"""Shared SQLite application logic. Festival data and participant services."""
import os, json, secrets, hashlib, hmac, re, time, io, sys
from pathlib import Path
from contextlib import contextmanager
ROOT = Path(__file__).resolve().parents[1]
from . import upgrade, access360, rbac, catalog, official, otp, assistant, volunteers, posters
from .database import connect as database_connect, table_columns, advisory_lock

# Local configuration works with both Flask and the dependency-free preview.
def load_env():
    from .envfile import read
    from .config import is_render_deployment
    if is_render_deployment(): return
    for key, value in read(ROOT / '.env').items():
        os.environ.setdefault(key, value)

load_env()
# Bundled BSD-licensed QR encoder for the no-install local preview.
sys.path.append(str(ROOT / 'vendor'))
DATA = json.loads((ROOT / 'data' / 'site.json').read_text(encoding='utf-8'))
# Legacy IDs are retained only for existing registrations and historical records.
DATA['events'] = json.loads((ROOT / 'data' / 'legacy_events.json').read_text(encoding='utf-8'))
EVENTS = {e['id']: e for e in DATA['events']}
GAMES = {'reaction': 500, 'quiz': 500, 'typing': 500, 'maze': 500, 'carrom': 500, 'chess': 500}
DB = Path(os.environ.get('TECH_DB', ROOT / 'instance' / 'techithon.db'))

@contextmanager
def connect():
    with database_connect(DB) as connection:
        yield connection

def init(seed_defaults=True):
    with connect() as c:
        advisory_lock(c, "techithon-schema-v2")
        c.executescript('CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,name TEXT NOT NULL,email TEXT UNIQUE NOT NULL, college TEXT NOT NULL,password TEXT NOT NULL, token TEXT UNIQUE);\n        CREATE TABLE IF NOT EXISTS registrations(id TEXT PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id),event_id TEXT NOT NULL, team TEXT NOT NULL, members TEXT NOT NULL,created TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(user_id,event_id));\n        CREATE TABLE IF NOT EXISTS scores(user_id INTEGER NOT NULL REFERENCES users(id),game TEXT NOT NULL,score INTEGER NOT NULL,PRIMARY KEY(user_id,game));')
        c.execute('CREATE TABLE IF NOT EXISTS event_overrides(id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
        c.execute('CREATE TABLE IF NOT EXISTS discoveries(user_id INTEGER NOT NULL REFERENCES users(id), secret TEXT NOT NULL, PRIMARY KEY(user_id,secret))')
        upgrade.migrate(c)
        access360.migrate(c)
        otp.migrate(c)
        rbac.migrate(c, EVENTS, seed_defaults=seed_defaults)
        catalog.migrate(c, EVENTS, seed_defaults=seed_defaults)
        if seed_defaults:
            catalog.refresh(c, DATA, EVENTS)
        volunteers.migrate(c)
        assistant.migrate(c)
        posters.migrate(c)
        if 'checked_in' not in table_columns(c, 'registrations'):
            c.execute('ALTER TABLE registrations ADD COLUMN checked_in INTEGER NOT NULL DEFAULT 0')
        if seed_defaults:
            seed_admin(c)

def seed_admin(c=None, email=None, password=None, name=None):
    """Idempotently seed the initial administrator from env vars or explicit arguments."""
    email = (email if email is not None else os.environ.get('ADMIN_EMAIL', '')).strip().lower()
    password = password if password is not None else os.environ.get('ADMIN_PASSWORD', '')
    name = (name if name is not None else os.environ.get('ADMIN_NAME', 'Administrator')).strip()[:120] or 'Administrator'
    if not email or not password:
        return False
    if not re.fullmatch('[^\\s@]+@[^\\s@]+\\.[^\\s@]+', email) or email.endswith('.invalid'):
        raise ValueError('ADMIN_EMAIL must be a valid real email address.')
    minimum = 12 if access360.production() else 6
    def _apply(conn):
        row = conn.execute('SELECT id,role FROM users WHERE email=?', (email,)).fetchone()
        if row:
            if row['role'] != 'admin':
                raise ValueError('ADMIN_EMAIL belongs to a non-admin account. Use a separate administrator email.')
            return False
        if not minimum <= len(password) <= 128:
            raise ValueError(f'ADMIN_PASSWORD must be {minimum}–128 characters.')
        conn.execute("INSERT INTO users(name,email,college,password,role,verified,active) VALUES(?,?,?,?, 'admin',1,1)", (name, email, 'Atharva University', pw(password)))
        return True
    if c is not None:
        return _apply(c)
    with connect() as conn:
        return _apply(conn)

def pw(password, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt + ':' + hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), 600000).hex()

