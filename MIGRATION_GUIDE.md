# SQLite to PostgreSQL migration

The application reads `DATABASE_URL` for PostgreSQL and keeps SQLite for local
development. Production does not fall back to SQLite when the PostgreSQL URL is
missing or invalid.

## Before migrating

1. Create or choose an authorized PostgreSQL database. The migration utility
   requires an **empty** target database; it never overwrites target rows.
2. Keep the application stopped or read-only while preparing the final copy so
   new registrations and account changes are not missed.
3. Keep the original SQLite file outside version control. The repository ignores
   `instance/` and database files.
4. Configure `DATABASE_URL` in the shell that will run the migration:

   ```powershell
   $env:DATABASE_URL = "postgresql://USER:PASSWORD@HOST:5432/DATABASE?sslmode=require"
   ```

   Use the provider's exact connection URL and do not paste it into source
   files or commit it.

## Dry run and import

From the project directory:

```powershell
python -m backend.migrate_db --source instance/techithon.db
python -m backend.migrate_db --source instance/techithon.db --apply
```

The default is a dry run. It validates SQLite integrity and foreign keys,
checks event references, rejects unsupported views/triggers and duplicate
pending invitations, reports row counts, and confirms that the target contains
no data. `--apply` creates a
new timestamped SQLite backup, initializes the additive PostgreSQL schema,
imports in foreign-key order inside a transaction, repairs identity sequences,
and verifies row counts and constraints. Use `--backup PATH` to select a new
backup filename; an existing file is never overwritten.

The import preserves existing IDs and password hashes. It does not delete or
modify the source database. If the import transaction fails, imported rows are
rolled back; the initialized but empty PostgreSQL schema can be inspected and
the import retried after addressing the reported issue.

## Verification and rollback

After import, verify administrator and candidate logins, volunteer invitation
acceptance, event registration, attendance, and application health against the
PostgreSQL database. Run the disposable integration test when an isolated test
database is available:

```powershell
$env:TEST_DATABASE_URL = "postgresql://USER:PASSWORD@HOST:5432/DISPOSABLE_TEST_DATABASE?sslmode=require"
python tests/check_postgres_integration.py
```

For rollback before PostgreSQL has accepted new writes, stop the application and
point `DATABASE_URL` back to the untouched SQLite database (or restore the
pre-migration backup). Once PostgreSQL has accepted new registrations or account
changes, switching back would lose those changes; export and reconcile them
before any rollback. Never drop the original database as part of migration.

The current environment has no PostgreSQL server, so a live migration has not
been run here. See [TEST_RESULTS.md](./TEST_RESULTS.md) for what remains pending.

## Important additions for this release

Run migration before any real admin is seeded in the target. From PowerShell use the actual private source path with `--source`, not a missing file in this distribution. The original uploaded database was checked read-only: 26 tables, 69 rows, integrity and foreign keys clean. Private data is excluded from the release archive. Import reads from a consistent SQLite backup. Counts are checked before intentional invalidation of old sessions, pending invitation links, OTPs and queued reset secrets. Resend affected invitations after migration. Password hashes and durable business records are retained. On Windows remove the temporary database URL from your terminal when finished (`Remove-Item Env:DATABASE_URL`). Local rollback to SQLite is only suitable for development or before production writes; never use ephemeral SQLite on Render.
