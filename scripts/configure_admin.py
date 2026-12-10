"""Create or update a real administrator from the server terminal or environment variables."""
import argparse, os, re
from getpass import getpass
from backend.access360 import production
from backend.core import init, connect, pw, seed_admin, DB
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--from-env', action='store_true', help='Seed initial administrator from ADMIN_EMAIL, ADMIN_PASSWORD, and ADMIN_NAME environment variables.')
parser.add_argument('--show-password', action='store_true', help='Show typed passwords only for trusted local setup.')
args = parser.parse_args()
if args.show_password and production():
    raise SystemExit('Visible password entry is disabled for production.')
if args.from_env:
    if not os.environ.get('ADMIN_EMAIL') or not os.environ.get('ADMIN_PASSWORD'):
        raise SystemExit('Set ADMIN_EMAIL and ADMIN_PASSWORD in .env or environment first.')
    existed = False
    if DB.exists():
        with connect() as c:
            existed = bool(c.execute('SELECT 1 FROM users WHERE email=?', (os.environ['ADMIN_EMAIL'].strip().lower(),)).fetchone())
    init()
    print('Administrator already exists; no changes made (idempotent).' if existed else 'Initial administrator created from environment.')
    raise SystemExit(0)
# Interactive reset must not be blocked by stale initial-seeding credentials.
os.environ['ADMIN_EMAIL']=''
os.environ['ADMIN_PASSWORD']=''
init()
email = input('Administrator email: ').strip().lower()
name = input('Administrator name: ').strip()
if not re.fullmatch('[^\\s@]+@[^\\s@]+\\.[^\\s@]+', email) or email.endswith('.invalid') or (not name):
    raise SystemExit('Enter a real email and name.')
minimum = 12 if production() else 6
read_password = getpass if production() else input
password = read_password(f'New password ({minimum}+ characters): ')
confirm = read_password('Repeat password: ')
if not minimum <= len(password) <= 128 or password != confirm:
    raise SystemExit(f'Passwords must match and contain {minimum}–128 characters.')
with connect() as c:
    row = c.execute('SELECT id,role FROM users WHERE email=?', (email,)).fetchone()
    if row and row['role'] != 'admin':
        raise SystemExit('This email belongs to a non-admin account. Use a separate administrator email.')
    if row:
        c.execute('UPDATE users SET name=?,password=?,verified=1,active=1,token=NULL,session_expires=0 WHERE id=?', (name, pw(password), row['id']))
    else:
        c.execute("INSERT INTO users(name,email,college,password,role,verified,active) VALUES(?,?,?,?, 'admin',1,1)", (name, email, 'Atharva University', pw(password)))
    c.execute('DELETE FROM login_limits WHERE email=?', (email,))
print('Administrator ready. Use the common email/password login. Email ownership is trusted by the local server operator.')
