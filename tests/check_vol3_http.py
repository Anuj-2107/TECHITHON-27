import os,sys,tempfile,subprocess,time,json,urllib.request,urllib.error,http.cookiejar,socket
from pathlib import Path
root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as td:
    with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    env={**os.environ,'TECH_DB':str(Path(td)/'fresh.db'),'PORT':str(port),'TECH_DISABLE_DEMO':'0','TECH_HTTPS':'0','TECH_REQUIRE_VERIFY':'0'}
    proc=subprocess.Popen([sys.executable,'preview.py','--demo'],cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    url=f'http://127.0.0.1:{port}';client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def call(path,b=None,status=200):
        req=urllib.request.Request(url+path,data=None if b is None else json.dumps(b).encode(),headers={'Content-Type':'application/json'} if b is not None else {})
        try:r=client.open(req,timeout=8)
        except urllib.error.HTTPError as e:r=e
        raw=r.read();assert r.code==status,(path,r.code,raw);return json.loads(raw) if path.startswith('/api/') else raw
    try:
        for i in range(100):
            try:call('/api/health');break
            except (OSError,urllib.error.URLError):time.sleep(.1)
        else:raise AssertionError('Server did not start')
        assert b'v=release-v5' in call('/')
        for role,email,pw in [('admin','admin@example.invalid','Admin@12345'),('participant','participant@example.invalid','Participant@123')]:
            call('/api/login',{'email':email,'password':pw});assert call('/api/me')['user']['role']==role
            call('/api/logout',{});assert call('/api/me')['user'] is None
        call('/api/login',{'email':'admin@example.invalid','password':'incorrect123','role':'admin'},401)
        call('/api/login',{'email':'admin@example.invalid','password':'Admin@12345','role':'participant'},200)
        assert call('/api/me')['user']['role']=='admin'
        call('/api/logout',{})
        assert len(call('/api/campus360')['rooms'])==11
        print('PASS: fresh startup, admin and candidate HTTP login and cookie sessions, logout, incorrect password/role errors, campus data and version.')
    finally:
        proc.terminate();proc.wait(timeout=5)
