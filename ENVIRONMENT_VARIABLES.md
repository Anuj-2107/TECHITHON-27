# Environment variables

| Key | Production setting |
|---|---|
| DATABASE_URL | Required PostgreSQL connection string; use private internal URL on Render where appropriate. |
| SECRET_KEY | Required persistent random secret, minimum 32 characters; use 64 random hex characters. |
| RENDER_EXTERNAL_URL | Supplied by Render; do not invent a value. |
| TECH_PUBLIC_URL | Optional validated custom HTTPS origin; unset for Render default. |
| TECH_HTTPS | 1 (automatically enforced on Render). |
| TECH_DISABLE_DEMO | 1. |
| TECH_LOCAL_DEMO | 0. |
| TECH_REQUIRE_VERIFY | 1; legacy flag, candidate signup never requires OTP. |
| TECH_REQUIRE_PUBLIC_INVITES | 1; real invitations require public HTTPS. |
| ADMIN_EMAIL / ADMIN_PASSWORD | Fresh installation only; strong password minimum 12 characters. Existing migrated admin retained. |
| ADMIN_NAME | Optional name for newly seeded admin. |
| MAIL_PROVIDER | brevo. |
| BREVO_API_KEY / MAIL_FROM | Required for invitations; not required for candidate registration or startup. |
| AI_PROVIDER | gemini. |
| GEMINI_API_KEY / GEMINI_MODEL | Optional; set supported provider model, otherwise retrieval fallback. |
| GEMINI_EMBEDDING_MODEL | Optional embedding model. |
| PORT | Supplied by Render. |
| WEB_CONCURRENCY | Optional Gunicorn workers; start with one for small plans. |

TECH_MAIL_UNAVAILABLE is a local launcher flag, not required on Render. SMTP variables are only for optional local mail testing. .env.example contains placeholders; production ignores local .env and uses injected environment. Poster storage uses the database, not another cloud account. Never commit secrets.
