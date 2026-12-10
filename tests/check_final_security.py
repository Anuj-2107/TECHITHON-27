"""Current release: no candidate email, volunteer OTP using captured Brevo payload."""
import os, sys, tempfile, re, time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as td:
    os.environ.update(TECH_DB=str(Path(td)/'test.db'), SECRET_KEY='fixture-key-only-for-local-tests-123456789', TECH_PUBLIC_URL='https://festival.example.test', TECH_HTTPS='1', TECH_REQUIRE_PUBLIC_INVITES='1', MAIL_PROVIDER='brevo',BREVO_API_KEY='fixture-key',MAIL_FROM='sender@example.test',ADMIN_EMAIL='',ADMIN_PASSWORD='')
    from backend import core,access360,config,database
    core.init();core.seed_admin(email='admin@example.test',password='AdminPass12345',name='Admin')
    def call(path,body=None,token='',status=200):
        result,got=core.handle('/api/'+path,'GET' if body is None else 'POST',body or {},token)
        assert got==status,(path,got,status,result)
        return result
    admin=call('login',{'email':'admin@example.test','password':'AdminPass12345'})['token']
    body={'name':'Unverified candidate','email':'invitee@example.test','phone':'9876543210','password':'OldPass12345','confirm':'OldPass12345','role':'admin'}
    with patch.object(access360,'send_smtp',side_effect=AssertionError('signup must not contact provider')):
        call('signup',{**body,'confirm':'wrong'},status=400)
        call('signup',{**body,'phone':''},status=400)
        candidate=call('signup',body,status=201)['token']
        assert call('me',token=candidate)['user']['role']=='participant'
        call('signup',body,status=409)
    call('otp/verify',{'email':body['email'],'code':'123456'},status=410)
    call('admin/volunteers',token=candidate,status=403)
    event='techithon-web-2027'; mail=[]
    def send(v,path,payload=None):
        assert path=='smtp/email'; mail.append(payload); return {'messageId':'fixture-message'}
    with patch.object(access360,'brevo_request',side_effect=send):
        inv=call('admin/volunteers/appoint',{'name':'Invitee','email':body['email'],'phone':'9876543210','events':[event]},admin,201)
        code=re.search(r'one-time code: (\d{6})',mail[-1]['textContent']).group(1)
        assert code in mail[-1]['htmlContent'] and 'Open this website manually' in mail[-1]['htmlContent']
        link=re.search(r'#access/invite/(\S+)',mail[-1]['textContent']).group(1)
        assert call('me',token=candidate)['user']['role']=='participant'
        call('council/dashboard',token=candidate,status=403)
        otp={'email':body['email'],'password':'NewPass123456','code':code,'accept':True}
        call('volunteer/invitation/otp',{**otp,'email':'wrong@example.test'},status=400)
        call('volunteer/invitation/otp',{**otp,'code':'000000' if code!='000000' else '111111'},status=400)
        call('volunteer/invitation/otp',{**otp,'accept':False},status=400)
        with core.connect() as c:
            r=c.execute('SELECT digest FROM volunteer_invitation_otp WHERE invitation_id=?',(inv['id'],)).fetchone(); assert r[0].startswith('v2:') and code!=r[0]
        vol=call('volunteer/invitation/otp',otp)['token']
        call('volunteer/invitation/otp',otp,status=400)
        call('access/accept',{'purpose':'invite','token':link,'email':body['email'],'password':'NewPass123456','accept':True},status=400)
        call('login',{'email':body['email'],'password':'OldPass12345'},status=401)
        assert call('me',token=candidate)['user'] is None
        assert call('me',token=vol)['assigned_events']==[event]
        call('council/dashboard',token=vol)
        for address,mode in [('limited@example.test','limit'),('expired@example.test','expiry')]:
            row=call('admin/volunteers/appoint',{'name':'Tester','email':address,'phone':'9876543210','events':[event]},admin,201)
            current=re.search(r'one-time code: (\d{6})',mail[-1]['textContent']).group(1)
            params={'email':address,'password':'Pass12345678','accept':True,'code':current}
            if mode=='limit':
                for _ in range(5): call('volunteer/invitation/otp',{**params,'code':'000000' if current!='000000' else '111111'},status=400)
            else:
                with core.connect() as c:c.execute('UPDATE volunteer_invitation_otp SET expires=? WHERE invitation_id=?',(int(time.time())-1,row['id']))
            call('volunteer/invitation/otp',params,status=400)
            call('admin/volunteers',{'action':'resend','id':row['id']},admin,429)
            with core.connect() as c:c.execute('UPDATE volunteer_invitations SET created=created-61 WHERE id=?',(row['id'],))
            call('admin/volunteers',{'action':'resend','id':row['id']},admin)
            newcode=re.search(r'one-time code: (\d{6})',mail[-1]['textContent']).group(1)
            if newcode!=current:call('volunteer/invitation/otp',params,status=400)
            call('admin/volunteers',{'action':'cancel','id':row['id']},admin)
            call('volunteer/invitation/otp',{**params,'code':newcode},status=400)
    with patch.dict(os.environ,{'BREVO_API_KEY':''}):
        info=call('admin/volunteers',token=admin);assert not info['invite_ready'] and 'BREVO_API_KEY' in info['invite_errors'][0]
    assert call('admin/volunteers',token=admin)['invite_ready']
    uid=call('me',token=vol)['user']['id'];call('admin/volunteers',{'action':'revoke','user_id':uid},admin)
    call('council/dashboard',token=vol,status=403)
    assert not next(e for e in call('data')['events'] if e['id']==event)['volunteer_contacts']
    with patch.dict(os.environ,{'RENDER':'true','RENDER_EXTERNAL_URL':'https://fest.onrender.com','TECH_PUBLIC_URL':'https://stale.trycloudflare.com','DATABASE_URL':''}):
        assert config.resolve_public_origin()=='https://fest.onrender.com'
        try: database._postgres_pool()
        except RuntimeError: pass
        else: raise AssertionError('Render fell back to SQLite')
    assert not config.normalize_origin('https://127.0.0.1:5000',True)
    assert not config.normalize_origin('https://localhost',True)
    with patch.dict(os.environ,{'DATABASE_URL':'postgresql://fixture@localhost/test'}),patch.object(database,'psycopg',object()),patch.object(database,'ConnectionPool') as pool:
        created=database._postgres_pool();created.open.assert_called_once();database._pool=None;database._pool_url=None
    print('PASS: strict signup/no mail, unauthorized escalation, HTML OTP, expiry, wrong email/code, attempts, resend/cancel, replay, old password/session rejection, revocation, Render origin and pool open contract.')
