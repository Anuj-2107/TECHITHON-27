"""Role management, session expiry and additive schema migration."""
import hashlib, time, re, json, secrets
from .database import table_columns, is_postgres, ensure_postgres_constraint
SESSION_TTL = 12 * 3600
ROLES = ('participant', 'council', 'admin')

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

def migrate(c, events, seed_defaults=True):
    cols = table_columns(c, 'users')
    for name, decl in [('created_at', 'TEXT'), ('session_expires', 'INTEGER NOT NULL DEFAULT 0')]:
        if name not in cols:
            c.execute(f'ALTER TABLE users ADD COLUMN {name} {decl}')
    c.execute('UPDATE users SET created_at=COALESCE(created_at,CURRENT_TIMESTAMP) WHERE created_at IS NULL')
    if is_postgres(c):
        c.execute('ALTER TABLE users ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP::text')
    else:
        c.execute('CREATE TRIGGER IF NOT EXISTS user_created AFTER INSERT ON users WHEN NEW.created_at IS NULL BEGIN UPDATE users SET created_at=CURRENT_TIMESTAMP WHERE id=NEW.id; END')
    c.execute('CREATE TABLE IF NOT EXISTS event_catalog(id TEXT PRIMARY KEY, payload TEXT NOT NULL, created_by INTEGER REFERENCES users(id), created_at TEXT DEFAULT CURRENT_TIMESTAMP)')
    if seed_defaults:
        for e in events.values():
            c.execute('INSERT INTO event_catalog(id,payload) VALUES(?,?) ON CONFLICT DO NOTHING', (e['id'], json.dumps(e)))
    # Preserve old rows, and add FK enforcement to existing event_id relationships without rebuilding tables.
    if is_postgres(c):
        ensure_postgres_constraint(c, 'registrations', 'registrations_event_fk', 'FOREIGN KEY (event_id) REFERENCES event_catalog(id)')
        ensure_postgres_constraint(c, 'assignments', 'assignments_event_fk', 'FOREIGN KEY (event_id) REFERENCES event_catalog(id)')
        ensure_postgres_constraint(c, 'announcements', 'announcements_event_fk', 'FOREIGN KEY (event_id) REFERENCES event_catalog(id)')
        ensure_postgres_constraint(c, 'users', 'users_role_check', "CHECK (role IN ('participant','council','admin'))")
    else:
        for table in ('registrations', 'assignments'):
            for op in ('INSERT', 'UPDATE OF event_id'):
                name = table + '_event_' + op.split()[0].lower()
                c.execute(f"CREATE TRIGGER IF NOT EXISTS {name} BEFORE {op} ON {table} WHEN NOT EXISTS(SELECT 1 FROM event_catalog WHERE id=NEW.event_id) BEGIN SELECT RAISE(ABORT,'Unknown event'); END")
        for op in ('INSERT', 'UPDATE OF role'):
            c.execute(f"CREATE TRIGGER IF NOT EXISTS users_role_{op.split()[0].lower()} BEFORE {op} ON users WHEN NEW.role NOT IN ('participant','council','admin') BEGIN SELECT RAISE(ABORT,'Invalid role'); END")
    cols = table_columns(c, 'assignments')
    if 'assigned_by' not in cols:
        c.execute('ALTER TABLE assignments ADD COLUMN assigned_by INTEGER REFERENCES users(id)')
    if 'approved_email' not in cols:
        # Only migrate grants with recorded administrator provenance; role alone is not approval.
        c.execute('ALTER TABLE assignments ADD COLUMN approved_email TEXT')
        c.execute("""UPDATE assignments SET approved_email=(SELECT lower(trim(email)) FROM users WHERE id=assignments.user_id)
            WHERE assigned_by IN (SELECT id FROM users WHERE role='admin')""")
    cols = table_columns(c, 'registrations')
    if 'registration_status' not in cols:
        c.execute("ALTER TABLE registrations ADD COLUMN registration_status TEXT NOT NULL DEFAULT 'confirmed'")
    if is_postgres(c):
        ensure_postgres_constraint(c, 'registrations', 'registration_status_check', "CHECK (registration_status IN ('confirmed','pending','rejected'))")
    else:
        for op in ('INSERT', 'UPDATE OF registration_status'):
            c.execute(f"CREATE TRIGGER IF NOT EXISTS registration_status_{op.split()[0].lower()} BEFORE {op} ON registrations WHEN NEW.registration_status NOT IN ('confirmed','pending','rejected') BEGIN SELECT RAISE(ABORT,'Invalid registration status'); END")
    c.execute('CREATE INDEX IF NOT EXISTS registration_event_idx ON registrations(event_id)')
    c.execute('CREATE INDEX IF NOT EXISTS assignment_event_idx ON assignments(event_id)')
    c.execute('CREATE TABLE IF NOT EXISTS login_limits(email TEXT PRIMARY KEY, failures INTEGER NOT NULL, until INTEGER NOT NULL)')
    c.execute('UPDATE users SET token=NULL WHERE token IS NOT NULL AND session_expires=0')

