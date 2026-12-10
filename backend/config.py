"""Validate public origin and request origin without trusting forwarded headers."""
import os
import ipaddress
from urllib.parse import urlsplit

def normalize_origin(value, https_only=False):
    value=(value or '').strip().strip('"\'').rstrip('/')
    try:
        u=urlsplit(value)
        if u.scheme not in (('https',) if https_only else ('http','https')) or not u.hostname or u.username or u.password or u.path or u.query or u.fragment or any(x.isspace() for x in value): return None
        port=u.port
        host=u.hostname.lower()
        if https_only:
            if host in ('localhost',) or host.endswith('.localhost') or '.' not in host and ':' not in host: return None
            try:
                if not ipaddress.ip_address(host).is_global: return None
            except ValueError: pass
        if ':' in host: host='['+host+']'
        if port and port != (443 if u.scheme=='https' else 80): host+=f':{port}'
        return u.scheme+'://'+host
    except ValueError:
        return None

def is_render_deployment():
    return os.getenv('RENDER', '').lower() == 'true' or bool(os.getenv('RENDER_EXTERNAL_URL', '').strip())


def is_https_deployment():
    return is_render_deployment() or os.getenv('TECH_HTTPS') == '1'


def resolve_public_origin():
    override = os.getenv('TECH_PUBLIC_URL', '').strip()
    if override:
        if is_render_deployment() and (urlsplit(normalize_origin(override, True) or '').hostname or '').endswith('.trycloudflare.com'):
            return normalize_origin(os.getenv('RENDER_EXTERNAL_URL', ''), True)
        return normalize_origin(override, True)
    if is_render_deployment():
        return normalize_origin(os.getenv('RENDER_EXTERNAL_URL', ''), True)
    return None


def resolve_public_url(local_port=None):
    origin = resolve_public_origin()
    if origin:
        return origin
    if is_https_deployment() or os.getenv('TECH_PUBLIC_URL', '').strip():
        return None
    port = local_port if local_port is not None else int(os.getenv('PORT', '5000'))
    return f'http://127.0.0.1:{port}'


def public_url_error():
    override = os.getenv('TECH_PUBLIC_URL', '').strip()
    if override and not normalize_origin(override, True):
        return 'TECH_PUBLIC_URL must be a valid HTTPS origin without a path, query, or fragment.'
    if is_render_deployment() and not resolve_public_origin():
        return 'Render did not provide a valid HTTPS public URL. Check RENDER_EXTERNAL_URL or set TECH_PUBLIC_URL.'
    if os.getenv('TECH_HTTPS') == '1' and not resolve_public_origin():
        return 'HTTPS mode requires a valid canonical public URL in TECH_PUBLIC_URL.'
    return None


def public_origin():
    return resolve_public_origin()

def request_origin(host, local_port):
    expected = resolve_public_url(local_port)
    if expected and host.lower() == urlsplit(expected).netloc.lower():
        return expected
    if not is_https_deployment() and host.lower() in (f'127.0.0.1:{local_port}', f'localhost:{local_port}'):
        return 'http://'+host.lower()
    return None

def origin_allowed(expected, origin, fetch_site):
    return bool(expected and fetch_site!='cross-site' and (not origin or normalize_origin(origin)==expected))


def local_redirect(host, port, method, path):
    """Only loopback browser navigation redirects; API and alien Hosts still fail closed."""
    public = resolve_public_origin()
    if is_https_deployment() and public and method in ('GET', 'HEAD') and host.lower() in (f'127.0.0.1:{port}', f'localhost:{port}') and (path == '/' or path == '/events' or path.startswith('/events/')):
        return public + '/'
    return None
