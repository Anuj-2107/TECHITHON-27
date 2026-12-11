"""Authoritative event dates, provenance, registration decisions and admin publishing.

All clients consume the same status. The clock is UTC internally; published
registration boundaries must include an offset (normally +05:30 for IST).
"""
import json
import re
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from .database import table_columns, table_exists

ROOT = Path(__file__).resolve().parents[1]
SEEDS = json.loads((ROOT / 'data/events.json').read_text(encoding='utf-8'))
SEED_IDS = {event['id'] for event in SEEDS}


def parse_time(value):
    """Reject naive timestamps; never infer a registration deadline."""
    value = datetime.fromisoformat(value)
    if value.tzinfo is None:
        raise ValueError('Registration timestamps must include a timezone offset.')
    return value


def registration_status(event, now=None):
    """Compute availability, independent of browser time or UI state."""
    now = now or datetime.now(timezone.utc)
    if event.get('archived'):
        return 'archived'
    if event.get('verification') != 'confirmed':
        return 'unverified'
    if event.get('registration_mode') not in ('external', 'internal'):
        return 'unavailable'
    if event.get('registration_mode') == 'external' and not event.get('registration_url'):
        return 'unavailable'
    try:
        opening = parse_time(event['registration_start'])
        closing = parse_time(event['registration_end'])
    except (KeyError, ValueError, TypeError):
        return 'unknown'
    if opening > closing:
        return 'unknown'
    if now < opening:
        return 'upcoming'
    if now > closing:
        return 'closed'
    return 'open'


def migrate(conn, events, seed_defaults=True):
    """One-time additive migration; retain original event IDs and foreign keys."""
    conn.execute('CREATE TABLE IF NOT EXISTS source_checks(url TEXT PRIMARY KEY, fingerprint TEXT, status TEXT, checked_at TEXT, note TEXT)')
    if 'pending_review' not in table_columns(conn, 'source_checks'):
        conn.execute('ALTER TABLE source_checks ADD COLUMN pending_review INTEGER NOT NULL DEFAULT 0')
    conn.execute('CREATE TABLE IF NOT EXISTS catalogue_migrations(name TEXT PRIMARY KEY)')
    if conn.execute("SELECT 1 FROM catalogue_migrations WHERE name='source-catalogue-v1'").fetchone():
        return
    # Only known sample IDs are archived. User-created events remain reviewable.
    sample_ids = {e['id'] for e in json.loads((ROOT/'data/legacy_events.json').read_text(encoding='utf-8'))}
    for row in conn.execute('SELECT id,payload FROM event_catalog').fetchall():
        event = json.loads(row['payload'])
        if row['id'] in sample_ids:
            event.update(archived=True, verification='unverified', registration_mode='none')
            conn.execute('UPDATE event_catalog SET payload=? WHERE id=?', (json.dumps(event), row['id']))
    if seed_defaults:
        for event in SEEDS:
            conn.execute('INSERT INTO event_catalog(id,payload) VALUES(?,?) ON CONFLICT DO NOTHING', (event['id'], json.dumps(event)))
        conn.execute("INSERT INTO catalogue_migrations VALUES('source-catalogue-v1')")


def refresh(conn, data, events):
    """Reload on each API request so all views and workers agree with SQLite."""
    # Keep authoritative seed information current while preserving administrator overrides.
    overrides = {r['id']: json.loads(r['payload']) for r in conn.execute('SELECT id,payload FROM event_overrides')}
    for seed in SEEDS:
        existing = conn.execute('SELECT payload FROM event_catalog WHERE id=?', (seed['id'],)).fetchone()
        if existing is None:
            conn.execute('INSERT INTO event_catalog(id,payload) VALUES(?,?)', (seed['id'], json.dumps(seed)))
        elif seed['id'] not in overrides:
            conn.execute('UPDATE event_catalog SET payload=? WHERE id=?', (json.dumps(seed), seed['id']))
    events.clear()
    checks = {r['url']: dict(r) for r in conn.execute('SELECT url,status,checked_at,note,pending_review FROM source_checks')}
    for row in conn.execute('SELECT id,payload FROM event_catalog'):
        event = json.loads(row['payload'])
        event.update(overrides.get(row['id'], {}))
        event['id'] = row['id']
        event.setdefault('verification', 'unverified')
        event.setdefault('registration_mode', 'none')
        event.setdefault('archived', False)
        event['source_check'] = checks.get(event.get('source_url'), {})
        event['registration_status'] = registration_status(event)
        events[row['id']] = event
    # Publish only the contact details explicitly accepted in the invitation, not profile edits.
    from . import rbac
    for e in events.values(): e['volunteer_contacts'] = []
    # First initialization runs before the invitation migration.
    if table_exists(conn, 'volunteer_invitations'):
        for user in conn.execute("SELECT * FROM users WHERE role='council' AND active=1 AND verified=1").fetchall():
            if not rbac.approved_grants(conn,user): continue
            rows=conn.execute("SELECT a.event_id,i.name,i.email,i.phone FROM assignments a JOIN volunteer_invitations i ON i.id=a.invitation_id WHERE a.user_id=? AND i.status='accepted'",(user['id'],))
            for row in rows:
                e=events.get(row['event_id'])
                if e and not e.get('archived') and e.get('verification')=='confirmed':
                    e['volunteer_contacts'].append({k:row[k] for k in ('name','email','phone')})
    data['events'] = list(events.values())


