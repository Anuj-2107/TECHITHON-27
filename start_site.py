"""Guided Windows launcher: one configuration, one server, one current HTTPS URL."""
import argparse, os, pathlib, re, shutil, socket, subprocess, sys, threading, queue, time, webbrowser, secrets, getpass, sqlite3, http.client, json, urllib.request, urllib.error
from backend.envfile import read, save
from backend import access360, config
ROOT=pathlib.Path(__file__).resolve().parent
SMTP_KEYS=('SMTP_HOST','SMTP_PORT','SMTP_FROM','SMTP_USER','SMTP_PASSWORD','MAIL_PROVIDER','BREVO_API_KEY','MAIL_FROM')


def old_configs(root):
    roots=[root.parent,root.parent.parent,pathlib.Path.home()/'Downloads']
    found={}
    for parent in dict.fromkeys(roots):
        if not parent.is_dir(): continue
        for folder in parent.glob('Techithon*'):
            if not folder.is_dir(): continue
            for p in (folder/'.env',folder/'Techithon'/'.env',folder/'Techithon_RELIABLE_FINAL'/'.env',folder/'Techithon_FINAL_INVITATIONS'/'Techithon'/'.env'):
                try:
                    if p.is_file() and p.resolve()!=(root/'.env').resolve() and not access360.smtp_missing(read(p)):
                        found[p.resolve()]=p.stat().st_mtime
                except (OSError,ValueError): continue
    return sorted(found,key=found.get,reverse=True)


def settings(root=ROOT, interactive=True):
    path=root/'.env'; vals={**read(root/'.env.example'),**read(path)}
    # Recover a complete prior SMTP configuration even when a blank .env already exists.
    if access360.smtp_missing(vals) and interactive:
        for source in old_configs(root):
            print('Found a complete email configuration in:',source.parent)
            if input('Import its email settings privately? [Y/n]: ').strip().lower() not in ('n','no'):
                old=read(source)
                candidate={**vals,**{k:old.get(k,'') for k in SMTP_KEYS}}; candidate['MAIL_PROVIDER']=old.get('MAIL_PROVIDER') or 'smtp'
                try: vals=verify_mail(candidate); break
                except Exception as exc: print('Previous settings could not be verified: '+mail_diagnostic(exc))
    if vals.get('SMTP_HOST','').strip().lower()=='smtp.gmail.com':
        vals['SMTP_PASSWORD']=vals.get('SMTP_PASSWORD','').replace(' ','')
    if len(vals.get('SECRET_KEY',''))<32 or vals.get('SECRET_KEY','').startswith('replace_'):
        vals['SECRET_KEY']=secrets.token_hex(32)
    # Never save a temporary tunnel address or process mode as a lasting default.
    vals.update(TECH_PUBLIC_URL='',TECH_HTTPS='0',TECH_DISABLE_DEMO='1',TECH_LOCAL_DEMO='0',TECH_REQUIRE_VERIFY='1',TECH_REQUIRE_PUBLIC_INVITES='1')
    save(path,vals)
    return vals


def secret_input(prompt):
    # Use a masked graphical input on Windows when available (works around console paste issues).
    if os.name=='nt':
        try:
            import tkinter as tk
            from tkinter import simpledialog
            win=tk.Tk();win.withdraw();win.attributes('-topmost',True)
            try: value=simpledialog.askstring('TECHITHON private email setup',prompt,show='*',parent=win)
            finally: win.destroy()
            if value is None: raise SystemExit('Setup cancelled. No email settings changed.')
            return value.strip()
        except (ImportError,RuntimeError): pass
        except Exception as exc:
            if type(exc).__name__!='TclError': raise
    return getpass.getpass(prompt+' (hidden; press Enter): ').strip()


def mail_diagnostic(exc):
    if isinstance(exc,access360.MailError):
        msg=str(exc)
        if exc.code in (534,535): msg+=' — credentials rejected; use a valid Google App Password.'
        elif exc.stage.startswith('SMTP') and ('connection' in exc.stage or 'STARTTLS' in exc.stage or exc.kind=='SMTPServerDisconnected'):
            msg+=' — connection closed or blocked; try the other port or the HTTPS email option.'
        elif exc.stage.startswith('Brevo') and exc.code in (401,403): msg+=' — '+(exc.hint or 'verify API key, account activation and IP authorization in Brevo.')
        return msg
    if isinstance(exc,ValueError):return 'Email configuration or sender verification is incomplete.'
    return type(exc).__name__


