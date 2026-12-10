# TECHITHON'27 — Test Vol 3 (RBAC + campus photo gallery)

This release is an in-place upgrade of Test Vol 2. It keeps the existing HTML/CSS/vanilla JavaScript interface, SQLite, shared Python application core, Flask entrypoint and loopback-only dependency-free preview. Existing festival content, schedules, games, QR passes, passport, notifications, chatbot, event editor, presentation mode, invitations and password visibility are retained.

## Quick start (local Windows presentation)

1. Stop any earlier server using Ctrl+C. Extract the archive to a new folder. Open the `TEST_FINAL` folder containing `preview.py`.
2. Double-click `START_WINDOWS.bat`, or use `python preview.py` (Python 3.10+). The batch file opens a browser on the actual server port; if 5000 is occupied it chooses a free loopback port. Keep the terminal open. Do not use VS Code Live Server or open index.html directly.
3. Open the exact URL printed by the terminal, then Ctrl+Shift+R. Use `/api/health` on that same origin to check for JSON `status: ok`. If requests fail, check the terminal. The server reports JSON errors for database/API failures and the UI distinguishes network and non-JSON responses from invalid credentials. The specific failure on your machine cannot be diagnosed without its browser Network tab or terminal output.
4. Click Login (Any account). The server reads the actual database role, not a role supplied by the browser. Optional role-specific login routes remain.

Local presentation accounts are provisioned only by the loopback preview (or explicitly opted-in Flask local run). Their known passwords are reset on preview startup; existing assignments and roles are preserved. These are not production credentials.

| Account | Email | Password |
|---|---|---|
| Admin | admin@example.invalid | Admin@12345 |
| Candidate | participant@example.invalid | Participant@123 |
| Council | council@example.invalid | Council@123 |

Fresh council account has Robo Race. Create a different candidate through public signup to test promotion. Reserved addresses cannot be used for new signup. If demo roles were modified, use Any account to route correctly. Do not use these accounts or the preview server publicly.

## Real administrator and user management

Stop the server and run `python -m scripts.configure_admin` in this folder. Enter your own real email, name and a strong unique password (12–128 characters, entered without echo). This trusted server-terminal operation creates or resets an admin; it will not overwrite a non-admin account. Log in using Any account or Admin login. To disable reserved demo logins, set `TECH_DISABLE_DEMO=1` in `.env`; do not publish the test database. In this configuration email verification is required for real candidates.

Admin console automatically loads registrations. Open **Manage registered users**, search by name/email, choose **Manage access**, select one or more events, and click **Promote / save assignments**. This changes the stored role and replaces the assignment list. Existing password, registrations and scores remain intact. Promotion ends the previous candidate session; the same email/password now signs into the council dashboard automatically. Council staff can view registrations, check in attendees, set registration status, publish updates and edit permitted details of only their assigned events. A council member cannot grant roles or access another event. Admin can reassign, deactivate/reactivate or **Revoke council role**; demotion removes all assignments and invalidates the previous session. Council access is checked on every protected operation. Admin accounts are managed through the server terminal, not public signup or role promotion. Invitation-based onboarding remains available for new volunteers who have not signed up yet.

Admin can create and edit events, manage registrations and view analytics. Candidate passport includes registered-event status, passes, profile editing and notifications. Rejected/pending registrations do not receive QR passes. All changes are stored in SQLite. The festival programme remains the user-requested planned 12 December 2026, 09:00–17:00 IST schedule; confirm the organiser's actual event details, locations, contact information, and permission to publish before accepting real registrations. Fictional council contacts use non-dialable sample numbers and `.invalid` addresses.

## Architecture and database migration

- `core.py`: shared business logic and data, salted PBKDF2-HMAC-SHA256 password hashing (600,000 iterations), credential validation, random sessions whose SHA-256 hashes are stored in the DB, 12-hour session expiration, single current login per user, account-level failed-login throttling, logout and existing registration/game APIs.
- `rbac.py`: additive migration, role/assignment management, profile and registration status, event creation, council-scoped event editing and central admin/council API checks.
- `upgrade.py` / `access360.py`: existing notifications, council operations, academic answers, invitation/verification/recovery, campus facility records. The legacy admin-key bypass is removed. Existing sessions without an expiry are invalidated during migration.
- `preview.py` / `app.py`: HTTP handlers with HttpOnly, SameSite cookies; JSON and same-origin POST checks; safe API error messages. `preview.py` is strictly a local presentation server. Production Flask WSGI imports disable demo accounts.
- `static/js/app.js`, `upgrade.js`, `access360.js`, `rbac.js`: preserved router and templates, role-aware login, account controls, gallery, user/registration management, dashboard states.
- SQLite `instance/techithon.db` is created automatically. `users` retains `id,name,email,college,password,role` (participant is the stored Candidate role); adds `created_at` and `session_expires`. `assignments` retains its unique `(user_id,event_id)` key, adds `assigned_by` referencing users. `registrations` retains its unique `(user_id,event_id)` key and existing user FK, adds `registration_status` (confirmed/pending/rejected). `event_catalog` stores persistent event IDs, initial event data and creator FK; prior `event_overrides` remain in use. Existing registration/assignment event_id columns are enforced against the catalogue by SQLite triggers rather than destructive table rebuilds. Role and registration-status values are also constrained by triggers. `login_limits` stores account-level throttling records. SQLite foreign keys are enabled on each connection. Existing user, event and registration IDs are retained.

