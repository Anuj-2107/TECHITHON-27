# Test report

Executed on the exact supplied project after updates (isolated temporary SQLite databases unless stated):

- `check_catalogue.py`: passed deadline boundaries, ten records/two confirmed/eight unverified, archived sample isolation, event guide, closed/unverified/external/archived API rejection, local registration and QR pass, duplicate prevention, promotion, council assignment denial, demotion, logout, server-rendered HTML, sitemap, robots, structured data and 404.
- `check_source_monitor.py`: passed baseline/change/outage and pending review persistence using mocked responses. Actual remote page monitoring not tested in this environment.
- `check_migration.py`: passed migration and preservation of historical password hash, registration, score, SQLite constraints.
- Separate migration test on a private copy of the supplied SQLite database: passed repeat startup, existing user/hash/role, registration and score equality, integrity and foreign-key checks.
- `check_vol3_http.py`: passed all three login roles and cookie/session logout, incorrect password/role, campus API.
- `check_frontend.js`: passed existing frontend template checks, source-backed event detail and registration status templates, schedule, login/password toggle, campus gallery and recovery UI, chess board and checkmate.
- `check_levels.js`: passed 240 generated maze solvability tests and typing level progression.
- Python compile checks and Node syntax checks passed. Reformatted Python ASTs were compared for semantic equivalence; CSS declarations/rules were fingerprinted before/after formatting. Frontend smoke tests repeated after formatting.
- Browser test attempted with installed Chromium + Playwright: navigation to local Python URL blocked with `ERR_BLOCKED_BY_ADMINISTRATOR`. Full visual, click and animation verification must be performed on the user's computer. Flask runtime dependency unavailable here; the dependency-free preview was tested over actual HTTP. Real email/WhatsApp/AI and external photo loading require local verification.

Previous tests with obsolete assumptions (sample competitions active, older admin-key flows) are retained as historical references in `legacy-tests/`, not counted as passed in this release. Run the maintained test commands in README.

## Latest polish verification

Passed: `python tests/check_official.py` (mocked official HTML, safe source allowlist, relevance, caching, stale/unavailable), `node tests/check_frontend.js`, `node tests/check_levels.js`, `python tests/check_migration.py`, `python tests/check_vol3_http.py` (three role logins without role field), `python tests/check_catalogue.py`. Real network attempt returned no accessible official pages. Chromium navigation returned `ERR_BLOCKED_BY_ADMINISTRATOR`; desktop/mobile visual checks remain manual. Flask not installed in this environment; preview HTTP server tested.
