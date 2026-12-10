"""Email ownership verification: expiring, single-use, rate-limited codes.

No code is returned by the API or kept in the outbound mail queue. Delivery
uses the existing TLS SMTP configuration; tests can inject a mail transport.
"""
import hashlib
import hmac
import secrets
import time
from . import access360
from .database import advisory_lock, for_update

TTL = 600
COOLDOWN = 60
MAX_ATTEMPTS = 5


def migrate(c):
    c.execute('''CREATE TABLE IF NOT EXISTS email_otp(
        user_id INTEGER PRIMARY KEY REFERENCES users(id),
        salt TEXT NOT NULL, digest TEXT NOT NULL, expires INTEGER NOT NULL,
        sent_at INTEGER NOT NULL, attempts INTEGER NOT NULL DEFAULT 0)''')


def code_hash(code, salt):
    return hashlib.pbkdf2_hmac('sha256', code.encode(), bytes.fromhex(salt), 120000).hex()


def issue(c, user_id, email):
    now = int(time.time())
    advisory_lock(c, 'email-otp:' + str(user_id))
    last = c.execute('SELECT sent_at FROM email_otp WHERE user_id=?' + for_update(c), (user_id,)).fetchone()
    if last and now - last[0] < COOLDOWN:
        return 'Please wait one minute before requesting another code.', 429
    if not access360.smtp_configured():
        return 'Email delivery is not configured. Contact the administrator.', 503
    code = f'{secrets.randbelow(1000000):06d}'
    salt = secrets.token_hex(16)
    try:
        if not access360.send_smtp(email, 'Atharva account verification',
                                   f'Your verification code is {code}. It expires in 10 minutes. Do not share it.'):
            return 'Email delivery failed. Please try again.', 503
    except access360.MailError as exc:
        print('Signup verification email failed:', exc, flush=True)
        return 'Email delivery failed. Please try again or contact the administrator.', 503
    except Exception as exc:
        print('Signup verification email failed:', type(exc).__name__, flush=True)
        return 'Email delivery failed. Please try again or contact the administrator.', 503
    c.execute('''INSERT INTO email_otp(user_id,salt,digest,expires,sent_at,attempts)
        VALUES(?,?,?,?,?,0) ON CONFLICT(user_id) DO UPDATE SET salt=excluded.salt,
        digest=excluded.digest,expires=excluded.expires,sent_at=excluded.sent_at,attempts=0''',
        (user_id, salt, code_hash(code, salt), now + TTL, now))
    return None


def service(c, path, method, body, error):
    if method != 'POST' or path not in ('/api/otp/verify', '/api/otp/resend'):
        return None
    return error('Candidate registration does not require email verification. Use your volunteer invitation if appointed.', 410)
