"""Source failure fallback must use actual public site data, not account records."""
import sys, os, tempfile, json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as td:
    os.environ.update(TECH_DB=str(Path(td)/'test.db'),TECH_SOURCE_CACHE=str(Path(td)/'cache'),ADMIN_EMAIL='',ADMIN_PASSWORD='',GEMINI_API_KEY='')
    from backend import core, official, assistant
    core.init()
    with patch.object(official,'answer',return_value={'answer':'Unavailable','mode':'Official source unavailable','sources':[],'topic':'test'}), patch.object(assistant,'generate',return_value=None):
        for query, expected in [('Who is the founder of Atharva University?','Sunil Rane'),('What courses are available?','B.Tech'),('How do I apply for admissions?','admissions'),('Which floor is the auditorium?','Historical campus record'),('What games are available?','Robo Maze'),('What events are there?','LogiTHON'),('When is LogiTHON?','2026')]:
            r,status=core.handle('/api/assistant','POST',{'question':query}); assert status==200 and expected.lower() in r['answer'].lower(),(query,r)
            assert r['mode'] in ('Local knowledge · limited fallback', 'Verified sources · limited fallback', 'Confirmed event information · instant answer') and r['sources'],(query,r)
            assert len(r['answer']) < 1600,(query,r['answer'])
        r,status=core.handle('/api/assistant','POST',{'question':'What is the surface temperature of Jupiter?'})
        assert 'could not find a reliable answer' in r['answer'].lower() and r['mode']=='Limited fallback · AI unavailable',r
    with patch.object(official,'answer',return_value={'answer':'Unavailable','mode':'Official source unavailable','sources':[],'topic':'test'}), patch.object(assistant,'generate',return_value='Jupiter has an average cloud-top temperature of about 165 K.') as generate:
        r=assistant.answer('What is the surface temperature of Jupiter?','',[])
        assert '165 K' in r['answer'] and r['mode']=='AI general answer · not university-verified',r
        generate.assert_called_once()
        assert generate.call_args.args[1]=='',generate.call_args
    events=core.handle('/api/data','GET',{})[0]['events']
    with patch.object(assistant,'_semantic_scores',side_effect=AssertionError('event FAQ must not call embeddings')), \
         patch.object(official,'answer',side_effect=AssertionError('event FAQ must not fetch the university website')), \
         patch.object(assistant,'generate',side_effect=AssertionError('event FAQ must not wait for Gemini')):
        r=assistant.answer('When and where is the Web Development Competition?','',events)
        assert '11:00' in r['answer'] and 'Banquet Hall' in r['answer'],r
        r=assistant.answer('What is LogiTHON 2026?','',events)
        assert '24-hour national-level hackathon' in r['answer'] and '2–4 members' in r['answer'],r
        assert '₹3,00,000' in r['answer'] and 'unstop.com' in r['answer'],r
    print('PASS: local source fallbacks and optional AI general-knowledge answer without source evidence.')
    print('PASS: event FAQs use confirmed data instantly without embeddings, AI calls or external retrieval.')
