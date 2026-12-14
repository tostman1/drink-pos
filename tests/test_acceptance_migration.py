"""RL-08 additive v7 preserves all frozen v1–6 suffixes and EF-08 state."""

import sqlite3
import unittest
from contextlib import closing
from datetime import datetime, timezone

import test_event_manual_migration as manual
from app import application_recovery as recovery
from app.db import migrations as m
from app.db.event_manual_schema import initialize
from app.services.acceptance_store import AcceptanceOperation, SQLiteAcceptanceStore
from app.services.payment_acceptance import (
    AcceptanceConfigIdentity,
    AcceptanceEvidence,
    AcceptanceKind,
    ObservedOutcome,
)


class AcceptanceMigrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = manual.EventManualMigrationTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root

    def historical_v6(self, first=6, adopt=False):
        database = self.fixture.historical_v5(min(first, 5), adopt)
        with closing(sqlite3.connect(database)) as conn, conn:
            initialize(conn)
            if first == 6:
                conn.execute("DELETE FROM schema_migrations")
            conn.execute(
                "INSERT INTO schema_migrations VALUES(?,?,?,?,?,?,?,?)",
                (
                    6,
                    m.EVENT_MANUAL_ID,
                    0 if first == 6 else 5,
                    m.EVENT_MANUAL_CHECKSUM,
                    (m.V6_SCHEMA if adopt else "") if first == 6 else m.V5_SCHEMA,
                    m.V6_SCHEMA,
                    "adopt" if first == 6 and adopt else "initialize",
                    "2026-01-06T00:00:00+00:00",
                ),
            )
            conn.execute("PRAGMA user_version=6")
        return database

    def test_all_frozen_suffixes_and_readonly_replay(self):
        self.assertEqual(m.V6_SCHEMA, "212fb1a4c73cb824a72171195ab53d711dbf10eda10cf775462158c4091c6f67")
        for first in range(1, 7):
            for adopt in (False, True):
                database = self.historical_v6(first, adopt)
                self.assertEqual(m.inspect(database)["state"], "versioned-upgrade-required")
                with closing(sqlite3.connect(database)) as conn:
                    original = {
                        r[0]: conn.execute(f'SELECT * FROM "{r[0]}"').fetchall()
                        for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
                    }
                self.assertEqual(m.migrate(database)["version"], m.VERSION)
                with closing(sqlite3.connect(database)) as conn:
                    for table, rows in original.items():
                        actual = conn.execute(f'SELECT * FROM "{table}"').fetchall()
                        self.assertEqual(actual[: len(rows)] if table == "schema_migrations" else actual, rows)
                before = database.read_bytes()
                m.migrate(database)
                self.assertEqual(before, database.read_bytes())
                database.unlink()

    def test_fault_tamper_populated_recovery_and_identity(self):
        database = self.historical_v6()
        original = recovery.database_metadata(database)
        for stage in ("after-schema", "after-acceptance-schema", "after-ledger", "before-commit"):

            def fault(point, conn):
                if point == stage:
                    raise sqlite3.OperationalError("acceptance fault")

            with self.assertRaises(sqlite3.OperationalError):
                m.migrate(database, fault=fault)
            self.assertEqual(original, recovery.database_metadata(database))
        m.migrate(database)
        now = datetime.now(timezone.utc)
        config = AcceptanceConfigIdentity("original-revision", "sumup", "original-merchant", "original-reader")
        store = SQLiteAcceptanceStore(database)
        store.begin(AcceptanceOperation("pending", config, AcceptanceKind.TIMEOUT, now))
        unknown = AcceptanceEvidence(AcceptanceKind.TIMEOUT, config, "pending", ObservedOutcome.UNKNOWN, 0, "EUR", now)
        store.save_evidence(unknown)
        messages = self.root / "messages.json"
        messages.write_text("{}", encoding="utf-8")
        bundle = recovery.create_backup(
            database, messages, self.root / "backup", deployment_id="acceptance", app_commit="a" * 40, quiesced=True
        )
        manifest = recovery.verify_application_bundle(bundle)
        restored = recovery.restore_application(
            bundle,
            self.root / "restored",
            expected_commit="a" * 40,
            expected_schema=manifest["database"]["schema_sha256"],
        )
        target = restored / "state/database.db"
        self.assertEqual(recovery.database_metadata(database), recovery.database_metadata(target))
        restarted = SQLiteAcceptanceStore(target)
        self.assertEqual(restarted.load_unresolved_operation_ids(), ("pending",))
        self.assertEqual(restarted.load_evidence(config), (unknown,))
        before = target.read_bytes()
        restarted.save_evidence(unknown)
        self.assertEqual(before, target.read_bytes())
        with closing(sqlite3.connect(target)) as conn, conn:
            conn.execute("UPDATE schema_migrations SET checksum='tampered' WHERE target_version=6")
        before = target.read_bytes()
        with self.assertRaises(m.MigrationRejected):
            m.migrate(target)
        self.assertEqual(before, target.read_bytes())


if __name__ == "__main__":
    unittest.main()
