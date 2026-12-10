"""Offline source fixtures test real parsing, retrieval, ranking and failure handling.
Fixtures are test-only; no fixture text can be served by the live application.
"""
import sys, time, os, tempfile
from pathlib import Path
from unittest.mock import patch
from datetime import datetime, timezone
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_temp = tempfile.TemporaryDirectory()
os.environ["TECH_DB"] = str(Path(_temp.name) / "official.db")
os.environ["TECH_SOURCE_CACHE"] = str(Path(_temp.name) / "cache")
from backend import official, core
core.init()

source = official.BASE + '/sports-2'
kind, locations = official.parse_sitemap(b'''<?xml version="1.0"?>
<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <sitemap><loc>https://atharvauniversity.org/page-sitemap.xml</loc></sitemap>
  <sitemap><loc>https://outside.example/sitemap.xml</loc></sitemap>
</sitemapindex>''')
assert kind == 'sitemapindex' and locations == [official.BASE + '/page-sitemap.xml']
kind, locations = official.parse_sitemap(b'''<?xml version="1.0"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://atharvauniversity.org/central-facilities</loc></url>
</urlset>''')
assert kind == 'urlset' and locations == [official.BASE + '/central-facilities']
assert official.sitemap_candidates(official.tokens('admissions scholarships'), [
    official.BASE + '/scholarships-and-admissions',
    official.BASE + '/sports-2',
]) == [official.BASE + '/scholarships-and-admissions']
official._site_urls_cache = []
official._site_urls_cached_at = 0
official._site_urls_failed_at = 0
with patch.object(official, 'download_sitemap', side_effect=[
    ('sitemapindex', [official.BASE + '/page-sitemap.xml', 'https://outside.example/sitemap.xml']),
    ('urlset', [official.BASE + '/library', 'https://outside.example/private']),
]):
    assert official.sitemap_urls() == [official.BASE + '/library']

parser = official.PageText(source)
parser.feed('''<html><nav><p>Ignore navigation content.</p></nav><main>
<h2>Sports and recreation</h2><p>Fixture: cricket and kabaddi facilities are available for students.</p>
<a href="/central-facilities">Facilities</a><a href="https://evil.example/">External</a>
<script>Bad script</script><h2>Chess tournament</h2><p>Fixture: chess tournament opens 1 January 2030.</p></main>
<footer><p>Ignore footer content.</p></footer></html>''')
parser.flush()
assert not any('Ignore' in v or 'Bad script' in v for _,v in parser.blocks)
assert all(official.allowed(url) for url in parser.links)
assert not official.allowed('https://atharvauniversity.org.evil.example/')
assert not official.allowed('http://atharvauniversity.org/')
fixture={'url': source, 'blocks':parser.blocks, 'links':[], 'fetched_at':datetime.now(timezone.utc).isoformat(), 'state':'fetched'}
with patch.object(official,'fetch_pages',return_value=[fixture]):
    with patch.object(official,'sitemap_urls',return_value=[source]):
        response,status=core.handle('/api/assistant','POST',{'question':'chess tournament'})
        assert status==200 and '1 January 2030' in response['answer'] and response['sources'][0]['url']==source
        assert 'cricket' not in response['answer']
        response=official.answer('When is LogiTHON?')
        assert response['mode']=='No matching official information' and '2030' not in response['answer']
    response,status=core.handle('/api/official-updates','GET',{})
    assert status==200 and any(x['title']=='Chess tournament' for x in response['items'])
with patch.object(official,'fetch_pages',return_value=[]):
    with patch.object(official,'sitemap_urls',return_value=[]):
        assert official.answer('What is the founder name?')['mode']=='Official source unavailable'
    assert official.updates()['status']=='unavailable'
with patch.object(official,'fetch_pages',return_value=[{**fixture,'state':'stale'}]):
    with patch.object(official,'sitemap_urls',return_value=[source]):
        assert official.answer('chess tournament')['mode']=='Official website · cached'
with patch.object(official,'download',return_value=fixture):
    official._cache.clear(); official._failures.clear()
    assert official.retrieve(source)['state']=='fetched'
    assert official.retrieve(source)['state']=='cached'
    official._cache[source]=(time.monotonic()-official.TTL-1,fixture)
with patch.object(official,'download',side_effect=OSError):
    assert official.retrieve(source)['state']=='stale'
print('PASS: official-only retrieval, source allowlist, relevant answers, unavailable/stale handling and live feed fixtures')
