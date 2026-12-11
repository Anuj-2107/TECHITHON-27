"""Invitation-only volunteer onboarding and scoped event communication."""
import re, secrets, time, json, hmac, os
import hashlib
from . import access360, rbac, config
from .database import table_columns, insert_id, for_update, advisory_lock, is_postgres


_local_otp_key = secrets.token_bytes(32)

def code_digest(code, salt):
    key = os.getenv("SECRET_KEY", "").encode() or _local_otp_key
    return "v2:" + hmac.new(key, (salt+":"+code).encode(), hashlib.sha256).hexdigest()

def migrate(conn):
    conn.execute('''CREATE TABLE IF NOT EXISTS team_messages(
        id INTEGER PRIMARY KEY, event_id TEXT NOT NULL REFERENCES event_catalog(id),
        sender_id INTEGER NOT NULL REFERENCES users(id),
        audience TEXT NOT NULL CHECK(audience IN ('organiser','team')),
        title TEXT NOT NULL, message TEXT NOT NULL,
        created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)''')
    conn.execute('CREATE TABLE IF NOT EXISTS mail_diagnostics(id INTEGER PRIMARY KEY CHECK(id=1), checked INTEGER NOT NULL DEFAULT 0, result TEXT NOT NULL DEFAULT \'not checked\', sent INTEGER NOT NULL DEFAULT 0)')
    conn.execute('CREATE INDEX IF NOT EXISTS team_message_event ON team_messages(event_id,id)')
    conn.execute("""CREATE TABLE IF NOT EXISTS volunteer_invitations(
        id INTEGER PRIMARY KEY, email TEXT NOT NULL, name TEXT NOT NULL, phone TEXT NOT NULL,
        events TEXT NOT NULL, admin_id INTEGER NOT NULL REFERENCES users(id),
        digest TEXT UNIQUE, status TEXT NOT NULL CHECK(status IN ('pending','accepted','failed','cancelled','expired')),
        created INTEGER NOT NULL, expires INTEGER NOT NULL, accepted_at INTEGER,
        user_id INTEGER REFERENCES users(id))""")
    conn.execute('''CREATE TABLE IF NOT EXISTS volunteer_invitation_otp(
        invitation_id INTEGER PRIMARY KEY REFERENCES volunteer_invitations(id) ON DELETE CASCADE,
        salt TEXT NOT NULL, digest TEXT NOT NULL, expires INTEGER NOT NULL,
        sent_at INTEGER NOT NULL, attempts INTEGER NOT NULL DEFAULT 0)''')
    if 'origin' not in table_columns(conn, 'volunteer_invitations'):
        conn.execute('ALTER TABLE volunteer_invitations ADD COLUMN origin TEXT')
    conn.execute("CREATE INDEX IF NOT EXISTS volunteer_inv_email ON volunteer_invitations(email,status)")
    if is_postgres(conn):
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS volunteer_pending_email_idx "
            "ON volunteer_invitations(email) WHERE status='pending'"
        )
    cols = table_columns(conn, 'assignments')
    if 'invitation_id' not in cols:
        conn.execute('ALTER TABLE assignments ADD COLUMN invitation_id INTEGER REFERENCES volunteer_invitations(id)')
        # Previous direct-promotion grants lack explicit acceptance. Fail closed, preserving accounts.
        conn.execute('DELETE FROM assignments WHERE invitation_id IS NULL')
        conn.execute("UPDATE users SET role='participant',token=NULL,session_expires=0 WHERE role='council'")
        conn.execute("UPDATE access_links SET used=1 WHERE purpose='invite'")
        conn.execute("UPDATE access_mail SET status='cancelled',message='' WHERE subject='TECHITHON: Your volunteer invitation' AND status='pending'")


def expire(c):
    # Links issued for an earlier public origin must not be accepted.
    origin=access360.base_url()
    if origin and origin.startswith('https://'):
        c.execute("UPDATE volunteer_invitations SET status='expired',digest=NULL WHERE status='pending' AND (origin IS NULL OR (origin LIKE 'https://%' AND origin<>?))",(origin,))
    c.execute("UPDATE volunteer_invitations SET status='expired',digest=NULL WHERE status='pending' AND expires<=?", (int(time.time()),))
    c.execute("DELETE FROM volunteer_invitation_otp WHERE invitation_id IN (SELECT id FROM volunteer_invitations WHERE status<>'pending')")


