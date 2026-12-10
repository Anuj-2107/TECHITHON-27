"""Flask entry point; run python app.py after installing requirements."""
import os, secrets
from flask import Flask, request, jsonify, send_from_directory, session, redirect
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.exceptions import HTTPException
from backend.core import ROOT, init, handle
from backend import seo, config, posters
from backend.database import is_database_error
# WSGI deployments default to disabling known local presentation credentials.
if __name__ != '__main__':
    os.environ['TECH_DISABLE_DEMO'] = '1'
if config.is_render_deployment():
    os.environ['TECH_HTTPS'] = '1'
    os.environ['TECH_DISABLE_DEMO'] = '1'
    os.environ['TECH_REQUIRE_VERIFY'] = '1'
    os.environ['TECH_REQUIRE_PUBLIC_INVITES'] = '1'
if config.public_url_error():
    raise RuntimeError(config.public_url_error())
init()
app = Flask(__name__, static_folder='static')
if config.is_render_deployment():
    app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)
app.secret_key = os.environ.get('SECRET_KEY')
if not app.secret_key or len(app.secret_key)<32 or app.secret_key.startswith('replace_'):
    if os.environ.get('TECH_HTTPS') == '1':
        raise RuntimeError('Configure a strong SECRET_KEY for deployment.')
    app.secret_key = os.urandom(32)
app.config.update(MAX_CONTENT_LENGTH=16384, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_SECURE=config.is_https_deployment())

@app.before_request
def validate_host():
    if config.is_render_deployment() and request.method in ('GET','HEAD') and request.path == '/api/health' and not request.headers.get('Origin') and not request.headers.get('X-Forwarded-Host'):
        try:
            from backend.core import connect
            with connect() as c: c.execute('SELECT 1').fetchone()
            return jsonify(status='ok',database='connected',release='startup-v5')
        except Exception:
            return jsonify(status='unavailable'),503
    expected=config.request_origin(request.host, int(os.getenv('PORT','5000')))
    if not expected:
        target=config.local_redirect(request.host,int(os.getenv('PORT','5000')),request.method,request.path)
        if target:
            response=redirect(target,302); response.headers['Cache-Control']='no-store'; return response
        return jsonify(error='Website address does not match this server configuration.'), 403
    if config.is_https_deployment() and not request.is_secure:
        if request.method in ('GET', 'HEAD'):
            origin = config.resolve_public_origin()
            path = request.full_path[:-1] if request.full_path.endswith('?') else request.full_path
            response = redirect(origin + path, code=308)
            response.headers['Cache-Control'] = 'no-store'
            return response
        return jsonify(error='Secure HTTPS is required for this request.'), 400
    if request.method == 'POST' and not config.origin_allowed(expected,request.headers.get('Origin'),request.headers.get('Sec-Fetch-Site')):
        return jsonify(error='Cross-site request denied. Open the website address printed by the server.'),403

@app.after_request
def security_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    response.headers['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
    if os.getenv('TECH_HTTPS') == '1':
        response.headers['Strict-Transport-Security'] = 'max-age=31536000'
    return response

@app.get('/')
def index():
    return app.response_class(seo.homepage(), mimetype='text/html')

@app.get('/events')
@app.get('/events/<event_id>')
def event_directory(event_id=None):
    body, status = seo.page(request.path)
    return app.response_class(body, status=status, mimetype='text/html')

@app.get('/robots.txt')
def robots():
    return app.response_class(seo.robots(), mimetype='text/plain')

@app.get('/sitemap.xml')
def sitemap():
    return app.response_class(seo.sitemap((config.resolve_public_url() or request.url_root.rstrip('/'))+'/'), mimetype='application/xml')

@app.get('/media/poster/<event_id>')
def event_poster(event_id):
    image=posters.public_image(event_id)
    if not image: return ('Not found',404)
    response=app.response_class(image[0],mimetype=image[1]);response.headers['Cache-Control']='no-store';return response

@app.route('/api/<path:endpoint>', methods=['GET', 'POST'])
def api(endpoint):
    if endpoint=='admin/poster': request.max_content_length=posters.MAX_REQUEST
    if request.method == 'POST' and (not request.is_json):
        return (jsonify(error='JSON required'), 415)
    try:
        client_id = ''
        if endpoint == 'assistant':
            client_id = session.setdefault('_assistant_rate_key', secrets.token_urlsafe(24))
        data, status = handle('/api/' + endpoint, request.method, request.get_json(silent=True) or {}, session.get('token', ''), client_id)
    except HTTPException:
        raise
    except Exception as exc:
        if is_database_error(exc):
            app.logger.error('Database request failed (%s)', type(exc).__name__)
            return (jsonify(error='Database unavailable. Please try again later.'), 503)
        app.logger.error('API request failed (%s)', type(exc).__name__)
        return (jsonify(error='Server error. Contact the organiser.'), 500)
    if 'token' in data:
        session.clear()
        session['token'] = data.pop('token')
    if endpoint == 'logout':
        session.clear()
    response = jsonify(data)
    response.headers['Cache-Control'] = 'no-store'
    return (response, status)
if __name__ == '__main__':
    if os.environ.get('TECH_LOCAL_DEMO') == '1':
        from scripts.setup_demo import setup
        setup(reset=True, legacy_key=False)
    app.run(host='127.0.0.1', port=int(os.environ.get('PORT', '5000')), debug=False)
