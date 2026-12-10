"""Additive role, announcement and academic services for both server entrypoints."""
import json, os, re, secrets, hmac, smtplib, ssl
from email.message import EmailMessage
from urllib.request import Request, urlopen
from pathlib import Path
from .database import table_columns, insert_id
ACADEMIC = json.loads((Path(__file__).resolve().parents[1] / 'data' / 'academic.json').read_text(encoding='utf-8'))

def migrate(c):
    cols = table_columns(c, 'users')
    for name, decl in [('role', "TEXT NOT NULL DEFAULT 'participant'"), ('phone', "TEXT NOT NULL DEFAULT ''"), ('email_opt', 'INTEGER NOT NULL DEFAULT 0'), ('wa_opt', 'INTEGER NOT NULL DEFAULT 0')]:
        if name not in cols:
            c.execute(f'ALTER TABLE users ADD COLUMN {name} {decl}')
    c.executescript("CREATE TABLE IF NOT EXISTS assignments(user_id INTEGER REFERENCES users(id),event_id TEXT,PRIMARY KEY(user_id,event_id));\n    CREATE TABLE IF NOT EXISTS announcements(id INTEGER PRIMARY KEY,event_id TEXT NOT NULL,title TEXT NOT NULL,message TEXT NOT NULL,created TEXT DEFAULT CURRENT_TIMESTAMP);\n    CREATE TABLE IF NOT EXISTS inbox(user_id INTEGER REFERENCES users(id),announcement_id INTEGER REFERENCES announcements(id),seen INTEGER DEFAULT 0,PRIMARY KEY(user_id,announcement_id));\n    CREATE TABLE IF NOT EXISTS delivery(id INTEGER PRIMARY KEY,user_id INTEGER REFERENCES users(id),announcement_id INTEGER REFERENCES announcements(id),channel TEXT NOT NULL,status TEXT DEFAULT 'pending',UNIQUE(user_id,announcement_id,channel));")

def announce(c, event_id, title, message):
    aid = insert_id(c, 'INSERT INTO announcements(event_id,title,message) VALUES(?,?,?)', (event_id, title, message))
    for u in c.execute('SELECT u.* FROM users u JOIN registrations r ON r.user_id=u.id WHERE r.event_id=?', (event_id,)).fetchall():
        c.execute('INSERT INTO inbox(user_id,announcement_id) VALUES(?,?)', (u['id'], aid))
        for channel, enabled in [('email', u['email_opt']), ('whatsapp', u['wa_opt'] and u['phone'])]:
            if enabled:
                c.execute('INSERT INTO delivery(user_id,announcement_id,channel) VALUES(?,?,?)', (u['id'], aid, channel))
    return aid

def is_admin(u, b):
    return bool(u and u['role'] == 'admin' and u['active'])

def service(c, path, method, b, u, events, clean, pw, error):
    uid = u['id'] if u else None
    admin = is_admin(u, b)
    assigned = [r[0] for r in c.execute('SELECT event_id FROM assignments WHERE user_id=?', (uid,))] if uid and u['role'] == 'council' else []
    if path == '/api/academic' and method == 'GET':
        return (ACADEMIC, 200)
    if path == '/api/preferences' and method == 'POST':
        if not uid:
            return error('Sign in first.', 401)
        phone = clean(b.get('phone'), 20).replace(' ', '')
        if phone and (not re.fullmatch('\\+[1-9]\\d{7,14}', phone)):
            return error('Use international format, e.g. +91 followed by your mobile number.')
        if b.get('wa_opt') is True and (not phone):
            return error('WhatsApp requires a phone number.')
        c.execute('UPDATE users SET phone=?,email_opt=?,wa_opt=? WHERE id=?', (phone, int(b.get('email_opt') is True), int(b.get('wa_opt') is True), uid))
        return ({'message': 'Contact preferences saved.'}, 200)
    if path == '/api/inbox' and method == 'GET':
        if not uid:
            return error('Sign in first.', 401)
        return ({'items': [dict(r) for r in c.execute('SELECT a.*,i.seen FROM inbox i JOIN announcements a ON a.id=i.announcement_id WHERE i.user_id=? ORDER BY a.id DESC', (uid,))]}, 200)
    if path == '/api/inbox/read' and method == 'POST':
        if not uid:
            return error('Sign in first.', 401)
        c.execute('UPDATE inbox SET seen=1 WHERE user_id=?', (uid,))
        return ({'message': 'Marked as read.'}, 200)
    if path == '/api/admin/council' and method == 'POST':
        if not admin:
            return error('Admin access denied.', 403)
        if b.get('action') in ('assign', 'revoke'):
            return error('Use Administrator User Management to change assignments.', 403)
        return ({'assignments': [dict(r) for r in c.execute('SELECT u.name,u.email,a.event_id FROM assignments a JOIN users u ON u.id=a.user_id ORDER BY u.name')]}, 200)
    if path == '/api/council/dashboard' and method == 'GET':
        if not uid or u['role'] != 'council':
            return error('Council account required.', 403)
        regs = [dict(r) for r in c.execute('SELECT r.*,u.name,u.email,u.college,u.phone FROM registrations r JOIN users u ON u.id=r.user_id JOIN assignments a ON a.event_id=r.event_id AND a.user_id=? ORDER BY r.created DESC', (uid,))]
        return ({'events': [events[e] for e in assigned if e in events], 'registrations': regs, 'announcements': [dict(r) for r in c.execute('SELECT n.* FROM announcements n JOIN assignments a ON a.event_id=n.event_id AND a.user_id=? ORDER BY n.id DESC', (uid,))]}, 200)
    if path == '/api/council/checkin' and method == 'POST':
        if not uid or u['role'] != 'council':
            return error('Council account required.', 403)
        n = c.execute("UPDATE registrations SET checked_in=? WHERE id=? AND (registration_status='confirmed' OR ?=0) AND event_id IN (SELECT event_id FROM assignments WHERE user_id=?)", (int(b.get('checked_in') is True), clean(b.get('id')), int(b.get('checked_in') is True), uid)).rowcount
        if n:
            from . import access360
            access360.audit(c, uid, 'Attendance updated: ' + clean(b.get('id')))
        return ({'message': 'Check-in updated.'}, 200) if n else error('Pass not found in assigned events.', 404)
    if path == '/api/announce' and method == 'POST':
        ev = clean(b.get('event_id'))
        title = clean(b.get('title'))
        msg = clean(b.get('message'), 2000)
        if not admin and ev not in assigned:
            return error('Not assigned to this event.', 403)
        if ev not in events or not title or (not msg):
            return error('Enter event, title and message.')
        aid = announce(c, ev, title, msg)
        from . import access360
        access360.audit(c, uid, f'Published announcement #{aid} for {ev}')
        return ({'message': 'Update published to registered participants. Opted-in external deliveries are queued.', 'id': aid}, 201)
    return None

