"""Safely copy the application's SQLite database into an empty PostgreSQL database."""
import argparse
from datetime import datetime, timezone
import re
import sqlite3
import sys
from pathlib import Path

from . import core
from .database import database_url, is_postgres, table_columns, table_exists

KNOWN_TRIGGERS = {
    'assignments_event_insert',
    'assignments_event_update',
    'registration_status_insert',
    'registration_status_update',
    'registrations_event_insert',
    'registrations_event_update',
    'user_created',
    'users_role_insert',
    'users_role_update',
}
EVENT_REFERENCES = {'assignments', 'announcements', 'registrations'}
BATCH_SIZE = 500
IDENTIFIER = re.compile(r'[A-Za-z_][A-Za-z0-9_]*\Z')


class MigrationError(RuntimeError):
    pass


def quote_identifier(value):
    if not IDENTIFIER.fullmatch(value):
        raise MigrationError('Unsupported database identifier in source schema.')
    return '"' + value + '"'


def sqlite_objects(connection):
    return connection.execute(
        "SELECT type,name,tbl_name,sql FROM sqlite_master "
        "WHERE name NOT LIKE 'sqlite_%' AND type IN ('table','index','trigger','view') "
        "ORDER BY type,name"
    ).fetchall()


def sqlite_table_names(connection):
    return [
        row['name'] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
    ]


def source_counts(connection, tables):
    return {
        table: connection.execute(f'SELECT COUNT(*) FROM {quote_identifier(table)}').fetchone()[0]
        for table in tables
    }


def validate_source(connection):
    integrity = connection.execute('PRAGMA integrity_check').fetchone()[0]
    if integrity != 'ok':
        raise MigrationError('SQLite integrity check failed.')
    if connection.execute('PRAGMA foreign_key_check').fetchone():
        raise MigrationError('SQLite foreign-key validation failed.')
    names = sqlite_table_names(connection)
    if 'volunteer_invitations' in names:
        columns = {
            row['name'] for row in connection.execute(
                'PRAGMA table_info("volunteer_invitations")'
            )
        }
        if {'email', 'status'} <= columns:
            duplicate = connection.execute(
                "SELECT 1 FROM volunteer_invitations WHERE status='pending' "
                "GROUP BY email HAVING COUNT(*)>1 LIMIT 1"
            ).fetchone()
            if duplicate:
                raise MigrationError('Source database has duplicate pending invitations; resolve them before migration.')
    if 'event_catalog' in names:
        for table in sorted(EVENT_REFERENCES & set(names)):
            orphaned = connection.execute(
                f'SELECT COUNT(*) FROM {quote_identifier(table)} AS source '
                f'LEFT JOIN event_catalog AS events ON events.id=source.event_id '
                'WHERE source.event_id IS NOT NULL AND events.id IS NULL'
            ).fetchone()[0]
            if orphaned:
                raise MigrationError(
                    f'Source database has {orphaned} {table} rows referencing events absent from event_catalog.'
                )
    for row in sqlite_objects(connection):
        if row['type'] == 'trigger' and row['name'] not in KNOWN_TRIGGERS:
            raise MigrationError('Unsupported SQLite trigger requires an explicit PostgreSQL equivalent: ' + row['name'])
        if row['type'] == 'view':
            raise MigrationError('SQLite views are not supported by this migration utility.')
    return names


def create_backup(source, requested=None):
    source = Path(source).resolve()
    if requested:
        backup = Path(requested).resolve()
    else:
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        backup = source.with_name(source.stem + '.pre-postgres-' + stamp + source.suffix)
    if backup == source or backup.exists():
        raise MigrationError('Backup path already exists or aliases the source; refusing to overwrite.')
    backup.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(source)
    dst = sqlite3.connect(backup)
    try:
        src.backup(dst)
        dst.commit()
    finally:
        dst.close()
        src.close()
    verify = sqlite3.connect(backup)
    try:
        if verify.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise MigrationError('SQLite backup integrity check failed.')
    finally:
        verify.close()
    return backup


def target_tables_and_counts(connection):
    tables = [
        row[0] for row in connection.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema=current_schema() AND table_type='BASE TABLE' "
            "ORDER BY table_name"
        ).fetchall()
    ]
    counts = {
        table: connection.execute(f'SELECT COUNT(*) FROM {quote_identifier(table)}').fetchone()[0]
        for table in tables
    }
    return tables, counts


def table_order(source, tables):
    available = set(tables)
    dependencies = {table: set() for table in tables}
    for table in tables:
        for row in source.execute(f'PRAGMA foreign_key_list({quote_identifier(table)})'):
            parent = row['table']
            if parent in available and parent != table:
                dependencies[table].add(parent)
    for table in EVENT_REFERENCES:
        if table in available and 'event_catalog' in available:
            dependencies[table].add('event_catalog')
    ordered = []
    while dependencies:
        ready = sorted(table for table, refs in dependencies.items() if not refs)
        if not ready:
            raise MigrationError('Source database has cyclic foreign keys; migration was not started.')
        for table in ready:
            ordered.append(table)
            dependencies.pop(table)
        for refs in dependencies.values():
            refs.difference_update(ready)
    return ordered


