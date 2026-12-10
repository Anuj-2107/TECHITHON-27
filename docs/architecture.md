# Architecture and maintenance guide

## Request and data flow

```text
Browser (HTML/CSS/vanilla JS)
      | same-origin HTTP /api/*, HttpOnly session cookie
      v
preview.py (local) or app.py (Flask)
      |
backend/core.py  -> SQLite connection + request lock + authenticated user
      |-- catalog.py     -> publication, IST registration window, source checks
      |-- rbac.py        -> admin/council/ownership permissions
      |-- access360.py   -> invitation, verification, reset, campus records
      |-- upgrade.py     -> notifications and academic reference
      `-- core services  -> registrations, QR, scores, guide, session

Public /events and /sitemap.xml -> backend/seo.py -> same catalogue
Source-monitor worker -> source_checks -> admin review -> catalogue overrides
```

`catalog.py` is the single server-side decision point for registration availability. `static/js/catalogue.js` renders the returned status; never use a client-only check to permit registrations. The admin publication form is in the existing Events & Campus tab. `static/js/app.js` retains the router and original registration workflow. `static/js/games.js` and `progressive-games.js` retain the game logic. CSS keeps existing design declarations and adds a small `catalogue.css` module.

## SQLite migration

`event_catalog` retains existing event IDs and stores event payloads. `event_overrides` retains admin changes and adds event provenance, individual dates, registration timestamps, visibility and verification. `catalogue_migrations` ensures the initial sample-event archive + seed migration executes once. `source_checks` tracks URL, fingerprint, status, last check, review note and persistent pending-review flag. Existing users, registrations, assignments, announcements, access links, game scores and foreign-key triggers are retained. Archive is reversible from the admin catalogue; it does not delete registrations or revoke permissions. To publish an internal event, verify its details and source; backend verifies opening and closing timestamps, local mode and team size.

## Maintenance rules

- Edit through admin for live data; JSON seeds only apply on a new catalogue migration.
- Treat `data/legacy_events.json` as historical fixture data, not the current programme.
- Retain source provenance. Missing dates/fees/prizes are unknown, not zero or guessed.
- Add source URLs to the trusted allowlist in `scripts/check_event_sources.py` only after verifying them. Do not fetch arbitrary browser-submitted URLs on the server.
- Keep login/role changes in the existing RBAC backend; do not trust frontend state for authorization.
- Keep credentials and database backups outside version control. The supplied archive was the base; old configuration/data can be restored by the documented process.

## Latest UI and official-source retrieval

`backend/official.py` fetches allowlisted official HTML using bounded parallel requests. Public `/api/official-updates` and `/api/assistant` are handled before the SQLite request lock, so a slow upstream site does not block account operations. The five-minute in-memory cache contains only fetched pages. `static/js/official.js` mounts the feed and cleans up its refresh interval on navigation. `auth()` in app.js renders a single form; the existing `/api/me` session supplies the role. `campusPage()` in access360.js renders the split hero. CSS files load in cascade order: style, motion, refinements, campus, account, gallery, catalogue, polish. The old deterministic guide is not an answer fallback. Managed catalogue dates still require administrator review.