def academic_answer(question):
    q = question.lower()
    words = set(re.findall('[a-z]+', q))
    schools = ACADEMIC['schools']
    aliases = {'aiml': 'ai & ml', 'aids': 'ai & data science', 'btech': 'b.tech', 'bdes': 'b.des', 'computer engg': 'computer engineering', 'cs': 'computer science', 'syllabus': 'syllabus'}
    for a, b in aliases.items():
        q = re.sub('\\b' + re.escape(a) + '\\b', b, q)
    if words & {'admission', 'admissions', 'eligibility', 'scholarship', 'scholarships', 'fees', 'lateral', 'diploma', 'apply'} and words & {'university', 'course', 'courses', 'btech', 'bca', 'mba', 'degree', 'college', 'syllabus', 'admission', 'admissions', 'scholarship', 'scholarships', 'lateral', 'diploma'}:
        return ACADEMIC['admissions'] + '\n\nOfficial admissions: https://atharvauniversity.org/admission-contact-us'
    academic = bool(words & {'syllabus', 'curriculum', 'semester', 'course', 'courses', 'programme', 'programmes', 'degree', 'degrees', 'school', 'schools', 'bca', 'mca', 'mba', 'bba', 'btech', 'bdes', 'phd', 'bsc', 'msc', 'architecture', 'hospitality', 'culinary', 'psychology', 'law', 'humanities', 'facilities', 'library', 'laboratory', 'labs', 'academic', 'admissions', 'admission', 'engineering'})
    if not academic:
        return None
    if words & {'facilities', 'library', 'labs', 'laboratory'}:
        return ACADEMIC['facilities'] + '\n\nhttps://atharvauniversity.org/central-facilities\nhttps://atharvauniversity.org/library'
    matched = []
    for s in schools:
        if s['name'].lower() in q or any((p.lower() in q for p in s['programmes'])) or any((n.lower() in q for n, _ in s.get('curricula', []))):
            matched.append(s)
    if not matched:
        for s in schools:
            if any((t in q for t in [s['name'].split(' & ')[0].lower(), *[p.lower().split(' ')[0] for p in s['programmes'] if p.split(' ')[0] in ('BCA', 'MCA', 'MBA', 'BBA', 'B.Arch', 'LL.B')]])):
                matched.append(s)
    if matched:
        return '\n\n'.join((s['name'] + '\n' + s['focus'] + '\n' + '\n'.join(('• ' + p for p in s['programmes'])) + '\nOfficial curriculum resources:\n' + '\n'.join((n + ': ' + url for n, url in s.get('curricula', []))) + '\n' + s.get('url', 'https://atharvauniversity.org/undergraduate-programs') for s in matched)) + '\n\nExact semester subjects, credits and current syllabus must be checked against the official programme curriculum; the local guide does not contain every semester table.'
    return 'Academic programmes at Atharva University\n\n' + '\n'.join(('• ' + s['name'] + ': ' + ', '.join(s['programmes']) for s in schools)) + '\n\nPhD study is also advertised. For exact semester syllabus, select a course: https://atharvauniversity.org/undergraduate-programs\nPostgraduate details: https://atharvauniversity.org/postgraduate-programs'

def deliver_one(row):
    if row['channel'] == 'email':
        from . import access360
        if not access360.smtp_configured(): return 'not configured'
        if not access360.send_smtp(row['email'], 'TECHITHON: ' + row['title'], row['message']): return 'failed'
    else:
        phone_id = os.getenv('WA_PHONE_ID')
        token = os.getenv('WA_TOKEN')
        template = os.getenv('WA_TEMPLATE')
        version = os.getenv('WA_GRAPH_VERSION')
        if not all((phone_id, token, template, version)):
            return 'not configured'
        if not re.fullmatch('v\\d+\\.\\d+', version) or not phone_id.isdigit():
            return 'invalid configuration'
        payload = {'messaging_product': 'whatsapp', 'to': row['phone'].lstrip('+'), 'type': 'template', 'template': {'name': template, 'language': {'code': os.getenv('WA_LANGUAGE', 'en')}, 'components': [{'type': 'body', 'parameters': [{'type': 'text', 'text': row['title']}, {'type': 'text', 'text': row['message']}]}]}}
        req = Request(f'https://graph.facebook.com/{version}/{phone_id}/messages', data=json.dumps(payload).encode(), headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'}, method='POST')
        with urlopen(req, timeout=15) as resp:
            json.load(resp)
    return 'accepted by provider'
