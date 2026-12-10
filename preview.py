"""Dependency-free local preview; not for public deployment."""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from http.cookies import SimpleCookie
from urllib.parse import urlsplit
import json, mimetypes, os, sys, traceback, sqlite3, threading, webbrowser
from backend.core import ROOT, init, handle
from backend import seo, config, posters

class Server(BaseHTTPRequestHandler):

    def end_headers(self):
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Referrer-Policy', 'strict-origin-when-cross-origin')
        if config.is_https_deployment():
            self.send_header('Strict-Transport-Security','max-age=86400')
        super().end_headers()

    def do_GET(self):
        self.dispatch('GET')

    def do_POST(self):
        self.dispatch('POST')

    def json_reply(self, result, status, cookie=None, clear=False):
        payload = json.dumps(result, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(payload)))
        if cookie or clear:
            self.send_header('Set-Cookie', f"techsession={cookie or ''}; Path=/; HttpOnly; SameSite=Lax" + ('; Secure' if config.is_https_deployment() else '') + ('' if cookie else '; Max-Age=0'))
        self.end_headers()
        self.wfile.write(payload)

    def text_reply(self, text, mime, status=200):
        payload = text.encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('Cache-Control', 'no-cache')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def dispatch(self, method):
        host = self.headers.get('Host', '')
        expected = self.server.server_address[1]
        origin = config.request_origin(host,expected)
        if not origin:
            target=config.local_redirect(host,expected,method,urlsplit(self.path).path)
            if target:
                self.send_response(302); self.send_header('Location',target); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length','0'); self.end_headers(); return
            return self.json_reply({'error': 'Website address does not match this server configuration.'}, 403)
        p = urlsplit(self.path).path
        if p.startswith('/api/'):
            try:
                body = {}
                if method == 'POST':
                    if not config.origin_allowed(origin,self.headers.get('Origin'),self.headers.get('Sec-Fetch-Site')):
                        return self.json_reply({'error': 'Cross-site request denied. Open the Python server URL directly.'}, 403)
                    n = int(self.headers.get('Content-Length', 0))
                    if n < 0 or n > (posters.MAX_REQUEST if p=='/api/admin/poster' else 16384) or self.headers.get('Content-Type', '').split(';')[0] != 'application/json':
                        return self.json_reply({'error': 'Invalid JSON request.'}, 400)
                    body = json.loads(self.rfile.read(n))
                cookie = SimpleCookie(self.headers.get('Cookie', ''))
                token = cookie['techsession'].value if 'techsession' in cookie else ''
                result, status = handle(p, method, body, token, self.client_address[0])
                new = result.pop('token', None)
                return self.json_reply(result, status, new, p == '/api/logout')
            except (BrokenPipeError, ConnectionResetError):
                return
            except (ValueError, TypeError):
                return self.json_reply({'error': 'Invalid request or account data. Check the server terminal if this persists.'}, 400)
            except sqlite3.Error:
                traceback.print_exc()
                return self.json_reply({'error': 'Database unavailable. Close other running copies of TECHITHON and retry. Check the terminal for details.'}, 503)
            except Exception:
                traceback.print_exc()
                return self.json_reply({'error': 'The server encountered an error. See the Python terminal for details.'}, 500)
        if method != 'GET':
            self.send_error(405)
            return
        # Public HTML and SEO endpoints share the same implementation as Flask.
        if p.startswith('/media/poster/'):
            image=posters.public_image(p.rsplit('/',1)[-1])
            if not image: self.send_error(404);return
            self.send_response(200);self.send_header('Content-Type',image[1]);self.send_header('Content-Length',str(len(image[0])));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(image[0]);return
        if p == '/robots.txt':
            return self.text_reply(seo.robots(), 'text/plain')
        if p == '/sitemap.xml':
            return self.text_reply(seo.sitemap(config.resolve_public_url(expected) or ('http://' + host)), 'application/xml')
        if p == '/':
            return self.text_reply(seo.homepage(), 'text/html')
        if p == '/events' or p.startswith('/events/'):
            html, status = seo.page(p)
            return self.text_reply(html, 'text/html', status)
        file = ROOT / 'templates/index.html' if p == '/' else (ROOT / p.lstrip('/')).resolve()
        if p != '/' and (not p.startswith('/static/') or not file.is_relative_to(ROOT / 'static')):
            self.send_error(404)
            return
        if not file.is_file():
            self.send_error(404)
            return
        payload = file.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', mimetypes.guess_type(file)[0] or 'application/octet-stream')
        self.send_header('Cache-Control', 'no-cache')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

def main():
    if config.public_url_error():
        print(config.public_url_error()); return 1
    # Bind before touching local accounts, so an old running copy cannot be mistaken for this build.
    port = int(os.environ.get('PORT', '5000'))
    try:
        server = ThreadingHTTPServer(('127.0.0.1', port), Server)
    except OSError:
        if '--open-browser' not in sys.argv:
            print(f'Port {port} is busy. Stop your old server (Ctrl+C), or use START_WINDOWS.bat to open a free local port.', flush=True)
            return 1
        server = ThreadingHTTPServer(('127.0.0.1', 0), Server)
        print(f'Port {port} was busy. This build will open on a separate free port.', flush=True)
    port = server.server_address[1]
    os.environ['PORT'] = str(port)
    try:
        if '--local-test' in sys.argv:
            if os.getenv('TECH_HTTPS') == '1' or os.getenv('TECH_DISABLE_DEMO') == '1':
                print('Local verification bypass is disabled in production.'); return 1
            os.environ['TECH_REQUIRE_VERIFY'] = '0'
            print('LOCAL TEST ONLY: email OTP disabled; do not use this mode for real participants.', flush=True)
        init()
        if '--demo' in sys.argv or os.getenv('TECH_LOCAL_DEMO') == '1':
            os.environ['TECH_LOCAL_DEMO'] = '1'
            from scripts.setup_demo import setup
            setup(reset=True, legacy_key=False)
        url = config.resolve_public_url(port)
        print(f'\nATHARVA / source-backed events — open {url}\nKeep this terminal open. Do not use Live Server or open index.html directly.\nHealth check: {url}/api/health\n', flush=True)
        if '--open-browser' in sys.argv:
            threading.Timer(0.3, lambda: webbrowser.open(url)).start()
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nServer stopped.')
    finally:
        server.server_close()
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
