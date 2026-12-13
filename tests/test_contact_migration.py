"""DP-042 exact historical v2 receipts, rollback, recovery and tamper gates."""

import sqlite3
import unittest
from contextlib import closing

import test_database_recovery as fixtures
from app import application_recovery as recovery
from app.db import migrations as m
from app.db import schema
from app.db.transaction_schema import initialize


class ContactMigrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.DatabaseRecoveryTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.tearDown)
        self.root = self.fixture.root

    def historical_v2(self, sequential=False, adopt=False):
        database = self.root / "v2.db"
        self.fixture.configure_schema_for(database)
        with closing(sqlite3.connect(database)) as conn:
            conn.row_factory = sqlite3.Row
            schema._init_legacy(connection=conn)
            initialize(conn)
            conn.execute(m.LEDGER_SQL)
            if sequential:
                conn.execute(
                    "INSERT INTO schema_migrations VALUES(?,?,?,?,?,?,?,?)",
                    (
                        1,
                        m.MIGRATION_ID,
                        0,
                        m.CHECKSUM,
                        m.BASELINE_SCHEMA if adopt else "",
                        m.BASELINE_SCHEMA,
                        "adopt" if adopt else "initialize",
                        "2026-01-01T00:00:00+00:00",
                    ),
                )
            conn.execute(
                "INSERT INTO schema_migrations VALUES(?,?,?,?,?,?,?,?)",
                (
                    2,
                    m.TRANSITION_ID,
                    1 if sequential else 0,
                    m.TRANSITION_CHECKSUM,
                    m.BASELINE_SCHEMA if sequential else (m.V2_SCHEMA if adopt else ""),
                    m.V2_SCHEMA,
                    "adopt" if adopt and not sequential else "initialize",
                    "2026-01-02T00:00:00+00:00",
                ),
            )
            conn.execute("PRAGMA user_version=2")
            conn.execute(f"PRAGMA application_id={m.APPLICATION_ID}")
            conn.commit()
        return database

    def test_every_exact_v2_ledger_shape_preserved_and_replay_readonly(self):
        for sequential, adopt in ((False, False), (False, True), (True, False), (True, True)):
            with self.subTest(sequential=sequential, adopt=adopt):
                database = self.historical_v2(sequential, adopt)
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
                    self.assertEqual(conn.execute("SELECT * FROM member_contacts").fetchall(), [])
                before = database.read_bytes()
                m.migrate(database)
                self.assertEqual(database.read_bytes(), before)
                database.unlink()

    def test_v2_faults_rollback_and_tamper_future_missing_ledger_fail_closed(self):
        database = self.historical_v2()
        before = recovery.database_metadata(database)
        for stage in ("after-schema", "after-contact-schema", "after-ledger", "before-commit"):

            def fault(point, conn):
                if point == stage:
                    raise sqlite3.OperationalError("synthetic contact fault")

            with self.assertRaises(sqlite3.OperationalError):
                m.migrate(database, fault=fault)
            self.assertEqual(recovery.database_metadata(database), before)
        baseline = database.read_bytes()
        for sql in (
            "PRAGMA user_version=6",
            "UPDATE schema_migrations SET checksum='changed'",
            "DROP TABLE schema_migrations",
            "CREATE TABLE member_contacts(person_id INTEGER,email TEXT)",
        ):
            database.write_bytes(baseline)
            with closing(sqlite3.connect(database)) as conn:
                conn.executescript(sql)
            original = database.read_bytes()
            with self.assertRaises(m.MigrationRejected):
                m.migrate(database, adopt_legacy=True)
            self.assertEqual(database.read_bytes(), original)

    def test_v3_full_state_recovery_retains_contacts_without_export(self):
        database = self.historical_v2()
        m.migrate(database)
        with closing(sqlite3.connect(database)) as conn:
            person = conn.execute("SELECT id FROM people LIMIT 1").fetchone()[0]
            conn.execute("INSERT INTO member_contacts VALUES(?,?)", (person, "Private@example.org"))
            conn.commit()
        messages = self.root / "messages.json"
        messages.write_text("{}", encoding="utf-8")
        bundle = recovery.create_backup(
            database, messages, self.root / "backup", deployment_id="contact", app_commit="a" * 40, quiesced=True
        )
        manifest = recovery.verify_application_bundle(bundle)
        recovered = recovery.restore_application(
            bundle,
            self.root / "restored",
            expected_commit="a" * 40,
            expected_schema=manifest["database"]["schema_sha256"],
        )
        with closing(sqlite3.connect(recovered / "state/database.db")) as conn:
            self.assertEqual(conn.execute("SELECT email FROM member_contacts").fetchall(), [("Private@example.org",)])
        for csv in bundle.rglob("*.csv"):
            self.assertNotIn("Private@example.org", csv.read_text(encoding="utf-8-sig"))


if __name__ == "__main__":
    unittest.main()
