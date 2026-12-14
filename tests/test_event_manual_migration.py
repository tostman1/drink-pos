"""DP-046 exact additive v6, frozen suffixes, isolated populated recovery."""

import sqlite3
import unittest
from contextlib import closing

import test_event_quantity_migration as quantity
from app import application_recovery as recovery
from app.db import migrations as m
from app.db.event_quantity_schema import initialize
from app.services import events


class EventManualMigrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = quantity.EventQuantityMigrationTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root

    def historical_v5(self, first=5, adopt=False):
        database = self.fixture.historical_v4(min(first, 4), adopt)
        with closing(sqlite3.connect(database)) as conn:
            initialize(conn)
            if first == 5:
                conn.execute("DELETE FROM schema_migrations")
            conn.execute(
                "INSERT INTO schema_migrations VALUES(?,?,?,?,?,?,?,?)",
                (
                    5,
                    m.EVENT_QUANTITY_ID,
                    0 if first == 5 else 4,
                    m.EVENT_QUANTITY_CHECKSUM,
                    (m.V5_SCHEMA if adopt else "") if first == 5 else m.V4_SCHEMA,
                    m.V5_SCHEMA,
                    "adopt" if first == 5 and adopt else "initialize",
                    "2026-01-05T00:00:00+00:00",
                ),
            )
            conn.execute("PRAGMA user_version=5")
            conn.commit()
        return database

    def test_frozen_suffixes_all_tables_and_readonly_replay(self):
        self.assertEqual(m.V5_SCHEMA, "6050262b7372a553a50e817fd25a4bbb0ce49d01793283a26ecfc49d7978cd62")
        for first in range(1, 6):
            for adopt in (False, True):
                database = self.historical_v5(first, adopt)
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

    def test_fault_tamper_and_full_state_recovery(self):
        database = self.historical_v5()
        original = recovery.database_metadata(database)
        for stage in ("after-schema", "after-event-manual-schema", "after-ledger", "before-commit"):

            def fault(point, conn):
                if point == stage:
                    raise sqlite3.OperationalError("manual schema fault")

            with self.assertRaises(sqlite3.OperationalError):
                m.migrate(database, fault=fault)
            self.assertEqual(original, recovery.database_metadata(database))
        m.migrate(database)
        with closing(sqlite3.connect(database)) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("BEGIN IMMEDIATE")
            event = events.start_event(conn, "Recovery")
            item = conn.execute("SELECT id FROM items WHERE active=1 AND admin_only=0 LIMIT 1").fetchone()[0]
            line = events.add_event_item(conn, item, 2)["line"]
            events.adjust_event_quantity(
                conn,
                dict(
                    event_id=event["id"],
                    line_id=line["id"],
                    quantity=1,
                    expected_revision=0,
                    reason="Recovery",
                    operation_id="adjust-recovery",
                ),
            )
            payload = dict(
                event_id=event["id"],
                description="Miete",
                unit="Stunden",
                quantity="1.25",
                unit_price_eur="2.004",
                operation_id="manual-recovery",
            )
            result = events.add_manual_position(conn, payload)
            conn.commit()
        messages = self.root / "messages.json"
        messages.write_text("{}", encoding="utf-8")
        bundle = recovery.create_backup(
            database, messages, self.root / "backup", deployment_id="manual", app_commit="a" * 40, quiesced=True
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
        before = target.read_bytes()
        with closing(sqlite3.connect(target)) as conn:
            conn.row_factory = sqlite3.Row
            self.assertEqual(events.add_manual_position(conn, payload), result)
        self.assertEqual(before, target.read_bytes())
        with closing(sqlite3.connect(target)) as conn:
            conn.execute("DROP TRIGGER event_manual_validate")
            conn.commit()
        before = target.read_bytes()
        with self.assertRaises(m.MigrationRejected):
            m.migrate(target)
        self.assertEqual(before, target.read_bytes())
