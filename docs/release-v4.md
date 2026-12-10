# Release v4 verification, 8 December 2026

## Fixed root causes
- The supplied .env contained a stale, temporary Cloudflare URL. New Windows launchers override old process and file public settings together. One actual tunnel URL is shared by trusted-host/origin checks and invitation links; localhost mode explicitly clears it. No guessing from browser headers.
- Environment loader tolerates UTF-8 BOM and duplicate keys with last value winning, while launchers provide an explicit environment. Public mode uses a strong secret and HTTPS cookie flags. Both server paths use the same strict configured-origin validator. Waitress dependency now declared.
- Pending invitations store their issuing origin; a changed origin expires previous pending links, requiring resend. Email setup errors identify SMTP vs URL rather than one generic error. Mail transport failures log exception class only.
- Coordinator contact records come from the accepted invitation, not arbitrary profile changes. Public listing, detail and council views show active accepted contacts; revocation removes them. Eight unverified third-party listings are hidden from public views but retained in the admin catalogue. New draft selection opens publication settings automatically.

## Tests actually executed successfully
- Python compilation and JS syntax checks.
- check_public_proxy.py: real HTTP to preview server with Cloudflare-style Host/Origin, Secure/HttpOnly cookies, cross-site and bad-host denial, exact email acceptance, pending hidden, public contact, new origin expiry/resend, immediate revocation.
- check_invitation_lifecycle.py: independent HTTP sessions, invitation-only grants, existing/new account, cancellation, expiry, replay, delivery failure, multiple assignment and revocation.
- check_professional.py: OTP, candidate registration, attendance, scoped announcements, roles and assistant.
- check_catalogue.py: publication visibility, dates, new event, QR, registration, SEO.
- check_chat_fallback.py, check_migration.py, check_vol3_http.py, check_frontend.js, check_levels.js.

## Limits
No live Gmail, Cloudflare, Windows or complete browser validation was possible from this environment. Flask and Waitress are not installed in the build environment and the package index was unreachable, so the actual Flask/Waitress integration test could not be executed here; the provided check_wsgi.py is for use after dependency installation. Preview HTTP tests exercise the same origin validator and business logic, not actual Cloudflare infrastructure. No claim of guaranteed error-free operation. SMTP password and prior secret from the input were deliberately excluded; copy your private .env locally. The original database is preserved, with old sessions invalidated. Keep it private. Real data from an external registration platform is not available without authorised integration.
