"""DP-044/RL-15 strict additive v12 migration reconciling frozen v11 credit.

Fresh exact-v12 fingerprint, populated v11->v12 upgrade preserving the frozen
v11 settlement receipt and credit records, atomic rollback on injected faults,
and durable v12 policy evidence surviving restart and isolated recovery.
"""

import sqlite3
import unittest
from contextlib import closing
from datetime import datetime, timezone

import test_credit_settlement_migration as settlement
from app import application_recovery as recovery
from app.db import migrations as m
from app.db import schema
from app.db.credit_settlement_schema import initialize as initialize_settlement
from app.db.event_end_schema import initialize as initialize_event_end
from app.db.reminder_policy_schema import TABLES as POLICY_TABLES
from app.release_identity import MIGRATION_INPUTS
from app.services import credit_ledger, credit_settlement
from app.services.reminder_store import SQLiteReminderStore, default_configuration

FIXED_CLOCK = datetime(2026, 1, 12, 12, 0, 0, tzinfo=timezone.utc)
CREDIT_TABLES = (
    "credit_entries",
    "credit_round_sources",
    "credit_policy_events",
    "credit_settlements",
    "credit_allocations",
)


class ReminderPolicyMigrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = settlement.CreditSettlementMigrationTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root

    def historical_v11(self):
        """Populated v11 with the contiguous frozen v1..v10 receipts plus the real
        v11 settlement receipt and v11-era credit/settlement evidence that v12 must
        preserve."""
        database = self.fixture.fixture.historical_v9(first=1)
        with closing(sqlite3.connect(database)) as conn, conn:
            initialize_event_end(conn)
            conn.execute(
                "INSERT INTO schema_migrations VALUES(?,?,?,?,?,?,?,?)",
                (
                    10,
                    m.EVENT_END_ID,
                    9,
                    m.EVENT_END_CHECKSUM,
                    m.V9_SCHEMA,
                    m.V10_SCHEMA,
                    "initialize",
                    "2026-01-10T00:00:00+00:00",
                ),
            )
            conn.execute("PRAGMA user_version=10")
            conn.execute("INSERT INTO people(id,name) VALUES(100,'Synthetic settlement')")
            conn.execute(
                "INSERT INTO order_lines(id,person_id,quantity,unit_price_eur,item_name_snapshot,item_short_label_snapshot,consumed_date,created_at,updated_at) VALUES(100,100,2,2.5,'Original drink','D','2026-01-01','original','original')"
            )
            conn.execute(
                "INSERT INTO transactions(id,person_id,type,total,details,timestamp) VALUES(100,100,'CONSUME',5,'original','original')"
            )
            conn.execute(
                "INSERT INTO transaction_items(id,transaction_id,person_id,item_name_snapshot,item_short_label_snapshot,quantity,unit_price_eur,total_eur,kind,timestamp) VALUES(100,100,100,'Original drink','D',2,2.5,5,'CONSUME','original')"
            )
            conn.execute("INSERT INTO booking_sources VALUES(100,100,'2026-01-01')")
        with closing(sqlite3.connect(database)) as conn, conn:
            initialize_settlement(conn)
            conn.execute(
                "INSERT INTO schema_migrations VALUES(?,?,?,?,?,?,?,?)",
                (
                    11,
                    m.SETTLEMENT_ID,
                    10,
                    m.SETTLEMENT_CHECKSUM,
                    m.V10_SCHEMA,
                    m.V11_SCHEMA,
                    "initialize",
                    "2026-01-11T00:00:00+00:00",
                ),
            )
            conn.execute("PRAGMA user_version=11")
        with closing(sqlite3.connect(database)) as conn:
            rows = conn.execute(
                "SELECT target_version, source_version FROM schema_migrations ORDER BY target_version"
            ).fetchall()
            self.assertEqual([r[0] for r in rows], list(range(1, 12)))
            self.assertEqual([r[1] for r in rows], list(range(0, 11)))
        with closing(sqlite3.connect(database)) as conn:
            conn.row_factory = sqlite3.Row
            credit_ledger.append(
                conn,
                dict(
                    person_id=100,
                    action="adjust",
                    amount_cents=37,
                    confirmed=True,
                    reason="Synthetic credit",
                    operation_id="fund",
                    source_entry_id=None,
                ),
            )
            conn.execute("BEGIN IMMEDIATE")
            line = conn.execute("SELECT * FROM order_lines WHERE id=100").fetchone()
            credit_settlement.settle(
                conn,
                dict(
                    person_id=100,
                    action="settle",
                    amount_cents=37,
                    expected_balance_cents=37,
                    expected_revision="synthetic",
                    confirmed=True,
                    reason="Synthetic partial debt",
                    operation_id="settle",
                ),
                [line],
                "synthetic",
            )
            conn.commit()
        return database

    def policy_values(self):
        values = default_configuration()
        values.pop("revision")
        values.update(
            cooldown_seconds=60,
            scheduling_enabled=True,
            schedule_interval_seconds=60,
            rule=dict(
                schema_version=1,
                rule_id="debt",
                enabled=True,
                root=dict(field="outstanding_cents", op="gte", value=1),
            ),
        )
        return values

    def store(self, database):
        return SQLiteReminderStore(database, clock=lambda: FIXED_CLOCK)

    def test_fresh_v12_exact_fingerprint_v11_credit_tables_and_readonly_repeat(self):
        self.assertGreaterEqual(m.VERSION, 12)
        self.assertEqual(m.V12_SCHEMA, "fe0915e088568c0d13d025543908939df1e8aa001e19f1a4e5691e44d75ea045")
        self.assertEqual(m.V11_SCHEMA, "33cffad7930f3d8d553425f0073f8a5a7c471ca6941d27c32a8c7763471bc721")
        self.assertEqual(m.REMINDER_POLICY_CHECKSUM, "4462132e51bab34b8556af63ce0f5339903406c0e55b54107b56d38e84b1c184")
        database = self.root / "fresh-v12.db"
        result = m.migrate(database, allow_fresh=True, initialize=schema.initialize_current)
        self.assertEqual((result["state"], result["version"]), ("versioned-current", m.VERSION))
        inspected = m.inspect(database)
        self.assertEqual(inspected["state"], "versioned-current")
        self.assertEqual(inspected["application_schema_sha256"], m.CURRENT_SCHEMA)
        with closing(sqlite3.connect(database)) as conn:
            tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertTrue(set(POLICY_TABLES) <= tables)
            for table in CREDIT_TABLES:
                self.assertIn(table, tables)
            receipts = conn.execute("SELECT * FROM schema_migrations ORDER BY target_version").fetchall()
        self.assertEqual(len(receipts), 1)
        (target, identity, source, checksum, source_hash, target_hash, kind, _completed) = receipts[0]
        self.assertEqual(
            (target, identity, source, checksum, source_hash, target_hash, kind),
            (
                m.VERSION,
                m.HOSTED_RECONCILIATION_ID,
                0,
                m.HOSTED_RECONCILIATION_CHECKSUM,
                "",
                m.CURRENT_SCHEMA,
                "initialize",
            ),
        )
        before = database.read_bytes()
        self.assertEqual(m.migrate(database)["version"], m.VERSION)
        self.assertEqual(database.read_bytes(), before)

    def test_populated_v11_upgrade_atomic_faults_frozen_receipt_credit_and_policy_recovery(self):
        database = self.historical_v11()
        self.assertEqual(m.inspect(database)["state"], "versioned-upgrade-required")
        self.assertEqual(m.inspect(database)["version"], 11)
        original = recovery.database_metadata(database)
        with closing(sqlite3.connect(database)) as conn:
            receipts = conn.execute("SELECT * FROM schema_migrations ORDER BY target_version").fetchall()
        self.assertEqual(len(receipts), 11)
        for stage in ("after-schema", "after-reminder-policy-schema", "after-ledger", "before-commit"):

            def fault(point, conn):
                if point == stage:
                    raise sqlite3.OperationalError("Synthetic v12 fault")

            with self.assertRaises(sqlite3.OperationalError):
                m.migrate(database, fault=fault)
            self.assertEqual(recovery.database_metadata(database), original)
        result = m.migrate(database)
        self.assertEqual((result["state"], result["version"]), ("versioned-current", m.VERSION))
        after = recovery.database_metadata(database)
        self.assertEqual(after["user_version"], m.VERSION)
        self.assertEqual(m.inspect(database)["application_schema_sha256"], m.CURRENT_SCHEMA)
        for table in original["tables"]:
            if table != "schema_migrations":
                self.assertEqual(original["tables"][table], after["tables"][table])
        with closing(sqlite3.connect(database)) as conn:
            rows = conn.execute("SELECT * FROM schema_migrations ORDER BY target_version").fetchall()
            self.assertEqual(rows[:11], receipts)
            (target, identity, source, checksum, source_hash, target_hash, kind, _completed) = rows[11]
            self.assertEqual(
                (target, identity, source, checksum, source_hash, target_hash, kind),
                (
                    12,
                    m.REMINDER_POLICY_ID,
                    11,
                    m.REMINDER_POLICY_CHECKSUM,
                    m.V11_SCHEMA,
                    m.V12_SCHEMA,
                    "initialize",
                ),
            )
            conn.row_factory = sqlite3.Row
            self.assertEqual(credit_ledger.read(conn, 100)["balance_cents"], 0)
            line = conn.execute("SELECT * FROM order_lines WHERE id=100").fetchone()
            self.assertEqual(credit_settlement.residual(conn, line), 463)
        store = self.store(database)
        with closing(sqlite3.connect(database)) as conn, conn:
            conn.execute("INSERT INTO member_contacts VALUES(100,'synthetic@example.org')")
        configured = store.configure(
            operation_id="policy-configure",
            expected_revision=0,
            confirmed=True,
            reason="Synthetic v12 policy",
            values=self.policy_values(),
        )
        granted = store.set_permission(
            operation_id="policy-permission",
            member_id=100,
            expected_revision=0,
            confirmed=True,
            reason="Synthetic permission",
            status="approved",
            purpose="reminder",
            legal_basis="owner-recorded",
            evidence="record-1",
        )
        proposal = store.propose(operation_id="proposal", member_ids=[100])
        slot = store.schedule()
        self.assertTrue(slot["scheduled"])
        batch = store.dispatch_batch(preview_ids=["proposal"], operation_id="recovery-batch", confirmed=True)
        proposal = batch[0]
        # Restart: fresh store connections re-derive the durable v12 evidence.
        restarted = self.store(database)
        self.assertEqual(restarted.configuration(), configured)
        self.assertEqual(restarted.permission(100), granted)
        self.assertEqual(restarted.read("proposal"), proposal)
        self.assertEqual(
            restarted.dispatch_batch(preview_ids=["proposal"], operation_id="recovery-batch", confirmed=True), batch
        )
        self.assertEqual(restarted.schedule(), slot)
        with closing(sqlite3.connect(database)) as conn:
            for table in POLICY_TABLES:
                with self.subTest(table=table):
                    with self.assertRaises(sqlite3.IntegrityError):
                        conn.execute("UPDATE " + table + " SET payload='tampered'")
                    with self.assertRaises(sqlite3.IntegrityError):
                        conn.execute("DELETE FROM " + table)
        messages = self.root / "messages.json"
        messages.write_text("{}", encoding="utf-8")
        bundle = recovery.create_backup(
            database,
            messages,
            self.root / "backup",
            deployment_id="reminder-policy",
            app_commit="a" * 40,
            quiesced=True,
        )
        manifest = recovery.verify_application_bundle(bundle)
        restored = recovery.restore_application(
            bundle,
            self.root / "restored",
            expected_commit="a" * 40,
            expected_schema=manifest["database"]["schema_sha256"],
        )
        target = restored / "state/database.db"
        self.assertEqual(recovery.database_metadata(target), recovery.database_metadata(database))
        with closing(sqlite3.connect(target)) as conn:
            conn.row_factory = sqlite3.Row
            self.assertEqual(credit_ledger.read(conn, 100)["balance_cents"], 0)
            self.assertEqual(
                credit_settlement.residual(conn, conn.execute("SELECT * FROM order_lines WHERE id=100").fetchone()),
                463,
            )
        restored_store = self.store(target)
        self.assertEqual(restored_store.configuration(), configured)
        self.assertEqual(restored_store.permission(100), granted)
        self.assertEqual(restored_store.read("proposal"), proposal)
        self.assertEqual(
            restored_store.dispatch_batch(preview_ids=["proposal"], operation_id="recovery-batch", confirmed=True),
            batch,
        )
        self.assertEqual(restored_store.schedule(), slot)
        before = database.read_bytes()
        m.migrate(database)
        self.assertEqual(before, database.read_bytes())

    def test_frozen_v11_receipt_tamper_rejection(self):
        database = self.historical_v11()
        with closing(sqlite3.connect(database)) as conn:
            row = conn.execute("SELECT * FROM schema_migrations WHERE target_version=11").fetchone()
        self.assertEqual(row[:6], (11, m.SETTLEMENT_ID, 10, m.SETTLEMENT_CHECKSUM, m.V10_SCHEMA, m.V11_SCHEMA))
        with closing(sqlite3.connect(database)) as conn, conn:
            conn.execute("UPDATE schema_migrations SET checksum='tampered' WHERE target_version=11")
        before = database.read_bytes()
        with self.assertRaises(m.MigrationRejected):
            m.migrate(database)
        self.assertEqual(before, database.read_bytes())

    def test_release_identity_includes_v12_policy_module(self):
        self.assertIn("db/reminder_policy_schema.py", MIGRATION_INPUTS)


if __name__ == "__main__":
    unittest.main()
