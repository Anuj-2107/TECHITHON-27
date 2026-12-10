"""Simulate Render URL/proxy settings without using Render or external mail."""
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
origin = 'https://tech-guide.onrender.com'
host = 'tech-guide.onrender.com'
mailbox = []

with tempfile.TemporaryDirectory() as temp_dir:
    os.environ.update({
        'DATABASE_URL': '',
        'TECH_DB': str(Path(temp_dir) / 'render-simulation.db'),
        'RENDER': 'false',
        'RENDER_EXTERNAL_URL': origin,
        'TECH_PUBLIC_URL': '',
        'TECH_HTTPS': '0',
        'TECH_DISABLE_DEMO': '0',
        'TECH_REQUIRE_VERIFY': '1',
        'TECH_REQUIRE_PUBLIC_INVITES': '1',
        'TECH_LOCAL_DEMO': '0',
        'SECRET_KEY': 'fixture-render-secret-key-not-for-production',
        'ADMIN_EMAIL': 'owner@example.test',
        'ADMIN_PASSWORD': 'RenderSimulationAdminPass!27',
        'MAIL_PROVIDER': 'brevo',
        'BREVO_API_KEY': 'fixture-restricted-send-only-key',
        'MAIL_FROM': 'no-reply@example.test',
        'PORT': '10000',
    })

    from backend import access360, config, core, database
    # Test-only SQLite fixture: actual production code refuses SQLite on Render.
    test_pool = patch.object(database, "_postgres_pool", return_value=None)
    test_pool.start()
    with patch.dict(os.environ, {'TECH_PUBLIC_URL': '', 'RENDER_EXTERNAL_URL': origin}):
        assert config.resolve_public_origin() == origin
        assert config.is_https_deployment()
    with patch.dict(os.environ, {
        'TECH_PUBLIC_URL': 'https://custom.example.test',
        'RENDER_EXTERNAL_URL': origin,
    }):
        assert config.resolve_public_origin() == 'https://custom.example.test'
    with patch.dict(os.environ, {
        'TECH_PUBLIC_URL': 'http://invalid.example.test/path',
        'RENDER_EXTERNAL_URL': origin,
    }):
        assert config.resolve_public_origin() is None
        assert 'TECH_PUBLIC_URL must be' in config.public_url_error()

    from app import app
    assert os.environ['TECH_HTTPS'] == '1'
    assert app.config['SESSION_COOKIE_SECURE'] is True
    client = app.test_client(use_cookies=False)

    def request(method, path, body=None, cookie=None, request_origin=origin, forwarded_host=host, forwarded_proto='https'):
        headers = {
            'X-Forwarded-Host': forwarded_host,
            'X-Forwarded-Proto': forwarded_proto,
            'Origin': request_origin,
            'Sec-Fetch-Site': 'same-origin',
        }
        if cookie:
            headers['Cookie'] = cookie
        response = client.open(
            path,
            method=method,
            json=body,
            base_url='http://internal-render-proxy',
            headers=headers,
        )
        return response, response.headers.get('Set-Cookie', '').split(';', 1)[0]

    response, admin_cookie = request(
        'POST', '/api/login',
        {'email': 'owner@example.test', 'password': 'RenderSimulationAdminPass!27'},
    )
    assert response.status_code == 200
    assert 'Secure' in response.headers['Set-Cookie'] and 'HttpOnly' in response.headers['Set-Cookie']
    response, _ = request('GET', '/api/me', cookie=admin_cookie)
    assert response.status_code == 200 and response.json['user']['role'] == 'admin'
    response, _ = request(
        'POST', '/api/login',
        {'email': 'owner@example.test', 'password': 'wrong'},
        request_origin='https://attacker.example.test',
    )
    assert response.status_code == 403
    response, _ = request(
        'GET', '/api/health', forwarded_host='attacker.example.test',
    )
    assert response.status_code == 403
    response, _ = request('GET', '/events', forwarded_proto='http')
    assert response.status_code == 308 and response.headers['Location'] == origin + '/events'

    event = {
        'id': 'render-simulation-event',
        'name': 'Render Simulation Event',
        'archived': False,
        'verification': 'confirmed',
    }
    with core.connect() as connection:
        connection.execute(
            'INSERT INTO event_catalog(id,payload) VALUES(?,?)',
            (event['id'], json.dumps(event)),
        )

    with patch.object(access360, 'smtp_configured', return_value=False):
        response, _ = request(
            'POST', '/api/signup',
            {'name': 'Offline Candidate', 'email': 'offline@example.test',
             'college': 'Test University', 'phone':'9876543210','confirm':'OfflineCandidatePass!27','password': 'OfflineCandidatePass!27'},
        )
    assert response.status_code == 201 and 'error' not in response.json
    response, _ = request(
        'POST', '/api/login',
        {'email': 'offline@example.test', 'password': 'OfflineCandidatePass!27'},
    )
    assert response.status_code == 200

    with patch.object(access360, 'send_smtp', side_effect=lambda address, subject, body: mailbox.append((address, subject, body)) or True):
        response, _ = request(
            'POST', '/api/signup',
            {'name': 'OTP Candidate', 'email': 'otp@example.test',
             'college': 'Test University','phone':'9876543210','confirm':'OtpCandidatePass!27', 'password': 'OtpCandidatePass!27'},
        )
        assert response.status_code == 201 and not mailbox
        response, _ = request('POST', '/api/otp/verify', {'email': 'otp@example.test', 'code': '123456'})
        assert response.status_code == 410

        overview, _ = request('GET', '/api/admin/volunteers', cookie=admin_cookie)
        assert overview.status_code == 200 and overview.json['invite_ready']
        assert overview.json['invitation_origin'] == origin
        with patch.dict(os.environ, {'BREVO_API_KEY': ''}):
            overview, _ = request('GET', '/api/admin/volunteers', cookie=admin_cookie)
            assert overview.status_code == 200 and not overview.json['invite_ready']
            assert 'BREVO_API_KEY' in overview.json['invite_errors'][0]
        response, _ = request(
            'POST', '/api/admin/volunteers/appoint',
            {'name': 'Render Volunteer', 'email': 'volunteer@example.test',
             'phone': '9876543210', 'events': [event['id']]},
            cookie=admin_cookie,
        )
        assert response.status_code == 201
        invitation = mailbox[-1][2]
        assert origin + '/#access/invite/' in invitation
        token = re.search(r'#access/invite/(\S+)', invitation).group(1)
        response, volunteer_cookie = request(
            'POST', '/api/access/accept',
            {'purpose': 'invite', 'token': token, 'email': 'volunteer@example.test',
             'password': 'VolunteerRenderPass!27', 'accept': True},
        )
        assert response.status_code == 200
        response, _ = request('GET', '/api/council/dashboard', cookie=volunteer_cookie)
        assert response.status_code == 200

        response, _ = request(
            'POST', '/api/admin/volunteers/appoint',
            {'name': 'OTP Volunteer', 'email': 'otp-volunteer@example.test',
             'phone': '9876543211', 'events': [event['id']]},
            cookie=admin_cookie,
        )
        assert response.status_code == 201
        code = re.search(r'one-time code: (\d{6})', mailbox[-1][2]).group(1)
        wrong_code = '999999' if code != '999999' else '000000'
        otp_body = {
            'email': 'otp-volunteer@example.test',
            'password': 'OtpVolunteerPassword!27',
            'accept': True,
        }
        response, _ = request(
            'POST', '/api/volunteer/invitation/otp',
            {**otp_body, 'code': wrong_code},
        )
        assert response.status_code == 400
        response, otp_volunteer_cookie = request(
            'POST', '/api/volunteer/invitation/otp',
            {**otp_body, 'code': code},
        )
        assert response.status_code == 200
        response, _ = request('GET', '/api/council/dashboard', cookie=otp_volunteer_cookie)
        assert response.status_code == 200
        response, _ = request(
            'POST', '/api/volunteer/invitation/otp',
            {**otp_body, 'code': code},
        )
        assert response.status_code == 400

    response, cleared_cookie = request('POST', '/api/logout', {}, cookie=admin_cookie)
    assert response.status_code == 200, (response.status_code, response.get_data(as_text=True))
    response, _ = request('GET', '/api/me', cookie=cleared_cookie)
    assert response.status_code == 200 and response.json['user'] is None

print('PASS: Render URL detection/override, trusted proxy host/proto, HTTPS cookies, origin checks, candidate email independence, candidate OTP, Brevo secure-link and volunteer OTP invitations, authorization, and logout.')
