"""Integration tests using a disposable SQLite database and a captured SMTP transport."""
import os, sys, tempfile, time, re, json
from pathlib import Path
from unittest.mock import patch
from datetime import datetime, timezone, timedelta
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as temp:
    os.environ.update(TECH_DB=str(Path(temp)/'integration.db'), TECH_REQUIRE_VERIFY='1', TECH_DISABLE_DEMO='0', TECH_HTTPS='0', TECH_PUBLIC_URL='https://fest.example.com', TECH_SOURCE_CACHE=str(Path(temp)/'cache'), SMTP_HOST='test.invalid', SMTP_FROM='test@example.invalid', ADMIN_EMAIL='', ADMIN_PASSWORD='')
    from backend import core, access360, otp, official, assistant
    core.init()
    core.seed_admin(email='owner@example.com', password='StrongAdmin!123', name='Owner')
    sent = {}
    def mail(to, subject, message):
        sent[to] = re.search(r'\b\d{6}\b', message).group(); return True
    def call(path, payload=None, token='', expected=200):
        result, status = core.handle('/api/'+path, 'GET' if payload is None else 'POST', payload or {}, token)
        assert status == expected, (path,status,result)
        return result
    def login(email, password='Student@123'):
        return call('login', {'email':email,'password':password})['token']
    def student(email):
        details={'name':email.split('@')[0],'email':email,'college':'Atharva','phone':'9876543210','password':'Student@123','confirm':'Student@123','role':'admin'}
        result=call('signup',details,expected=201)
        assert 'token' in result and not result.get('verification_pending')
        assert call('me',token=result['token'])['user']['role']=='participant'
        call('signup',details,expected=409)
        return login(email)
    with patch.object(access360,'send_smtp',side_effect=AssertionError('signup must never send email')):
        a,b,c=[student(e+'@example.com') for e in ['volunteer-one','volunteer-two','candidate']]
        call('otp/verify',{'email':'candidate@example.com','code':'123456'},expected=410)
        call('otp/resend',{'email':'candidate@example.com'},expected=410)
        student('failed@example.com')
    with patch.dict(os.environ,{'MAIL_PROVIDER':'brevo','BREVO_API_KEY':'','MAIL_FROM':''}):
        student('no-mail@example.com')
    admin=login('owner@example.com','StrongAdmin!123')
    assert call('me',token=c)['user']['role']=='participant'
    call('admin/users',{},c,403)
    def new_event(name):
        e=call('admin/event/create',{'name':name,'description':'Integration event','venue':'Test lab','time':'10:00','duration':'60 min','team':1,'category':'Test'},admin,201)['event']
        now=datetime.now(timezone.utc)
        call('admin/catalogue',{'action':'save','id':e['id'],'date':(now+timedelta(days=2)).date().isoformat(),'time':'10:00','registration_start':(now-timedelta(hours=1)).isoformat(),'registration_end':(now+timedelta(hours=1)).isoformat(),'source_url':'https://atharvauniversity.org/','source_label':'Test source','organiser':'QA','verification':'confirmed','registration_mode':'internal','archived':False},admin)
        return e['id']
    x,y=new_event('Fixture Robotics Challenge'),new_event('Fixture Coding Challenge')
    users=call('admin/users',{},admin)['users']; ids={u['email']:u['id'] for u in users}; i,j=ids['volunteer-one@example.com'],ids['volunteer-two@example.com']
    invites={}
    with patch.object(access360,'send_smtp',side_effect=lambda address,subject,message: invites.update({address:re.search(r'#access/invite/([^\s]+)',message).group(1)}) or True):
        for email in ('volunteer-one@example.com','volunteer-two@example.com'):
            call('admin/volunteers/appoint',{'name':'Volunteer','email':email,'phone':'9876543210','events':[x]},admin,201)
            call('access/accept',{'purpose':'invite','email':email,'token':invites[email],'password':'Student@123','accept':True})
    a,b=login('volunteer-one@example.com'),login('volunteer-two@example.com')
    assert call('me',token=a)['assigned_events']==[x]
    assert call('me',token=b)['assigned_events']==[x]
    call('admin/event/assign',{'event_id':x,'user_ids':[i,j]},admin,403)
    call('register',{'event_id':x},a,403)
    other=call('register',{'event_id':y},a,201)['id']
    reg=call('register',{'event_id':x},c,201)['id']
    for token in (a,b):
        d=call('council/dashboard',token=token); assert [r['id'] for r in d['registrations']]==[reg]
        call('council/event',{'id':x},token,403)
        call('council/registration',{'id':other,'status':'rejected'},token,404)
        call('council/checkin',{'id':other,'checked_in':True},token,404)
        call('announce',{'event_id':y,'title':'Unauthorized','message':'test'},token,403)
    call('council/checkin',{'id':reg,'checked_in':True},a)
    assert call('council/dashboard',token=b)['registrations'][0]['checked_in']==1
    call('council/registration',{'id':reg,'status':'pending'},b)
    call('council/checkin',{'id':reg,'checked_in':True},a,404)
    call('announce',{'event_id':x,'title':'Update','message':'Fixture update'},b,201)
    assert len(call('inbox',token=c)['items'])==1
    assert not call('inbox',token=a)['items']
    call('admin/volunteers/appoint',{'name':'Volunteer','email':'volunteer-one@example.com','phone':'9876543210','events':[y]},admin,409)
    call('admin/volunteers',{'action':'revoke','user_id':i},admin)
    call('council/dashboard',token=a,expected=403)
    assert call('me',token=login('volunteer-one@example.com'))['user']['role']=='participant'
    assert call('council/dashboard',token=b)['events'][0]['id']==x
    call('admin/users',{'action':'demote','user_id':j},admin)
    call('council/dashboard',token=b,expected=403)
    assert call('me',token=login('volunteer-two@example.com'))['user']['role']=='participant'
    call('logout',{},a); assert call('me',token=a)['user'] is None
    # Source-backed assistant can answer from approved event information without any participant data.
    with patch.object(official,'answer',return_value={'answer':'Unavailable','mode':'Official source unavailable','sources':[],'topic':'fixture'}),patch.object(assistant,'generate',return_value=None):
        response=call('assistant',{'question':'When is Fixture Robotics Challenge?'})
        assert 'Fixture Robotics Challenge' in response['answer'] and 'volunteer-one@example.com' not in response['answer']
        assert response['sources']
    with core.connect() as conn:
        assert conn.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert not conn.execute('PRAGMA foreign_key_check').fetchall()
    print('PASS: candidate signup without email or OTP, duplicate prevention, mail-outage independence, invitation-only access, multiple volunteers, cross-event isolation, personal registration, check-in, announcements, revocation, session logout, and source-backed assistant.')
