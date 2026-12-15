"""DP-043 populated v10 upgrade, failure atomicity and isolated recovery."""

import sqlite3
import unittest
from contextlib import closing

import test_event_end_migration as event
from app import application_recovery as recovery
from app.db import migrations as m
from app.db.event_end_schema import initialize
from app.services import credit_ledger, credit_settlement


class CreditSettlementMigrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = event.EventEndMigrationTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root

    def historical_v10(self):
        database = self.fixture.historical_v9()
        with closing(sqlite3.connect(database)) as conn, conn:
            initialize(conn)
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
        return database

    def test_populated_upgrade_atomic_faults_frozen_v10_and_recovery(self):
        self.assertEqual(m.V10_SCHEMA, "651414f35080ee9e26af2e3adff4cac5da334cc9ddd2aa3c1e9d86e05645cddd")
        database = self.historical_v10()
        original = recovery.database_metadata(database)
        with closing(sqlite3.connect(database)) as conn:
            receipts = conn.execute("SELECT * FROM schema_migrations").fetchall()
        for stage in ("after-schema", "after-settlement-schema", "after-ledger", "before-commit"):

            def fault(point, conn):
                if point == stage:
                    raise sqlite3.OperationalError("Synthetic settlement migration fault")

            with self.assertRaises(sqlite3.OperationalError):
                m.migrate(database, fault=fault)
            self.assertEqual(recovery.database_metadata(database), original)
        self.assertEqual(m.migrate(database)["version"], m.VERSION)
        after = recovery.database_metadata(database)
        for table in original["tables"]:
            if table != "schema_migrations":
                self.assertEqual(original["tables"][table], after["tables"][table])
        with closing(sqlite3.connect(database)) as conn:
            self.assertEqual(
                conn.execute("SELECT * FROM schema_migrations WHERE target_version<=10").fetchall(), receipts
            )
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
            retained = credit_settlement.settle(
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
        messages = self.root / "messages.json"
        messages.write_text("{}", encoding="utf-8")
        bundle = recovery.create_backup(
            database, messages, self.root / "backup", deployment_id="settlement", app_commit="a" * 40, quiesced=True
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
                credit_settlement.residual(conn, conn.execute("SELECT * FROM order_lines WHERE id=100").fetchone()), 463
            )
            from app.services.corrections import replay

            self.assertEqual(
                replay(
                    conn,
                    "settle",
                    "credit-settle",
                    dict(
                        person_id=100,
                        action="settle",
                        amount_cents=37,
                        expected_revision="synthetic",
                        expected_balance_cents=37,
                        reason="Synthetic partial debt",
                        confirmed=True,
                        authorization="manual-admin-pin",
                    ),
                ),
                retained,
            )
        before = database.read_bytes()
        m.migrate(database)
        self.assertEqual(before, database.read_bytes())