def load_events(c, data, events):
    for r in c.execute('SELECT id,payload FROM event_catalog'):
        if r['id'] not in events:
            e = json.loads(r['payload'])
            events[r['id']] = e
            data['events'].append(e)
    for r in c.execute('SELECT id,payload FROM event_overrides'):
        if r['id'] in events:
            events[r['id']].update(json.loads(r['payload']))

def assignments(c, uid, ids, admin, invitation_id=None):
    """Every grant must refer to an explicitly accepted invitation for this email/event."""
    target=c.execute('SELECT email FROM users WHERE id=?',(uid,)).fetchone()
    invite=c.execute("SELECT * FROM volunteer_invitations WHERE id=? AND status='accepted' AND user_id=? AND admin_id=?",(invitation_id,uid,admin)).fetchone()
    if not target or not invite or target['email']!=invite['email'] or not set(ids)<=set(json.loads(invite['events'])):
        raise ValueError('An accepted invitation is required.')
    for ev in ids:
        c.execute("""INSERT INTO assignments(user_id,event_id,assigned_by,approved_email,invitation_id) VALUES(?,?,?,?,?)
            ON CONFLICT(user_id,event_id) DO UPDATE SET assigned_by=excluded.assigned_by,approved_email=excluded.approved_email,invitation_id=excluded.invitation_id""",(uid,ev,admin,target['email'],invitation_id))


def approved_grants(c,user):
    rows=c.execute("""SELECT a.event_id,a.approved_email,a.assigned_by,i.email,i.events,i.status,i.user_id,i.admin_id,u.role AS approver_role,u.active AS approver_active
        FROM assignments a LEFT JOIN volunteer_invitations i ON i.id=a.invitation_id
        LEFT JOIN users u ON u.id=a.assigned_by WHERE a.user_id=?""",(user['id'],)).fetchall()
    return bool(rows) and all(r['approved_email']==user['email']==r['email'] and r['status']=='accepted' and r['user_id']==user['id'] and r['admin_id']==r['assigned_by'] and r['approver_role']=='admin' and r['approver_active']==1 and r['event_id'] in json.loads(r['events']) for r in rows)

def council_allowed(c, user):
    return bool(user['active'] and user['verified'] and approved_grants(c, user))


def revoke_if_unassigned(c, uid):
    """Return an unassigned volunteer to candidate access and invalidate old credentials."""
    if not c.execute('SELECT 1 FROM assignments WHERE user_id=?', (uid,)).fetchone():
        c.execute("UPDATE users SET role='participant',token=NULL,session_expires=0 WHERE id=? AND role='council'", (uid,))
        c.execute("UPDATE access_links SET used=1 WHERE user_id=? AND purpose='invite'", (uid,))