def clean(x, n=120):
    return str(x or '').strip()[:n]

def error(msg, status=400):
    return ({'error': msg}, status)
import threading
_request_lock = threading.RLock()

def handle(path, method, body, token='', client_id=''):
    # Network retrieval must not hold the shared SQLite request lock.
    if path == '/api/assistant' and method == 'POST':
        if not isinstance(body, dict):
            return error('Invalid request')
        raw_question = body.get('question')
        if not isinstance(raw_question, str):
            return error('Enter a university question.')
        question = clean(raw_question, 500)
        if not question:
            return error('Enter a question.')
        history = assistant.normalize_history(body.get('history'))
        with _request_lock, connect() as c:
            if not assistant.allow_request(c, client_id):
                return error('Too many chatbot requests. Please wait a minute and try again.', 429)
            catalog.refresh(c, DATA, EVENTS)
            public_events = [e.copy() for e in DATA['events'] if not e.get('archived') and e.get('verification') == 'confirmed']
            approved_knowledge = [dict(row) for row in c.execute('SELECT title,content,source_url FROM assistant_knowledge ORDER BY updated_at DESC LIMIT 100')]
        result = assistant.answer(question, clean(body.get('topic'), 180), public_events, history, approved_knowledge)
        with _request_lock, connect() as c:
            result['answer_id'] = assistant.record_query(c, question, result)
        return result, 200
    if path == '/api/official-updates' and method == 'GET':
        return official.updates(), 200
    with _request_lock:
        return _handle(path, method, body, token)

