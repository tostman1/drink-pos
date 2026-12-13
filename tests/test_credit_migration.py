"""DP-043 frozen v3 receipt suffixes, append-only v4 and isolated recovery."""

import sqlite3
import unittest
from contextlib import closing

import test_contact_migration as contacts
from app import application_recovery as recovery
from app.db import migrations as m
from app.db.contact_schema import initialize as initialize_contacts
from app.services.credit_ledger import append


class CreditMigrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = contacts.ContactMigrationTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root

    def historical_v3(self, first=3, adopt=False):
        database = self.fixture.historical_v2(sequential=first == 1, adopt=adopt)
        with closing(sqlite3.connect(database)) as conn:
            initialize_contacts(conn)
            if first == 3:
                conn.execute("DELETE FROM schema_migrations")
            conn.execute(
                "INSERT INTO schema_migrations VALUES(?,?,?,?,?,?,?,?)",
                (
                    3,
                    m.CONTACT_ID,
                    0 if first == 3 else 2,
                    m.CONTACT_CHECKSUM,
                    (m.V3_SCHEMA if adopt else "") if first == 3 else m.V2_SCHEMA,
                    m.V3_SCHEMA,
                    "adopt" if first == 3 and adopt else "initialize",
                    "2026-01-03T00:00:00+00:00",
                ),
            )
            person = conn.execute("SELECT id FROM people LIMIT 1").fetchone()[0]
            conn.execute("INSERT INTO member_contacts VALUES(?,?)", (person, "private@example.org"))
            conn.execute(
                "INSERT INTO transactions(person_id,type,total,details,timestamp) VALUES(?,'PAID_CASH',3.25,'original','2026-01-01')",
                (person,),
            )
            conn.execute("PRAGMA user_version=3")
            conn.commit()
        return database

    def test_all_v3_suffixes_frozen_receipts_and_readonly_replay(self):
        for first in (1, 2, 3):
            for adopt in (False, True):
                with self.subTest(first=first, adopt=adopt):
                    database = self.historical_v3(first, adopt)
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
                            self.assertEqual(
                                actual[: len(rows)] if table == "schema_migrations" else actual, rows, table
                            )
                        self.assertEqual(conn.execute("SELECT * FROM credit_entries").fetchall(), [])
                        self.assertEqual(
                            conn.execute(
                                "SELECT source_version,target_schema_sha256 FROM schema_migrations WHERE target_version=4"
                            ).fetchone(),
                            (3, m.V4_SCHEMA),
                        )
                    before = database.read_bytes()
                    m.migrate(database)
                    self.assertEqual(database.read_bytes(), before)
                    database.unlink()

    def test_faults_future_and_tamper_no_success_or_state_repair(self):
        database = self.historical_v3()
        original = recovery.database_metadata(database)
        for stage in ("after-schema", "after-credit-schema", "after-ledger", "before-commit"):

            def fault(point, conn):
                if point == stage:
                    raise sqlite3.OperationalError("credit fault")

            with self.assertRaises(sqlite3.OperationalError):
                m.migrate(database, fault=fault)
            self.assertEqual(recovery.database_metadata(database), original)
        baseline = database.read_bytes()
        for sql in (
            "PRAGMA user_version=6",
            "UPDATE schema_migrations SET checksum='tampered'",
            "DROP TABLE schema_migrations",
            "CREATE TABLE credit_entries(id INTEGER)",
        ):
            database.write_bytes(baseline)
            with closing(sqlite3.connect(database)) as conn:
                conn.executescript(sql)
            before = database.read_bytes()
            with self.assertRaises(m.MigrationRejected):
                m.migrate(database, adopt_legacy=True)
            self.assertEqual(database.read_bytes(), before)

    def test_populated_v4_recovery_replays_receipt_without_duplicate(self):
        database = self.historical_v3()
        m.migrate(database)
        with closing(sqlite3.connect(database)) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys=ON")
            person = conn.execute("SELECT id FROM people LIMIT 1").fetchone()[0]
            payload = dict(
                person_id=person,
                amount_cents=731,
                reason="Bestätigte Anpassung",
                operation_id="recover",
                action="adjust",
                source_entry_id=None,
                confirmed=True,
            )
            result = append(conn, payload)
        messages = self.root / "messages.json"
        messages.write_text("{}", encoding="utf-8")
        bundle = recovery.create_backup(
            database, messages, self.root / "backup", deployment_id="credit", app_commit="a" * 40, quiesced=True
        )
        manifest = recovery.verify_application_bundle(bundle)
        restored = recovery.restore_application(
            bundle,
            self.root / "restored",
            expected_commit="a" * 40,
            expected_schema=manifest["database"]["schema_sha256"],
        )
        target = restored / "state/database.db"
        self.assertEqual(m.inspect(target)["state"], "versioned-current")
        before = target.read_bytes()
        with closing(sqlite3.connect(target)) as conn:
            conn.row_factory = sqlite3.Row
            self.assertEqual(append(conn, payload), result)
        self.assertEqual(target.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
