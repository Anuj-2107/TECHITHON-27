"""Actual preview-server HTTP requests, isolated DB and mocked SMTP mailbox."""
import os,sys,tempfile,re,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
brevo='--brevo' in sys.argv
with tempfile.TemporaryDirectory() as td:
    os.environ.update(TECH_DB=str(Path(td)/'test.db'),TECH_REQUIRE_VERIFY='0',TECH_DISABLE_DEMO='0',TECH_HTTPS='0',TECH_LOCAL_DEMO='0',SMTP_HOST='test.invalid',SMTP_FROM='owner@example.com',ADMIN_EMAIL='',ADMIN_PASSWORD='',TECH_PUBLIC_URL='https://fest.example.com',SECRET_KEY='test-secret-only')
    os.environ.update(MAIL_PROVIDER='brevo' if brevo else 'smtp', BREVO_API_KEY='test-key' if brevo else '', MAIL_FROM='owner@example.com' if brevo else '')
    from backend import core, access360
    from preview import Server, ThreadingHTTPServer
    import threading, urllib.request, urllib.error, http.cookiejar, json
    class QuietServer(Server):
        def log_message(self,*args):pass
    server=ThreadingHTTPServer(('127.0.0.1',0),QuietServer)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    base='http://127.0.0.1:'+str(server.server_port)
    def client():return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    core.init()
    core.seed_admin(email='owner@example.com',password='AdminPassword123',name='Owner')
    admin=client(); candidate=client(); staff=client(); outsider=client(); mailbox=[]
    def req(client,path,body=None,code=200):
        request=urllib.request.Request(base+'/api/'+path,data=None if body is None else json.dumps(body).encode(),headers={'Content-Type':'application/json'})
        try:res=client.open(request,timeout=15)
        except urllib.error.HTTPError as e:res=e
        with res: result=json.load(res)
        assert res.code==code,(path,res.code,result)
        return result
    def login(client,email,password,code=200):return req(client,'login',{'email':email,'password':password},code)
    def signup(client,email):return req(client,'signup',{'email':email,'password':'Candidate123','confirm':'Candidate123','phone':'9876543210','name':'Candidate','college':'College'},201)
    def invite(email,events,code=201):return req(admin,'admin/volunteers/appoint',{'name':'Volunteer','email':email,'phone':'9876543210','events':events},code)
    def mock_delivery(fail=False):
        def smtp(*args):
            if fail:raise OSError('simulated mail failure')
            mailbox.append(args);return True
        def api(v,path,payload=None):
            if fail:raise OSError('simulated HTTPS failure')
            assert path=='smtp/email' and payload['sender']['email']=='owner@example.com'
            mailbox.append((payload['to'][0]['email'],payload['subject'],payload['textContent']))
            assert 'htmlContent' in payload and 'Accept volunteer invitation' in payload['htmlContent']
            return {'messageId':'test-id'}
        return patch.object(access360,'brevo_request',side_effect=api) if brevo else patch.object(access360,'send_smtp',side_effect=smtp)
    def latest_token():return re.search(r'#access/invite/([^\s]+)',mailbox[-1][2]).group(1)
    def accept(token,email,password='Candidate123',yes=True,code=200):return req(outsider,'access/accept',{'purpose':'invite','token':token,'email':email,'password':password,'accept':yes},code)
    login(admin,'owner@example.com','AdminPassword123')
    event='techithon-web-2027'; others=[e['id'] for e in core.EVENTS.values() if not e.get('archived') and e['id']!=event]; other=others[0]
    signup(candidate,'candidate@example.com',)
    # Existing verified candidate should keep their own login and must accept separately.
    with core.connect() as c:c.execute("UPDATE users SET verified=1 WHERE email='candidate@example.com'")
    uid=req(candidate,'me')['user']['id']
    req(admin,'admin/users',{'action':'promote','user_id':uid,'events':[event]},403)
    req(admin,'admin/event/assign',{'event_id':event,'user_ids':[uid]},403)
    req(candidate,'admin/volunteers/appoint',{},403)
    with mock_delivery():
        inv=invite('Candidate@EXAMPLE.COM',[event]); tok=latest_token()
        assert mailbox[-1][0]=='candidate@example.com' and inv['status']=='pending' and 'invitation_url' not in inv
        assert req(candidate,'me')['user']['role']=='participant'
        req(candidate,'council/dashboard',code=403)
        assert req(outsider,'volunteer/invitation',{'token':tok})['existing_account']
        accept(tok,'wrong@example.com',code=403)
        accept(tok,'candidate@example.com',yes=False,code=400)
        accept(tok,'candidate@example.com','WrongPassword',code=401)
        accept(tok,'candidate@example.com'); accept(tok,'candidate@example.com',code=400)
        req(candidate,'council/dashboard',code=403) # prior session invalidated
        login(candidate,'candidate@example.com','Candidate123')
        assert req(candidate,'me')['assigned_events']==[event]
        inv2=invite('candidate@example.com',[other]); tok2=latest_token()
        assert req(candidate,'me')['assigned_events']==[event]
        accept(tok2,'candidate@example.com');login(candidate,'candidate@example.com','Candidate123')
        assert set(req(candidate,'me')['assigned_events'])=={event,other}
        new=invite('new@example.com',[event]); tok3=latest_token()
        login(staff,'new@example.com','NewPassword123',401)
        assert not req(outsider,'volunteer/invitation',{'token':tok3})['existing_account']
        accept(tok3,'new@example.com','NewPassword123');login(staff,'new@example.com','NewPassword123')
        assert req(staff,'me')['assigned_events']==[event]
        req(staff,'team/send',{'event_id':other,'audience':'organiser','title':'No','message':'No'},403)
        req(staff,'team/send',{'event_id':event,'audience':'organiser','title':'Update','message':'Ready'},201)
        assert len(req(admin,'team/messages')['messages'])==1 and not req(candidate,'team/messages')['messages']
        cancel=invite('cancel@example.com',[event]); old=latest_token();req(admin,'admin/volunteers',{'action':'cancel','id':cancel['id']});accept(old,'cancel@example.com',code=400)
        exp=invite('expire@example.com',[event]); old=latest_token()
        with core.connect() as c:c.execute('UPDATE volunteer_invitations SET expires=?,created=created-120 WHERE id=?',(int(time.time())-1,exp['id']))
        accept(old,'expire@example.com',code=400);req(admin,'admin/volunteers',{'action':'resend','id':exp['id']});newtok=latest_token();assert old!=newtok;accept(old,'expire@example.com',code=400);accept(newtok,'expire@example.com','NewPassword123')
        req(admin,'admin/volunteers',{'action':'revoke','user_id':uid,'event_id':other});assert req(candidate,'me')['assigned_events']==[event]
        req(admin,'admin/volunteers',{'action':'revoke','user_id':uid});req(candidate,'council/dashboard',code=403);login(candidate,'candidate@example.com','Candidate123');assert req(candidate,'me')['user']['role']=='participant'
    with mock_delivery(True):
        invite('failed@example.com',[event],503)
    overview=req(admin,'admin/volunteers');failed=next(x for x in overview['invitations'] if x['email']=='failed@example.com');assert failed['status']=='failed';assert all('digest' not in x for x in overview['invitations'])
    with core.connect() as c:assert not c.execute("SELECT 1 FROM users WHERE email='failed@example.com'").fetchone()
    with core.connect() as c: c.execute('UPDATE volunteer_invitations SET created=created-120 WHERE id=?',(failed['id'],))
    with mock_delivery():
        req(admin,'admin/volunteers',{'action':'resend','id':failed['id']});accept(latest_token(),'failed@example.com','NewPassword123')
    os.environ.update(SMTP_HOST='',SMTP_FROM='',BREVO_API_KEY='');invite('no-mail@example.com',[event],503)
    with core.connect() as c:
        # Tampered or legacy grant lacking the accepted invitation cannot pass the role guard.
        c.execute("UPDATE assignments SET invitation_id=NULL WHERE user_id=(SELECT id FROM users WHERE email='new@example.com')")
    req(staff,'council/dashboard',code=403)
    print('PASS: HTTP login, verified-candidate pending state, new account, exact email, explicit acceptance, old-session invalidation, replay, additional scopes, private messages, cancellation, expiry, resend, partial/full revocation, delivery failure, no SMTP, and grant provenance.')
