"""Check known organiser/university URLs and flag changes for manual review.

Usage: python -m scripts.check_event_sources
This deliberately does not scrape dates out of arbitrary HTML or auto-publish.
Schedule this command through Windows Task Scheduler/cron if desired.
"""
import argparse
import time
import hashlib
import re
from datetime import datetime, timezone
from urllib.error import URLError
from urllib.request import Request, urlopen, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit
from backend.core import init, connect
from backend.catalog import SEEDS
OFFICIAL = ['https://atharvauniversity.org/events-at-atharva', 'https://atharvauniversity.org/notification']
SOURCES = sorted(set(OFFICIAL + [e['source_url'] for e in SEEDS if e['id'] != 'techithon-web-2027']))
ALLOWED_HOSTS = {urlsplit(url).hostname for url in SOURCES} | {'unstop.com', 'www.unstop.com', 'www.atharvauniversity.org', 'www.collegeevent.in'}

class SafeRedirect(HTTPRedirectHandler):

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urlsplit(newurl)
        if u.scheme != 'https' or u.hostname not in ALLOWED_HOSTS or u.username or u.password:
            raise URLError('Unexpected external redirect')
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def check(url):
    """Hash the text snapshot, not scripts/styles, to reduce noisy changes."""
    opener = build_opener(SafeRedirect())
    with opener.open(Request(url, headers={'User-Agent': 'AtharvaStudentPortal/1.0 (source review)', 'Accept': 'text/html,application/json'}), timeout=8) as response:
        data = response.read(2000001)
        if len(data) > 2000000:
            raise ValueError('Response too large')
        text = data.decode('utf-8', errors='replace')
        text = re.sub('<(script|style)\\b[^>]*>.*?</\\1>', ' ', text, flags=re.S | re.I)
        text = re.sub('<[^>]*>', ' ', text)
        text = ' '.join(text.split())
        if not text:
            raise ValueError('Empty source page')
        return hashlib.sha256(text.encode()).hexdigest()

def run_once():
    init()
    with connect() as c:
        c.execute('CREATE TABLE IF NOT EXISTS source_checks(url TEXT PRIMARY KEY, fingerprint TEXT, status TEXT, checked_at TEXT, note TEXT)')
    for url in SOURCES:
        with connect() as c:
            old = c.execute('SELECT * FROM source_checks WHERE url=?', (url,)).fetchone()
        try:
            fingerprint = check(url)
            pending = int(not old or not old['fingerprint'] or old['fingerprint'] != fingerprint or old['pending_review'])
            if not old or not old['fingerprint']:
                status = 'baseline'
            elif pending:
                status = 'changed'
            else:
                status = 'unchanged'
            note = 'Administrator review required' if pending else 'No text change detected'
        except Exception as exc:
            fingerprint = old['fingerprint'] if old else ''
            status = 'unreachable'
            pending = old['pending_review'] if old else 0
            note = type(exc).__name__ + ': source could not be checked'
        with connect() as c:
            c.execute('INSERT INTO source_checks(url,fingerprint,status,checked_at,note,pending_review) VALUES(?,?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET fingerprint=excluded.fingerprint,status=excluded.status,checked_at=excluded.checked_at,note=excluded.note,pending_review=excluded.pending_review', (url, fingerprint, status, datetime.now(timezone.utc).isoformat(), note, pending))
        print(status, url, note, flush=True)
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--watch', action='store_true', help='Check periodically until stopped (default: once).')
    parser.add_argument('--minutes',type=int,default=60,help='Watch interval, minimum 15 minutes.')
    args=parser.parse_args()
    if args.minutes<15: parser.error('Minimum source-check interval is 15 minutes.')
    try:
        while True:
            run_once()
            if not args.watch: break
            time.sleep(args.minutes*60)
    except KeyboardInterrupt:
        print('Source monitor stopped.')

if __name__ == '__main__':
    main()