def eligible(c, email, ids, events):
    if not ids or any(not isinstance(e,str) or e not in events or (events[e].get('archived') or events[e].get('verification')!='confirmed') for e in ids):
        return 'Select at least one published, verified event.'
    row = c.execute('SELECT * FROM users WHERE email=?', (email,)).fetchone()
    if row and (row['role']=='admin' or not row['active']):
        return 'Administrator or disabled accounts cannot be appointed.'
    if row and any(c.execute('SELECT 1 FROM registrations WHERE user_id=? AND event_id=?',(row['id'],e)).fetchone() for e in ids):
        return 'A volunteer cannot manage an event they registered for.'
    return None


def deliver(c, invite, events):
    # No manual link, no queue containing secrets, no access before acceptance.
    now = int(time.time())
    token = secrets.token_urlsafe(32)
    code = f'{secrets.randbelow(1000000):06d}'
    base = access360.base_url()
    errors = access360.invitation_configuration_errors()
    if errors:
        return 'Cannot send invitation: ' + ' '.join(errors)
    url = base + '/#access/invite/' + token
    names = '\n'.join('  - ' + events[e]['name'] for e in json.loads(invite['events']))
    local_note = 'This test link opens on the computer running TECHITHON.\n\n' if base.startswith('http://') else ''
    body = (f"Dear {invite['name']},\n\nYou have been invited to volunteer at TECHITHON’27, Atharva University, for:\n{names}\n\n"
            f"{local_note}Accept your invitation: {url}\n\nSign in with your existing account password, or create one if you are new. "
            f"If you cannot open the link, visit {base}/#access/invite-otp and enter this one-time code: {code}\n\n"
            "Your appointed name, email and phone will be displayed publicly as event coordinator contact details. Your volunteer permissions will activate only after you explicitly accept. This link expires in 24 hours and can be used once. "
            "The email code expires in 10 minutes and can be used once. If you did not expect this invitation, ignore it.\n\nTECHITHON’27 Organising Committee")
    failure = None
    try:
        sent = access360.send_smtp(invite['email'], 'TECHITHON’27 | Official volunteer invitation', body)
    except Exception as exc:
        # Never print SMTP exception text, which may contain addresses or provider details.
        print('Volunteer email delivery failed:',str(exc) if isinstance(exc,access360.MailError) else type(exc).__name__,flush=True)
        failure = access360.email_delivery_error(exc)
        sent = False
    if not sent:
        c.execute("UPDATE volunteer_invitations SET status='failed',digest=NULL,expires=0 WHERE id=?",(invite['id'],))
        c.execute('DELETE FROM volunteer_invitation_otp WHERE invitation_id=?',(invite['id'],))
        failure = failure or access360.email_configuration_error() or 'The email provider did not accept the invitation.'
        return failure + ' No volunteer access was granted.'
    c.execute("UPDATE volunteer_invitations SET status='pending',digest=?,created=?,expires=?,origin=? WHERE id=?",(access360.digest(token),now,now+86400,base,invite['id']))
    salt = secrets.token_hex(16)
    digest = code_digest(code, salt)
    c.execute('''INSERT INTO volunteer_invitation_otp(invitation_id,salt,digest,expires,sent_at,attempts)
        VALUES(?,?,?,?,?,0) ON CONFLICT(invitation_id) DO UPDATE SET salt=excluded.salt,
        digest=excluded.digest,expires=excluded.expires,sent_at=excluded.sent_at,attempts=0''',
        (invite['id'], salt, digest, now + 600, now))
    return None


