"""Invitation, account lifecycle and editable campus records. Shared by Flask and preview."""
import os, re, time, secrets, hashlib, json, smtplib, ssl
from email.message import EmailMessage
from urllib.parse import urlsplit
from contextlib import contextmanager
from urllib import request, error as urlerror
from .database import table_columns, insert_id

def migrate(c):
    cols = table_columns(c, 'users')
    for name, decl in [('active', 'INTEGER NOT NULL DEFAULT 1'), ('verified', 'INTEGER NOT NULL DEFAULT 0')]:
        if name not in cols:
            c.execute(f'ALTER TABLE users ADD COLUMN {name} {decl}')
    c.executescript("CREATE TABLE IF NOT EXISTS access_links(digest TEXT PRIMARY KEY,user_id INTEGER REFERENCES users(id),purpose TEXT,expires INTEGER,used INTEGER DEFAULT 0);\n    CREATE TABLE IF NOT EXISTS access_mail(id INTEGER PRIMARY KEY,email TEXT,subject TEXT,message TEXT,status TEXT DEFAULT 'pending');\n    CREATE TABLE IF NOT EXISTS access_log(id INTEGER PRIMARY KEY,user_id INTEGER REFERENCES users(id),action TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);\n    CREATE TABLE IF NOT EXISTS campus_overrides(id TEXT PRIMARY KEY,payload TEXT NOT NULL);\n    CREATE TABLE IF NOT EXISTS event_locations(event_id TEXT PRIMARY KEY,room_id TEXT NOT NULL);")

def production():
    from . import config
    return config.is_https_deployment() or os.getenv('TECH_DISABLE_DEMO') == '1'

def verify_required():
    return production() or os.getenv('TECH_REQUIRE_VERIFY', '1') != '0'

def base_url():
    from .config import resolve_public_url
    return resolve_public_url()

def mail_provider(values=None):
    v=os.environ if values is None else values
    return v.get('MAIL_PROVIDER','brevo' if v.get('RENDER','').lower()=='true' or v.get('RENDER_EXTERNAL_URL') else 'smtp').strip().lower() or 'smtp'

def smtp_missing(values=None):
    v=os.environ if values is None else values
    provider=mail_provider(v)
    if provider=='brevo':
        return [k for k in ('BREVO_API_KEY','MAIL_FROM') if not v.get(k,'').strip() or v.get(k,'').strip().upper().startswith(('YOUR_', 'REPLACE_'))]
    if provider!='smtp': return ['MAIL_PROVIDER']
    missing=[k for k in ('SMTP_HOST','SMTP_FROM') if not v.get(k,'').strip()]
    try:
        if not 1<=int(v.get('SMTP_PORT','587'))<=65535: missing.append('SMTP_PORT')
    except (ValueError,TypeError): missing.append('SMTP_PORT')
    if v.get('SMTP_HOST','').strip().lower()=='smtp.gmail.com' or v.get('SMTP_USER'):
        if not v.get('SMTP_USER','').strip(): missing.append('SMTP_USER')
        if not v.get('SMTP_PASSWORD','').strip() or v.get('SMTP_PASSWORD','').strip().upper() in ('YOUR_GOOGLE_APP_PASSWORD','YOUR_APP_PASSWORD','REPLACE_ME'): missing.append('SMTP_PASSWORD')
    return missing

def smtp_configured():
    return not smtp_missing()

def email_configuration_error():
    missing = smtp_missing()
    if not missing:
        return None
    provider = mail_provider()
    if provider == 'brevo':
        return 'Brevo email configuration is incomplete. Set: ' + ', '.join(missing) + '.'
    return 'Email delivery configuration is incomplete. Set: ' + ', '.join(missing) + '.'

