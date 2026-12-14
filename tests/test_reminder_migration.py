"""DP-044 v9 freezes v1..8 and preserves populated isolated recovery."""

import sqlite3
import unittest
from contextlib import closing

import test_payment_request_migration as payment
from app import application_recovery as recovery
from app.db import migrations as m
from app.db.payment_request_schema import initialize
from app.services.reminder_store import SQLiteReminderStore


class ReminderMigrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = payment.PaymentRequestMigrationTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root

    def historical_v8(self, first=8, adopt=False):
        database = self.fixture.historical_v7(min(first, 7), adopt)
        with closing(sqlite3.connect(database)) as conn, conn:
            initialize(conn)
            if first == 8:
                conn.execute("DELETE FROM schema_migrations")
            conn.execute(
                "INSERT INTO schema_migrations VALUES(?,?,?,?,?,?,?,?)",
                (
                    8,
                    m.PAYMENT_REQUEST_ID,
                    0 if first == 8 else 7,
                    m.PAYMENT_REQUEST_CHECKSUM,
                    (m.V8_SCHEMA if adopt else "") if first == 8 else m.V7_SCHEMA,
                    m.V8_SCHEMA,
                    "adopt" if first == 8 and adopt else "initialize",
                    "2026-01-08T00:00:00+00:00",
                ),
            )
            conn.execute("PRAGMA user_version=8")
        return database

    def test_frozen_receipts_suffixes_and_readonly_repeat(self):
        frozen = (
            "b0f143430191435877d1e09756d77cd8246ec9abe9c9f970043df9fa0f3df5f0",
            "45670c4a52ce2f950fe652be655f9325587d9e73fd21153e516921f8b15a11c7",
            "cdcb37c8658a600365bd65e509538a563cac4478365459f27870b4606e5ac3bb",
            "d1e86983750383b4a429238cc13e85a6c2d8be5033869b92d43eb1bddeed64f6",
            "acb4d489bbc408c1c6be92033539002dd91d3f6a5e28fd0b1b4985ed80a330c6",
            "f5c554e9848cc3bebb87dc68645431805f80b4a117aaf8249758c33908f07ca2",
            "85abea48954b3ccfcb037e42bc85850b88f519b547f867c22b661282b83f79fc",
        )
        self.assertEqual(tuple(m.contracts()[v][1] for v in range(1, 8)), frozen)
        self.assertEqual(m.PAYMENT_REQUEST_CHECKSUM, "d2e738d88348fc8111c74a5e563bccb9d66bca6d74c592eec92cca8d0e9ff92e")
        self.assertEqual(m.V8_SCHEMA, "ab9298fb1a9b84b3a2d239ad8a7a7fed3da01fa800d1f3c0c1da8220d247a3bb")
        for first in range(1, 9):
            for adopt in (False, True):
                database = self.historical_v8(first, adopt)
                original = recovery.database_metadata(database)
                with closing(sqlite3.connect(database)) as conn:
                    receipts = conn.execute("SELECT * FROM schema_migrations").fetchall()
                self.assertEqual(m.migrate(database)["version"], m.VERSION)
                with closing(sqlite3.connect(database)) as conn:
                    self.assertEqual(
                        conn.execute("SELECT * FROM schema_migrations").fetchall()[: len(receipts)], receipts
                    )
                actual = recovery.database_metadata(database)
                for table in original["tables"]:
                    if table != "schema_migrations":
                        self.assertEqual(actual["tables"][table], original["tables"][table])
                before = database.read_bytes()
                m.migrate(database)
                self.assertEqual(before, database.read_bytes())
                database.unlink()

    def test_faults_tamper_release_identity_and_populated_fullstate_recovery(self):
        database = self.historical_v8()
        original = recovery.database_metadata(database)
        for stage in ("after-schema", "after-reminder-schema", "after-ledger", "before-commit"):

            def fault(point, conn):
                if point == stage:
                    raise sqlite3.OperationalError("Synthetic v9 fault")

            with self.assertRaises(sqlite3.OperationalError):
                m.migrate(database, fault=fault)
            self.assertEqual(recovery.database_metadata(database), original)
        m.migrate(database)
        with closing(sqlite3.connect(database)) as conn, conn:
            conn.execute("INSERT INTO people(id,name) VALUES(100,'Synthetic reminder')")
            conn.execute("INSERT INTO member_contacts VALUES(100,'private@example.org')")
            conn.execute("""INSERT INTO order_lines(id,person_id,quantity,unit_price_eur,item_name_snapshot,
                item_short_label_snapshot,consumed_date,created_at,updated_at)
                VALUES(100,100,2,2.5,'Original drink','D','2026-01-01','original','original')""")
        store = SQLiteReminderStore(database)
        store.preview(operation_id="preview", member_ids=(100,), mode="MANUAL_NO_LINK")
        retained = store.confirm(
            preview_id="preview", operation_id="confirm", confirmed=True, synthetic_outcomes={100: "UNKNOWN"}
        )
        messages = self.root / "messages.json"
        messages.write_text("{}", encoding="utf-8")
        bundle = recovery.create_backup(
            database, messages, self.root / "backup", deployment_id="reminders", app_commit="a" * 40, quiesced=True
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
        self.assertEqual(SQLiteReminderStore(target).read("preview"), retained)
        self.assertEqual(
            SQLiteReminderStore(target).confirm(
                preview_id="preview", operation_id="confirm", confirmed=True, synthetic_outcomes={100: "UNKNOWN"}
            ),
            retained,
        )
        from app.release_identity import MIGRATION_INPUTS

        self.assertIn("db/reminder_schema.py", MIGRATION_INPUTS)
        with closing(sqlite3.connect(target)) as conn, conn:
            conn.execute("UPDATE schema_migrations SET checksum='tampered' WHERE target_version=8")
        before = target.read_bytes()
        with self.assertRaises(m.MigrationRejected):
            m.migrate(target)
        self.assertEqual(before, target.read_bytes())


if __name__ == "__main__":
    unittest.main()