def accept_invitation(c, inv, b, events, clean, pw, error):
    advisory_lock(c, 'login:' + inv['email'])
    advisory_lock(c, 'volunteer-account:' + inv['email'])
    account = c.execute('SELECT * FROM users WHERE email=?'+for_update(c),(inv['email'],)).fetchone()
    ids = json.loads(inv['events'])
    problem = eligible(c,inv['email'],ids,events)
    approver = c.execute("SELECT 1 FROM users WHERE id=? AND role='admin' AND active=1",(inv['admin_id'],)).fetchone()
    if problem or not approver: return error(problem or 'Invitation no longer authorised.',403)
    existing = bool(account and account['verified'])
    if clean(b.get('email'),254).lower() != inv['email']: return error('Use the exact invited email address.',403)
    if b.get('accept') is not True: return error('Explicitly accept the invitation to continue.',400)
    password = str(b.get('password',''))
    if not (1 if existing else 8) <= len(password) <= 128: return error('Enter your existing password or choose a new password of 8–128 characters.')
    if existing:
        now=int(time.time()); limit=c.execute('SELECT * FROM login_limits WHERE email=?',(inv['email'],)).fetchone()
        if limit and limit['until']>now and limit['failures']>=8: return error('Too many attempts. Try again in 15 minutes.',429)
        stored=account['password']
        try: valid=hmac.compare_digest(stored,pw(password,stored.split(':')[0]))
        except (ValueError,TypeError): valid=False
        if not valid:
            count=limit['failures']+1 if limit and limit['until']>now else 1
            c.execute('INSERT INTO login_limits VALUES(?,?,?) ON CONFLICT(email) DO UPDATE SET failures=excluded.failures,until=excluded.until',(inv['email'],count,now+900))
            return error('Incorrect existing password. Reset it from the login page if needed.',401)
        c.execute('DELETE FROM login_limits WHERE email=?',(inv['email'],))
    claimed = c.execute(
        "UPDATE volunteer_invitations SET status='accepted',digest=NULL,accepted_at=? "
        "WHERE id=? AND status='pending' AND expires>?",
        (int(time.time()), inv['id'], int(time.time())),
    ).rowcount
    if not claimed:
        return error('Invitation invalid, expired, cancelled or already accepted.', 400)
    if account:
        target=account['id']
        c.execute("UPDATE users SET role='council',verified=1,name=?,phone=?,token=NULL,session_expires=0 WHERE id=?",(inv['name'],inv['phone'],target))
        if not existing: c.execute('UPDATE users SET password=? WHERE id=?',(pw(password),target))
    else:
        target=insert_id(c,"INSERT INTO users(name,email,college,password,role,phone,verified) VALUES(?,?,?,?,'council',?,1)",(inv['name'],inv['email'],'Atharva University',pw(password),inv['phone']))
    linked = c.execute(
        "UPDATE volunteer_invitations SET user_id=? WHERE id=? AND status='accepted' AND user_id IS NULL",
        (target, inv['id']),
    ).rowcount
    if not linked:
        raise RuntimeError('Accepted invitation could not be linked to its volunteer account.')
    c.execute('DELETE FROM volunteer_invitation_otp WHERE invitation_id=?',(inv['id'],))
    c.execute('DELETE FROM email_otp WHERE user_id=?',(target,))
    c.execute('UPDATE access_links SET used=1 WHERE user_id=?',(target,))
    rbac.assignments(c,target,ids,inv['admin_id'],inv['id'])
    access360.audit(c,target,'Accepted volunteer invitation #'+str(inv['id']))
    session_token = secrets.token_urlsafe(32)
    expires = int(time.time()) + rbac.SESSION_TTL
    c.execute('UPDATE users SET token=?,session_expires=? WHERE id=?',
              (rbac.digest(session_token),expires,target))
    return {'message':'Invitation accepted. Your event access is active.','role':'council','token':session_token},200


