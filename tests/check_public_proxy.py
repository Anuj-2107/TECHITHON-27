"""Exercise real HTTP with Cloudflare-style Host/Origin and secure-cookie handling.
Flask/Waitress integration can also be run when installed (see check_wsgi.py).
"""
import os,sys,tempfile,threading,http.client,json,re
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as td:
    os.environ.update(TECH_DB=str(Path(td)/'test.db'),TECH_HTTPS='1',TECH_DISABLE_DEMO='1',TECH_REQUIRE_VERIFY='1',TECH_LOCAL_DEMO='0',TECH_PUBLIC_URL='https://new-test.trycloudflare.com',SMTP_HOST='test.invalid',SMTP_FROM='owner@example.com',SMTP_USER='',ADMIN_EMAIL='',ADMIN_PASSWORD='')
    from backend import core,access360,config
    from preview import Server,ThreadingHTTPServer
    class Quiet(Server):
        def log_message(self,*args):pass
    core.init();core.seed_admin(email='owner@example.com',password='AdminPassword123',name='Owner')
    server=ThreadingHTTPServer(('127.0.0.1',0),Quiet);threading.Thread(target=server.serve_forever,daemon=True).start()
    origin='https://new-test.trycloudflare.com';host=origin.split('//')[1]; mailbox=[]; cookies={}
    def req(path,body=None,status=200,who='guest',origin_header=None,host_header=None,fetch_site='same-origin',html=False):
        conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=15)
        headers={'Host':host_header or host,'X-Forwarded-Proto':'https','Sec-Fetch-Site':fetch_site}
        if who in cookies:headers['Cookie']=cookies[who]
        if body is not None:headers.update({'Origin':origin if origin_header is None else origin_header,'Content-Type':'application/json'})
        conn.request('GET' if body is None else 'POST',path,body=None if body is None else json.dumps(body),headers=headers)
        res=conn.getresponse();raw=res.read().decode();assert res.status==status,(path,res.status,raw)
        if res.getheader('Set-Cookie'):
            cookie=res.getheader('Set-Cookie');assert 'Secure' in cookie and 'HttpOnly' in cookie;cookies[who]=cookie.split(';')[0]
        conn.close();return raw if html else json.loads(raw)
    conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
    conn.request('GET','/',headers={'Host':f'127.0.0.1:{server.server_port}'})
    res=conn.getresponse();assert res.status==302 and res.getheader('Location')==origin+'/';res.read();conn.close()
    req('/api/login',{},403,host_header=f'127.0.0.1:{server.server_port}')
    req('/api/login',{},400)
    login={'email':'owner@example.com','password':'AdminPassword123'}
    req('/api/login',login,403,origin_header='https://old-test.trycloudflare.com')
    req('/api/login',login,403,fetch_site='cross-site')
    req('/api/login',login,403,host_header='attacker.example.com')
    req('/api/login',login,200,'admin');assert req('/api/me',who='admin')['user']['role']=='admin'
    event='techithon-web-2027'; other='logithon-2026'
    def contacts():return next(e for e in req('/api/data')['events'] if e['id']==event)['volunteer_contacts']
    assert len(req('/api/data')['events'])==2 and not contacts()
    def invite(email):return req('/api/admin/volunteers/appoint',{'name':'Fixture Coordinator','email':email,'phone':'9876543210','events':[event]},201,'admin')
    with patch.object(access360,'send_smtp',side_effect=lambda *a:mailbox.append(a) or True):
        inv=invite('volunteer@example.com');assert not contacts();assert origin+'/#access/invite/' in mailbox[-1][2]
        tok=re.search(r'#access/invite/(\S+)',mailbox[-1][2]).group(1)
        req('/api/council/dashboard',status=403)
        req('/api/access/accept',{'purpose':'invite','email':'other@example.com','password':'VolunteerPassword123','token':tok,'accept':True},403)
        req('/api/access/accept',{'purpose':'invite','email':'volunteer@example.com','password':'VolunteerPassword123','token':tok,'accept':True})
        assert contacts()==[{'name':'Fixture Coordinator','email':'volunteer@example.com','phone':'+919876543210'}]
        assert 'Fixture Coordinator' in req('/events/'+event,html=True)
        req('/api/login',{'email':'volunteer@example.com','password':'VolunteerPassword123'},200,'vol')
        assert [e['id'] for e in req('/api/council/dashboard',who='vol')['events']]==[event]
        req('/api/announce',{'event_id':other,'title':'Denied','message':'Denied'},403,'vol')
        pending=invite('pending@example.com');old_token=re.search(r'#access/invite/(\S+)',mailbox[-1][2]).group(1)
        origin='https://changed-test.trycloudflare.com';host=origin.split('//')[1];os.environ['TECH_PUBLIC_URL']=origin
        overview=req('/api/admin/volunteers',who='admin');assert next(x for x in overview['invitations'] if x['id']==pending['id'])['status']=='expired'
        req('/api/access/accept',{'purpose':'invite','email':'pending@example.com','password':'VolunteerPassword123','token':old_token,'accept':True},400)
        with core.connect() as c: c.execute('UPDATE volunteer_invitations SET created=created-120 WHERE id=?',(pending['id'],))
        req('/api/admin/volunteers',{'action':'resend','id':pending['id']},200,'admin');assert origin in mailbox[-1][2]
        uid=req('/api/me',who='vol')['user']['id'];req('/api/admin/volunteers',{'action':'revoke','user_id':uid},200,'admin');assert not contacts();req('/api/council/dashboard',status=403,who='vol')
    server.shutdown();server.server_close()
    assert config.normalize_origin(' "https://NEW-test.trycloudflare.com/" ')=='https://new-test.trycloudflare.com'
    assert not config.normalize_origin('https://good.example/#login',True)
    with patch.dict(os.environ,{'TECH_PUBLIC_URL':'','RENDER':'false','RENDER_EXTERNAL_URL':'https://tech-guide.onrender.com'}):
        assert config.public_origin()=='https://tech-guide.onrender.com'
        assert config.request_origin('tech-guide.onrender.com',10000)=='https://tech-guide.onrender.com'
    with patch.dict(os.environ,{'TECH_PUBLIC_URL':'https://custom.example.com','RENDER':'true','RENDER_EXTERNAL_URL':'https://tech-guide.onrender.com'}):
        assert config.public_origin()=='https://custom.example.com'
    print('PASS: real HTTP with public Host and Origin, cross-site denial, secure cookies, invitation links, acceptance, public contacts, tunnel rollover and immediate revocation.')
