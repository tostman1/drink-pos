"""DP-045 additive v15 preserves populated v14 and every frozen identity."""

import sqlite3
import unittest
from contextlib import closing

from app.db import migrations as m, schema
from app.db.hosted_allocation_schema import initialize as initialize_allocation
from app.db.hosted_topup_schema import TABLES
from app.release_identity import MIGRATION_INPUTS
import test_hosted_allocation_migration as historical


class HostedTopupMigrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = historical.HostedAllocationMigrationTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def historical_v14(self):
        path = self.fixture.historical_v13()
        with closing(sqlite3.connect(path)) as conn, conn:
            initialize_allocation(conn)
            conn.execute(
                "INSERT INTO schema_migrations VALUES(?,?,?,?,?,?,?,?)",
                (
                    14,
                    m.HOSTED_ALLOCATION_ID,
                    13,
                    m.HOSTED_ALLOCATION_CHECKSUM,
                    m.V13_SCHEMA,
                    m.V14_SCHEMA,
                    "initialize",
                    "2026-01-14T00:00:00+00:00",
                ),
            )
            conn.execute("PRAGMA user_version=14")
        self.assertEqual(m.inspect(path)["state"], "versioned-upgrade-required")
        return path

    def test_fresh_frozen_v14_identity_and_v15(self):
        self.assertGreaterEqual(m.VERSION, 15)
        self.assertEqual(m.V15_SCHEMA, "e8a23236022e8c5240fbe737dc1c457f5a23453e439a907f89dfd99ea0f2f303")
        self.assertEqual(m.V14_SCHEMA, "21a121adb4278b60960819540ee4550b17d6bf9e2729ec4fba20c575f0171cf5")
        self.assertEqual(
            m.HOSTED_ALLOCATION_CHECKSUM, "dd4fc4cefbe3d7e7db5e70d3df32374d6c06464af573fec8dc70f9541d4de911"
        )
        self.assertIn("db/hosted_topup_schema.py", MIGRATION_INPUTS)
        path = self.fixture.fixture.root / "fresh-v15.db"
        result = m.migrate(path, allow_fresh=True, initialize=schema.initialize_current)
        self.assertEqual((result["state"], result["version"]), ("versioned-current", m.VERSION))
        before = path.read_bytes()
        self.assertEqual(m.migrate(path), result)
        self.assertEqual(path.read_bytes(), before)

    def test_populated_v14_faults_preserve_receipts_and_data(self):
        path = self.historical_v14()
        before = self.fixture.fixture.contents(path)
        for stage in ("after-hosted-topup-schema", "after-ledger", "before-commit"):

            def fault(point, conn):
                if point == stage:
                    raise OSError("synthetic migration fault")

            raw = path.read_bytes()
            with self.subTest(stage=stage), self.assertRaises(OSError):
                m.migrate(path, fault=fault)
            self.assertEqual(path.read_bytes(), raw)
            self.assertEqual(self.fixture.fixture.contents(path), before)
        self.assertEqual(m.migrate(path)["version"], m.VERSION)
        after = self.fixture.fixture.contents(path)
        for table, rows in before.items():
            self.assertEqual(after[table][: len(rows)] if table == "schema_migrations" else after[table], rows)
        for table in TABLES:
            self.assertEqual(after[table], [])

    def test_tampered_v14_rejected_before_write(self):
        path = self.historical_v14()
        with closing(sqlite3.connect(path)) as conn, conn:
            conn.execute("UPDATE schema_migrations SET checksum='tampered' WHERE target_version=14")
        before = path.read_bytes()
        with self.assertRaises(m.MigrationRejected):
            m.migrate(path)
        self.assertEqual(path.read_bytes(), before)