def _handle(path, method, body, token=''):
    if not isinstance(body, dict):
        return error('Invalid request')
    with connect() as c:
        catalog.refresh(c, DATA, EVENTS)
        u = c.execute('SELECT * FROM users WHERE token=? AND session_expires>?', (rbac.digest(token), int(time.time()))).fetchone() if token else None
        if u and (os.getenv('TECH_HTTPS') == '1' or os.getenv('TECH_DISABLE_DEMO') == '1') and (u['email'] in ('admin@example.invalid', 'council@example.invalid', 'participant@example.invalid')):
            u = None
        if u and (not u['active'] or (u['role'] == 'council' and access360.verify_required() and not u['verified'])):
            u = None
        # Never trust a council role without a verified, administrator-approved email grant.
        if u and u['role'] == 'council' and not rbac.council_allowed(c, u):
            c.execute('UPDATE users SET token=NULL,session_expires=0 WHERE id=?', (u['id'],))
            u = None
        if u and u['email'].endswith('.invalid') and os.getenv('TECH_LOCAL_DEMO') != '1':
            u = None
        uid = u['id'] if u else None
        poster_result=posters.service(c,path,method,body,u,EVENTS,error)
        if poster_result is not None: return poster_result
        # Source/date publication has its own validated administrator endpoint.
        catalogue_result = catalog.service(c, path, method, body, u, EVENTS, error)
        if catalogue_result is not None:
            return catalogue_result
        if path in ('/api/admin/event', '/api/council/event') and method == 'POST':
            source_event = EVENTS.get(clean(body.get('id')))
            if source_event and source_event.get('source_url') and (body.get('time') != source_event.get('time')):
                return error('Use the administrator catalogue editor to change source-backed event times.', 403)
        protected = rbac.service(c, path, method, body, u, EVENTS, clean, error)
        if protected is not None:
            return protected
        team_result = volunteers.service(c, path, method, body, u, EVENTS, clean, pw, error)
        if team_result is not None:
            return team_result
        otp_result = otp.service(c, path, method, body, error)
        if otp_result is not None:
            return otp_result
        new = access360.service(c, path, method, body, u, DATA, EVENTS, pw, error)
        if new is not None:
            return new
        assistant_result = assistant.service(c, path, method, body, u, EVENTS, error)
        if assistant_result is not None:
            return assistant_result
        special = upgrade.service(c, path, method, body, u, EVENTS, clean, pw, error)
        if special is not None:
            return special
        if path == '/api/health' and method == 'GET':
            return ({'status': 'ok', 'database': 'connected', 'release':'startup-v5'}, 200)
        if path == '/api/data' and method == 'GET':
            return (catalog.public_data(DATA), 200)
        if path in ('/api/signup', '/api/login') and method == 'POST':
            email = clean(body.get('email'), 254).lower()
            password = str(body.get('password', ''))
            if not re.fullmatch('[^\\s@]+@[^\\s@]+\\.[^\\s@]+', email) or not (8 if path.endswith('signup') else 1) <= len(password) <= 128:
                return error('Enter a valid email and password.' if path.endswith('login') else 'Use a password of 8–128 characters.')
            t = secrets.token_urlsafe(32)
            hashed = rbac.digest(t)
            expires = int(time.time()) + rbac.SESSION_TTL
            if path.endswith('signup'):
                if email.endswith('.invalid'):
                    return error('Use a real email address.')
                name = clean(body.get('name'))
                college = clean(body.get('college'))
                if not name:
                    return error('Name is required.')
                if password != body.get('confirm'):
                    return error('Passwords must match.')
                phone = clean(body.get('phone'), 20).replace(' ', '')
                if re.fullmatch(r'[6-9]\d{9}',phone): phone='+91'+phone
                if not re.fullmatch(r'\+[1-9]\d{7,14}', phone):
                    return error('Enter an international phone number, e.g. +91 followed by your mobile number.')
                advisory_lock(c, 'volunteer-account:' + email)
                created = c.execute(
                    'INSERT INTO users(name,email,college,password,token,phone,session_expires) '
                    'VALUES(?,?,?,?,?,?,?) ON CONFLICT(email) DO NOTHING',
                    (name, email, college, pw(password), hashed, phone, expires),
                )
                if not created.rowcount:
                    return error('Account already exists. Please sign in.', 409)
                return {'token': t, 'message': 'Account created. Welcome to TECHITHON!'}, 201
            else:
                now = int(time.time())
                advisory_lock(c, 'login:' + email)
                limit = c.execute('SELECT * FROM login_limits WHERE email=?', (email,)).fetchone()
                if limit and limit['until'] > now and (limit['failures'] >= 8):
                    return error('Too many attempts. Try again in 15 minutes.', 429)
                row = c.execute('SELECT * FROM users WHERE email=?', (email,)).fetchone()
                stored = row['password'] if row else '0' * 32 + ':' + '0' * 64
                try:
                    valid = hmac.compare_digest(stored, pw(password, stored.split(':')[0]))
                except (ValueError, TypeError):
                    valid = False
                if not row or not valid:
                    attempts = limit['failures'] + 1 if limit and limit['until'] > now else 1
                    c.execute('INSERT INTO login_limits VALUES(?,?,?) ON CONFLICT(email) DO UPDATE SET failures=excluded.failures,until=excluded.until', (email, attempts, now + 900))
                    return error('Incorrect email or password.', 401)
                c.execute('DELETE FROM login_limits WHERE email=?', (email,))
                if not row['active']:
                    return error('Account inactive. Contact your administrator.', 403)
                if row['role'] == 'council' and access360.verify_required() and not row['verified']:
                    return error('Verify your email or accept your invitation before signing in.', 403)
                if (os.getenv('TECH_HTTPS') == '1' or os.getenv('TECH_DISABLE_DEMO') == '1') and row['email'] in ('admin@example.invalid', 'council@example.invalid', 'participant@example.invalid'):
                    return error('Local test accounts are disabled for HTTPS deployment.', 403)
                if row['email'].endswith('.invalid') and os.getenv('TECH_LOCAL_DEMO') != '1':
                    return error('Test accounts require the explicit local demo launcher.', 403)
                if row['role'] == 'council' and not rbac.council_allowed(c, row):
                    return error('Volunteer access requires activation of the exact email approved by the administrator. Contact the organiser.', 403)
                # Roles are always read from SQLite; ignore any frontend role field.
                c.execute('UPDATE users SET token=?,session_expires=? WHERE id=?', (hashed, expires, row['id']))
                access360.audit(c, row['id'], 'Login successful')
            return ({'token': t, 'message': 'Welcome to TECHITHON!'}, 200)
        if path == '/api/logout' and method == 'POST':
            if token:
                c.execute('UPDATE users SET token=NULL,session_expires=0 WHERE token=?', (rbac.digest(token),))
            return ({'message': 'Signed out'}, 200)
        if path == '/api/leaderboard' and method == 'GET':
            rows = c.execute('SELECT u.name, SUM(s.score) xp FROM scores s JOIN users u ON s.user_id=u.id GROUP BY u.id ORDER BY xp DESC,u.name LIMIT 20').fetchall()
            return ({'leaders': [dict(r) for r in rows]}, 200)
        if path == '/api/discover' and method == 'POST':
            if not uid:
                return error('Sign in to unlock this achievement.', 401)
            secret = clean(body.get('secret'))
            if secret not in ('core', 'history', 'arena'):
                return error('Unknown discovery.')
            count = c.execute('INSERT INTO discoveries(user_id,secret) VALUES(?,?) ON CONFLICT DO NOTHING', (uid, secret)).rowcount
            return ({'message': 'Achievement unlocked!' if count else 'Already discovered.'}, 200)
        if path in ('/api/admin', '/api/admin/checkin', '/api/admin/event') and method == 'POST':
            key = os.environ.get('TECH_ADMIN_KEY', '')
            if not upgrade.is_admin(u, body):
                return error('Admin access denied or not configured.', 403)
            if path == '/api/admin/event':
                e = EVENTS.get(clean(body.get('id')))
                if not e:
                    return error('Unknown event.', 404)
                update = {k: clean(body.get(k), 500 if k == 'description' else 120) for k in ('name', 'description', 'venue', 'time', 'duration', 'coordinator', 'phone', 'fee', 'prize', 'email')}
                if 'email' not in body:
                    update['email'] = e.get('email', '')
                if update['email'] and (not re.fullmatch('[^\\s@]+@[^\\s@]+\\.[^\\s@]+', update['email'])):
                    return error('Enter a valid contact email.')
                update['contact_sample'] = update['email'].endswith('.invalid') or update['phone'].startswith('000')
                if not all((update[k] for k in ('name', 'description', 'venue', 'duration'))) or (update['time'] and (not re.fullmatch('(?:[01]\\d|2[0-3]):[0-5]\\d', update['time']))):
                    return error('Complete the required fields and use HH:MM.')
                if update['phone'] and (not re.fullmatch('[+0-9 ()-]{7,24}', update['phone'])):
                    return error('Enter a valid public contact number.')
                prior = c.execute('SELECT payload FROM event_overrides WHERE id=?', (e['id'],)).fetchone()
                merged = json.loads(prior[0]) if prior else {}
                merged.update(update)
                c.execute('INSERT INTO event_overrides VALUES(?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload', (e['id'], json.dumps(merged)))
                changed = [k for k in update if e.get(k) != update[k]]
                e.update(update)
                if changed:
                    upgrade.announce(c, e['id'], 'Event details updated', e['name'] + ' — ' + ', '.join((k + ': ' + str(update[k]) for k in changed)))
            if path == '/api/admin/checkin':
                count = c.execute("UPDATE registrations SET checked_in=? WHERE id=? AND (registration_status='confirmed' OR ?=0)", (1 if body.get('checked_in') is True else 0, clean(body.get('id')), 1 if body.get('checked_in') is True else 0)).rowcount
                if not count:
                    return error('Confirmed pass not found.', 404)
                access360.audit(c, uid, 'Attendance updated: ' + clean(body.get('id')))
            rows = c.execute('SELECT r.id,u.name,u.email,u.college,u.phone,r.event_id,r.team,r.members,r.created,r.checked_in,r.registration_status FROM registrations r JOIN users u ON u.id=r.user_id ORDER BY r.created DESC').fetchall()
            user_counts = {r['role']: r['cnt'] for r in c.execute('SELECT role,COUNT(*) cnt FROM users GROUP BY role')}
            reg_counts = {r['registration_status']: r['cnt'] for r in c.execute('SELECT registration_status,COUNT(*) cnt FROM registrations GROUP BY registration_status')}
            assign_rows = c.execute('SELECT a.event_id,u.id,u.name,u.email FROM assignments a JOIN users u ON u.id=a.user_id ORDER BY u.name').fetchall()
            event_managers = {}
            for ar in assign_rows:
                event_managers.setdefault(ar['event_id'], []).append({'id': ar['id'], 'name': ar['name'], 'email': ar['email']})
            listed_events = [event for event in DATA['events'] if not event.get('archived')]
            stats = {'users': sum(user_counts.values()), 'candidates': user_counts.get('participant', 0), 'council': user_counts.get('council', 0), 'admins': user_counts.get('admin', 0), 'registrations': len(rows), 'confirmed': reg_counts.get('confirmed', 0), 'pending': reg_counts.get('pending', 0), 'rejected': reg_counts.get('rejected', 0), 'checked_in': sum((1 for r in rows if r['checked_in'])), 'events': len(listed_events)}
            return ({'registrations': [dict(r) for r in rows], 'events': listed_events, 'stats': stats, 'event_managers': event_managers}, 200)
        if path == '/api/me' and method == 'GET':
            if not uid:
                return ({'user': None, 'registrations': [], 'scores': [], 'discoveries': []}, 200)
            regs = [dict(r) for r in c.execute('SELECT id,event_id,team,members,created,checked_in,registration_status FROM registrations WHERE user_id=? ORDER BY created DESC', (uid,))]
            scores = [dict(r) for r in c.execute('SELECT game,score FROM scores WHERE user_id=?', (uid,))]
            return ({'user': {k: u[k] for k in ('id', 'name', 'email', 'college', 'role', 'phone', 'email_opt', 'wa_opt', 'verified', 'created_at')}, 'assigned_events': [r[0] for r in c.execute('SELECT event_id FROM assignments WHERE user_id=?', (uid,))] if u['role']=='council' else [], 'registrations': regs, 'scores': scores, 'discoveries': [r[0] for r in c.execute('SELECT secret FROM discoveries WHERE user_id=?', (uid,))]}, 200)
        if path in ('/api/register', '/api/cancel', '/api/score', '/api/pass') and method == 'POST':
            if not uid:
                return error('Sign in first.', 401)
            if path == '/api/pass':
                r = c.execute("SELECT id FROM registrations WHERE id=? AND user_id=? AND registration_status='confirmed'", (clean(body.get('id')), uid)).fetchone()
                if not r:
                    return error('Pass not found.', 404)
                try:
                    import qrcode, qrcode.image.svg, base64
                    image = qrcode.make('TECHITHON27:' + r['id'], image_factory=qrcode.image.svg.SvgPathImage)
                    buf = io.BytesIO()
                    image.save(buf)
                    return ({'qr': 'data:image/svg+xml;base64,' + base64.b64encode(buf.getvalue()).decode()}, 200)
                except ImportError:
                    return ({'qr': None, 'message': 'Install qrcode for QR passes.'}, 200)
            if path == '/api/register':
                if u['role'] not in ('participant', 'council'):
                    return error('Use a candidate or volunteer account to register.', 403)
                e = EVENTS.get(clean(body.get('event_id')))
                if not e:
                    return error('Choose a valid event.')
                if u['role'] == 'council' and c.execute('SELECT 1 FROM assignments WHERE user_id=? AND event_id=?', (uid, e['id'])).fetchone():
                    return error('You cannot participate in a competition you manage.', 403)
                if catalog.registration_status(e) != 'open' or e.get('registration_mode') != 'internal':
                    return error('Local registration is unavailable. Check the event listing for the current status and official form.', 409)
                team = clean(body.get('team'))
                members = [clean(m) for m in str(body.get('members', '')).splitlines() if clean(m)]
                if len(members) > e['team'] - 1:
                    return error(f"Maximum {e['team']} participants including you.")
                if members and (not team):
                    return error('Enter a team name.')
                advisory_lock(c, 'event-registration:' + e['id'])
                capacity = e.get('capacity')
                if type(capacity) is int and capacity > 0:
                    used = c.execute("SELECT COUNT(*) FROM registrations WHERE event_id=? AND registration_status<>'rejected'",(e['id'],)).fetchone()[0]
                    if used >= capacity: return error('Event registration capacity reached.',409)
                rid = 'TECH-' + secrets.token_hex(5).upper()
                created = c.execute(
                    'INSERT INTO registrations(id,user_id,event_id,team,members) VALUES(?,?,?,?,?) '
                    'ON CONFLICT(user_id,event_id) DO NOTHING',
                    (rid, uid, e['id'], team, json.dumps(members)),
                )
                if not created.rowcount:
                    return error('You are already registered for this event.', 409)
                return ({'id': rid, 'message': 'Registration saved. Your pass is ready in Passport.'}, 201)
            if path == '/api/cancel':
                count = c.execute('DELETE FROM registrations WHERE id=? AND user_id=?', (clean(body.get('id')), uid)).rowcount
                return ({'message': 'Registration cancelled.'}, 200) if count else error('Pass not found.', 404)
            game = clean(body.get('game'))
            score = body.get('score')
            if game not in GAMES or type(score) is not int or (not 0 <= score <= GAMES[game]):
                return error('Invalid score.')
            c.execute('INSERT INTO scores(user_id,game,score) VALUES(?,?,?) ON CONFLICT(user_id,game) DO UPDATE SET score=max(score,excluded.score)', (uid, game, score))
            return ({'message': 'Personal best saved.'}, 200)
        return error('Not found.', 404)
