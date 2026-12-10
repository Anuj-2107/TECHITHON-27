# Verification report

Status: **BLOCKED for verified production use** (source preparation complete; mandatory live integration not demonstrated).

## Executed

- `python run_tests.py`: 18 successful script executions (15 Python scripts, a second Brevo lifecycle variant, two Node scripts). Isolated databases, real local HTTP via preview server, simulated SMTP/Brevo, no real email. See TEST_EXECUTION.log for output.
- `python -m compileall -q ...` and `node --check` for application JavaScript: passed syntax checks.
- Original SQLite read-only inspection: 26 tables, 69 rows; integrity check and foreign-key checks clean. Source unchanged; not included in source archive.
- Render YAML parsed; configuration and official requirements reviewed. No resources provisioned.

Covered: signup without mail, passwords and confirmation, admin/candidate/volunteer roles, pending denial, OTP wrong email/code/expiry/attempt limits/replay/resend, scoped access, old unverified password/session invalidation, revoke, public contacts, simulated mail errors, PostgreSQL SQL translation and pool-open contract, migration preflight, canonical origin simulation, SQLite persistence, validated poster uploads, events and deadlines, source fallback, templates, games. These do not prove live production PostgreSQL or WSGI compatibility.

## Blocked or not executed

| Test | Status / reason |
|---|---|
| Actual PostgreSQL import and concurrency | BLOCKED: no PostgreSQL server/driver available; `python tests/check_postgres_integration.py` explicitly skipped without TEST_DATABASE_URL. |
| Flask WSGI and Render-origin suite | BLOCKED: Flask unavailable; the regression runner skipped both scripts. |
| Gunicorn/Linux production service startup | BLOCKED: Gunicorn unavailable. Dependency installation attempted; environment could not obtain packages. |
| Browser desktop/mobile | BLOCKED: Playwright attempted navigation; Chromium returned ERR_BLOCKED_BY_ADMINISTRATOR. Template/JS tests are not visual tests. |
| Live Brevo API and actual inbox/OTP delivery | NOT RUN: no authorized live service configuration used. Simulated provider tests passed. |
| Live Gemini generation | NOT RUN: no authorized live service configuration used. Existing retrieval fallback tests passed. |
| Actual Render deployment | NOT RUN: account access and live infrastructure unavailable; no service created. |

## Next verification commands

`python -m pip install -r requirements.txt`, `python run_tests.py` (confirm WSGI tests actually run), set `TEST_DATABASE_URL` to an authorized disposable database and execute `python tests/check_postgres_integration.py`. Follow DEPLOYMENT_GUIDE.md and POST_DEPLOYMENT_CHECKLIST.md. Do not treat a skipped test as passed. No claim of zero future errors is made.
