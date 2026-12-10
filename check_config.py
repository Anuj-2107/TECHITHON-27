"""Show safe local configuration diagnostics; no credential values are printed."""
import argparse
import os
from pathlib import Path
from backend.envfile import read
from backend import access360
from start_site import mail_diagnostic, verify_mail
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--smtp',action='store_true');p.add_argument('--send-test',action='store_true');a=p.parse_args()
from backend import config
if not config.is_render_deployment():
    for key,value in read(ROOT/'.env').items(): os.environ.setdefault(key,value)
values=dict(os.environ)
print('Configuration file:', 'found' if (ROOT/'.env').is_file() else 'missing')
missing=access360.smtp_missing(values)
print('Email provider:',values.get('MAIL_PROVIDER') or 'smtp')
print('Email configured:',not missing)
if missing:print('Missing:',', '.join(missing))
from backend import config
origin = config.resolve_public_origin()
print('Public URL:', origin or config.public_url_error() or 'Local development URL')
if a.smtp or a.send_test:
    try:verify_mail(values)
    except Exception as exc:raise SystemExit('Email check failed: '+mail_diagnostic(exc)+'. Run START_WINDOWS.bat --email-setup. No credentials printed.')
    print('Email connection and authentication successful. No email sent.')
    if a.send_test:
        if input('Send one real test message to your configured sender mailbox? [y/N]: ').strip().lower() != 'y': raise SystemExit('Cancelled.')
        os.environ.update(verify_mail(values))
        recipient=os.getenv('MAIL_FROM' if access360.mail_provider()=='brevo' else 'SMTP_FROM','')
        try: sent=access360.send_smtp(recipient,'TECHITHON | Email delivery test','Confirm receipt in your inbox. This test does not grant any access.')
        except Exception as exc: raise SystemExit('Test submission failed: '+access360.email_delivery_error(exc))
        if not sent: raise SystemExit('Provider did not confirm submission.')
        print('Provider accepted the test message. Check the inbox/spam; actual delivery is not yet verified.')