def verify_mail(vals):
    """Try both Gmail TLS modes only before sending; persist the successful mode."""
    if (vals.get('MAIL_PROVIDER') or 'smtp')=='smtp' and vals.get('SMTP_HOST','').lower()=='smtp.gmail.com':
        first=vals.get('SMTP_PORT','587'); ports=list(dict.fromkeys([first,'465','587']))
        for i,port in enumerate(ports):
            candidate={**vals,'SMTP_PORT':port}
            print('Checking Gmail SMTP port '+port+'...',flush=True)
            try:access360.smtp_check(candidate);return candidate
            except access360.MailError as exc:
                print(mail_diagnostic(exc),flush=True)
                if exc.code in (534,535) or i==len(ports)-1: raise
    access360.smtp_check(vals);return vals


def email_setup(vals,root=ROOT):
    print('\nEMAIL SETUP — credentials saved only on this computer.')
    print('1. Gmail SMTP (automatically checks both secure ports)')
    print('2. Brevo HTTPS email API (recommended if SMTP disconnects)')
    choice=input('Choose 1 or 2 [1]: ').strip() or '1'
    if choice not in ('1','2'):raise SystemExit('Invalid selection. Run setup again.')
    if choice=='2':
        print('Create an account at https://www.brevo.com/, activate transactional email, verify a sender, and create an API key in SMTP & API settings.')
        address=input('Verified sender email: ').strip()
        secret=secret_input('Brevo API key')
        candidate={**vals,'MAIL_PROVIDER':'brevo','MAIL_FROM':address,'BREVO_API_KEY':secret}
    else:
        print('Google App Password: https://myaccount.google.com/apppasswords (2-Step Verification required).')
        address=input('Gmail address: ').strip()
        secret=''.join(secret_input('Google App Password').split())
        if len(secret)!=16:raise SystemExit('A Gmail App Password contains 16 characters. No email settings changed.')
        candidate={**vals,'MAIL_PROVIDER':'smtp','SMTP_HOST':'smtp.gmail.com','SMTP_PORT':'587','SMTP_FROM':address,'SMTP_USER':address,'SMTP_PASSWORD':secret}
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',address):raise SystemExit('Enter a valid sender email. No email settings changed.')
    try:candidate=verify_mail(candidate)
    except Exception as exc:
        print('Email check failed: '+mail_diagnostic(exc)+'. No email settings changed.')
        if choice=='1':
            print('If both SMTP ports disconnect, use option 2 (HTTPS port 443) instead. No verification bypass is enabled.')
            if input('Configure HTTPS email now? [y/N]: ').strip().lower() in ('y','yes'):return email_setup(vals,root)
        raise SystemExit(1)
    save(root/'.env',candidate)
    print('Email connection and authentication successful. Settings saved privately. No email sent.',flush=True)
    return candidate


def preflight_mail(vals,root=ROOT,interactive=True):
    missing=access360.smtp_missing(vals)
    if missing:
        print('Email configuration missing: '+', '.join(missing),flush=True)
        if not interactive:raise SystemExit('Run START_WINDOWS.bat --email-setup first.')
        return email_setup(vals,root)
    try:
        candidate=verify_mail(vals)
        if candidate!=vals:save(root/'.env',candidate)
        print('Email connection and authentication successful. No email sent.',flush=True)
        return candidate
    except Exception as exc:
        print('Email preflight failed: '+mail_diagnostic(exc)+'. No secrets printed.',flush=True)
        if interactive and input('Reconfigure email now? [Y/n]: ').strip().lower() not in ('n','no'):return email_setup(vals,root)
        raise SystemExit('Public startup stopped before sending any invitations. Fix email delivery and retry.')


