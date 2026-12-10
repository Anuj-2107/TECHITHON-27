"""Retrieve public university content; no prewritten university answers.

Only HTTPS pages on the university's main domain are fetched. A bounded cache
prevents repeated requests; failures are shown explicitly, never invented.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urlsplit, urljoin
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import URLError
import re
import os, json, hashlib
from pathlib import Path
import threading
import time
from xml.etree import ElementTree

BASE = 'https://atharvauniversity.org'
HOSTS = {'atharvauniversity.org', 'www.atharvauniversity.org'}
SITEMAP_URL = BASE + '/sitemap.xml'
SITEMAP_TTL = 3600
MAX_SITEMAP_BYTES = 2_000_000
MAX_SITEMAPS = 12
MAX_SITE_URLS = 5000
# These are source addresses, not stored answers or event dates.
GROUPS = {
    'updates': ['/', '/events-at-atharva', '/guest-visit-atharva-university', '/notification', '/project-friday', '/sports-2'],
    'academic': ['/ug', '/undergraduate-programs', '/schools', '/mandatory-discloure'],
    'campus': ['/overview', '/central-facilities', '/sports-2', '/images'],
    'leadership': ['/overview', '/leadership-governance', '/leadership'],
}
TTL = 300
MAX_BYTES = 1_500_000
_cache = {}
_failures = {}
_lock = threading.Lock()
_pool = ThreadPoolExecutor(max_workers=6)
_site_urls_cache = []
_site_urls_cached_at = 0.0
_site_urls_failed_at = 0.0
_site_urls_lock = threading.Lock()
STOP = set('a an and are at about can could do does for from how i in is it me my of on or please tell the their this to was what when where which who will with you your atharva university mumbai'.split())


def allowed(url):
    u = urlsplit(url)
    return (u.scheme == 'https' and u.hostname in HOSTS and not u.username
            and not u.password and u.port in (None, 443))


def parse_sitemap(raw):
    root = ElementTree.fromstring(raw)
    kind = root.tag.rsplit('}', 1)[-1]
    if kind not in ('sitemapindex', 'urlset'):
        raise ValueError('Unsupported sitemap document')
    entry_tag = 'sitemap' if kind == 'sitemapindex' else 'url'
    locations = []
    for entry in root:
        if entry.tag.rsplit('}', 1)[-1] != entry_tag:
            continue
        location = next((child.text.strip() for child in entry
                         if child.tag.rsplit('}', 1)[-1] == 'loc' and child.text), '')
        if location and allowed(location) and not urlsplit(location).query:
            locations.append(location)
    return kind, list(dict.fromkeys(locations))


class OfficialRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(newurl):
            raise URLError('Non-university redirect blocked')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class PageText(HTMLParser):
    """Capture headings and paragraphs, excluding navigation and scripts."""
    SKIP = {'script', 'style', 'nav', 'footer', 'header', 'noscript', 'svg', 'iframe'}
    BLOCKS = {'h1','h2','h3','h4','h5','h6','p','li','tr','article','section','div','br'}

    def __init__(self, url):
        super().__init__(convert_charrefs=True)
        self.url = url
        self.skip = []
        self.buffer = []
        self.blocks = []
        self.links = []
        self.heading = ''
        self.heading_tag = None
        self.main_seen = False
        self.main_depth = 0

    def flush(self):
        value = ' '.join(' '.join(self.buffer).split())
        self.buffer = []
        if not value or len(value) < 4:
            return
        if self.heading_tag:
            self.heading = value[:200]
        elif len(value) >= 20 and value not in {'Read More', 'Learn More'}:
            self.blocks.append((self.heading, value[:1000]))

    def handle_starttag(self, tag, attrs):
        if self.skip:
            if tag in self.SKIP:
                self.skip.append(tag)
            return
        if tag in self.SKIP:
            self.flush()
            self.skip.append(tag)
            return
        if tag == 'main' and not self.main_seen:
            self.blocks.clear()
            self.buffer.clear()
            self.main_seen = True
            self.main_depth = 1
        if tag in self.BLOCKS:
            self.flush()
        if re.fullmatch(r'h[1-6]', tag):
            self.heading_tag = tag
        if tag == 'a':
            href = dict(attrs).get('href', '')
            url = urljoin(self.url, href).split('#')[0]
            if allowed(url) and not urlsplit(url).query and not re.search(r'\.(pdf|jpg|jpeg|png|webp|zip|docx?)$', url, re.I):
                self.links.append(url)

    def handle_endtag(self, tag):
        if self.skip:
            if tag == self.skip[-1]:
                self.skip.pop()
            return
        if tag in self.BLOCKS:
            self.flush()
        if tag == self.heading_tag:
            # Include standalone event titles even when a description is absent.
            if self.heading:
                self.blocks.append((self.heading, self.heading))
            self.heading_tag = None
        if tag == 'main':
            self.main_depth = 0

    def handle_data(self, data):
        if not self.skip and (not self.main_seen or self.main_depth):
            self.buffer.append(data)


def download(url):
    if not allowed(url):
        raise ValueError('Invalid source')
    opener = build_opener(OfficialRedirect())
    req = Request(url, headers={'User-Agent': 'AtharvaStudentPortal/2.0 (public source reader)', 'Accept': 'text/html'})
    with opener.open(req, timeout=8) as response:
        if not allowed(response.geturl()) or response.headers.get_content_type() not in ('text/html', 'application/xhtml+xml'):
            raise ValueError('Not a university HTML page')
        raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError('Source too large')
        parser = PageText(response.geturl())
        parser.feed(raw.decode(response.headers.get_content_charset() or 'utf-8', errors='replace'))
        parser.flush()
        blocks = list(dict.fromkeys(parser.blocks))
        if not blocks or any(re.search(r'account suspended|access denied|just a moment|403 forbidden|404 not found', b[1], re.I) for b in blocks[:4]):
            raise ValueError('No usable source content')
        return {'url': response.geturl(), 'blocks': blocks[:350], 'links': list(dict.fromkeys(parser.links))[:250], 'fetched_at': datetime.now(timezone.utc).isoformat()}


def _cache_path(url):
    folder = Path(os.getenv('TECH_SOURCE_CACHE', str(Path(__file__).resolve().parents[1] / 'instance' / 'official_cache')))
    return folder / (hashlib.sha256(url.encode()).hexdigest() + '.json')


def download_sitemap(url):
    if not allowed(url):
        raise ValueError('Invalid sitemap source')
    opener = build_opener(OfficialRedirect())
    req = Request(url, headers={'User-Agent': 'AtharvaStudentPortal/2.0 (public source reader)', 'Accept': 'application/xml,text/xml'})
    with opener.open(req, timeout=8) as response:
        if not allowed(response.geturl()) or response.headers.get_content_type() not in ('application/xml', 'text/xml', 'text/plain'):
            raise ValueError('Not a university sitemap')
        raw = response.read(MAX_SITEMAP_BYTES + 1)
        if len(raw) > MAX_SITEMAP_BYTES:
            raise ValueError('Sitemap too large')
    return parse_sitemap(raw)


def sitemap_urls():
    """Return bounded public page URLs from the university's sitemap, using disk cache offline."""
    global _site_urls_cache, _site_urls_cached_at, _site_urls_failed_at
    now = time.time()
    with _site_urls_lock:
        cached = list(_site_urls_cache)
        cached_at = _site_urls_cached_at
        if not cached:
            try:
                saved = json.loads(_cache_path(SITEMAP_URL).with_name('site-urls.json').read_text(encoding='utf-8'))
                saved_urls = saved['urls']
                saved_at = datetime.fromisoformat(saved['fetched_at']).timestamp()
                if isinstance(saved_urls, list) and all(allowed(url) and not urlsplit(url).query for url in saved_urls):
                    cached = list(dict.fromkeys(saved_urls))[:MAX_SITE_URLS]
                    cached_at = saved_at
                    _site_urls_cache = cached
                    _site_urls_cached_at = cached_at
            except (OSError, ValueError, KeyError, TypeError):
                pass
        if cached and now - cached_at < SITEMAP_TTL:
            return cached
        if now - _site_urls_failed_at < 60:
            return cached
    try:
        kind, locations = download_sitemap(SITEMAP_URL)
        urls = locations if kind == 'urlset' else []
        if kind == 'sitemapindex':
            sitemap_files = [url for url in locations if allowed(url)][:MAX_SITEMAPS]
            from concurrent.futures import wait
            futures = [_pool.submit(download_sitemap, url) for url in sitemap_files]
            done, pending = wait(futures, timeout=6)
            for task in pending:
                task.cancel()
            for task in done:
                try:
                    child_kind, child_locations = task.result()
                    if child_kind == 'urlset':
                        urls.extend(child_locations)
                except (OSError, ValueError, ElementTree.ParseError, UnicodeError):
                    continue
        urls = list(dict.fromkeys(
            url for url in urls
            if allowed(url) and not urlsplit(url).query
            and not re.search(r'\.(pdf|jpe?g|png|gif|webp|svg|zip|docx?)$', urlsplit(url).path, re.I)
        ))[:MAX_SITE_URLS]
        if not urls:
            raise ValueError('No public pages in university sitemap')
        fetched_at = datetime.now(timezone.utc).isoformat()
        with _site_urls_lock:
            _site_urls_cache = urls
            _site_urls_cached_at = time.time()
            _site_urls_failed_at = 0.0
        try:
            path = _cache_path(SITEMAP_URL).with_name('site-urls.json')
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix('.tmp')
            tmp.write_text(json.dumps({'urls': urls, 'fetched_at': fetched_at}), encoding='utf-8')
            tmp.replace(path)
        except OSError:
            pass
        return list(urls)
    except (OSError, ValueError, ElementTree.ParseError, UnicodeError):
        with _site_urls_lock:
            _site_urls_failed_at = time.time()
        return cached


