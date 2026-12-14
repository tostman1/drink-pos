"""DP-046 frozen v4 receipt suffixes and full-state EF-08 recovery."""

import sqlite3
import unittest
from contextlib import closing

import test_credit_migration as credit
from app import application_recovery as recovery
from app.db import migrations as m
from app.db.credit_schema import initialize


class EventQuantityMigrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = credit.CreditMigrationTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root

    def historical_v4(self, first=4, adopt=False):
        database = self.fixture.historical_v3(first=min(first, 3), adopt=adopt)
        with closing(sqlite3.connect(database)) as conn:
            initialize(conn)
            if first == 4:
                conn.execute("DELETE FROM schema_migrations")
            conn.execute(
                "INSERT INTO schema_migrations VALUES(?,?,?,?,?,?,?,?)",
                (
                    4,
                    m.CREDIT_ID,
                    0 if first == 4 else 3,
                    m.CREDIT_CHECKSUM,
                    (m.V4_SCHEMA if adopt else "") if first == 4 else m.V3_SCHEMA,
                    m.V4_SCHEMA,
                    "adopt" if first == 4 and adopt else "initialize",
                    "2026-01-04T00:00:00+00:00",
                ),
            )
            conn.execute("PRAGMA user_version=4")
            conn.commit()
        return database

    def test_frozen_all_suffixes_and_readonly_replay(self):
        for first in (1, 2, 3, 4):
            for adopt in (False, True):
                with self.subTest(first=first, adopt=adopt):
                    database = self.historical_v4(first, adopt)
                    self.assertEqual(m.inspect(database)["application_schema_sha256"], m.V4_SCHEMA)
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

    def test_historical_oversized_source_is_preserved_and_adjustment_fails_cleanly(self):
        database = self.historical_v4()
        with closing(sqlite3.connect(database)) as conn:
            conn.execute(
                "INSERT INTO event_sessions(id,name,status,start_time,created_at,updated_at) VALUES(999,'Historical','ACTIVE','now','now','now')"
            )
            conn.execute(
                "INSERT INTO event_lines(id,event_id,item_id,item_name_snapshot,item_short_label_snapshot,quantity,unit_price_eur,unit_purchase_price_eur,created_at,updated_at) VALUES(999,999,1,'Historical','H',2147483649,1,0,'now','now')"
            )
            conn.commit()
        m.migrate(database)
        from app.services import events

        with closing(sqlite3.connect(database)) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("BEGIN IMMEDIATE")
            with self.assertRaisesRegex(ValueError, "Historische Menge"):
                events.adjust_event_quantity(
                    conn,
                    dict(
                        event_id=999,
                        line_id=999,
                        quantity=0,
                        expected_revision=0,
                        reason="Historical bounds",
                        operation_id="historical-bounds",
                    ),
                )
            conn.rollback()
            self.assertEqual(conn.execute("SELECT quantity FROM event_lines WHERE id=999").fetchone()[0], 2147483649)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM event_quantity_adjustments").fetchone()[0], 0)

    def test_schema_faults_tamper_and_recovery(self):
        database = self.historical_v4()
        metadata = recovery.database_metadata(database)
        for stage in ("after-schema", "after-event-quantity-schema", "after-ledger", "before-commit"):

            def fault(point, conn):
                if stage == point:
                    raise sqlite3.OperationalError("event schema fault")

            with self.assertRaises(sqlite3.OperationalError):
                m.migrate(database, fault=fault)
            self.assertEqual(metadata, recovery.database_metadata(database))
        m.migrate(database)
        with closing(sqlite3.connect(database)) as conn:
            conn.row_factory = sqlite3.Row
            from app.services import events

            conn.execute(
                "INSERT INTO event_sessions(name,status,start_time,created_at,updated_at) VALUES('Recovery','ACTIVE','2026-01-01','2026-01-01','2026-01-01')"
            )
            event_id = conn.execute("SELECT MAX(id) FROM event_sessions").fetchone()[0]
            item_id = conn.execute("SELECT id FROM items WHERE active=1 AND admin_only=0 LIMIT 1").fetchone()[0]
            line = events.add_event_item(conn, item_id, 3)["line"]
            payload = dict(
                event_id=event_id,
                line_id=line["id"],
                quantity=0,
                expected_revision=0,
                reason="Recovery",
                operation_id="recovery",
            )
            result = events.adjust_event_quantity(conn, payload)
            conn.commit()
        messages = self.root / "messages.json"
        messages.write_text("{}", encoding="utf-8")
        bundle = recovery.create_backup(
            database, messages, self.root / "backup", deployment_id="event", app_commit="a" * 40, quiesced=True
        )
        manifest = recovery.verify_application_bundle(bundle)
        restored = recovery.restore_application(
            bundle,
            self.root / "restored",
            expected_commit="a" * 40,
            expected_schema=manifest["database"]["schema_sha256"],
        )
        target = restored / "state/database.db"
        before = target.read_bytes()
        with closing(sqlite3.connect(target)) as conn:
            conn.row_factory = sqlite3.Row
            self.assertEqual(events.adjust_event_quantity(conn, payload), result)
        self.assertEqual(before, target.read_bytes())
        with closing(sqlite3.connect(target)) as conn:
            conn.execute("DROP TRIGGER event_quantity_validate")
            conn.commit()
        before = target.read_bytes()
        with self.assertRaises(m.MigrationRejected):
            m.migrate(target)
        self.assertEqual(before, target.read_bytes())


if __name__ == "__main__":
    unittest.main()
