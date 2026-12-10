"""Launcher, SMTP configuration migration, localhost redirect and real local login tests."""
import os, sys, tempfile, shutil, socket, subprocess, time, json, http.client, threading, sqlite3, io
from pathlib import Path
from unittest.mock import patch, MagicMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import start_site as launch
from backend import access360, config
from backend.envfile import read, save
ROOT=launch.ROOT
with tempfile.TemporaryDirectory() as td:
    root=Path(td)/'Techithon_NEW'; root.mkdir()
    old=Path(td)/'Techithon_RELIABLE_FINAL'/'Techithon_FINAL_INVITATIONS'/'Techithon';old.mkdir(parents=True)
    shutil.copy(ROOT/'.env.example',root/'.env.example')
    (root/'.env').write_text('TECH_PUBLIC_URL=https://old.example.com\nSMTP_HOST=\n',encoding='utf-8')
    oldvals={'SMTP_HOST':'smtp.gmail.com','SMTP_PORT':'587','SMTP_FROM':'fixture@example.com','SMTP_USER':'fixture@example.com','SMTP_PASSWORD':'fixturefakepassx','SECRET_KEY':'old-secret-not-imported','TECH_PUBLIC_URL':'https://stale.example.com'}
    save(old/'.env',oldvals)
    with patch.object(Path,'home',return_value=Path(td)),patch('builtins.input',return_value='y'),patch.object(launch,'verify_mail',side_effect=lambda v:v):
        vals=launch.settings(root)
    assert not access360.smtp_missing(vals) and vals['SMTP_PASSWORD']==oldvals['SMTP_PASSWORD']
    assert vals['SECRET_KEY']!=oldvals['SECRET_KEY'] and len(vals['SECRET_KEY'])>=32 and not vals['TECH_PUBLIC_URL']
    assert read(root/'.env')==vals
    with patch.dict(os.environ,{'TECH_PUBLIC_URL':'https://wrong.example.com','SMTP_HOST':'old.example.com','TECH_DB':'old.db','TECH_HTTPS':'1'}):
        runtime=launch.runtime_env(vals,5678,'https://new.example.com',root)
        assert runtime['TECH_PUBLIC_URL']=='https://new.example.com' and runtime['SMTP_HOST']=='smtp.gmail.com' and runtime['TECH_DB']==str(root/'instance'/'techithon.db')
        local=launch.runtime_env(vals,5678,'',root);assert local['TECH_PUBLIC_URL']=='' and local['TECH_HTTPS']=='0'
    with patch.object(access360.smtplib,'SMTP') as smtp:
        client=smtp.return_value.__enter__.return_value
        assert access360.smtp_check(vals)
        client.starttls.assert_called_once();client.login.assert_called_once_with(vals['SMTP_USER'],vals['SMTP_PASSWORD']);client.send_message.assert_not_called()
    with patch.object(access360,'smtp_check',side_effect=OSError),patch('builtins.input',return_value='n'):
        try:launch.preflight_mail(vals,root);raise AssertionError('Failed SMTP must block public startup')
        except SystemExit:pass
    with patch.dict(os.environ,{'TECH_HTTPS':'1','TECH_PUBLIC_URL':'https://new.example.com'}):
        assert config.local_redirect('127.0.0.1:5000',5000,'GET','/')=='https://new.example.com/'
        assert not config.local_redirect('evil.example.com',5000,'GET','/')
        assert not config.local_redirect('127.0.0.1:5000',5000,'POST','/api/login')
        assert not config.request_origin('evil.example.com',5000)
    # A captured tunnel transcript exercises discovery and connection confirmation.
    fake=MagicMock();fake.stdout=io.StringIO('INF https://test-tunnel.trycloudflare.com\nINF Registered tunnel connection\n');fake.poll.return_value=None
    with patch.object(launch.subprocess,'Popen',return_value=fake):
        got,origin=launch.start_tunnel('fake-cloudflared',5000)
        assert got is fake and origin=='https://test-tunnel.trycloudflare.com'
    # Exercise the real launcher with a fresh, disposable directory, stale environment, and busy port.
    work=Path(td)/'isolated'
    shutil.copytree(ROOT,work,ignore=shutil.ignore_patterns('instance','.env','__pycache__','*.pyc','venv','.venv','node_modules','.git'))
    save(work/'.env',{**vals,'ADMIN_EMAIL':'owner@example.com','ADMIN_NAME':'Owner','ADMIN_PASSWORD':'AdminPassword123','TECH_PUBLIC_URL':'https://stale.example.com'})
    with socket.socket() as occupied:
        occupied.bind(('127.0.0.1',0));occupied.listen();port=occupied.getsockname()[1]
        log=Path(td)/'launch.log'
        with log.open('w') as out:
            proc=subprocess.Popen([sys.executable,'start_site.py','--no-browser','--non-interactive','--port',str(port)],cwd=work,env={**os.environ,'TECH_PUBLIC_URL':'https://wrong.example.com','TECH_HTTPS':'1'},stdout=out,stderr=subprocess.STDOUT)
            try:
                import re
                for _ in range(100):
                    text=log.read_text();m=re.search(r'OPEN THIS WEBSITE: http://127\.0\.0\.1:(\d+)',text)
                    if m:break
                    if proc.poll() is not None:raise AssertionError(text)
                    time.sleep(.15)
                else:raise AssertionError(log.read_text())
                realport=int(m.group(1));assert realport!=port
                # Stop the launcher gracefully below so its server is stopped too.
                def req(path,body=None,cookie=None,expect=200):
                    conn=http.client.HTTPConnection('127.0.0.1',realport,timeout=8);headers={}
                    if cookie:headers['Cookie']=cookie
                    if body is not None:headers.update({'Content-Type':'application/json','Origin':f'http://127.0.0.1:{realport}'})
                    conn.request('GET' if body is None else 'POST',path,body=None if body is None else json.dumps(body),headers=headers)
                    res=conn.getresponse();data=json.loads(res.read());assert res.status==expect,(res.status,data);new=res.getheader('Set-Cookie');conn.close();return data,new
                assert req('/api/health')[0]['release']=='startup-v5'
                _,cookie=req('/api/login',{'email':'owner@example.com','password':'AdminPassword123'});cookie=cookie.split(';')[0]
                assert req('/api/me',cookie=cookie)[0]['user']['role']=='admin'
                state=req('/api/admin/volunteers',cookie=cookie)[0]
                assert not state['invite_ready'] and state['local_url']
                assert state['invitation_origin']==f'http://127.0.0.1:{realport}'
                req('/api/logout',{},cookie);assert req('/api/me',cookie=cookie)[0]['user'] is None
            finally:
                # SIGINT triggers launcher cleanup on POSIX. Windows test uses a new process group below.
                if os.name!='nt':
                    import signal;proc.send_signal(signal.SIGINT)
                    try:proc.wait(timeout=10)
                    except subprocess.TimeoutExpired:proc.kill();proc.wait()
                else:
                    subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],capture_output=True);proc.wait(timeout=10)
print('PASS: private SMTP recovery, stale configuration override, SMTP TLS/authentication fixture, failed preflight, tunnel discovery, safe redirects, busy port, real launcher, administrator login/logout and local invitation blocking.')
