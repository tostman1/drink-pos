"""DP-045 additive v14 retains populated v13 frozen receipts exactly."""

import sqlite3
import unittest
from contextlib import closing

from app.db import migrations as m, schema
from app.db.hosted_reconciliation_schema import initialize as initialize_hosted
from app.release_identity import MIGRATION_INPUTS
import test_hosted_reconciliation_migration as historical
import test_hosted_reconciliation as hosted


class HostedAllocationMigrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = historical.HostedReconciliationMigrationTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def historical_v13(self):
        path = self.fixture.historical_v12()
        with closing(sqlite3.connect(path)) as conn, conn:
            initialize_hosted(conn)
            conn.execute(
                "INSERT INTO schema_migrations VALUES(?,?,?,?,?,?,?,?)",
                (
                    13,
                    m.HOSTED_RECONCILIATION_ID,
                    12,
                    m.HOSTED_RECONCILIATION_CHECKSUM,
                    m.V12_SCHEMA,
                    m.V13_SCHEMA,
                    "initialize",
                    "2026-01-13T00:00:00+00:00",
                ),
            )
            conn.execute("PRAGMA user_version=13")
        # Populate immutable late held receipt with existing test-only capability.
        from datetime import datetime, timezone

        store = hosted.SQLiteHostedReconciliationStore(
            path, lookup=hosted.Lookup(), clock=lambda: datetime(2026, 1, 13, tzinfo=timezone.utc)
        )
        store.bind_synthetic_intent(
            intent_id="frozen",
            request_id="frozen-local",
            provider="sumup",
            config_revision="revision",
            merchant_code="merchant",
            checkout_id="checkout",
            checkout_reference="frozen",
            amount_cents=250,
            currency="EUR",
        )
        store.lookup.fixture.queue_checkout(
            "checkout",
            dict(
                id="checkout",
                checkout_reference="frozen",
                merchant_code="merchant",
                amount=2.5,
                currency="EUR",
                status="PAID",
                transaction_id="transaction",
            ),
        )
        store.lookup.fixture.queue_transaction(
            "transaction",
            dict(id="transaction", merchant_code="merchant", amount=2.5, currency="EUR", status="SUCCESSFUL"),
        )
        self.assertEqual(store.reconcile("frozen", owner="worker")["receipt"]["hold_reason"], "SOURCE_DRIFT")
        return path

    def test_fresh_exact_v14_and_frozen_v13_checksum(self):
        self.assertEqual(m.V14_SCHEMA, "21a121adb4278b60960819540ee4550b17d6bf9e2729ec4fba20c575f0171cf5")
        self.assertEqual(m.V13_SCHEMA, "31303328d0d5e19e1a73b39f53c51523cd485f902662311cbe787c7e1c16052d")
        self.assertEqual(m.contracts()[13][2], m.V13_SCHEMA)
        self.assertEqual(
            m.HOSTED_RECONCILIATION_CHECKSUM, "042e93c197a8596f04c0662ec6cb285e63aeac3f4e847abd8832b3278c85b360"
        )
        self.assertIn("db/hosted_allocation_schema.py", MIGRATION_INPUTS)
        path = self.fixture.root / "fresh-v14.db"
        result = m.migrate(path, allow_fresh=True, initialize=schema.initialize_current)
        self.assertEqual((result["state"], result["version"]), ("versioned-current", m.VERSION))
        before = path.read_bytes()
        self.assertEqual(m.migrate(path), result)
        self.assertEqual(path.read_bytes(), before)

    def test_populated_v13_atomic_upgrade_fault_rollback_and_frozen_receipt(self):
        path = self.historical_v13()
        before = self.fixture.contents(path)
        for stage in ("after-hosted-allocation-schema", "after-ledger", "before-commit"):

            def fault(point, conn):
                if point == stage:
                    raise OSError("synthetic migration fault")

            raw = path.read_bytes()
            with self.subTest(stage=stage), self.assertRaises(OSError):
                m.migrate(path, fault=fault)
            self.assertEqual(path.read_bytes(), raw)
            self.assertEqual(self.fixture.contents(path), before)
        self.assertEqual(m.migrate(path)["version"], m.VERSION)
        after = self.fixture.contents(path)
        for table, rows in before.items():
            self.assertEqual(after[table][: len(rows)] if table == "schema_migrations" else after[table], rows)
        self.assertEqual(after["hosted_allocations"], [])
        self.assertEqual(after["hosted_allocation_sources"], [])

    def test_tampered_v13_receipt_rejects_without_write(self):
        path = self.historical_v13()
        with closing(sqlite3.connect(path)) as conn, conn:
            conn.execute("UPDATE schema_migrations SET checksum='tampered' WHERE target_version=13")
        before = path.read_bytes()
        with self.assertRaises(m.MigrationRejected):
            m.migrate(path)
        self.assertEqual(path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
