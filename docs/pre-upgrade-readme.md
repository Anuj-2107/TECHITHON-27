# Atharva University / TECHITHON — Source-backed event portal

This release is an **in-place upgrade of the supplied `TEST_FINAL(1).zip`**, not a rebuild and not a copy of Test Vol 4. The original UI, role-management dashboards, campus photo gallery, games, QR passes, notification tools and access-recovery features are retained. New event publication, SEO and source review modules share the existing SQLite database.

## Latest polish release

- Campus uses a responsive split hero with a credited campus photograph and a decorative fallback; no repeated university logo. Its gallery heading now uses the full width.
- One professional email/password login for all roles, with password visibility and recovery controls. The authenticated server role determines the destination; permissions remain server-enforced.
- Official university updates appear on Home, Events, Arena, Schedule and Academics. The Python service retrieves the main university site, events, notices, sports and Project Friday pages. Pages are refreshed on request, with a five-minute in-memory cache and explicit stale/unavailable states. Registration decisions still use verified catalogue records. It never converts a gallery/news item into an open competition automatically.
- TECH GUIDE is extractive retrieval from official HTML pages, not a trained model or a canned answer database. It looks for relevant passages and related official links, displays sources and retrieval timestamps, and reports missing information. It has no predefined factual fallback. It does not read PDFs, password-protected pages or JavaScript-only content, and cannot guarantee that the official site publishes every event or syllabus.
- Direct official website requests from the test environment failed. Parsing, ranking, caching and failure handling were tested with test-only HTML fixtures; successful live remote retrieval must be tested on your own network. Browser navigation was also blocked by the environment. Local HTTP authentication and catalogue tests passed.
- CSS is separated into base, motion, refinements, campus, account, gallery, catalogue and polish modules, in the same cascade order. The HTML shell is indented, JavaScript is formatted, and obsolete 3D CSS and unused canned chatbot code were removed. Large existing template literals remain to preserve behaviour.

## Quick start (Windows)

1. Extract the ZIP into a new folder. Stop the old Python server (`Ctrl+C`).
2. Open the `TEST_FINAL` folder containing `preview.py`.
3. Double-click `START_WINDOWS.bat`, or run `python preview.py` from that folder.
4. Open the exact address shown in the terminal. Do **not** open the HTML file directly or use VS Code Live Server.
5. Use the single **Sign in** form; the server detects the account role. Local presentation accounts are created at startup, unless deployment configuration disables them:

| Role | Email | Password |
|---|---|---|
| Admin | admin@example.invalid | Admin@12345 |
| Candidate | participant@example.invalid | Participant@123 |
| Council | council@example.invalid | Council@123 |

These are for **local testing only**. Never publish them. An existing administrator can keep their own real credentials by following the data migration steps below. The initial demo council account is assigned to the website development event on a fresh database; it may retain previous assignments if the original database is restored.

## Keep your original administrator, accounts and data

The supplied ZIP contained a configured `.env` and a SQLite database with existing account information. For privacy and secure distribution, this source ZIP excludes both private files. The original archive is unchanged.

To keep your exact records:

1. Stop both the old and new server. Back up the old project folder.
2. From your original `TEST_FINAL(1).zip` or its extracted folder, copy `instance/techithon.db` to the **new** `TEST_FINAL/instance/techithon.db`. If there is a SQLite `-wal` or `-shm` file, stop the old server and make a proper SQLite backup first, rather than copying an active database. Do not overwrite new registrations accidentally.
3. If you configured email or your own admin through environment variables, copy your private `.env` to the new project root. Keep it on your computer; don't publish it or paste its secrets into source files. For a clean start instead, copy `.env.example` to `.env` and configure locally.
4. Start the new app. The additive catalogue migration archives the original eight sample event IDs, adds the ten sourced listings, and preserves existing users, assignments, registrations, passes and scores. Historical records remain visible in admin/council records and the passport. The old sample events cannot accept new registrations.

The actual database copy from the supplied ZIP was tested for migration twice; account hashes, roles, registration rows and score rows were preserved. SQLite integrity and foreign-key checks passed.

To create a new real administrator securely from the terminal, run `python -m scripts.configure_admin` (or `python -m scripts.configure_admin`). Existing admin accounts retain their existing password; see the command's help for its supported options.

## Event catalogue and source policy

The event records are stored in `data/events.json`. Initial source review: **7 December 2026**. The committee announcement supplied by the student is the basis for the website development competition (registration 3–9 December; presentation 11 December). The exact closing time was not provided: the portal treats 9 December as inclusive, ending that day in IST. The supplied Google Form could not be opened during review; this is **not** a live confirmation that it still accepts submissions. The organiser's Unstop listing confirms LogiTHON on 12–13 December and registration closed on 30 November at 11:59 PM IST. Its separate hackathon is not presented as part of TECHITHON.

The eight January listings come from CollegeEvent, not an independently verified university announcement. They are labelled **Awaiting official verification**. The catalogue does not invent official deadlines, contacts, fees, prizes, room allocations or TECHITHON membership. The complete TECHITHON'27 programme is not verified. Do not use third-party dates without confirming them with organisers.

- The server calculates registration availability from timezone-aware published deadlines on every request; browser status refreshes every 30 seconds on event-related pages.
- External events use the organiser's form, never a fake local registration or QR pass. An existing local registration retains its pass and history.
- For newly approved local registrations: Admin → Events & Campus → Create event; then use **Event dates & registration** to enter source, date, start/end times, verification, mode `internal` and clear the archive flag. New records initially remain unpublished. The existing event details editor controls team size, description and venue information.
- Status is server-enforced. Direct API attempts to register for a closed, unverified, archived or external event are rejected.
- Dates, event cards, schedule, registration and event locator use the managed catalogue. TECH GUIDE now reads the official university website independently. Existing game scores are recreational, not official competition results.

