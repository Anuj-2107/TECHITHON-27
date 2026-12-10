"""Provision known local presentation accounts. Never enable on a public server."""
import argparse, os, secrets
from backend.core import ROOT, init, connect, pw, EVENTS
from backend.database import insert_id, database_url
from backend.config import is_render_deployment
ACCOUNTS = (('Test Participant', 'participant@example.invalid', 'Participant@123', 'participant'), ('Test Administrator', 'admin@example.invalid', 'Admin@12345', 'admin'))

def setup(reset=False, announce=True, legacy_key=True):
    if is_render_deployment() or database_url() or os.getenv('TECH_HTTPS') == '1' or os.getenv('TECH_DISABLE_DEMO') == '1':
        if announce:
            print('Local test accounts are disabled by configuration.')
        return False
    init()
    with connect() as c:
        for name, email, password, role in ACCOUNTS:
            row = c.execute('SELECT id,role,password FROM users WHERE email=?', (email,)).fetchone()
            # Existing local accounts keep any role or assignment changes made by the administrator.
            if row:
                uid = row['id']
                if reset:
                    c.execute('UPDATE users SET password=?, token=NULL, verified=1 WHERE id=?', (pw(password), uid))
            else:
                uid = insert_id(c, 'INSERT INTO users(name,email,college,password,role,verified) VALUES(?,?,?,?,?,1)', (name, email, 'Atharva University', pw(password), role))
    if announce:
        for _, email, password, role in ACCOUNTS:
            print(f'Local account: {email} / {password} (choose Any account to detect current role)')
        print('Local test accounts ' + ('reset to the above passwords.' if reset else 'created if missing; existing passwords retained.'))
    return True
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reset', action='store_true', help='Reset only the reserved local test accounts, preserving registrations and scores.')
    args = parser.parse_args()
    if not setup(reset=args.reset):
        raise SystemExit(1)
