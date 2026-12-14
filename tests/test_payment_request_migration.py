"""DP-045 strict v8: frozen v1–7 receipts, atomic faults and populated recovery."""

import sqlite3
import unittest
from contextlib import closing

import test_acceptance_migration as acceptance
from app import application_recovery as recovery
from app.db import migrations as m
from app.db.acceptance_schema import initialize
from app.services.payment_request_store import SQLitePaymentRequestStore


class PaymentRequestMigrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = acceptance.AcceptanceMigrationTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root

    def historical_v7(self, first=7, adopt=False):
        database = self.fixture.historical_v6(min(first, 6), adopt)
        with closing(sqlite3.connect(database)) as conn, conn:
            initialize(conn)
            if first == 7:
                conn.execute("DELETE FROM schema_migrations")
            conn.execute(
                "INSERT INTO schema_migrations VALUES(?,?,?,?,?,?,?,?)",
                (
                    7,
                    m.ACCEPTANCE_ID,
                    0 if first == 7 else 6,
                    m.ACCEPTANCE_CHECKSUM,
                    (m.V7_SCHEMA if adopt else "") if first == 7 else m.V6_SCHEMA,
                    m.V7_SCHEMA,
                    "adopt" if first == 7 and adopt else "initialize",
                    "2026-01-07T00:00:00+00:00",
                ),
            )
            conn.execute("PRAGMA user_version=7")
        return database

    def test_all_frozen_suffixes_preserved_and_current_replay(self):
        frozen_checksums = (
            "b0f143430191435877d1e09756d77cd8246ec9abe9c9f970043df9fa0f3df5f0",
            "45670c4a52ce2f950fe652be655f9325587d9e73fd21153e516921f8b15a11c7",
            "cdcb37c8658a600365bd65e509538a563cac4478365459f27870b4606e5ac3bb",
            "d1e86983750383b4a429238cc13e85a6c2d8be5033869b92d43eb1bddeed64f6",
            "acb4d489bbc408c1c6be92033539002dd91d3f6a5e28fd0b1b4985ed80a330c6",
            "f5c554e9848cc3bebb87dc68645431805f80b4a117aaf8249758c33908f07ca2",
            "85abea48954b3ccfcb037e42bc85850b88f519b547f867c22b661282b83f79fc",
        )
        self.assertEqual(tuple(m.contracts()[v][1] for v in range(1, 8)), frozen_checksums)
        self.assertEqual(m.V7_SCHEMA, "67b7c4428b912baeb660ea6f7076cc1d06c071094d48ceb3590885a9c0b3df58")
        for first in range(1, 8):
            for adopt in (False, True):
                database = self.historical_v7(first, adopt)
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

    def test_fault_tamper_release_identity_and_fullstate_recovery(self):
        database = self.historical_v7()
        original = recovery.database_metadata(database)
        for stage in ("after-schema", "after-payment-request-schema", "after-ledger", "before-commit"):

            def fault(point, conn):
                if point == stage:
                    raise sqlite3.OperationalError("synthetic v8 fault")

            with self.assertRaises(sqlite3.OperationalError):
                m.migrate(database, fault=fault)
            self.assertEqual(original, recovery.database_metadata(database))
        m.migrate(database)
        with closing(sqlite3.connect(database)) as conn, conn:
            conn.execute("INSERT INTO people(id,name) VALUES(100,'Synthetic request member')")
            conn.execute("""INSERT INTO order_lines(id,person_id,quantity,unit_price_eur,item_name_snapshot,
                item_short_label_snapshot,consumed_date,created_at,updated_at)
                VALUES(100,100,2,2.5,'Original drink','D','2026-01-01','original','original')""")
        store = SQLitePaymentRequestStore(database)
        original = store.create(
            operation_id="original",
            member_id=100,
            order_line_ids=(100,),
            config_revision="original-revision",
            provider="sumup",
            merchant_code="original-merchant",
        )
        store.invalidate("original", operation_id="invalidate", reason="Local obsolete intent")
        retained = store.read("original")
        messages = self.root / "messages.json"
        messages.write_text("{}", encoding="utf-8")
        bundle = recovery.create_backup(
            database, messages, self.root / "backup", deployment_id="claims", app_commit="a" * 40, quiesced=True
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
        loaded = SQLitePaymentRequestStore(target).read("original")
        self.assertEqual(loaded, retained)
        self.assertEqual(loaded["claims"], original["claims"])
        from app.release_identity import MIGRATION_INPUTS

        self.assertIn("db/payment_request_schema.py", MIGRATION_INPUTS)
        with closing(sqlite3.connect(target)) as conn, conn:
            conn.execute("UPDATE schema_migrations SET checksum='tampered' WHERE target_version=7")
        before = target.read_bytes()
        with self.assertRaises(m.MigrationRejected):
            m.migrate(target)
        self.assertEqual(before, target.read_bytes())


if __name__ == "__main__":
    unittest.main()