### Source monitoring (real-time status versus actual source changes)

Run the following from the project folder to compare known official and organiser pages:

```bash
python -m scripts.check_event_sources
```

To check periodically while a separate terminal remains open:

```bash
python -m scripts.check_event_sources --watch --minutes 60
```

Or schedule the one-shot command in Windows Task Scheduler / cron. Review the result in Admin → Events & Campus → Event dates & registration → Source monitor. The worker stores a snapshot fingerprint, timestamp, availability and a persistent review flag. A network failure does not silently overwrite event dates. On the first check it records a baseline. A changed page must be reviewed manually; after comparing the source, save the verified event settings. The original sources may block automated access or modify page content for unrelated reasons, so a hash change does **not** prove an event schedule changed. No reliable official live event API was available and official university event/notification pages could not be opened during this research. Automatic importing of new competitions, exact times or cancellation announcements is not implemented. Monitor only known public sources; the committee-supplied form is linked, not scraped.

## SEO

- `/` — original interactive homepage with server-rendered event summaries and real links for crawlers/no-JavaScript visitors.
- `/events` — public, crawlable directory.
- `/events/<event-id>` — unique title, description, source-backed date, canonical URL and event content.
- `/sitemap.xml` — homepage, event directory, verified event URLs only.
- `/robots.txt` — local previews disallow crawling. Public deployment includes sitemap reference.
- Confirmed source-backed event detail pages receive Event JSON-LD. Unverified event detail pages have `noindex` and no Event structured data.

Set `TECH_PUBLIC_URL=https://your-real-domain.example` in `.env` at deployment (replace with the actual HTTPS origin). Do not leave this example domain in production. Canonical URLs are based on this configured origin, not arbitrary incoming Host headers. SEO improvements do not guarantee ranking or indexing. Submit the production sitemap to Google Search Console after deployment.

## File structure

```text
TEST_FINAL/
  app.py                       # Flask entry point (public hosting)
  preview.py                   # Dependency-free local server
  START_WINDOWS.bat            # Windows launcher
  requirements.txt
  .env.example                 # Configuration template; no private secrets
  backend/
    core.py                    # Shared SQLite/API and authentication orchestration
    catalog.py                 # Event sources, date logic and admin publication
    seo.py                     # Crawlable HTML, sitemap, robots, schema
    rbac.py                    # User roles and event assignment permissions
    access360.py               # Invitation, password reset and campus records
    upgrade.py                 # Notifications, academics and participant services
  data/
    events.json                # Ten source-backed event records
    legacy_events.json         # Archived sample IDs for backwards compatibility
    site.json                  # University/campus and site configuration
    academic.json              # Academic knowledge base
    campus_photos.json          # Credited campus image references
  static/
    css/                       # Original visual styles + event catalogue styles
    js/                        # Router, catalogue, games, role and campus modules
    images/                    # University branding and event illustrations
  templates/index.html         # Shared interactive website shell
  scripts/                     # Admin setup, notifications, photo download, source checks
  instance/                    # Local SQLite database created on startup
  tests/                       # Maintained regression tests
  docs/                        # Architecture, sources, test notes, legacy references
  vendor/                      # Bundled licensed QR encoder (unchanged)
```

Small root-level utility launchers remain for compatibility with older commands. Their implementations are under `scripts/`. No virtual environment, caches, bytecode, personal database or private `.env` is packaged. Existing Python/JS/CSS files are formatted for readability, with descriptive module and important logic comments. Dense template literals remain where necessary to preserve rendering. See `docs/architecture.md` for module flow.

## Email and WhatsApp

Copy `.env.example` to `.env`; set your actual SMTP host, port, username, application password and sender address. Set `TECH_REQUIRE_VERIFY=1` if you require registration verification (public deployment enforces it). For public use configure a valid HTTPS `TECH_PUBLIC_URL`. Use `python -m scripts.send_access_mail` and `python -m scripts.send_notifications` for queued delivery. Set WhatsApp Business credentials only after obtaining an approved provider template and recipient consent. TECH GUIDE no longer uses the old optional AI configuration or the prewritten academic/event answer system. Live email/WhatsApp provider delivery has not been tested in this environment.

For campus photography, `python -m scripts.download_campus_photos` can cache the existing credited image references when their servers are accessible. The original photo gallery and fallbacks remain available; exact current indoor locations still require organiser verification.

## Deployment

Use the Flask application rather than `preview.py` on a public server. Install `pip install -r requirements.txt`. Use a production WSGI server, HTTPS, a strong random `SECRET_KEY`, persistent SQLite storage/backups, `TECH_HTTPS=1`, `TECH_DISABLE_DEMO=1`, `TECH_PUBLIC_URL` and the real admin/email settings. Do not serve `.env` or SQLite files. Review the security configuration and test before public use. Multiple high-traffic workers may require moving SQLite to a server database; no database engine change is made here.

## Test commands

```bash
python tests/check_catalogue.py
python tests/check_source_monitor.py
python tests/check_migration.py
python tests/check_vol3_http.py
node tests/check_frontend.js
node tests/check_levels.js
```

Tests use temporary databases; Node is only needed for frontend/game-logic tests, not the local website. See `docs/testing.md`. Historical tests that intentionally assume the old sample events are public were retained in `docs/legacy-tests/` as non-executable reference files, not presented as current passing tests.

## Sources

See `docs/event-sources.md` for the exact source URLs, scope and verification limits. The old README is preserved as historical documentation, not current instructions.
