"""DP-046 strict additive v10, frozen history and populated recovery."""

import sqlite3
import unittest
from contextlib import closing

import test_reminder_migration as reminder
from app import application_recovery as recovery
from app.db import migrations as m
from app.db.reminder_schema import initialize


class EventEndMigrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = reminder.ReminderMigrationTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root

    def historical_v9(self, first=9, adopt=False):
        database = self.fixture.historical_v8(min(first, 8), adopt)
        with closing(sqlite3.connect(database)) as conn, conn:
            initialize(conn)
            if first == 9:
                conn.execute("DELETE FROM schema_migrations")
            conn.execute(
                "INSERT INTO schema_migrations VALUES(?,?,?,?,?,?,?,?)",
                (
                    9,
                    m.REMINDER_ID,
                    0 if first == 9 else 8,
                    m.REMINDER_CHECKSUM,
                    (m.V9_SCHEMA if adopt else "") if first == 9 else m.V8_SCHEMA,
                    m.V9_SCHEMA,
                    "adopt" if first == 9 and adopt else "initialize",
                    "2026-01-09T00:00:00+00:00",
                ),
            )
            conn.execute("PRAGMA user_version=9")
        return database

    def test_frozen_v9_and_every_suffix_atomic_readonly_repeat(self):
        self.assertEqual(m.V9_SCHEMA, "dd87282477e5fbabbb7398ff06fe01ac075bf8e3ba3e84fdd89929f837c86abd")
        self.assertEqual(m.REMINDER_CHECKSUM, "81a756ce25f2c64f8cb6600b783b63c7f8e257994848fbf434332d7361b96a2b")
        for first in range(1, 10):
            for adopt in (False, True):
                database = self.historical_v9(first, adopt)
                before = recovery.database_metadata(database)
                with closing(sqlite3.connect(database)) as conn:
                    receipts = conn.execute("SELECT * FROM schema_migrations").fetchall()
                    self.assertEqual(m.migrate(database)["version"], m.VERSION)
                after = recovery.database_metadata(database)
                for table in before["tables"]:
                    if table != "schema_migrations":
                        self.assertEqual(before["tables"][table], after["tables"][table])
                with closing(sqlite3.connect(database)) as conn:
                    self.assertEqual(
                        conn.execute("SELECT * FROM schema_migrations").fetchall()[: len(receipts)], receipts
                    )
                original = database.read_bytes()
                m.migrate(database)
                self.assertEqual(original, database.read_bytes())
                database.unlink()

    def test_faults_tamper_release_identity(self):
        database = self.historical_v9()
        original = recovery.database_metadata(database)
        for stage in ("after-schema", "after-event-end-schema", "after-ledger", "before-commit"):

            def fault(point, conn):
                if point == stage:
                    raise sqlite3.OperationalError("Synthetic v10 fault")

            with self.assertRaises(sqlite3.OperationalError):
                m.migrate(database, fault=fault)
            self.assertEqual(recovery.database_metadata(database), original)
        m.migrate(database)
        from app.release_identity import MIGRATION_INPUTS

        self.assertIn("db/event_end_schema.py", MIGRATION_INPUTS)
        with closing(sqlite3.connect(database)) as conn, conn:
            conn.execute("UPDATE schema_migrations SET checksum='tampered' WHERE target_version=9")
        before = database.read_bytes()
        with self.assertRaises(m.MigrationRejected):
            m.migrate(database)
        self.assertEqual(database.read_bytes(), before)