def _check_destination_schema(connection, source, tables):
    missing = [table for table in tables if not table_exists(connection, table)]
    if missing:
        raise MigrationError('PostgreSQL application schema is missing tables: ' + ', '.join(missing))
    for table in tables:
        source_columns = [row['name'] for row in source.execute(f'PRAGMA table_info({quote_identifier(table)})')]
        destination_columns = table_columns(connection, table)
        extra = [column for column in source_columns if column not in destination_columns]
        if extra:
            raise MigrationError(
                f'SQLite table {table} has columns without PostgreSQL migrations: {", ".join(extra)}'
            )
    source_indexes = {
        row['name'] for row in source.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND sql IS NOT NULL"
        )
    }
    destination_indexes = {
        row[0] for row in connection.execute(
            'SELECT indexname FROM pg_indexes WHERE schemaname=current_schema()'
        ).fetchall()
    }
    missing_indexes = sorted(source_indexes - destination_indexes)
    if missing_indexes:
        raise MigrationError(
            'SQLite indexes without PostgreSQL equivalents: ' + ', '.join(missing_indexes)
        )


def _copy_table(source, destination, table):
    columns = [row['name'] for row in source.execute(f'PRAGMA table_info({quote_identifier(table)})')]
    quoted = ','.join(quote_identifier(column) for column in columns)
    marks = ','.join('?' for _ in columns)
    statement = f'INSERT INTO {quote_identifier(table)} ({quoted}) VALUES ({marks})'
    cursor = source.execute(f'SELECT {quoted} FROM {quote_identifier(table)}')
    while True:
        batch = cursor.fetchmany(BATCH_SIZE)
        if not batch:
            break
        destination.executemany(statement, [tuple(row) for row in batch])


def _repair_identity_sequences(connection, tables):
    for table in tables:
        identity = connection.execute(
            "SELECT is_identity FROM information_schema.columns "
            "WHERE table_schema=current_schema() AND table_name=? AND column_name='id'",
            (table,),
        ).fetchone()
        if not identity or identity[0] != 'YES':
            continue
        maximum = connection.execute(
            f'SELECT MAX("id") FROM {quote_identifier(table)}'
        ).fetchone()[0]
        if maximum is not None:
            connection.execute(
                "SELECT setval(pg_get_serial_sequence(?, 'id'), ?, true)",
                (table, maximum),
            )


def migrate(source_path=None, apply=False, backup_path=None):
    if not database_url():
        raise MigrationError('Set DATABASE_URL to the target PostgreSQL database; SQLite fallback is disabled.')
    source_path = Path(source_path or core.DB).resolve()
    if not source_path.is_file():
        raise MigrationError('SQLite source database does not exist.')

    source = sqlite3.connect(source_path.as_uri()+'?mode=ro', uri=True)
    source.execute('BEGIN')
    source.row_factory = sqlite3.Row
    try:
        tables = validate_source(source)
        counts = source_counts(source, tables)
        order = table_order(source, tables)
        print(f'Source validated: {len(tables)} tables, {sum(counts.values())} rows.')
        for table in sorted(counts):
            print(f'  {table}: {counts[table]} rows')

        with core.connect() as destination:
            if not is_postgres(destination):
                raise MigrationError('DATABASE_URL did not select PostgreSQL.')
            target_names, target_counts = target_tables_and_counts(destination)
            populated = [table for table, count in target_counts.items() if count]
            if populated:
                raise MigrationError(
                    'PostgreSQL target is not empty; refusing to overwrite existing rows in: '
                    + ', '.join(sorted(populated))
                )
            if apply and target_names:
                print(f'Existing empty PostgreSQL schema detected: {len(target_names)} tables.')

        if not apply:
            print('Dry run only. PostgreSQL target is empty; no backup or data changes were made.')
            return None

        backup = create_backup(source_path, backup_path)
        source.close()
        source = sqlite3.connect(backup.as_uri()+'?mode=ro', uri=True)
        source.row_factory = sqlite3.Row
        source.execute('BEGIN')
        tables=validate_source(source); counts=source_counts(source,tables); order=table_order(source,tables)
        core.init(seed_defaults=False)
        with core.connect() as destination:
            _check_destination_schema(destination, source, tables)
            for table in order:
                _copy_table(source, destination, table)
            _repair_identity_sequences(destination, tables)
            destination.execute('SET CONSTRAINTS ALL IMMEDIATE')
            actual = {
                table: destination.execute(
                    f'SELECT COUNT(*) FROM {quote_identifier(table)}'
                ).fetchone()[0]
                for table in tables
            }
            mismatches = [
                f'{table}: source={counts[table]}, PostgreSQL={actual[table]}'
                for table in tables if counts[table] != actual[table]
            ]
            if mismatches:
                raise MigrationError('Row-count verification failed: ' + '; '.join(mismatches))
            # Preserve accounts, but never migrate active sessions or outstanding email proofs.
            destination.execute('UPDATE users SET token=NULL,session_expires=0')
            destination.execute("UPDATE volunteer_invitations SET status='expired',digest=NULL WHERE status='pending'")
            destination.execute('DELETE FROM volunteer_invitation_otp')
            destination.execute('DELETE FROM email_otp')
            destination.execute('UPDATE access_links SET used=1')
            destination.execute("UPDATE access_mail SET message='',status=CASE WHEN status='pending' THEN 'cancelled' ELSE status END")
        print(f'Migration committed. {sum(counts.values())} rows copied across {len(tables)} tables.')
        print('Verified SQLite backup:', backup)
        return backup
    finally:
        source.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description='Copy a SQLite database to an empty PostgreSQL database.')
    parser.add_argument('--source', help='SQLite source path (defaults to TECH_DB / instance/techithon.db).')
    parser.add_argument('--backup', help='Optional new backup path; existing files are never overwritten.')
    parser.add_argument('--apply', action='store_true', help='Create a backup and import data (default is dry-run).')
    args = parser.parse_args(argv)
    try:
        migrate(args.source, apply=args.apply, backup_path=args.backup)
    except Exception as exc:
        message = str(exc) if isinstance(exc, MigrationError) else 'Check database connectivity, schema and constraints; private details withheld.'
        print(f'Migration failed ({type(exc).__name__}): {message}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
