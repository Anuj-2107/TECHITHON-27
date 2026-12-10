"""Real Flask routing, signed cookies and complete invitation workflow. Requires Flask."""
import os,sys,tempfile,re,sqlite3
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as td:
    origin='https://festival.example.com'
    os.environ.update(TECH_DB=str(Path(td)/'test.db'),TECH_HTTPS='1',TECH_DISABLE_DEMO='1',TECH_REQUIRE_VERIFY='1',TECH_LOCAL_DEMO='0',TECH_PUBLIC_URL=origin,SECRET_KEY='only-a-test-secret-not-for-production-12345',ADMIN_EMAIL='',ADMIN_PASSWORD='',MAIL_PROVIDER='smtp',BREVO_API_KEY='',MAIL_FROM='',SMTP_HOST='test.invalid',SMTP_FROM='owner@example.com',SMTP_USER='',SMTP_PASSWORD='',SMTP_PORT='587',PORT='5000')
    from app import app
    from backend.core import seed_admin
    from backend import access360
    seed_admin(email='owner@example.com',password='AdminPassword123',name='Owner')
    admin=app.test_client(); volunteer=app.test_client(); candidate=app.test_client(); guest=app.test_client(); mail=[]
    def req(client,path,body=None,expect=200,host=origin,request_origin=origin):
        headers={'Origin':request_origin,'Sec-Fetch-Site':'same-origin'}
        r=(client.get(path,base_url=host) if body is None else client.post(path,json=body,base_url=host,headers=headers))
        assert r.status_code==expect,(path,r.status_code,r.json)
        return r
    data={'email':'owner@example.com','password':'AdminPassword123'}
    assert req(admin,'/',expect=302,host='http://127.0.0.1:5000').headers['Location']==origin+'/'
    req(admin,'/api/login',data,403,request_origin='https://evil.example.com');req(admin,'/api/login',data,403,host='https://evil.example.com')
    req(admin,'/api/login',data,403,host='http://127.0.0.1:5000')
    req(admin,'/api/login',{},400)
    r=req(admin,'/api/login',data);assert 'Secure' in r.headers['Set-Cookie'] and 'HttpOnly' in r.headers['Set-Cookie']
    assert req(admin,'/api/me').json['user']['role']=='admin'
    req(guest,'/api/admin/volunteers',expect=403)
    event='techithon-web-2027'; other='logithon-2026'
    with patch.object(access360,'send_smtp',side_effect=lambda *a:mail.append(a) or True):
        req(candidate,'/api/signup',{'email':'candidate@example.com','password':'CandidatePassword123','confirm':'CandidatePassword123','name':'Candidate','college':'College','phone':'9876543210'},201)
        with closing(sqlite3.connect(os.environ['TECH_DB'])) as conn:
            assert conn.execute("SELECT phone FROM users WHERE email='candidate@example.com'").fetchone()==('+919876543210',)
        assert not mail
        req(candidate,'/api/otp/verify',{'email':'candidate@example.com','code':'123456'},410)
        req(candidate,'/api/login',{'email':'candidate@example.com','password':'CandidatePassword123'})
        req(candidate,'/api/admin/volunteers',expect=403)
        req(candidate,'/api/council/dashboard',expect=403)
        req(admin,'/api/admin/volunteers/appoint',{'name':'Volunteer','email':'volunteer@example.com','phone':'9876543210','events':[event]},201)
        tok=re.search(r'#access/invite/(\S+)',mail[-1][2]).group(1);assert mail[-1][2].startswith('Dear Volunteer') and origin in mail[-1][2]
        req(volunteer,'/api/login',{'email':'volunteer@example.com','password':'VolunteerPassword123'},401)
        req(volunteer,'/api/access/accept',{'email':'wrong@example.com','password':'VolunteerPassword123','purpose':'invite','token':tok,'accept':True},403)
        req(volunteer,'/api/access/accept',{'email':'volunteer@example.com','password':'VolunteerPassword123','purpose':'invite','token':tok,'accept':False},400)
        accepted=req(volunteer,'/api/access/accept',{'email':'volunteer@example.com','password':'VolunteerPassword123','purpose':'invite','token':tok,'accept':True})
        assert 'Secure' in accepted.headers['Set-Cookie'] and 'HttpOnly' in accepted.headers['Set-Cookie']
        assert 'token' not in accepted.json
        req(volunteer,'/api/access/accept',{'email':'volunteer@example.com','password':'VolunteerPassword123','purpose':'invite','token':tok,'accept':True},400)
        assert req(volunteer,'/api/me').json['user']['role']=='council'
        assert [e['id'] for e in req(volunteer,'/api/council/dashboard').json['events']]==[event]
        req(volunteer,'/api/announce',{'event_id':other,'title':'Denied','message':'Denied'},403)
        uid=req(volunteer,'/api/me').json['user']['id'];req(admin,'/api/admin/volunteers',{'action':'revoke','user_id':uid})
        req(volunteer,'/api/council/dashboard',expect=403)
        default_phone=app.test_client()
        req(default_phone,'/api/signup',{'email':'default-phone@example.com','password':'CandidatePassword123','confirm':'CandidatePassword123','name':'Default Phone','college':'College','phone':'+91'},400)
        with closing(sqlite3.connect(os.environ['TECH_DB'])) as conn:
            assert conn.execute("SELECT phone FROM users WHERE email='default-phone@example.com'").fetchone() is None
    req(admin,'/api/logout',{});assert req(admin,'/api/me').json['user'] is None
    print('PASS: Flask HTTPS login, origin checks, redirect, secure cookies, OTP, invitation acceptance, permissions, revocation and logout.')