def public_data(data):
    active = [e.copy() for e in data['events'] if not e.get('archived') and e.get('verification')=='confirmed']
    active.sort(key=lambda e: (e.get('date') or '9999', e.get('time') or '99', e['name']))
    return {**data, 'events': active,
            'archived_events': [{'id': e['id'], 'name': e['name']} for e in data['events'] if e.get('archived')],
            'server_time': datetime.now(timezone.utc).isoformat()}


def safe_url(value):
    if not value:
        return ''
    u = urlsplit(value)
    if u.scheme != 'https' or not u.netloc or u.username or u.password or any(ch.isspace() for ch in value):
        raise ValueError('Enter a valid HTTPS source or registration link.')
    return value


def service(conn, path, method, body, user, events, error):
    if path != '/api/admin/catalogue' or method != 'POST':
        return None
    if not user or user['role'] != 'admin':
        return error('Administrator login required.', 403)
    if body.get('action') != 'save':
        return {'events': list(events.values()), 'source_checks': [dict(r) for r in conn.execute('SELECT url,status,checked_at,note,pending_review FROM source_checks')]}, 200
    if not isinstance(body.get('id'), str):
        return error('Select an event.')
    event = events.get(body['id'])
    if not event:
        return error('Event not found.', 404)
    try:
        # Existing event details are retained. This editor manages provenance and dates.
        fields = {k: str(body.get(k, '')).strip()[:1000] for k in (
            'date', 'end_date', 'time', 'registration_start', 'registration_end',
            'source_url', 'registration_url', 'source_label', 'organiser', 'verification', 'registration_mode', 'poster_url')}
        fields['archived'] = body.get('archived') is True
        raw_capacity = body.get('capacity',event.get('capacity'))
        fields['capacity'] = None if raw_capacity in (None,'') else int(raw_capacity)
        if fields['capacity'] is not None and not 1 <= fields['capacity'] <= 100000: raise ValueError('Capacity must be 1–100000 registrations or blank for unlimited.')
        if fields['verification'] not in ('confirmed', 'unverified') or fields['registration_mode'] not in ('internal', 'external', 'none'):
            raise ValueError('Select a valid verification and registration type.')
        if fields['date']:
            start = date.fromisoformat(fields['date'])
            end = date.fromisoformat(fields['end_date'] or fields['date'])
            if end < start:
                raise ValueError('End date must not precede the event date.')
        elif fields['verification'] == 'confirmed':
            raise ValueError('A confirmed event needs a date.')
        if fields['time'] and not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', fields['time']):
            raise ValueError('Time must use HH:MM.')
        for key in ('source_url', 'registration_url', 'poster_url'):
            if key=='poster_url' and fields[key]=='/media/poster/'+event['id'] and conn.execute('SELECT 1 FROM event_posters WHERE event_id=?',(event['id'],)).fetchone(): continue
            fields[key] = safe_url(fields[key])
        if fields['verification'] == 'confirmed' and not fields['source_url']:
            raise ValueError('A confirmed event needs its original source.')
        if fields['registration_mode'] == 'external' and not fields['registration_url']:
            raise ValueError('External registration needs an official form link.')
        if fields['registration_mode'] != 'none' and fields['verification'] == 'confirmed':
            if parse_time(fields['registration_start']) > parse_time(fields['registration_end']):
                raise ValueError('Registration closing must follow opening.')
            if fields['registration_mode'] == 'internal' and not 1 <= event.get('team', 0) <= 20:
                raise ValueError('Set a valid team size in the event editor first.')
        fields['verified_at'] = datetime.now(timezone.utc).date().isoformat() if fields['verification'] == 'confirmed' else ''
        fields['source_reviewed_at'] = datetime.now(timezone.utc).date().isoformat()
    except (ValueError, TypeError) as exc:
        return error(str(exc) or 'Invalid event details.')
    # Preserve unrelated administrative overrides and update in a single transaction.
    old = conn.execute('SELECT payload FROM event_overrides WHERE id=?', (event['id'],)).fetchone()
    payload = json.loads(old[0]) if old else {}
    payload.update(fields)
    conn.execute('INSERT INTO event_overrides VALUES(?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload', (event['id'], json.dumps(payload)))
    conn.execute("UPDATE source_checks SET status='reviewed',pending_review=0,note='Administrator reviewed the source' WHERE url=? AND status IN ('changed','baseline')", (fields['source_url'],))
    from .upgrade import announce
    if any(event.get(k) != fields[k] for k in ('date','end_date','time','registration_start','registration_end','verification','archived')):
        announce(conn, event['id'], 'Event schedule or availability updated', event['name']+' — check the latest event listing.')
    return {'message': 'Catalogue saved. All public views use these details.'}, 200
