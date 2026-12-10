"""Disposable-schema PostgreSQL migration and application regression test."""
import json
import os
from pathlib import Path
import secrets
import sqlite3
import sys
import tempfile
import threading
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit
from unittest.mock import patch


test_url = os.environ.get('TEST_DATABASE_URL', '').strip()
if not test_url:
    print('SKIP: set TEST_DATABASE_URL to an authorized disposable PostgreSQL database.')
    raise SystemExit(0)

import psycopg
from psycopg import sql


root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
schema = 'techithon_test_' + secrets.token_hex(6)

with psycopg.connect(test_url, autocommit=True) as admin_connection:
    admin_connection.execute(
        sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema))
    )

normalized_test_url = test_url.replace('postgres://', 'postgresql://', 1)
url = urlsplit(normalized_test_url)
query = dict(parse_qsl(url.query, keep_blank_values=True))
query['options'] = '-c search_path=' + schema
target_url = urlunsplit(url._replace(query=urlencode(query, quote_via=quote)))

try:
    with tempfile.TemporaryDirectory() as temp_dir:
        temp = Path(temp_dir)
        source_path = temp / 'source.db'
        backup_path = temp / 'source.backup.db'
        env = {
            'DATABASE_URL': '',
            'TECH_DB': str(source_path),
            'RENDER': 'false',
            'RENDER_EXTERNAL_URL': '',
            'PGOPTIONS': '',
            'TECH_HTTPS': '0',
            'ADMIN_EMAIL': '',
            'ADMIN_PASSWORD': '',
            'TECH_DISABLE_DEMO': '0',
            'TECH_LOCAL_DEMO': '0',
            'TECH_REQUIRE_VERIFY': '1',
            'TECH_PUBLIC_URL': 'https://test.example',
            'TECH_REQUIRE_PUBLIC_INVITES': '0',
        }
        with patch.dict(os.environ, env):
            from backend import access360, core, otp, volunteers
            from backend.database import database_url
            from backend.migrate_db import migrate

            core.init()
            now = datetime.now(timezone.utc)
            event_ids = ('pg-test-event', 'pg-race-event')

            def event_payload(event_id):
                return {
                    'id': event_id,
                    'name': event_id,
                    'description': 'Isolated PostgreSQL integration fixture.',
                    'details': 'Isolated PostgreSQL integration fixture.',
                    'category': 'Testing',
                    'icon': '*',
                    'venue': 'Test venue',
                    'time': '10:00',
                    'duration': '1 hour',
                    'team': 4,
                    'rules': [],
                    'rounds': [],
                    'judging': [],
                    'coordinator': '',
                    'phone': '',
                    'email': '',
                    'desk': event_id,
                    'fee': 'None',
                    'prize': 'None',
                    'archived': False,
                    'verification': 'confirmed',
                    'registration_mode': 'internal',
                    'registration_start': (now - timedelta(days=1)).isoformat(),
                    'registration_end': (now + timedelta(days=1)).isoformat(),
                }

            password_values = {
                'admin': 'IntegrationAdminPass!27',
                'candidate': 'IntegrationCandidatePass!27',
                'volunteer': 'IntegrationVolunteerPass!27',
                'race': 'IntegrationRacePass!27',
            }

            with core.connect() as source:
                for event_id in event_ids:
                    source.execute(
                        'INSERT INTO event_catalog(id,payload) VALUES(?,?)',
                        (event_id, json.dumps(event_payload(event_id))),
                    )

                accounts = (
                    (1, 'Test Administrator', 'admin-pg@test.example', 'admin', password_values['admin'], 1),
                    (2, 'Test Candidate', 'candidate-pg@test.example', 'participant', password_values['candidate'], 1),
                    (3, 'Test Volunteer', 'volunteer-pg@test.example', 'council', password_values['volunteer'], 1),
                    (4, 'Race Candidate', 'race-pg@test.example', 'participant', password_values['race'], 1),
                )
                for user_id, name, email, role, password, verified in accounts:
                    source.execute(
                        'INSERT INTO users(id,name,email,college,password,role,verified,active) '
                        'VALUES(?,?,?,?,?,?,?,1)',
                        (user_id, name, email, 'Test University', core.pw(password), role, verified),
                    )

                accepted = source.execute(
                    "INSERT INTO volunteer_invitations(email,name,phone,events,admin_id,status,created,expires,accepted_at,user_id,origin) "
                    "VALUES(?,?,?,?,?,'accepted',?,?,?,?,?)",
                    (
                        'volunteer-pg@test.example',
                        'Test Volunteer',
                        '+919876543210',
                        json.dumps([event_ids[0]]),
                        1,
                        int(now.timestamp()),
                        int(now.timestamp()) + 3600,
                        int(now.timestamp()),
                        3,
                        'https://test.example',
                    ),
                )
                accepted_id = accepted.lastrowid
                source.execute(
                    'INSERT INTO assignments(user_id,event_id,assigned_by,approved_email,invitation_id) VALUES(?,?,?,?,?)',
                    (3, event_ids[0], 1, 'volunteer-pg@test.example', accepted_id),
                )
                source.execute(
                    'INSERT INTO registrations(id,user_id,event_id,team,members,registration_status) VALUES(?,?,?,?,?,?)',
                    ('MIGRATION-FIXTURE', 2, next(iter(core.EVENTS)), '', '[]', 'confirmed'),
                )

                pending_token = 'integration-pending-invitation-token'
                source.execute(
                    "INSERT INTO volunteer_invitations(email,name,phone,events,admin_id,digest,status,created,expires,origin) "
                    "VALUES(?,?,?,?,?,?,'pending',?,?,?)",
                    (
                        'new-volunteer-pg@test.example',
                        'New Test Volunteer',
                        '+919876543211',
                        json.dumps([event_ids[0]]),
                        1,
                        access360.digest(pending_token),
                        int(now.timestamp()),
                        int(now.timestamp()) + 3600,
                        'https://test.example',
                    ),
                )

            os.environ['DATABASE_URL'] = target_url
            assert database_url().startswith('postgresql://')
            backup = migrate(source_path, apply=True, backup_path=backup_path)
            assert backup == backup_path

            with sqlite3.connect(backup_path) as copied:
                assert copied.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'

            admin_login, status = core.handle(
                '/api/login', 'POST',
                {'email': 'admin-pg@test.example', 'password': password_values['admin']},
            )
            assert status == 200
            candidate_login, status = core.handle(
                '/api/login', 'POST',
                {'email': 'candidate-pg@test.example', 'password': password_values['candidate']},
            )
            assert status == 200
            race_login, status = core.handle(
                '/api/login', 'POST',
                {'email': 'race-pg@test.example', 'password': password_values['race']},
            )
            assert status == 200

            registration, status = core.handle(
                '/api/register', 'POST',
                {'event_id': event_ids[0], 'team': '', 'members': ''},
                candidate_login['token'],
            )
            assert status == 201
            duplicate, status = core.handle(
                '/api/register', 'POST',
                {'event_id': event_ids[0], 'team': '', 'members': ''},
                candidate_login['token'],
            )
            assert status == 409 and 'already registered' in duplicate['error']

            def concurrent_registration(index):
                with core.connect() as connection:
                    return connection.execute(
                        'INSERT INTO registrations(id,user_id,event_id,team,members) VALUES(?,?,?,?,?) '
                        'ON CONFLICT(user_id,event_id) DO NOTHING',
                        ('RACE-' + str(index), 4, event_ids[1], '', '[]'),
                    ).rowcount

            registration_results = []
            barrier = threading.Barrier(2)

            def race_registration(index):
                barrier.wait()
                registration_results.append(concurrent_registration(index))

            threads = [threading.Thread(target=race_registration, args=(i,)) for i in range(2)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            assert sorted(registration_results) == [0, 1]

            # Candidate registration is independent of the mail provider.
            with patch('backend.access360.send_smtp', side_effect=AssertionError('signup must not send email')):
                signup, status = core.handle('/api/signup', 'POST', {
                    'name':'New Candidate','email':'otp-candidate-pg@test.example','college':'',
                    'phone':'9876543210','password':'IntegrationOtpPass!27','confirm':'IntegrationOtpPass!27'})
            assert status == 201 and 'token' in signup
            with core.connect() as connection:
                assert connection.execute("SELECT status FROM volunteer_invitations WHERE email='new-volunteer-pg@test.example'").fetchone()[0] == 'expired'
            import re
            mailbox=[]
            os.environ.update(MAIL_PROVIDER='brevo', BREVO_API_KEY='fixture-key', MAIL_FROM='sender@example.test', SECRET_KEY='fixture-pg-secret-key-12345678901234567890')
            with patch('backend.access360.send_smtp', side_effect=lambda *a: mailbox.append(a) or True):
                created,status=core.handle('/api/admin/volunteers/appoint','POST',{
                    'name':'New Test Volunteer','email':'new-volunteer-pg@test.example','phone':'9876543210','events':[event_ids[0]]},admin_login['token'])
            assert status==201,created
            pending_token=re.search(r'#access/invite/(\S+)',mailbox[-1][2]).group(1)
            code=re.search(r'one-time code: (\d{6})',mailbox[-1][2]).group(1)
            invitation_body = {
                'code': code,
                'email': 'new-volunteer-pg@test.example',
                'password': 'IntegrationNewVolunteerPass!27',
                'accept': True,
            }
            event_snapshot = {key: value.copy() for key, value in core.EVENTS.items()}

            def accept_invitation():
                with core.connect() as connection:
                    return volunteers.onboarding(
                        connection, '/api/volunteer/invitation/otp', 'POST',
                        invitation_body, None, event_snapshot,
                        core.clean, core.pw, core.error,
                    )

            acceptance_results = []
            barrier = threading.Barrier(2)

            def race_acceptance():
                barrier.wait()
                acceptance_results.append(accept_invitation())

            threads = [threading.Thread(target=race_acceptance) for _ in range(2)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            assert sum(status == 200 for _, status in acceptance_results) == 1
            volunteer_response = next(body for body, status in acceptance_results if status == 200)
            council_data, status = core.handle(
                '/api/council/dashboard', 'GET', {}, volunteer_response['token'],
            )
            assert status == 200 and event_ids[0] in [event['id'] for event in council_data['events']]
            _, status = core.handle(
                '/api/council/dashboard', 'GET', {}, candidate_login['token'],
            )
            assert status == 403

            created_event, status = core.handle(
                '/api/admin/event/create', 'POST',
                {
                    'name': 'PostgreSQL Created Event',
                    'description': 'Created by the isolated integration test.',
                    'venue': 'Test hall',
                    'time': '11:00',
                    'duration': '1 hour',
                    'category': 'Testing',
                    'team': 2,
                },
                admin_login['token'],
            )
            assert status == 201 and created_event['event']['id'].startswith('event-')

            try:
                with core.connect() as connection:
                    connection.execute(
                        'INSERT INTO registrations(id,user_id,event_id,team,members) VALUES(?,?,?,?,?)',
                        ('ROLLBACK-FIXTURE', 2, event_ids[0], '', '[]'),
                    )
                    raise RuntimeError('rollback probe')
            except RuntimeError as exc:
                assert str(exc) == 'rollback probe'

            core.init(seed_defaults=False)
            with core.connect() as connection:
                assert connection.execute(
                    "SELECT COUNT(*) FROM registrations WHERE id='ROLLBACK-FIXTURE'"
                ).fetchone()[0] == 0
                assert connection.execute(
                    "SELECT COUNT(*) FROM registrations WHERE id='MIGRATION-FIXTURE'"
                ).fetchone()[0] == 1
                assert connection.execute(
                    "SELECT COUNT(*) FROM volunteer_invitations WHERE status='accepted'"
                ).fetchone()[0] == 2
                assert connection.execute(
                    "SELECT COUNT(*) FROM users WHERE email='otp-candidate-pg@test.example' AND verified=0"
                ).fetchone()[0] == 1
                otp_user_id = connection.execute(
                    "SELECT id FROM users WHERE email='otp-candidate-pg@test.example'"
                ).fetchone()[0]
                volunteer_user_id = connection.execute(
                    "SELECT id FROM users WHERE email='new-volunteer-pg@test.example'"
                ).fetchone()[0]
                assert otp_user_id > 4 and volunteer_user_id > otp_user_id

            print(
                'PASS: PostgreSQL migration, sequence-generated signup, admin/candidate login, '
                'candidate signup without email, volunteer OTP acceptance race, RBAC, event creation, '
                'duplicate/concurrent registrations, rollback, and restart persistence.'
            )
finally:
    try:
        from backend import database
        if database._pool is not None:
            database._pool.close()
            database._pool = None
            database._pool_url = None
    except ImportError:
        pass
    with psycopg.connect(test_url, autocommit=True) as admin_connection:
        admin_connection.execute(
            sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema))
        )
