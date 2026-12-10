> Historical release notes — superseded by invitation-guide.md. Direct promotion and manual activation are no longer available.

# Volunteer appointment, authentication and communication upgrade

## Start here

This is an in-place upgrade of the supplied Techithon.zip. The included private SQLite database retains the uploaded administrator account and password hash. Existing sessions are invalidated once for this delivered copy. Do not share the private archive or database publicly; keep a separate sanitized deployment copy. Stop old servers before running `python preview.py` or `START_WINDOWS.bat`. Use the exact local URL printed in the terminal. Sign in with your existing administrator email/password. No role picker is used.

If you need to reset the administrator password or add an administrator, run `python -m scripts.configure_admin` in this folder. Local administrator creation accepts 6–128 characters; production setup requires 12–128. Hidden password entry is normal; for local setup only, `python -m scripts.configure_admin --show-password` explicitly enables visible entry (avoid shoulder surfing and clear the terminal). Existing shorter valid passwords can still authenticate; rotate weak passwords before deployment. This script is a trusted server-side operation. Public signup cannot create administrator accounts.

## Appoint volunteers

Open Admin → Users & Council → Appoint a volunteer. Enter name, email, contact number and one or more events. Indian mobile numbers are normalized to +91. A verified existing account keeps its password and receives additional event permissions. A new or unverified account receives a single-use invitation valid for 24 hours; Normal mode requires SMTP for unverified volunteers and never returns their activation link to the dashboard. Only the explicitly selected local test mode without SMTP offers a manual activation link for a private demonstration; it cannot prove mailbox ownership. For production, configure SMTP and the public HTTPS origin. Invites can be reissued by appointing the same unverified account again. No volunteer passwords are generated or displayed in the dashboard. Event-team contact details are private staff records and are not automatically published publicly. Existing public event coordinator information remains editable separately. Admins can use the original user management controls to revoke individual assignments or demote a council member.

Volunteers cannot access unassigned participant records or alter event details. They may register for other open internal events but cannot register for events they manage. The existing events registered on external organiser forms do not provide participant records to this application without an authorised import/integration.

## Communication

Admin → Announcements & Invites and Council workspace include Event communication centre. Everyone on the event staff can read general event announcements across events. Only assigned staff can send a team message or organiser report for a particular event. Team messages are visible to the assigned team and administrators; organiser-only messages are visible to administrators and their sender while assigned. Revocation immediately removes access. Publishing participant announcements remains separate and queues opted-in external email/WhatsApp delivery. Do not include confidential participant data in announcements. Use the organiser-only channel for private reports.

## Email verification

Normal startup requires OTP for new public candidates. Copy `.env.example` to `.env` and configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM`, `SMTP_USER`, `SMTP_PASSWORD`. Use an app password or service credential, never your normal email password. `TECH_REQUIRE_VERIFY=1` remains the default. The local-only `python preview.py --local-test` explicitly skips email verification for candidate testing when SMTP is not available; it is not a public deployment setting. Local preview links only work on that machine unless hosted. For production set `TECH_HTTPS=1`, `TECH_DISABLE_DEMO=1`, `TECH_PUBLIC_URL=https://your-domain`, and a strong `SECRET_KEY`. Use Flask behind HTTPS with persistent storage. Never distribute private database, credentials or demo accounts.

## Chatbot

TECH GUIDE prioritizes official website evidence and approved public event records. If no relevant official evidence is available, it ranks content from our own website's public academic catalogue, campus records/gallery, history, university contacts and arena descriptions. Cached official records retain retrieval timestamps. Optional Gemini configuration (`GEMINI_API_KEY`, `GEMINI_MODEL`) enables source-grounded summaries and general-knowledge answers when no source evidence exists; those answers are labelled AI-generated and not university-verified. Without it, relevant passages and event records are displayed, or the assistant reports when no answer is available. Sources are labelled. It does not read accounts, private participant records, team messages or emails. External source and AI delivery remain dependent on connectivity and credentials.

## Verification

Real HTTP tests used separate cookie sessions and disposable SQLite databases. `tests/check_appointments_http.py` exercises six-character admin login, public signup role isolation, invitation activation/replay prevention, multiple volunteers, cross-event denial, registration, attendance, private organiser reports, public staff announcements and role revocation. `tests/check_chat_fallback.py` verifies fallback from actual public site data. The existing catalogue, migration, OTP, frontend template, chess and maze/typing checks also passed. Chromium local navigation returned `ERR_BLOCKED_BY_ADMINISTRATOR`; full browser layout and interaction tests are not certified. Flask is not installed in the test environment; HTTP testing used the bundled Python preview. Live SMTP/Gemini were not tested. OTP mail uses simulated transport in tests.