def sitemap_candidates(query, urls, limit=4):
    if not query:
        return []
    equivalents = {
        'admissions': 'admission', 'apply': 'admission', 'application': 'admission',
        'applications': 'admission', 'fees': 'fee', 'programmes': 'program',
        'programs': 'program',
        'facilities': 'facility', 'labs': 'laboratory',
    }
    terms = set(query)
    terms.update(equivalents[word] for word in query if word in equivalents)
    ranked = []
    for url in urls:
        path = re.sub(r'\.(?:html?|htm)$', '', urlsplit(url).path, flags=re.I)
        page_terms = tokens(path.replace('-', ' ').replace('_', ' '))
        hits = terms & page_terms
        if hits:
            ranked.append((len(hits), len(hits & query), url))
    ranked.sort(key=lambda item: (-item[0], -item[1], item[2]))
    return [url for _, _, url in ranked[:limit]]


def retrieve(url):
    """Use memory cache, then last successful official fetch on disk (across restarts)."""
    if not allowed(url):
        return None
    now = time.monotonic()
    with _lock:
        cached = _cache.get(url)
        if not cached:
            try:
                page = json.loads(_cache_path(url).read_text(encoding='utf-8'))
                if allowed(page['url']) and all(allowed(link) for link in page['links']):
                    age = max(0, time.time() - datetime.fromisoformat(page['fetched_at']).timestamp())
                    cached = (now - age, page)
                    _cache[url] = cached
            except (OSError, ValueError, KeyError, TypeError):
                pass
        if cached and now - cached[0] < TTL:
            return {**cached[1], 'state': 'cached'}
        if now - _failures.get(url, -1e9) < 60:
            return {**cached[1], 'state': 'stale'} if cached else None
    try:
        page = download(url)
    except (OSError, ValueError, UnicodeError):
        with _lock:
            _failures[url] = now
        return {**cached[1], 'state': 'stale'} if cached else None
    with _lock:
        _cache[url] = (now, page)
        _failures.pop(url, None)
        if len(_cache) > 80:
            _cache.pop(min(_cache, key=lambda k: _cache[k][0]))
        try:
            path = _cache_path(url)
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix('.tmp')
            tmp.write_text(json.dumps(page, ensure_ascii=False), encoding='utf-8')
            tmp.replace(path)
        except OSError:
            pass
    return {**page, 'state': 'fetched'}


