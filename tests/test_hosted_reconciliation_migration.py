"""DP-045 strict v13 companions preserve frozen v1..12 receipt contracts."""

import sqlite3
import unittest
from contextlib import closing
from datetime import datetime, timezone

from app.db import migrations as m, schema
from app.db.reminder_policy_schema import initialize as initialize_policy
from app.release_identity import MIGRATION_INPUTS
from app.services.payment_request_store import SQLitePaymentRequestStore
import test_reminder_policy_migration as reminder_migration


class HostedReconciliationMigrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = reminder_migration.ReminderPolicyMigrationTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root

    def historical_v12(self):
        path = self.fixture.historical_v11()
        with closing(sqlite3.connect(path)) as conn, conn:
            initialize_policy(conn)
            conn.execute(
                "INSERT INTO schema_migrations VALUES(?,?,?,?,?,?,?,?)",
                (
                    12,
                    m.REMINDER_POLICY_ID,
                    11,
                    m.REMINDER_POLICY_CHECKSUM,
                    m.V11_SCHEMA,
                    m.V12_SCHEMA,
                    "initialize",
                    "2026-01-12T00:00:00+00:00",
                ),
            )
            conn.execute("PRAGMA user_version=12")
            conn.execute("""INSERT INTO order_lines SELECT 101,person_id,item_id,1,2.5,unit_purchase_price_eur,
                item_name_snapshot,item_short_label_snapshot,admin_only_snapshot,consumed_date,event_open,
                created_at,updated_at FROM order_lines WHERE id=100""")
        store = SQLitePaymentRequestStore(path, clock=lambda: datetime(2026, 1, 12, tzinfo=timezone.utc))
        store.create(
            operation_id="frozen-local",
            member_id=100,
            order_line_ids=[101],
            config_revision="revision",
            provider="sumup",
            merchant_code="merchant",
        )
        store.invalidate("frozen-local", operation_id="frozen-invalidation", reason="Synthetic local history")
        return path

    @staticmethod
    def contents(path):
        with closing(sqlite3.connect(path)) as conn:
            return {
                row[0]: conn.execute(f'SELECT * FROM "{row[0]}"').fetchall()
                for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            }

    def test_fresh_v13_exact_schema_and_frozen_v12_contract(self):
        self.assertEqual(m.VERSION, 16)
        self.assertEqual(m.V12_SCHEMA, "fe0915e088568c0d13d025543908939df1e8aa001e19f1a4e5691e44d75ea045")
        self.assertEqual(m.REMINDER_POLICY_CHECKSUM, "4462132e51bab34b8556af63ce0f5339903406c0e55b54107b56d38e84b1c184")
        self.assertEqual(m.contracts()[12][2], m.V12_SCHEMA)
        self.assertIn("db/hosted_reconciliation_schema.py", MIGRATION_INPUTS)
        path = self.root / "fresh-v13.db"
        result = m.migrate(path, allow_fresh=True, initialize=schema.initialize_current)
        self.assertEqual((result["state"], result["version"]), ("versioned-current", m.VERSION))
        self.assertEqual(result["application_schema_sha256"], m.CURRENT_SCHEMA)
        tables = self.contents(path)
        for name in (
            "hosted_provider_intents",
            "hosted_reconciliation_leases",
            "hosted_reconciliation_events",
            "hosted_verified_receipts",
        ):
            self.assertEqual(tables[name], [])
        before = path.read_bytes()
        self.assertEqual(m.migrate(path), result)
        self.assertEqual(path.read_bytes(), before)

    def test_populated_v12_upgrade_and_faults_preserve_every_old_row_and_receipt(self):
        path = self.historical_v12()
        self.assertEqual(m.inspect(path)["state"], "versioned-upgrade-required")
        before = self.contents(path)
        for stage in ("after-hosted-reconciliation-schema", "after-ledger", "before-commit"):

            def fault(point, conn):
                if point == stage:
                    raise sqlite3.OperationalError("synthetic fault")

            with self.assertRaises(sqlite3.OperationalError):
                m.migrate(path, fault=fault)
            self.assertEqual(self.contents(path), before)
            self.assertEqual(m.inspect(path)["version"], 12)
        self.assertEqual(m.migrate(path)["version"], m.VERSION)
        after = self.contents(path)
        for table, rows in before.items():
            self.assertEqual(after[table][:12] if table == "schema_migrations" else after[table], rows)
        self.assertEqual(after["schema_migrations"][12][0:3], (13, m.HOSTED_RECONCILIATION_ID, 12))
        self.assertEqual(after["schema_migrations"][12][5], m.V13_SCHEMA)

    def test_tampered_frozen_receipt_rejects_before_writes(self):
        path = self.historical_v12()
        with closing(sqlite3.connect(path)) as conn, conn:
            conn.execute("UPDATE schema_migrations SET checksum='tampered' WHERE target_version=12")
        before = path.read_bytes()
        with self.assertRaises(m.MigrationRejected):
            m.migrate(path)
        self.assertEqual(path.read_bytes(), before)