def invitation_configuration_errors():
    from . import config
    errors = []
    email_error = email_configuration_error()
    if email_error:
        errors.append(email_error)
    origin = base_url()
    if config.is_render_deployment() and os.getenv('MAIL_PROVIDER','brevo').strip().lower() != 'brevo':
        errors.append('Render requires MAIL_PROVIDER=brevo for volunteer invitations.')
    if not origin:
        errors.append(config.public_url_error() or 'No valid canonical public URL is configured.')
    elif (config.is_https_deployment() or os.getenv('TECH_REQUIRE_PUBLIC_INVITES', '1') == '1') and not origin.startswith('https://'):
        errors.append('Volunteer invitations require a public HTTPS URL. Set TECH_PUBLIC_URL or use the optional local tunnel in development.')
    return errors

def email_delivery_error(exc):
    provider = mail_provider()
    if provider == 'brevo':
        if isinstance(exc, MailError) and isinstance(exc.code, int):
            if exc.code in (401, 403):
                return f'Brevo authorization failed (HTTP {exc.code}). ' + (exc.hint or 'Check API key, sender permissions and Render outbound IP authorization.')
            if exc.code == 429:
                return 'Brevo rate limit or sending quota reached. Retry later.'
            if exc.code >= 500:
                return 'Brevo is temporarily unavailable; delivery may be uncertain. Check provider logs before resending.'
            if exc.code == 400:
                return 'Brevo rejected the sender or message. Verify MAIL_FROM is an active, authorized sender.'
            return f'Brevo email delivery failed with HTTP {exc.code}. Check the API key permission and verified sender.'
        kind = exc.kind if isinstance(exc, MailError) else type(exc).__name__
        return f'Brevo email delivery failed ({kind}). Check network access, API-key send permission, and sender configuration.'
    return 'Email delivery failed. Check the email provider configuration and try again.'

class MailError(Exception):
    """Safe diagnostic: no provider response body, token or credentials."""
    def __init__(self, stage, exc):
        self.stage=stage
        self.kind=type(exc).__name__
        self.code=getattr(exc,'smtp_code',getattr(exc,'code',None))
        self.hint=''
        if isinstance(exc,urlerror.HTTPError):
            try:
                raw=json.loads(exc.read(4096)); message=str(raw.get('message','')).lower()
                if 'unrecognised ip' in message or 'unrecognized ip' in message or 'ip address' in message: self.hint='Authorize the running server outbound IP ranges in Brevo.'
                elif 'key not found' in message or 'invalid api key' in message: self.hint='API key is invalid or revoked.'
                elif 'permission' in message or 'access denied' in message: self.hint='API key permissions are insufficient.'
                elif 'sender' in message: self.hint='Check the active verified sender.'
            except Exception: pass
        super().__init__(f'{stage}: {self.kind}' + (f' ({self.code})' if isinstance(self.code,int) else ''))

@contextmanager
def smtp_session(v):
    host=v['SMTP_HOST']; port=int(v.get('SMTP_PORT','587')); ctx=ssl.create_default_context()
    stage=f'SMTP port {port} connection / greeting'
    try:
        client=smtplib.SMTP_SSL(host,port,timeout=12,context=ctx) if port==465 else smtplib.SMTP(host,port,timeout=12)
        with client as smtp:
            if port!=465:
                stage=f'SMTP port {port} STARTTLS'
                smtp.starttls(context=ctx)
            if v.get('SMTP_USER'):
                stage=f'SMTP port {port} authentication'
                smtp.login(v['SMTP_USER'],v.get('SMTP_PASSWORD',''))
            stage=f'SMTP port {port} message transfer'
            yield smtp
    except Exception as exc:
        raise MailError(stage,exc) from None

class _NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def brevo_request(v,path,payload=None):
    # Fixed provider host; never forward an API key through redirects.
    req=request.Request('https://api.brevo.com/v3/'+path,
        data=None if payload is None else json.dumps(payload).encode('utf-8'),
        headers={'api-key':v['BREVO_API_KEY'],'Accept':'application/json','Content-Type':'application/json'})
    try:
        with request.build_opener(_NoRedirect()).open(req,timeout=15) as response:
            return json.load(response)
    except Exception as exc:
        raise MailError('Brevo HTTPS '+('sender verification' if payload is None else 'message submission'),exc) from None

