"""Verify an older schema is upgraded without losing account or registration records."""
import os,sys,tempfile,sqlite3,json
from contextlib import closing
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as t:
    os.environ['TECH_DB']=str(Path(t)/'old.db');os.environ['TECH_DISABLE_DEMO']='0';os.environ['TECH_HTTPS']='0';os.environ['TECH_REQUIRE_VERIFY']='0'
    from backend import core
    with closing(sqlite3.connect(core.DB)) as c:
        with c:
            c.executescript('''CREATE TABLE users(id INTEGER PRIMARY KEY,name TEXT NOT NULL,email TEXT UNIQUE NOT NULL,college TEXT NOT NULL,password TEXT NOT NULL,token TEXT UNIQUE); CREATE TABLE registrations(id TEXT PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id),event_id TEXT NOT NULL,team TEXT NOT NULL,members TEXT NOT NULL,created TEXT DEFAULT CURRENT_TIMESTAMP,UNIQUE(user_id,event_id)); CREATE TABLE scores(user_id INTEGER NOT NULL REFERENCES users(id),game TEXT NOT NULL,score INTEGER NOT NULL,PRIMARY KEY(user_id,game));''')
            hashed=core.pw('Original@123');c.execute('INSERT INTO users VALUES(1,?,?,?,?,?)',('Existing Student','existing@example.com','Atharva',hashed,'old-plain-token'));c.execute('INSERT INTO registrations(id,user_id,event_id,team,members) VALUES(?,?,?,?,?)',('TECH-OLD',1,'chess','Old Team','[]'));c.execute('INSERT INTO scores VALUES(1,?,?)',('quiz',300))
    core.init();core.init()
    assert core.handle('/api/me','GET',{},'old-plain-token')[0]['user'] is None
    login,status=core.handle('/api/login','POST',{'email':'existing@example.com','password':'Original@123'});assert status==200
    result,status=core.handle('/api/me','GET',{},login['token']);assert result['user']['role']=='participant' and result['registrations'][0]['id']=='TECH-OLD' and result['scores'][0]['score']==300
    with core.connect() as c:
        assert c.execute('SELECT password FROM users WHERE id=1').fetchone()[0]==hashed
        assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok';assert not c.execute('PRAGMA foreign_key_check').fetchall()
        try:c.execute("INSERT INTO assignments(user_id,event_id) VALUES(1,'not-real')")
        except sqlite3.IntegrityError:pass
        else:raise AssertionError('Invalid event accepted')
    print('PASS: additive migration, preserved passwords, registrations, scores, old token invalidation, SQLite constraints')
