"""Isolated transport fixtures: real message construction, no live network or credentials."""
import os,sys,smtplib,tempfile
from pathlib import Path
from unittest.mock import patch,MagicMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import start_site as launch
from backend import access360 as a, upgrade
from backend.envfile import read,save
v={'MAIL_PROVIDER':'smtp','SMTP_HOST':'smtp.gmail.com','SMTP_PORT':'587','SMTP_FROM':'owner@example.com','SMTP_USER':'owner@example.com','SMTP_PASSWORD':'fake-test-secret'}
with patch.object(a.smtplib,'SMTP',side_effect=smtplib.SMTPServerDisconnected('private error data')),patch.object(a.smtplib,'SMTP_SSL') as ssl:
    chosen=launch.verify_mail(v)
    assert chosen['SMTP_PORT']=='465'
    ssl.return_value.__enter__.return_value.login.assert_called_once_with(v['SMTP_USER'],v['SMTP_PASSWORD'])
with patch.object(a.smtplib,'SMTP') as smtp,patch.object(a.smtplib,'SMTP_SSL') as ssl:
    smtp.return_value.__enter__.return_value.login.side_effect=smtplib.SMTPAuthenticationError(535,b'private data')
    try:launch.verify_mail(v);raise AssertionError('auth rejection should not be retried')
    except a.MailError as exc:assert exc.code==535 and 'private data' not in str(exc)
    ssl.assert_not_called()
with patch.dict(os.environ,{**v,'SMTP_PORT':'465'},clear=True),patch.object(a.smtplib,'SMTP_SSL') as ssl:
    conn=ssl.return_value.__enter__.return_value;conn.send_message.return_value={}
    assert a.send_smtp('volunteer@example.com','subject','message')
    conn.starttls.assert_not_called();conn.send_message.assert_called_once()
with tempfile.TemporaryDirectory() as td:
    root=Path(td);save(root/'.env',v)
    with patch.object(a.smtplib,'SMTP',side_effect=smtplib.SMTPServerDisconnected('private error')),patch.object(a.smtplib,'SMTP_SSL'):
        assert launch.preflight_mail(v,root)['SMTP_PORT']=='465'
    assert read(root/'.env')['SMTP_PORT']=='465'
b={'MAIL_PROVIDER':'brevo','BREVO_API_KEY':'fixture-key','MAIL_FROM':'owner@example.com'}
with patch.dict(os.environ,b,clear=True),patch.object(a,'brevo_request') as api:
    api.return_value={'senders':[{'email':b['MAIL_FROM'],'active':True}]}
    assert a.smtp_configured() and a.smtp_check()
    api.return_value={'senders':[{'email':b['MAIL_FROM'],'active':False}]}
    try:a.smtp_check();raise AssertionError('unverified sender')
    except ValueError:pass
    api.return_value={'messageId':'fixture-id'}
    assert a.send_smtp('volunteer@example.com','TECHITHON’27 | Official volunteer invitation','Dear Volunteer\nAccept your invitation: https://fest.example.com/#access/invite/token\n')
    payload=api.call_args.args[2];assert payload['to']==[{'email':'volunteer@example.com'}] and 'Accept volunteer invitation' in payload['htmlContent']
    assert upgrade.deliver_one({'channel':'email','email':'candidate@example.com','title':'Update','message':'Hello'})=='accepted by provider'
    api.return_value={};assert not a.send_smtp('volunteer@example.com','test','test')
with patch.object(a.request,'build_opener') as opener:
    opener.return_value.open.side_effect=a.urlerror.HTTPError('https://api.brevo.com/v3/senders',403,'secret body',None,None)
    try:a.brevo_request(b,'senders');raise AssertionError('must fail')
    except a.MailError as exc:assert exc.code==403 and 'fixture-key' not in str(exc) and 'secret body' not in str(exc)
print('PASS: secure port fallback, no auth retry, private diagnostics, saved working port, SSL delivery, verified HTTPS sender, HTML email, notification delivery, provider rejection.')
