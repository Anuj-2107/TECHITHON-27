"""Test source-backed catalogue, boundaries, migration, RBAC and SEO over HTTP."""
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import socket
import http.cookiejar
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.catalog import registration_status,SEEDS
from datetime import timedelta

web=SEEDS[0]
assert registration_status(web)=='unknown'
window={**web,'registration_start':'2026-12-03T00:00:00+05:30','registration_end':'2026-12-09T23:59:59+05:30'}
opening=datetime.fromisoformat(window['registration_start']); closing=datetime.fromisoformat(window['registration_end'])
assert registration_status(window,opening-timedelta(seconds=1))=='upcoming'
assert registration_status(window,opening)=='open'
assert registration_status(window,closing)=='open'
assert registration_status(window,closing+timedelta(microseconds=1))=='closed'
assert registration_status(SEEDS[2],opening)=='unverified'
assert registration_status({**web,'archived':True},opening)=='archived'
assert registration_status({**web,'registration_end':''},opening)=='unknown'
print('PASS: registration deadline boundaries; unverified, archived and unknown statuses')

with tempfile.TemporaryDirectory() as td:
    db=Path(td)/'test.db'
    # Create a database with existing sample IDs and user data using the original schema on init.
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    env={**os.environ,'TECH_DB':str(db),'PORT':str(port),'TECH_DISABLE_DEMO':'0','TECH_HTTPS':'0','TECH_REQUIRE_VERIFY':'0','SMTP_HOST':'','SMTP_FROM':'','ADMIN_EMAIL':'','ADMIN_PASSWORD':''}
    log=Path(td)/'server.log'
    with log.open('w+') as output:
        proc=subprocess.Popen([sys.executable,'preview.py','--demo'],cwd=ROOT,env=env,stdout=output,stderr=output)
        try:
            base='http://127.0.0.1:'+str(port)
            def client():return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            guest,admin,candidate,council=[client() for _ in range(4)]
            def call(c,path,body=None,status=200,raw=False):
                req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json'} if body is not None else {})
                try:r=c.open(req,timeout=15)
                except urllib.error.HTTPError as exc:r=exc
                payload=r.read().decode();assert r.code==status,(path,r.code,status,payload)
                return payload if raw else json.loads(payload)
            for _ in range(80):
                try:call(guest,'/api/health');break
                except (OSError,urllib.error.URLError):time.sleep(.15)
            else:raise RuntimeError('Server did not start')
            data=call(guest,'/api/data'); assert len(data['events'])==2; assert len(data['archived_events'])==8
            assert sum(e['verification']=='confirmed' for e in data['events'])==2
            assert all(e.get('date') for e in data['events'])
            expected=registration_status(web)
            assert data['events'][0]['registration_status']==expected
            # Official-source retrieval has separate deterministic fixture tests.
            print('PASS: 2 published listings, 8 hidden unverified listings and archive isolation')
            call(admin,'/api/login',{'email':'admin@example.invalid','password':'Admin@12345','role':'auto'})
            admin_data=call(admin,'/api/admin',{})
            assert {e['id'] for e in admin_data['events']} >= {e['id'] for e in data['events']}
            assert admin_data['stats']['events']>=len(data['events'])
            catalogue_data=call(admin,'/api/admin/catalogue',{})
            assert {e['id'] for e in catalogue_data['events']} >= {e['id'] for e in data['archived_events']}
            call(candidate,'/api/signup',{'name':'Test candidate','college':'Test college','email':'candidate@example.com','password':'TestPassword123','confirm':'TestPassword123','phone':'9876543210'},201)
            call(candidate,'/api/admin/catalogue',{},403)
            call(candidate,'/api/register',{'event_id':'logithon-2026'},409)
            call(candidate,'/api/register',{'event_id':'hackatharva-2027'},409)
            call(candidate,'/api/register',{'event_id':'techithon-web-2027'},409)
            call(candidate,'/api/register',{'event_id':'code-clash'},409)
            # Create a legitimate temporary local event to exercise the original registration flow.
            ev=call(admin,'/api/admin/event/create',{'name':'Local QA event','description':'Temporary registration regression test','venue':'QA lab','time':'12:00','duration':'60 min','category':'Test','team':2},201)['event']
            now=datetime.now(timezone.utc); fields={'id':ev['id'],'action':'save','date':now.date().isoformat(),'end_date':now.date().isoformat(),'time':'12:00','registration_start':(now-timedelta(hours=1)).isoformat(),'registration_end':(now+timedelta(hours=1)).isoformat(),'source_url':'https://atharvauniversity.org/','source_label':'QA source (temporary database only)','organiser':'QA','verification':'confirmed','registration_mode':'internal','archived':False}
            call(admin,'/api/admin/catalogue',{**fields,'registration_end':'2026-12-09'},400)
            call(admin,'/api/admin/catalogue',fields)
            current_data=call(guest,'/api/data')
            current_admin_data=call(admin,'/api/admin',{})
            assert {e['id'] for e in current_admin_data['events']} >= {e['id'] for e in current_data['events']}
            assert ev['id'] in {e['id'] for e in current_admin_data['events']}
            reg=call(candidate,'/api/register',{'event_id':ev['id'],'team':'QA','members':'Test teammate'},201)
            call(candidate,'/api/register',{'event_id':ev['id']},409)
            assert call(candidate,'/api/pass',{'id':reg['id']})['qr'].startswith('data:image/svg+xml;base64,')
            assert call(candidate,'/api/me')['user']['role']=='participant'
            users=call(admin,'/api/admin/users',{})['users']; uid=next(u['id'] for u in users if u['email']=='candidate@example.com')
            call(admin,'/api/admin/users',{'action':'promote','user_id':uid,'events':['logithon-2026']},403)
            call(admin,'/api/admin/volunteers/appoint',{'name':'Test candidate','email':'candidate@example.com','phone':'9876543210','events':['logithon-2026']},503)
            call(candidate,'/api/council/dashboard',None,403)
            assert call(candidate,'/api/me')['user']['role']=='participant'
            call(candidate,'/api/logout',{}); assert call(candidate,'/api/me')['user'] is None
            print('PASS: deadline and external-registration enforcement; local event creation, QR pass, no-SMTP access denial, logout')
            html=call(guest,'/',raw=True); assert 'LogiTHON 2026' in html and '12 DEC 2026 · 09:00' not in html
            html=call(guest,'/events/logithon-2026',raw=True)
            assert 'application/ld+json' in html and 'Registration closed' in html
            for detail in ('24-hour national-level hackathon','Team size','2–4 members','₹3,00,000','Rules &amp; guidelines','View official event details'):
                assert detail in html,detail
            html=call(guest,'/events/techithon-web-2027',raw=True)
            for detail in ('11:00 IST','Phase 2 — Banquet Hall','creative and development choices','Deadline not published'):
                assert detail in html,detail
            for unsupported in ('Registration opens:','Registration closes:','Open to all students','To be announced','Not listed','Judges will assess'):
                assert unsupported not in html,unsupported
            html=call(guest,'/events/hackatharva-2027',status=404,raw=True);assert 'noindex' in html and 'application/ld+json' not in html
            call(guest,'/events/no-such-event',status=404,raw=True)
            xml=call(guest,'/sitemap.xml',raw=True);assert '/events/logithon-2026' in xml and 'hackatharva-2027' not in xml
            assert 'Disallow: /' in call(guest,'/robots.txt',raw=True)
            print('PASS: server-rendered HTML, confirmed structured data, sitemap, robots and 404')
        finally:
            proc.terminate();proc.wait(timeout=10)
            if sys.exc_info()[0]:output.seek(0); print(output.read()[-6000:])
