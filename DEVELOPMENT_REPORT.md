# Development audit summary

| Priority / defect found | Correction | Verification |
|---|---|---|
| P0 PostgreSQL pool created closed | Open pool explicitly, strengthen database selection and schema lock; convert additional SQL operations | Adapter/pool fixture passed; actual PostgreSQL blocked |
| P0 Candidate signup still triggered OTP with configured mail | Removed signup mail dependency, validated phone and password confirmation | Isolated HTTP passed |
| P0 HTML invitation omitted code | Include OTP and readable canonical URL in both MIME forms; standalone acceptance option | Payload and invitation lifecycle fixtures passed |
| P0 stale public URL / inconsistent readiness | Central validated origin, Render auto-detection, safe redirect/health handling, shared mail readiness | Preview HTTP/origin fixture passed; WSGI pending |
| P0 pre-registered unverified email privilege risk | Fresh credentials on verified acceptance, invalidate sessions; locking and keyed OTP | Isolated lifecycle passed |
| P0 private data in input package | Exclude private DB/.env; preserve original; migration backup and credential invalidation | Read-only SQLite integrity and migration preflight passed |
| P1 unclear Brevo 401 / failures | Safe classified error messages, administrator diagnostics/test mail, verified local config recovery | Simulated transport tests passed; live pending |
| P1 poster uploads lost on ephemeral disk | Store validated, normalized images in database; restrict upload and visibility | Poster fixture passed on SQLite |
| P1 Render commands/configuration | Correct Python runtime, Blueprint and fail-closed DB initialization; no paid provisioning | YAML/syntax reviewed; live pending |
| P1 old raw reset queue | Stop persisting raw reset secrets and retire old queued links | Syntax checked; regression output in TEST_EXECUTION.log |

Major files: backend/database.py, core.py, config.py, access360.py, volunteers.py, otp.py, assistant.py, migrate_db.py, db_init.py, posters.py; app.py, preview.py; frontend templates/JS/CSS; start_site.py, check_config.py, render.yaml, gunicorn.conf.py, requirements.txt, .env.example, scripts and tests. Existing design and source-backed chatbot retained; not a full visual redesign or independently verified live model upgrade. See TEST_RESULTS.md and SECURITY_REPORT.md for remaining gates. No production deployment performed.