**To migrate your own data:** stop both servers, make a separate backup of your old `instance/techithon.db`, then copy the database into this extracted project's `instance` directory before launching. Preserve your real `.env` secrets privately (remove obsolete TECH_ADMIN_KEY). No private user database is included in the ZIP. The initial migration has been tested on a representative older database, not your personal machine's database. Do not delete the backup. Old sessions require fresh login.

## Email verification, reset and real invitations

Real email addresses may register locally. By default local signup does not require email verification; set `TECH_REQUIRE_VERIFY=1` to require it. For public deployment verification is required. Email verification, invitation and reset tokens are cryptographically random, single-use, hashed in the access-link table and expire after 1 hour (24 hours for invitations). Reset invalidates the current session. Delivery is queued in SQLite and performed by the worker; no SMTP credentials are bundled.

Copy `.env.example` to `.env`, then configure your provider:

```
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_FROM=your-authorised-sender@example.com
SMTP_USER=your-smtp-account
SMTP_PASSWORD=your-provider-app-password-or-secret
TECH_REQUIRE_VERIFY=1
```

Use the provider's actual settings and a STARTTLS-compatible SMTP service (port 587 is common). Never commit `.env` or share secrets. Run `python -m scripts.send_access_mail` to deliver pending verification, reset and invitation emails; run it periodically for automatic delivery. `python -m scripts.send_notifications` handles existing opt-in event notifications (email and WhatsApp). WhatsApp requires separately configured approved templates and business API credentials listed in `.env.example`. The workers are not an automatic live provider without configuration. Local default links point to `http://127.0.0.1:<port>`; they work only on the server computer. On other devices use your deployed HTTPS origin. Public URLs must be configured explicitly in `TECH_PUBLIC_URL`. SMTP delivery can work locally if the network and credentials allow it. Live provider delivery has not been tested in this build.

## Campus gallery

The 360-degree building schematic has been replaced by **Explore campus through real photographs** on the homepage and Campus page, with category filters, an image viewer, credited online photographs, and the existing event locator / documented facility records. The university's own site provides public campus information and a gallery; additional credited sources include the Sunil Rane educational development site and Shiksha's Atharva gallery. Original image downloads failed in the build environment. The gallery attempts a local file and then the credited remote photo; unavailable photos show a readable fallback and source link. Run `python -m scripts.download_campus_photos` on a network that can reach the image hosts to cache them locally, or place approved campus photographs under `static/images/campus` using names in `campus_photos.json`. Verify photos and permission to reproduce before public use. No fabricated indoor floor plan or room positions are shown.

## Flask and public deployment

Install dependencies in a virtual environment with `python -m pip install -r requirements.txt`. Local Flask alternative: run `python -m scripts.configure_admin` then `python app.py` (for local demo seed explicitly set `TECH_LOCAL_DEMO=1`). `preview.py` requires no Flask install and is the tested local runner. Production: use a production WSGI server (for example Gunicorn on Linux) behind HTTPS, not Flask's development server or preview.py. Store SQLite on a persistent volume, enable backups, restrict filesystem access, and initially use a single WSGI worker for the shared in-memory event cache and SQLite concurrency. Set `TECH_HTTPS=1`, `TECH_DISABLE_DEMO=1`, `TECH_REQUIRE_VERIFY=1`, `TECH_PUBLIC_URL=https://your-real-domain` (origin only), and `SECRET_KEY` generated securely with `python -c "import secrets; print(secrets.token_hex(32))"`. Configure SMTP and run email workers on a schedule. Example Linux invocation after installing gunicorn: `gunicorn --workers 1 --bind 127.0.0.1:8000 app:app`. Set reverse-proxy host/proto headers correctly and use HTTPS only; verify secure cookie behavior, external rate limits, privacy requirements, logs, backup/restore, and full security review before accepting real student information. The SQLite design remains appropriate for this project; capacity testing is needed before large-scale use. For optional chatbot AI, set `TECH_AI_URL`, `TECH_AI_MODEL`, `TECH_AI_KEY` to your supported HTTPS endpoint. No private user data is intentionally passed to the assistant's public festival guide.

## Tests run in this build

```
python tests/check_rbac_http.py
python tests/check_vol3_http.py
python tests/check_vol2.py
python tests/check_migration.py
python tests/check_vol1.py
node tests/check_frontend.js
node tests/check_levels.js
```

All commands above passed. The eight requested authentication workflows ran through actual HTTP requests and independent cookie jars on a temporary database. Additional tests covered role injection, duplicate registrations, ownership, legacy admin bypass rejection, multi-event reassignment, deactivation, QR generation, database integrity, invitation expiry/recovery/verification, old schema migration, frontend template rendering, chess logic, maze solvability and typing progression. Older version-specific test files may assume the removed admin key and are not the current test suite. Python and JavaScript syntax checks passed. Chromium navigation was blocked by the environment administrator (`ERR_BLOCKED_BY_ADMINISTRATOR`), so browser visual behavior, actual gallery image loading and real game input need local testing. Flask package is unavailable in the build environment; its source syntax was checked but its runtime was not executed. No live email, WhatsApp, AI, or production penetration/load test was performed. This is a competition build, not an audited production service.
