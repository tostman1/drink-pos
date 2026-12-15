"""DP-045 additive v16, frozen v1-15, atomic populated upgrade/recovery."""

import sqlite3
import unittest
from contextlib import closing

from app.db import migrations as m, schema
from app.db.hosted_topup_schema import initialize as initialize_topup
from app.db.hosted_creation_schema import TABLES
from app.release_identity import MIGRATION_INPUTS
import test_hosted_topup_migration as historical


class HostedCreationMigrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = historical.HostedTopupMigrationTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def historical_v15(self):
        path = self.fixture.historical_v14()
        with closing(sqlite3.connect(path)) as conn, conn:
            initialize_topup(conn)
            conn.execute(
                "INSERT INTO schema_migrations VALUES(?,?,?,?,?,?,?,?)",
                (
                    15,
                    m.HOSTED_TOPUP_ID,
                    14,
                    m.HOSTED_TOPUP_CHECKSUM,
                    m.V14_SCHEMA,
                    m.V15_SCHEMA,
                    "initialize",
                    "2026-01-15T00:00:00+00:00",
                ),
            )
            conn.execute("PRAGMA user_version=15")
        self.assertEqual(m.inspect(path)["state"], "versioned-upgrade-required")
        return path

    def test_fresh_and_frozen_v15_identity_and_repeat(self):
        self.assertEqual(m.VERSION, 16)
        self.assertEqual(m.V15_SCHEMA, "e8a23236022e8c5240fbe737dc1c457f5a23453e439a907f89dfd99ea0f2f303")
        self.assertEqual(m.HOSTED_TOPUP_CHECKSUM, "4949fdd41d6c773166bd6485fae917419d6d618698c54f436e82e5e9583a1579")
        self.assertIn("db/hosted_creation_schema.py", MIGRATION_INPUTS)
        path = self.fixture.fixture.fixture.root / "fresh-v16.db"
        result = m.migrate(path, allow_fresh=True, initialize=schema.initialize_current)
        self.assertEqual((result["state"], result["version"]), ("versioned-current", 16))
        before = path.read_bytes()
        self.assertEqual(m.migrate(path), result)
        self.assertEqual(path.read_bytes(), before)

    def test_populated_upgrade_fault_rollback_and_backup_restore_repeat(self):
        path = self.historical_v15()
        contents = self.fixture.fixture.fixture.contents
        before = contents(path)
        for stage in ("after-hosted-creation-schema", "after-ledger", "before-commit"):

            def fault(point, conn):
                if point == stage:
                    raise OSError("synthetic fault")

            raw = path.read_bytes()
            with self.subTest(stage=stage), self.assertRaises(OSError):
                m.migrate(path, fault=fault)
            self.assertEqual(path.read_bytes(), raw)
            self.assertEqual(contents(path), before)
        self.assertEqual(m.migrate(path)["version"], 16)
        after = contents(path)
        for table, rows in before.items():
            self.assertEqual(after[table][: len(rows)] if table == "schema_migrations" else after[table], rows)
        for table in TABLES:
            self.assertEqual(after[table], [])
        restored = path.with_name("restored-v16.db")
        with closing(sqlite3.connect(path)) as src, closing(sqlite3.connect(restored)) as dest:
            src.backup(dest)
        self.assertEqual(contents(restored), after)
        self.assertEqual(m.migrate(restored)["version"], 16)

    def test_tampered_v15_rejected_without_write(self):
        path = self.historical_v15()
        with closing(sqlite3.connect(path)) as conn, conn:
            conn.execute("UPDATE schema_migrations SET checksum='tampered' WHERE target_version=15")
        raw = path.read_bytes()
        with self.assertRaises(m.MigrationRejected):
            m.migrate(path)
        self.assertEqual(path.read_bytes(), raw)

    def test_populated_creation_backup_restores_result_and_never_recreates(self):
        from test_hosted_creation_store import HostedCreationStoreTests, Transport
        from app.services.hosted_creation import SQLiteHostedCreationStore
        from app.services.hosted_reconciliation import SQLiteHostedReconciliationStore

        base = HostedCreationStoreTests()
        base.setUp()
        self.addCleanup(base.doCleanups)

        def fault(point, conn):
            if point == "after-result-commit":
                raise OSError("synthetic death")

        with self.assertRaises(OSError):
            base.issue(base.store(fault))
        m.migrate(base.path, adopt_legacy=True)
        restored = base.path.with_name("populated-restored.db")
        with closing(sqlite3.connect(base.path)) as src, closing(sqlite3.connect(restored)) as dest:
            src.backup(dest)
        transport = Transport()
        central = SQLiteHostedReconciliationStore(restored, lookup=base.lookup, clock=lambda: base.base.now)
        store = SQLiteHostedCreationStore(
            restored, cfg=base.cfg, transport=transport, reconciliation=central, clock=lambda: base.base.now
        )
        self.assertEqual(base.issue(store)["state"], "BOUND")
        self.assertEqual(transport.calls, [])
        self.assertEqual(m.inspect(restored)["state"], "versioned-current")
