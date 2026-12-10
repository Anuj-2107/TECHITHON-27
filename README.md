# TECHITHON’27 — production preparation release

**Status: BLOCKED for verified production use.** PostgreSQL and Flask/Gunicorn integration, live Brevo delivery and Render smoke tests remain mandatory. See TEST_RESULTS.md. This is the corrected source package, not a deployed website.

## Start here

- Windows/local: extract this single folder, open it in VS Code, run `python -m pip install -r requirements.txt`, then `python -m scripts.configure_admin` for a fresh local administrator, and `python start_site.py`. Open the address printed by the launcher.
- Existing records: the original uploaded ZIP remains your private backup. Copy its `instance/techithon.db` into this project's `instance/` folder only for local use. It is deliberately not included in the distribution. Do not overwrite a live database.
- Run `python run_tests.py` for isolated regression tests. Install Node.js to include the JS tests.
- Render: follow DEPLOYMENT_GUIDE.md and MIGRATION_GUIDE.md before uploading real participant information.
- Email: use BREVO_SETUP.md and `python check_config.py --smtp`. `python check_config.py --send-test` asks before sending one actual email to the configured sender. API acceptance is not inbox delivery.

## Workflows

Candidates register with name, email, phone and password confirmation, without email OTP. Admin → Events & campus creates/edits events and persists uploaded posters in the database. Admin → Volunteers sends a single-use invitation link and a six-digit OTP to the approved mailbox. Accept via link or choose Accept volunteer invitation on the login page. No new privileges until verified acceptance and secure credentials. Pending contacts are hidden; accepted contacts are published after disclosure. Revocation removes management access and the corresponding contacts. Volunteers may manage only their assigned events. External registration forms do not automatically share their participant records with this website.

TECH GUIDE retains Gemini, RAG, conversation support and public source fallbacks. Configure a supported Gemini model and key to enable live generation. Unverified events remain hidden until reviewed.

## Security and production

The distribution contains no private .env or original SQLite database. Rotate previously exposed administrator passwords and Brevo keys. Preserve the original database outside Git. Set a persistent random SECRET_KEY, DATABASE_URL and Brevo credentials in Render, not source. Production uses PostgreSQL and a canonical HTTPS URL supplied by Render; no Cloudflare or Windows scripts are needed. See SECURITY_REPORT.md, ENVIRONMENT_VARIABLES.md and POST_DEPLOYMENT_CHECKLIST.md.

Older docs/ release notes are historical; use root-level current guides for startup and deployment.