def runtime_env(vals,port,origin='',root=ROOT):
    env={**os.environ,**vals,'PORT':str(port),'TECH_DB':str(root/'instance'/'techithon.db'),'TECH_HTTPS':'1' if origin else '0','TECH_DISABLE_DEMO':'1','TECH_LOCAL_DEMO':'0','TECH_REQUIRE_VERIFY':'1','TECH_REQUIRE_PUBLIC_INVITES':'1','TECH_PUBLIC_URL':origin}
    # An old seeding password must not block startup or overwrite an existing admin.
    db=root/'instance'/'techithon.db'
    if db.is_file():
        try:
            with sqlite3.connect(db) as c:
                if c.execute("SELECT 1 FROM users WHERE role='admin' AND active=1 LIMIT 1").fetchone():
                    env.update(ADMIN_EMAIL='',ADMIN_PASSWORD='')
        except sqlite3.Error: pass
    return env


def find_port(port):
    with socket.socket() as s:
        try:s.bind(('127.0.0.1',port));return port
        except OSError:pass
    with socket.socket() as s:
        s.bind(('127.0.0.1',0));free=s.getsockname()[1]
    print(f'Port {port} is occupied. This project will use port {free}. Close any old server if possible.',flush=True)
    return free


def start_tunnel(exe,port):
    tunnel=subprocess.Popen([exe,'tunnel','--url',f'http://127.0.0.1:{port}'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
    messages=queue.Queue()
    def reader():
        for line in tunnel.stdout:
            if re.search(r'https://[a-z0-9-]+\.trycloudflare\.com',line) or 'Registered tunnel connection' in line:messages.put(line)
            elif 'ERR' in line:print('[Cloudflare]',line.strip(),flush=True)
    threading.Thread(target=reader,daemon=True).start()
    origin=None; connected=False; deadline=time.monotonic()+60
    try:
        while time.monotonic()<deadline and tunnel.poll() is None:
            try:line=messages.get(timeout=1)
            except queue.Empty:continue
            match=re.search(r'https://[a-z0-9-]+\.trycloudflare\.com',line)
            if match:origin=match.group()
            if 'Registered tunnel connection' in line:connected=True
            if origin and connected:return tunnel,origin
        raise SystemExit('Cloudflare did not connect. Check internet and retry.')
    except BaseException:
        stop(tunnel);raise


def stop(child):
    if child and child.poll() is None:
        child.terminate()
        try:child.wait(timeout=5)
        except subprocess.TimeoutExpired:child.kill();child.wait()


def verify_http(port,origin,server):
    host=origin.split('://',1)[1]; deadline=time.monotonic()+30
    while time.monotonic()<deadline:
        if server.poll() is not None:raise SystemExit('Python server stopped. Read the error above.')
        conn=None
        try:
            conn=http.client.HTTPConnection('127.0.0.1',port,timeout=2)
            conn.request('GET','/api/health',headers={'Host':host})
            response=conn.getresponse(); payload=json.loads(response.read())
            if response.status==200 and payload.get('status')=='ok' and payload.get('release')=='startup-v5':return
        except (OSError,ValueError,http.client.HTTPException):pass
        finally:
            if conn:conn.close()
        time.sleep(.25)
    raise SystemExit('The expected TECHITHON server did not pass its HTTP health check. Close older copies and retry.')


def probe_origin(origin):
    # Actual public browser-shaped requests; deliberately no credentials or account mutation.
    def post(request_origin):
        req=urllib.request.Request(origin+'/api/login',data=b'{}',headers={'Content-Type':'application/json','Origin':request_origin,'Sec-Fetch-Site':'same-origin'})
        try:res=urllib.request.urlopen(req,timeout=8)
        except urllib.error.HTTPError as exc:res=exc
        with res:return res.status,json.load(res)
    try:
        status,body=post(origin)
        blocked,denial=post('https://cross-site.invalid')
        return status==400 and 'email and password' in body.get('error','').lower() and blocked==403 and 'cross-site' in denial.get('error','').lower()
    except (OSError,ValueError):return False


def verify_public(origin):
    # Check the actual public route rather than assuming the tunnel works.
    deadline=time.monotonic()+180
    host=urllib.parse.urlsplit(origin).hostname
    if host and host.endswith('.trycloudflare.com'):
        # Wait for public DNS before asking Windows to resolve a new hostname.
        # An early NXDOMAIN can be cached after the public record appears.
        request=urllib.request.Request(
            'https://cloudflare-dns.com/dns-query?'+urllib.parse.urlencode({'name':host,'type':'A'}),
            headers={'Accept':'application/dns-json'},
        )
        while time.monotonic()<deadline:
            try:
                with urllib.request.urlopen(request,timeout=5) as response:
                    if any(record.get('type')==1 for record in json.load(response).get('Answer',[])):
                        break
            except (OSError,ValueError):
                # Continue with the regular resolver if DNS over HTTPS is unavailable.
                break
            time.sleep(2)
    while time.monotonic()<deadline:
        try:
            with urllib.request.urlopen(origin+'/api/health',timeout=5) as response:
                payload=json.load(response)
                if response.status==200 and payload.get('release')=='startup-v5' and probe_origin(origin):return True
        except (OSError,ValueError):pass
        time.sleep(1)
    return False


def main():
    p=argparse.ArgumentParser();p.add_argument('--public',action='store_true');p.add_argument('--origin',help='Existing trusted HTTPS origin (no automatic tunnel)');p.add_argument('--port',type=int,default=5000);p.add_argument('--no-browser',action='store_true');p.add_argument('--email-setup',action='store_true');p.add_argument('--non-interactive',action='store_true');args=p.parse_args()
    os.chdir(ROOT)
    if not 1<=args.port<=65535:raise SystemExit('Invalid port.')
    vals=settings(interactive=not args.non_interactive)
    if args.email_setup:
        email_setup(vals);return
    public=bool(args.public or args.origin);tunnel=None;server=None
    try:
        if public:
            vals=preflight_mail(vals,interactive=not args.non_interactive)
            check=subprocess.run([sys.executable,'-c','import flask, waitress'],capture_output=True)
            if check.returncode:
                print('Installing Flask and Waitress for this Python interpreter...',flush=True)
                if subprocess.run([sys.executable,'-m','pip','install','-r',str(ROOT/'requirements.txt')]).returncode:raise SystemExit('Dependency installation failed. Check internet and rerun START_WINDOWS.bat --public.')
            print('Checking Flask authentication and invitation routes with a disposable test database...',flush=True)
            if subprocess.run([sys.executable,str(ROOT/'tests'/'check_wsgi.py')],cwd=ROOT).returncode:raise SystemExit('Authentication self-test failed. Public startup stopped. See the test error above.')
        port=find_port(args.port)
        if public:
            if args.origin:
                origin=config.normalize_origin(args.origin,True)
                if not origin:raise SystemExit('Enter a valid HTTPS origin without a path.')
            else:
                exe=shutil.which('cloudflared') or next((str(x) for x in (ROOT/'cloudflared.exe',ROOT/'cloudflared') if x.is_file()),None)
                if not exe:raise SystemExit('Cloudflared not installed. Run: winget install --id Cloudflare.cloudflared --exact ; then reopen VS Code.')
                tunnel,origin=start_tunnel(exe,port)
        else:origin=f'http://127.0.0.1:{port}'
        env=runtime_env(vals,port,origin if public else '')
        cmd=[sys.executable,'-m','waitress',f'--listen=127.0.0.1:{port}','app:app'] if public else [sys.executable,'preview.py']
        server=subprocess.Popen(cmd,env=env)
        verify_http(port,origin,server)
        if public:
            print('Waiting for public HTTPS to become reachable at '+origin+' ...',flush=True)
            if not verify_public(origin):
                raise SystemExit('The local server is healthy but the HTTPS tunnel did not pass its public health check. Check internet and retry. No invitations sent.')
        print('\n==================================================\nOPEN THIS WEBSITE: '+origin+'\n==================================================',flush=True)
        if public:print('Public HTTPS health and login-origin checks passed. Email transport verified. Resend invitations from old tunnels.',flush=True)
        else:print('LOCAL MODE: candidate signup/login work; real volunteer invitations require a public HTTPS address. Use START_WINDOWS.bat --public for a tunnel test.',flush=True)
        if not args.no_browser:webbrowser.open(origin)
        while server.poll() is None:
            if tunnel and tunnel.poll() is not None:raise SystemExit('Cloudflare stopped. Restart the launcher and resend pending invitations.')
            time.sleep(.5)
        raise SystemExit('Python server stopped. Check the message above.')
    except KeyboardInterrupt:pass
    finally:
        stop(server);stop(tunnel)
if __name__=='__main__':main()