def smtp_check(values=None):
    """Verify the selected email transport without sending a message."""
    v=os.environ if values is None else values
    missing=smtp_missing(v)
    if missing: raise ValueError('Missing: '+', '.join(missing))
    if mail_provider(v)=='brevo':
        senders=brevo_request(v,'senders').get('senders',[])
        if not any(x.get('active') is True and x.get('email','').lower()==v['MAIL_FROM'].lower() for x in senders):
            raise ValueError('Brevo sender is not active; verify the sender in your Brevo account.')
    else:
        with smtp_session(v): pass
    return True

def send_smtp(to_email, subject, body):
    # Historical name retained for all invitation, OTP and password-reset callers.
    v=os.environ
    if not smtp_configured(): return False
    provider=mail_provider(v)
    sender=v['MAIL_FROM'] if provider=='brevo' else v['SMTP_FROM']
    m = EmailMessage()
    m['From'] = sender
    m['To'] = to_email
    m['Subject'] = subject
    m.set_content(body)
    if subject == 'TECHITHON’27 | Official volunteer invitation':
        import html
        url = next((line.split('Accept your invitation: ',1)[1] for line in body.splitlines() if line.startswith('Accept your invitation: ')), '')
        if url:
            safe_body=html.escape(body.split('Accept your invitation: ',1)[0]).replace('\n','<br>')
            safe_url=html.escape(url,quote=True)
            # Preserve the OTP and manual instructions in the HTML part, not only text/plain.
            match=re.search(r'one-time code: (\d{6})',body)
            origin=url.split('/#',1)[0]
            manual=(f'<p><strong>Verification code: {match.group(1)}</strong> (expires in 10 minutes).</p><p>Open this website manually: <span>{html.escape(origin)}</span>. Select Accept volunteer invitation on the login page, enter your email and code.</p>' if match else '')
            m.add_alternative(f"""<!doctype html><html><body style="margin:0;background:#f4f1eb;color:#222;font-family:Arial,sans-serif"><div style="max-width:580px;margin:24px auto;background:white;border:1px solid #ded8cc;border-radius:12px;overflow:hidden"><div style="background:#291a22;color:#f0cc7c;padding:25px"><strong style="font-size:24px">TECHITHON’27</strong><br>Atharva University | Organising Committee</div><div style="padding:28px;line-height:1.6"><h2 style="margin-top:0">Your volunteer invitation</h2><p>{safe_body}</p><p style="margin:24px 0"><a href="{safe_url}" style="background:#eac778;color:#20151b;padding:14px 22px;border-radius:7px;text-decoration:none;font-weight:bold">Accept volunteer invitation</a></p>{manual}<p>Use your existing password if your email is already verified, or create a fresh password otherwise. No volunteer access is granted until you explicitly accept. Your appointed name, email and phone will be shown as public event contact details.</p><p style="font-size:13px;color:#666">Expires in 24 hours. Single use only. If unexpected, ignore this email.</p><p style="font-size:12px;overflow-wrap:anywhere">If the button does not work, copy this link:<br>{safe_url}</p></div></div></body></html>""",subtype='html')
    if provider=='brevo':
        payload={'sender':{'email':sender,'name':'TECHITHON Organising Committee'},'to':[{'email':to_email}], 'subject':subject, 'textContent':body}
        html_part=m.get_body(preferencelist=('html',))
        if html_part is not None: payload['htmlContent']=html_part.get_content()
        result=brevo_request(v,'smtp/email',payload)
        return bool(result.get('messageId'))
    accepted=False
    try:
        with smtp_session(v) as smtp:
            accepted=not smtp.send_message(m)
        return accepted
    except MailError as exc:
        if accepted: return True

        # Retry Gmail on its other port only before any message was submitted.
        if v['SMTP_HOST'].lower() != 'smtp.gmail.com' or not exc.stage.endswith((' connection / greeting', ' STARTTLS')):
            raise
    other_port = '587' if v.get('SMTP_PORT') == '465' else '465'
    try:
        with smtp_session({**v, 'SMTP_PORT': other_port}) as smtp:
            accepted=not smtp.send_message(m)
        return accepted
    except MailError:
        if accepted: return True
        raise

