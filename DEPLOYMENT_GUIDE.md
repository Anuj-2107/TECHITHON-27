# Render deployment guide

**Gate:** Actual PostgreSQL integration and Flask/Gunicorn must pass before deploying participant data. Use a test service and disposable test data first. No resources were provisioned by the developer.

## 1. Prepare on Windows

Extract this ZIP, open the containing folder in VS Code and run in PowerShell:

```powershell
python -m pip install -r requirements.txt
python run_tests.py
```

Node is required for JavaScript tests. Use a disposable PostgreSQL database (not your final database) for the integration suite; set `TEST_DATABASE_URL` privately to its exact external connection URL and run `python tests/check_postgres_integration.py`. A SKIP is not a pass. The suite creates and removes its own temporary schema; use a user permitted to create schemas. Use a Linux test environment for Gunicorn. Do not put connection strings in your source or share screenshots of them.

## 2. Create the database and migrate

In https://dashboard.render.com/ choose New → Postgres. Select the same region you will use for the web service (Singapore if available and appropriate). Review the cost and expiration before choosing a plan. The free database is temporary (30 days as documented at review); use a durable plan/provider for long-term festival records. No paid provisioning is implied by this guide.

Create the target database before creating the web service. Keep the target empty. Stop writes to the old SQLite database. Keep your original ZIP and extract its database to a private location. Use the database's **External Database URL** for migration from your computer; follow MIGRATION_GUIDE.md for exact commands and verification. Do not start a fresh web service that seeds an admin before migrating. For an empty installation without old records, skip migration and configure a new administrator in Step 4.

## 3. Upload source to GitHub

Create a private empty repository, then in the extracted project directory:

```powershell
git init
git add .
git status
git diff --cached --name-only
```

Check that no private databases, .env, credentials or participant records are staged. Only then:

```powershell
git commit -m "TECHITHON production preparation"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPOSITORY.git
git push -u origin main
```

If a remote already exists, inspect it before changing it. If Git is missing, install Git first.

## 4. Render web service

Select New → Web Service; connect the private repository. Configure Python runtime, same region as database, root directory blank if app.py is at repository root, branch main, a suitable instance type. The supplied render.yaml is an alternative Blueprint for a free web service with external database configuration; it does not provision a database. Review the deployment plan before creating resources.

| Setting | Value |
|---|---|
| Build command | `pip install -r requirements.txt` |
| Start command | `python -m backend.db_init && gunicorn app:app --config gunicorn.conf.py` |
| Health check | `/api/health` |
| Auto-deploy | Off until verified |

The server binds to `0.0.0.0:$PORT`. Render supplies PORT and RENDER_EXTERNAL_URL. Do not set a localhost or temporary Cloudflare URL. Leave TECH_PUBLIC_URL unset unless a valid custom HTTPS origin is required.

Use Render Environment settings, not a committed .env. Required configuration: `DATABASE_URL` = Internal Database URL (if same Render region), `SECRET_KEY` = random persistent 64 hex characters, `TECH_HTTPS=1`, `TECH_DISABLE_DEMO=1`, `TECH_LOCAL_DEMO=0`, `TECH_REQUIRE_VERIFY=1`, `TECH_REQUIRE_PUBLIC_INVITES=1`, `MAIL_PROVIDER=brevo`, `BREVO_API_KEY`, `MAIL_FROM`. Set `ADMIN_EMAIL`, `ADMIN_PASSWORD` (at least 12 characters) for fresh admin only; leave blank on migrated database. Set Gemini credentials and a currently supported model if using live AI. See ENVIRONMENT_VARIABLES.md. Generate SECRET_KEY privately using `python -c "import secrets; print(secrets.token_hex(32))"`. Keep the same key across deployments.

## 5. Deploy, authorize and verify

Deploy, inspect Logs, open the actual Render HTTPS address and `/api/health`. A healthy endpoint alone is not evidence that login or mail works. If startup fails, inspect the database configuration, schema, admin setup and secret/origin checks. Do not bypass them.

Go to your service's Connect → Outbound tab, copy relevant IP ranges and authorize them in Brevo (BREVO_SETUP.md). Recheck mail in Admin → Volunteers; send a real test email to the configured sender, confirm inbox receipt, then invite an authorized separate test mailbox. Verify the OTP and link independently with new invitations, then revoke access. Test candidate registration while email is unavailable. Run POST_DEPLOYMENT_CHECKLIST.md, including restart persistence, before handling real participant data.

## 6. Updates and limits

Commit and push verified source changes; manually deploy the reviewed commit. Do not migrate the same data twice. Free web services can sleep, have resource limits, an ephemeral disk and blocked SMTP ports; use Brevo HTTPS. PostgreSQL and uploaded poster storage in the database avoid dependence on the ephemeral disk, but require durable DB service and backups. If the free database expires it is not durable. See ROLLBACK_GUIDE.md.

Official references reviewed: https://render.com/docs/web-services ; https://render.com/docs/free ; https://render.com/docs/postgresql-creating-connecting ; https://render.com/docs/outbound-ip-addresses ; https://render.com/docs/environment-variables ; https://render.com/docs/health-checks ; https://render.com/docs/python-version ; https://render.com/docs/blueprint-spec .