def onboarding(c,path,method,b,u,events,clean,pw,error):
    if path not in ('/api/admin/volunteers','/api/admin/volunteers/appoint','/api/volunteer/invitation','/api/volunteer/invitation/otp','/api/access/accept'):
        return None
    if path == '/api/access/accept' and b.get('purpose') != 'invite':
        return None
    expire(c)
    if path in ('/api/volunteer/invitation','/api/volunteer/invitation/otp','/api/access/accept'):
        if method != 'POST': return error('Method not allowed.',405)
        if path == '/api/volunteer/invitation/otp':
            email = clean(b.get('email'),254).lower()
            inv = c.execute(
                "SELECT * FROM volunteer_invitations WHERE email=? AND status='pending' AND expires>?"
                + for_update(c),
                (email, int(time.time())),
            ).fetchone()
            if not inv or inv['origin'] != access360.base_url():
                return error('Invitation code is invalid, expired or already used.',400)
            code = str(b.get('code',''))
            record = c.execute(
                'SELECT * FROM volunteer_invitation_otp WHERE invitation_id=?' + for_update(c),
                (inv['id'],),
            ).fetchone()
            if not record or record['expires'] <= time.time() or record['attempts'] >= 5 or len(code) != 6 or not code.isascii() or not code.isdigit():
                return error('Invitation code is invalid, expired or attempt limit reached.',400)
            c.execute('UPDATE volunteer_invitation_otp SET attempts=attempts+1 WHERE invitation_id=?',(inv['id'],))
            digest = code_digest(code, record['salt'])
            if not hmac.compare_digest(record['digest'], digest):
                return error('Invitation code is incorrect.',400)
            result = accept_invitation(c, inv, b, events, clean, pw, error)
            if result[1] == 200:
                c.execute('DELETE FROM volunteer_invitation_otp WHERE invitation_id=?',(inv['id'],))
            return result
        token = str(b.get('token',''))[:128]
        inv = c.execute(
            "SELECT * FROM volunteer_invitations WHERE digest=? AND status='pending' AND expires>?"
            + for_update(c),
            (access360.digest(token), int(time.time())),
        ).fetchone()
        if not inv or inv['origin'] != access360.base_url(): return error('Invitation invalid, expired, cancelled or already accepted.',400)
        if path == '/api/volunteer/invitation':
            account = c.execute('SELECT * FROM users WHERE email=?',(inv['email'],)).fetchone()
            ids = json.loads(inv['events'])
            problem = eligible(c,inv['email'],ids,events)
            approver = c.execute("SELECT 1 FROM users WHERE id=? AND role='admin' AND active=1",(inv['admin_id'],)).fetchone()
            if problem or not approver: return error(problem or 'Invitation no longer authorised.',403)
            return {'email':inv['email'],'name':inv['name'],'events':[events[e]['name'] for e in ids], 'existing_account':bool(account and account['verified'])},200
        return accept_invitation(c, inv, b, events, clean, pw, error)
    if not u or u['role']!='admin': return error('Administrator access required.',403)
    if method=='GET' and path=='/api/admin/volunteers':
        c.execute("UPDATE volunteer_invitations SET email=lower(trim(email))")
        c.execute("UPDATE users SET email=lower(trim(email))")
        invitations_by_email = {}
        history=[]
        for r in c.execute('SELECT id,email,name,phone,events,status,created,expires,accepted_at,user_id FROM volunteer_invitations ORDER BY id DESC'):
            d=dict(r)
            d['email']=clean(d['email'],254).lower()
            d['events']=sorted(set(json.loads(d['events'])))
            history.append(d)
            if d['email'] not in invitations_by_email:
                invitations_by_email[d['email']] = d
        invitations=list(invitations_by_email.values())
        active=[]
        for r in c.execute("SELECT * FROM users WHERE role='council' ORDER BY name"):
            if not rbac.approved_grants(c,r): continue
            d={k:r[k] for k in ('id','name','email','phone','active')}; d['events']=[x[0] for x in c.execute('SELECT event_id FROM assignments WHERE user_id=?',(r['id'],))]; active.append(d)
        origin = access360.base_url()
        errors = access360.invitation_configuration_errors()
        return {
            'invitations': invitations,
            'invitation_history': history,
            'volunteers': active,
            'mail_configured': access360.smtp_configured(),
            'mail_configuration_error': access360.email_configuration_error(),
            'public_url': bool(origin),
            'public_url_error': config.public_url_error(),
            'invitation_origin': origin,
            'local_url': bool(origin and origin.startswith('http://')),
            'invite_ready': not errors,
            'invite_errors': errors,
            'mail_provider': access360.mail_provider(),
            'database_type': 'PostgreSQL' if is_postgres(c) else 'SQLite',
            'production': config.is_render_deployment(),
            'mail_diagnostics': dict(c.execute('SELECT checked,result,sent FROM mail_diagnostics WHERE id=1').fetchone() or {}),
        }, 200
    if method!='POST': return error('Method not allowed.',405)
    action=b.get('action','invite')
    if action in ('check_email','test_email'):
        advisory_lock(c, 'admin-mail-diagnostic')
        c.execute("INSERT INTO mail_diagnostics(id) VALUES(1) ON CONFLICT DO NOTHING")
        diag=c.execute('SELECT * FROM mail_diagnostics WHERE id=1'+for_update(c)).fetchone()
        now=int(time.time())
        if now-diag['checked']<15 or (action=='test_email' and now-diag['sent']<60): return error('Wait before repeating the email check or test.',429)
        if action=='test_email' and b.get('confirm') is not True: return error('Confirm sending one test email to the configured sender.')
        try:
            access360.smtp_check()
            message='Email provider authentication and sender check passed. No email sent.'
            if action=='test_email':
                recipient=os.getenv('MAIL_FROM' if access360.mail_provider()=='brevo' else 'SMTP_FROM','')
                c.execute('UPDATE mail_diagnostics SET sent=? WHERE id=1',(now,))
                if not access360.send_smtp(recipient,'TECHITHON | Email delivery test','This is an authorized test. Confirm receipt in your mailbox.'): raise ValueError('submission rejected')
                message='Provider accepted the test email. Confirm actual receipt in the sender mailbox.'
            c.execute('UPDATE mail_diagnostics SET checked=?,result=? WHERE id=1',(now,message))
            return {'message':message},200
        except Exception as exc:
            message=access360.email_configuration_error() or (access360.email_delivery_error(exc) if isinstance(exc,access360.MailError) else 'Check verified sender and provider configuration.')
            c.execute('UPDATE mail_diagnostics SET checked=?,result=? WHERE id=1',(now,message))
            return error(message,503)
    if action=='revoke':
        target=b.get('user_id'); ev=b.get('event_id')
        if type(target) is not int: return error('Select a volunteer.')
        row=c.execute("SELECT * FROM users WHERE id=? AND role='council'",(target,)).fetchone()
        if not row: return error('Volunteer not found.',404)
        if ev:
            c.execute('DELETE FROM assignments WHERE user_id=? AND event_id=?',(target,ev))
        else:
            c.execute('DELETE FROM assignments WHERE user_id=?',(target,))
        # Cancel any outstanding invitations that could restore the revoked scope.
        for inv in c.execute("SELECT id,events FROM volunteer_invitations WHERE email=? AND status IN ('pending','failed','expired')",(row['email'],)).fetchall():
            if not ev or ev in json.loads(inv['events']): c.execute("UPDATE volunteer_invitations SET status='cancelled',digest=NULL WHERE id=?",(inv['id'],))
            c.execute("DELETE FROM volunteer_invitation_otp WHERE invitation_id IN (SELECT id FROM volunteer_invitations WHERE status<>'pending')")
        rbac.revoke_if_unassigned(c,target)
        access360.audit(c,u['id'],f'Revoked volunteer #{target} access')
        return {'message':'Volunteer access revoked.'},200
    if action == 'resend':
        errors = access360.invitation_configuration_errors()
        if errors:
            return error('Cannot resend invitation: ' + ' '.join(errors) + ' Existing invitation unchanged.', 503)
    if action in ('resend','cancel'):
        ident=b.get('id')
        inv=c.execute('SELECT * FROM volunteer_invitations WHERE id=?' + for_update(c),(ident,)).fetchone()
        if not inv or inv['status'] not in ('pending','failed','expired'): return error('Invitation is no longer available for this action.',409)
        if action=='cancel':
            c.execute("UPDATE volunteer_invitations SET status='cancelled',digest=NULL WHERE id=?",(ident,))
            c.execute('DELETE FROM volunteer_invitation_otp WHERE invitation_id=?',(ident,))
            return {'message':'Invitation cancelled.'},200
        if int(time.time())-inv['created']<60: return error('Wait one minute before resending.',429)
        problem=eligible(c,inv['email'],json.loads(inv['events']),events)
        if problem: return error(problem,409)
        # A newer invitation for this email must not be replaced by an older failed one.
        if c.execute("SELECT 1 FROM volunteer_invitations WHERE email=? AND id>? AND status IN ('pending','accepted','failed','expired')",(inv['email'],ident)).fetchone(): return error('Use the most recent invitation for this email.',409)
        c.execute("UPDATE volunteer_invitations SET status='failed',digest=NULL,admin_id=?,created=? WHERE id=?",(u['id'],int(time.time()),ident))
        failure=deliver(c,inv,events)
        return error(failure,503) if failure else ({'message':'Invitation resent. Access remains pending.'},200)
    if action!='invite': return error('Unknown action.')
    name=clean(b.get('name')); email=clean(b.get('email'),254).lower(); phone=re.sub(r'[\s()-]','',clean(b.get('phone'),30)); ids=b.get('events')
    if re.fullmatch(r'[6-9]\d{9}',phone): phone='+91'+phone
    if not name or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or email.endswith('.invalid') or not re.fullmatch(r'\+[1-9]\d{7,14}',phone): return error('Enter name, real email and a valid phone number.')
    if not isinstance(ids,list): return error('Select at least one published, verified event.')
    advisory_lock(c, 'volunteer-invitation:' + email)
    problem=eligible(c,email,ids,events)
    if problem: return error(problem,409)
    errors = access360.invitation_configuration_errors()
    if errors: return error('Cannot send invitation: ' + ' '.join(errors) + ' No volunteer access was granted.',503)
    ids=sorted(set(ids))
    row=c.execute('SELECT id FROM users WHERE email=?',(email,)).fetchone()
    if row:
        already={r[0] for r in c.execute('SELECT event_id FROM assignments WHERE user_id=?',(row['id'],))}
        ids=[e for e in ids if e not in already]
        if not ids: return error('This volunteer already has access to the selected events.',409)
    if c.execute("SELECT 1 FROM volunteer_invitations WHERE email=? AND status='pending'",(email,)).fetchone(): return error('An invitation is already pending for this email. Resend or cancel it first.',409)
    c.execute("UPDATE volunteer_invitations SET status='cancelled',digest=NULL WHERE email=? AND status IN ('failed','expired')",(email,))
    ident=insert_id(c,"INSERT INTO volunteer_invitations(email,name,phone,events,admin_id,status,created,expires) VALUES(?,?,?,?,?,'failed',?,0)",(email,name,phone,json.dumps(ids),u['id'],int(time.time())))
    inv=c.execute('SELECT * FROM volunteer_invitations WHERE id=?',(ident,)).fetchone()
    failure=deliver(c,inv,events)
    if failure: return error(failure,503)
    access360.audit(c,u['id'],f'Sent volunteer invitation #{ident}')
    return {'message':'Invitation sent. Volunteer access is pending acceptance.','status':'pending','id':ident},201


