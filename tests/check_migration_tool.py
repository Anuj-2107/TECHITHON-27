"""Exercise SQLite migration preflight and backup safety without a PostgreSQL server."""
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.migrate_db import (
    MigrationError,
    create_backup,
    source_counts,
    table_order,
    validate_source,
)


schema = '''
CREATE TABLE event_catalog(id TEXT PRIMARY KEY);
CREATE TABLE registrations(id TEXT PRIMARY KEY, event_id TEXT NOT NULL);
CREATE TABLE assignments(user_id INTEGER, event_id TEXT);
CREATE TABLE announcements(event_id TEXT NOT NULL);
CREATE TABLE volunteer_invitations(email TEXT NOT NULL, status TEXT NOT NULL);
'''


def make_database(path, *, orphan=False, duplicate_invites=False, unsupported=None):
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            connection.executescript(schema)
            connection.execute("INSERT INTO event_catalog VALUES('event-1')")
            event_id = 'missing-event' if orphan else 'event-1'
            connection.execute("INSERT INTO registrations VALUES('reg-1',?)", (event_id,))
            connection.execute('INSERT INTO assignments VALUES(1,?)', (event_id,))
            connection.execute('INSERT INTO announcements VALUES(?)', (event_id,))
            connection.execute("INSERT INTO volunteer_invitations VALUES('person@example.test','pending')")
            if duplicate_invites:
                connection.execute("INSERT INTO volunteer_invitations VALUES('person@example.test','pending')")
            if unsupported == 'trigger':
                connection.executescript(
                    'CREATE TRIGGER unexpected_trigger AFTER INSERT ON registrations '
                    'BEGIN SELECT 1; END;'
                )
            elif unsupported == 'view':
                connection.execute('CREATE VIEW unexpected_view AS SELECT * FROM registrations')
    finally:
        connection.close()


def expect_rejected(path, message):
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    try:
        try:
            validate_source(connection)
        except MigrationError as exc:
            assert message in str(exc)
        else:
            raise AssertionError('Migration preflight accepted invalid source data.')
    finally:
        connection.close()


with tempfile.TemporaryDirectory() as temp_dir:
    directory = Path(temp_dir)
    source_path = directory / 'valid.db'
    backup_path = directory / 'valid.backup.db'
    make_database(source_path)
    source = sqlite3.connect(source_path)
    source.row_factory = sqlite3.Row
    try:
        tables = validate_source(source)
        counts = source_counts(source, tables)
        order = table_order(source, tables)
        assert counts['registrations'] == 1
        assert order.index('event_catalog') < order.index('registrations')
    finally:
        source.close()

    backup = create_backup(source_path, backup_path)
    assert backup == backup_path.resolve()
    with closing(sqlite3.connect(backup_path)) as copied:
        assert copied.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        assert copied.execute('SELECT COUNT(*) FROM registrations').fetchone()[0] == 1
    try:
        create_backup(source_path, backup_path)
    except MigrationError as exc:
        assert 'already exists' in str(exc)
    else:
        raise AssertionError('Backup utility overwrote an existing file.')

    cases = (
        ('orphan.db', {'orphan': True}, 'referencing events absent'),
        ('duplicate.db', {'duplicate_invites': True}, 'duplicate pending invitations'),
        ('trigger.db', {'unsupported': 'trigger'}, 'Unsupported SQLite trigger'),
        ('view.db', {'unsupported': 'view'}, 'SQLite views are not supported'),
    )
    for filename, options, expected in cases:
        path = directory / filename
        make_database(path, **options)
        expect_rejected(path, expected)

print('PASS: migration preflight, event dependencies, backup integrity/non-overwrite, and unsafe-source rejection.')