def digest(t):
    return hashlib.sha256(t.encode()).hexdigest()

def issue(c, uid, email, purpose):
    base = base_url()
    if not base:
        from .config import public_url_error
        raise ValueError(public_url_error() or 'No valid canonical public URL is configured.')
    t = secrets.token_urlsafe(32)
    now = int(time.time())
    ttl = 86400 if purpose == 'invite' else 3600
    c.execute('UPDATE access_links SET used=1 WHERE user_id=? AND purpose=? AND used=0', (uid, purpose))
    c.execute('INSERT INTO access_links VALUES(?,?,?,?,0)', (digest(t), uid, purpose, now + ttl))
    url = base + '/#access/' + purpose + '/' + t
    subject = {'invite': 'Your volunteer invitation', 'verify': 'Verify your email', 'reset': 'Reset your password'}[purpose]
    full_subject = 'TECHITHON: ' + subject
    body = subject + '\n\n' + url + '\n\nExpires in ' + str(ttl // 3600) + ' hour(s). If unexpected, ignore this message.'
    # Keep delivery metadata, never persist raw password-reset secrets.
    sent=False
    if smtp_configured():
        try:
            sent=bool(send_smtp(email, full_subject, body))
        except Exception:
            pass
    c.execute('INSERT INTO access_mail(email,subject,message,status) VALUES(?,?,?,?)', (email, full_subject, '', 'sent' if sent else 'failed'))
    if not sent:
        c.execute('UPDATE access_links SET used=1 WHERE digest=?', (digest(t),))
    return url

def audit(c, uid, action):
    c.execute('INSERT INTO access_log(user_id,action) VALUES(?,?)', (uid, action))

def room_records(c, data):
    records = {f'room-{i + 1}': dict(r, id=f'room-{i + 1}', status='Historical record') for i, r in enumerate(data['campus_rooms'])}
    for row in c.execute('SELECT * FROM campus_overrides'):
        records[row['id']] = json.loads(row['payload'])
    return list(records.values())

def campus(c, data):
    return {'rooms': room_records(c, data), 'locations': {r['event_id']: r['room_id'] for r in c.execute('SELECT * FROM event_locations')}}

def service(c, path, method, b, u, data, events, pw, error):
    uid = u['id'] if u else None
    admin = bool(u and u['role'] == 'admin' and u['active'])
    email = str(b.get('email', '')).strip().lower()[:254]
    valid = bool(re.fullmatch('[^\\s@]+@[^\\s@]+\\.[^\\s@]+', email))
    if path == '/api/campus360' and method == 'GET':
        return (campus(c, data), 200)
    if path == '/api/access/config' and method == 'GET':
        return ({'verification_required': False, 'volunteer_verification_required': True, 'local': not production(), 'mail_configured': smtp_configured()}, 200)
    if path == '/api/access/request' and method == 'POST':
        purpose = b.get('purpose')
        row = c.execute('SELECT * FROM users WHERE email=?', (email,)).fetchone() if valid else None
        if purpose == 'verify':
            return error('Candidates do not need email verification. Volunteers must accept their invitation.', 410)
        if purpose != 'reset':
            return error('Invalid request.')
        if row and row['active'] and row['verified'] and base_url():
            # Avoid repeated emails in short bursts.
            recent = c.execute('SELECT 1 FROM access_links WHERE user_id=? AND purpose=? AND expires>? AND used=0', (row['id'], purpose, int(time.time()) + 3300)).fetchone()
            if not recent:
                issue(c, row['id'], email, purpose)
        return ({'message': 'If the account is eligible, a reset email will be sent if delivery is available.'}, 200)
    if path == '/api/access/accept' and method == 'POST':
        t = str(b.get('token', ''))[:128]
        purpose = b.get('purpose')
        password = str(b.get('password', ''))
        row = c.execute('SELECT l.*,u.active,u.role,u.email,u.verified FROM access_links l JOIN users u ON u.id=l.user_id WHERE digest=?', (digest(t),)).fetchone()
        if not row or row['used'] or row['expires'] <= int(time.time()) or (row['purpose'] != purpose) or (not row['active']):
            return error('Link is invalid, expired or already used.', 400)
        if purpose not in ('invite', 'reset'):
            return error('Invalid link.')
        minimum = 12 if row['role']=='admin' and production() else 8
        if not minimum <= len(password) <= 128:
            return error(f'Choose a password of {minimum}–128 characters.')
        if purpose == 'invite':
            return error('Use the new volunteer invitation sent by your organiser.', 403)
        n = c.execute('UPDATE access_links SET used=1 WHERE digest=? AND used=0', (digest(t),)).rowcount
        if not n:
            return error('Link already used.')
        c.execute('UPDATE users SET password=?,verified=1,token=NULL,session_expires=0 WHERE id=?', (pw(password), row['user_id']))
        c.execute("UPDATE access_links SET used=1 WHERE user_id=? AND purpose IN ('invite','reset')", (row['user_id'],))
        audit(c, row['user_id'], purpose + ' completed')
        return ({'message': 'Account ready. Sign in with your password.', 'role': row['role']}, 200)
    if path == '/api/admin/access' and method == 'POST':
        if not admin:
            return error('Administrator login required.', 403)
        action = b.get('action', 'list')
        row = c.execute('SELECT * FROM users WHERE email=?', (email,)).fetchone() if valid else None
        url = None
        if action == 'invite':
            return error('Use Volunteer invitations to send an invitation to the approved email.', 403)
        if action in ('assign', 'revoke', 'disable', 'enable'):
            return error('Use Administrator User Management to change volunteer access.', 403)
        if action != 'list':
            return error('Invalid action.')
        users = []
        for r in c.execute("SELECT id,name,email,verified,active FROM users WHERE role='council' ORDER BY name"):
            d = dict(r)
            d['events'] = [x[0] for x in c.execute('SELECT event_id FROM assignments WHERE user_id=?', (r['id'],))]
            users.append(d)
        return ({'users': users, 'invitation_url': None, 'message': 'Council accounts', 'activity': [dict(r) for r in c.execute('SELECT l.action,l.created,u.email FROM access_log l JOIN users u ON u.id=l.user_id ORDER BY l.id DESC LIMIT 30')]}, 200)
    if path == '/api/admin/campus360' and method == 'POST':
        if not admin:
            return error('Administrator login required.', 403)
        action = b.get('action')
        records = room_records(c, data)
        ids = {r['id'] for r in records}
        if action == 'room':
            rid = str(b.get('id', ''))
            name = str(b.get('name', '')).strip()[:120]
            phase = str(b.get('phase', '')).strip()[:120]
            room = str(b.get('room', '')).strip()[:100]
            floor = b.get('floor')
            if not name or not phase or (not room) or (type(floor) is not int) or (not -2 <= floor <= 100):
                return error('Enter facility, building, room and valid floor.')
            if rid and rid not in ids:
                return error('Unknown room.')
            rid = rid or 'custom-' + secrets.token_hex(6)
            r = {'id': rid, 'name': name, 'phase': phase, 'room': room, 'floor': floor, 'status': 'Administrator supplied', 'year': 'Administrator supplied; verify on site'}
            c.execute('INSERT INTO campus_overrides VALUES(?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload', (rid, json.dumps(r)))
        elif action == 'event':
            ev = b.get('event_id')
            rid = b.get('room_id')
            if ev not in events or (rid and rid not in ids):
                return error('Select valid event and room.')
            if rid:
                c.execute('INSERT INTO event_locations VALUES(?,?) ON CONFLICT(event_id) DO UPDATE SET room_id=excluded.room_id', (ev, rid))
            else:
                c.execute('DELETE FROM event_locations WHERE event_id=?', (ev,))
        else:
            return error('Invalid action.')
        return (campus(c, data), 200)
    return None