def service(c,path,method,body,user,events,clean,pw,error):
    result=onboarding(c,path,method,body,user,events,clean,pw,error)
    if result is not None: return result
    if path not in ('/api/team/messages','/api/team/send'): return None
    if not user or user['role'] not in ('admin','council'): return error('Authorised event staff only.',403)
    admin=user['role']=='admin'; uid=user['id']
    assigned={r[0] for r in c.execute('SELECT event_id FROM assignments WHERE user_id=?',(uid,))}
    if path == '/api/team/messages' and method == 'GET':
        # General event announcements are shared among staff; private team notes stay scoped.
        general = [dict(r) for r in c.execute('SELECT id,event_id,title,message,created FROM announcements ORDER BY id DESC LIMIT 100') if r['event_id'] in events and not events[r['event_id']].get('archived')]
        sql = 'SELECT m.*,u.name AS sender FROM team_messages m JOIN users u ON u.id=m.sender_id'
        args = ()
        if not admin:
            sql += " WHERE m.event_id IN (SELECT event_id FROM assignments WHERE user_id=?) AND (m.audience='team' OR m.sender_id=?)"
            args = (uid, uid)
        messages = [dict(r) for r in c.execute(sql + ' ORDER BY m.id DESC LIMIT 100', args)]
        available = [{'id': e['id'], 'name': e['name']} for e in events.values() if not e.get('archived') and (admin or e['id'] in assigned)]
        return {'announcements': general, 'messages': messages, 'events': available}, 200
    if path == '/api/team/send' and method == 'POST':
        ev = clean(body.get('event_id'))
        if ev not in events or events[ev].get('archived') or (not admin and ev not in assigned):
            return error('You are not assigned to this event.', 403)
        audience = body.get('audience')
        title, message = clean(body.get('title')), clean(body.get('message'), 2000)
        if audience not in ('organiser', 'team') or not title or not message:
            return error('Choose an audience and enter a title and message.')
        mid = insert_id(c, 'INSERT INTO team_messages(event_id,sender_id,audience,title,message) VALUES(?,?,?,?,?)', (ev, uid, audience, title, message))
        access360.audit(c, uid, f'Sent {audience} message #{mid} for {ev}')
        return {'message': 'Message delivered to the organiser.' if audience == 'organiser' else 'Message shared with assigned event volunteers and the administrator.'}, 201
    return error('Method not allowed.', 405)