def service(c, path, method, b, u, events, clean, error):
    """Enforce server-side RBAC for admin, council, and participant endpoints."""
    uid = u['id'] if u else None
    role = u['role'] if u else None
    if path.startswith('/api/admin') and role != 'admin':
        return error('Administrator login required.', 403)
    if path.startswith('/api/council/') and role != 'council':
        return error('Council login required.', 403)
    if path == '/api/profile' and method == 'POST':
        if not uid:
            return error('Sign in first.', 401)
        name = clean(b.get('name'))
        college = clean(b.get('college'))
        phone = clean(b.get('phone'), 20).replace(' ', '')
        if not name or not college or (phone and (not re.fullmatch('\\+[1-9]\\d{7,14}', phone))):
            return error('Enter a name, college and optional international phone number.')
        c.execute('UPDATE users SET name=?,college=?,phone=? WHERE id=?', (name, college, phone, uid))
        return ({'message': 'Profile updated.'}, 200)
    if path == '/api/admin/users' and method == 'POST':
        action = b.get('action', 'list')
        target = b.get('user_id')
        ids = b.get('events', [])
        if action != 'list':
            if type(target) is not int:
                return error('Select a valid user.')
            row = c.execute('SELECT * FROM users WHERE id=?', (target,)).fetchone()
            if not row:
                return error('User not found.', 404)
            if row['role'] == 'admin':
                return error('Administrator accounts must be managed from the server terminal.', 403)
            if action in ('promote','assign'):
                return error('Use Volunteer invitations. Explicit email acceptance is required.',403)
            elif action == 'demote':
                c.execute("UPDATE volunteer_invitations SET status='cancelled',digest=NULL WHERE email=? AND status IN ('pending','failed','expired')",(row['email'],))
                c.execute('DELETE FROM assignments WHERE user_id=?', (target,))
                c.execute("UPDATE users SET role='participant',token=NULL,session_expires=0 WHERE id=?", (target,))
                c.execute("UPDATE access_links SET used=1 WHERE user_id=? AND purpose='invite'", (target,))
            elif action in ('disable', 'enable'):
                c.execute('UPDATE users SET active=?,token=NULL,session_expires=0 WHERE id=?', (int(action == 'enable'), target))
                if action == 'disable':
                    c.execute("UPDATE volunteer_invitations SET status='cancelled',digest=NULL WHERE email=? AND status IN ('pending','failed','expired')",(row['email'],))
                    c.execute('UPDATE access_links SET used=1 WHERE user_id=?', (target,))
            else:
                return error('Unknown action.')
            c.execute('INSERT INTO access_log(user_id,action) VALUES(?,?)', (target, f'{action} by administrator #{uid}'))
        rows = []
        for row in c.execute('SELECT id,name,email,college,phone,role,active,verified,created_at FROM users ORDER BY name,email'):
            item = dict(row)
            item['events'] = [r[0] for r in c.execute('SELECT event_id FROM assignments WHERE user_id=?', (row['id'],))]
            rows.append(item)
        return ({'users': rows, 'message': 'User management updated.'}, 200)
    if path == '/api/admin/event/assign' and method == 'POST':
        return error('Use Volunteer invitations to grant access or revoke it in the volunteer directory.',403)
    if path in ('/api/admin/registration', '/api/council/registration') and method == 'POST':
        status = b.get('status')
        rid = clean(b.get('id'))
        if status not in ('confirmed', 'pending', 'rejected'):
            return error('Invalid registration status.')
        sql = "UPDATE registrations SET registration_status=?,checked_in=CASE WHEN ?='confirmed' THEN checked_in ELSE 0 END WHERE id=?"
        args = [status, status, rid]
        if role == 'council':
            sql += ' AND event_id IN (SELECT event_id FROM assignments WHERE user_id=?)'
            args.append(uid)
        if not c.execute(sql, args).rowcount:
            return error('Registration not found or not assigned.', 404)
        from . import access360
        access360.audit(c, uid, f'Registration {rid} status: {status}')
        return ({'message': 'Registration status updated.'}, 200)
    if path == '/api/council/event' and method == 'POST':
        return error('Only administrators can edit event details.', 403)
    if path == '/api/admin/event/create' and method == 'POST':
        name = clean(b.get('name'))
        description = clean(b.get('description'), 2000)
        venue = clean(b.get('venue'))
        start = clean(b.get('time'))
        duration = clean(b.get('duration'))
        cat = clean(b.get('category'))
        team = b.get('team')
        if not all((name, description, venue, duration, cat)) or not re.fullmatch('(?:[01]\\d|2[0-3]):[0-5]\\d', start) or type(team) is not int or (not 1 <= team <= 20):
            return error('Complete the event fields, time and team size (1–20).')
        ident = 'event-' + secrets.token_hex(5)
        e = {'id': ident, 'name': name, 'description': description, 'details': description, 'category': cat, 'icon': '✦', 'venue': venue, 'time': start, 'duration': duration, 'team': team, 'rules': ['Bring your student ID and report to the event desk.'], 'rounds': [], 'judging': [], 'coordinator': '', 'phone': '', 'email': '', 'desk': name + ' desk', 'fee': 'No payment collected on this website', 'prize': 'See event desk', 'contact_sample': False, 'archived': True, 'verification': 'unverified', 'registration_mode': 'none'}
        c.execute('INSERT INTO event_catalog(id,payload,created_by) VALUES(?,?,?)', (ident, json.dumps(e), uid))
        return ({'event': e, 'message': 'Event created.'}, 201)
    return None