def fetch_pages(urls):
    # Bound total waiting time even if a remote site is slow.
    from concurrent.futures import wait
    urls = list(dict.fromkeys(urls))[:6]
    futures = [_pool.submit(retrieve, u) for u in urls]
    done, pending = wait(futures, timeout=8)
    for task in pending:
        task.cancel()
    pages = []
    for task in done:
        try:
            page = task.result()
            if page:
                pages.append(page)
        except Exception:
            continue
    return pages


def tokens(text):
    return set(re.findall(r'[a-z0-9]{2,}', text.lower())) - STOP


def answer(question, previous=''):
    query = tokens(question)
    # Resolve short follow-ups using the previous question, not canned answers.
    if len(query) <= 3 and previous:
        query |= tokens(previous)
    if query & {'course','courses','syllabus','curriculum','degree','admission','admissions','btech','bca','mba','fees','engineering','programmes','program','programs','eligibility'}:
        group = 'academic'
    elif query & {'founder','chancellor','leadership','history','sunil','rane'}:
        group = 'leadership'
    elif query & {'campus','library','lab','labs','laboratory','auditorium','facilities','facility','classroom','location'}:
        group = 'campus'
    else:
        group = 'updates'
    candidates = sitemap_candidates(query, sitemap_urls())
    if not candidates:
        candidates = [BASE + '/', BASE + '/overview']
    urls = list(dict.fromkeys(candidates + [BASE + path for path in GROUPS[group]]))[:6]
    pages = fetch_pages(urls)
    if not pages:
        return {'answer': 'The official Atharva website could not be reached right now. I cannot verify an answer without its published content. Please retry or open the official website: ' + BASE, 'topic': question[:180], 'mode': 'Official source unavailable', 'sources': []}
    # Rank exact passages and optionally discover related course/event pages.
    links = {link for page in pages for link in page['links']}
    known = {page['url'] for page in pages}
    ranked_links = sorted((u for u in links-known if tokens(urlsplit(u).path) & query), key=lambda u: (-len(tokens(urlsplit(u).path) & query), u))[:3]
    if ranked_links:
        pages += fetch_pages(ranked_links)
    ranked = []
    specific = query - {'date','dates','time','times','registration','register','open','closed','event','events','competition','competitions','deadline','schedule','information','details','available','offer','courses','course','programmes','programs','admissions','admission','facilities','campus','sports','games'}
    for page in pages:
        for heading, text in page['blocks']:
            passage_tokens = tokens(text + ' ' + heading)
            if specific and not (specific & passage_tokens):
                continue
            score = len(query & tokens(text)) * 2 + len(query & tokens(heading)) * 3
            if score and len(text) > 30:
                ranked.append((score, heading, text, page))
    ranked.sort(key=lambda item: (-item[0], item[3]['url'], item[2]))
    chosen = []
    seen = set()
    for _, heading, text, page in ranked:
        if text not in seen:
            chosen.append((heading, text, page))
            seen.add(text)
        if len(chosen) >= 3:
            break
    if not chosen:
        return {'answer': 'I could not find that information in the accessible official university pages. Please check the original source for confirmation.', 'topic': question[:180], 'mode': 'No matching official information', 'sources': [{'url': p['url'], 'fetched_at': p['fetched_at'], 'state': p['state']} for p in pages[:3]]}
    sources = list({p['url']: {'url':p['url'], 'fetched_at':p['fetched_at'], 'state':p['state']} for _, _, p in chosen}.values())
    excerpts = '\n\n'.join((heading + '\n' if heading and heading != text else '') + text + '\nSource: ' + page['url'] for heading,text,page in chosen)
    stale = any(s['state'] == 'stale' for s in sources)
    return {'answer': ('Official website excerpts (last successful fetch; source currently unavailable):\n\n' if stale else 'Relevant information from Atharva University’s official website:\n\n') + excerpts + '\n\nThese are source excerpts, not a verified registration decision. Check the organiser for dates or details not stated.', 'topic': question[:180], 'mode': 'Official website · cached' if stale else 'Official website retrieval', 'sources': sources}


def updates():
    pages = fetch_pages([BASE + p for p in GROUPS['updates']])
    entries = []
    for page in sorted(pages, key=lambda p: p['url']):
        if not any(x in page['url'] for x in ('events-at-atharva','guest-visit','sports-2','project-friday','notification')):
            continue
        seen = set()
        for heading, text in page['blocks']:
            if not heading or heading in seen or len(heading) < 8:
                continue
            # Prefer descriptive text when it follows the heading.
            if text == heading:
                description = next((value for title, value in page['blocks'] if title == heading and value != heading), '')
                text = description or heading
            seen.add(heading)
            entries.append({'title': heading, 'excerpt': text[:300], 'url': page['url'], 'fetched_at': page['fetched_at'], 'state': page['state']})
            if len(seen) >= 5:
                break
    return {'items': entries[:24], 'sources': [{'url': p['url'], 'fetched_at':p['fetched_at'], 'state':p['state']} for p in pages], 'status': 'available' if entries else 'unavailable'}
