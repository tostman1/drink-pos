"""DP-044 durable manual NO_LINK synthetic reminders; never real delivery."""

import sqlite3
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from app.db.schema import initialize_current
from app.services.reminder_store import SQLiteReminderStore


class ReminderStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "reminders.db"
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.row_factory = sqlite3.Row
            initialize_current(conn)
            for member in (100, 101, 102):
                conn.execute("INSERT INTO people(id,name) VALUES(?,?)", (member, f"Synthetic member {member}"))
                conn.execute(
                    """INSERT INTO order_lines(id,person_id,quantity,unit_price_eur,
                    item_name_snapshot,item_short_label_snapshot,consumed_date,created_at,updated_at)
                    VALUES(?,?,2,2.5,'Original drink','D','2026-01-01','original','original')""",
                    (member, member),
                )
            conn.execute("INSERT INTO member_contacts VALUES(100,'private@example.org')")
            conn.execute("INSERT INTO member_contacts VALUES(101,'second@example.org')")
        self.now = datetime.now(timezone.utc)
        self.store = SQLiteReminderStore(self.path, clock=lambda: self.now)

    def preview(self, operation_id="preview", members=(100,)):
        return self.store.preview(operation_id=operation_id, member_ids=members, mode="MANUAL_NO_LINK")

    def confirm(self, preview_id="preview", operation_id="confirm", outcomes=None):
        return self.store.confirm(
            preview_id=preview_id,
            operation_id=operation_id,
            confirmed=True,
            synthetic_outcomes=outcomes or {100: "SIMULATED_SUCCESS"},
        )

    def test_exact_private_snapshot_and_durable_once_only_result(self):
        preview = self.preview()
        self.assertEqual(preview["recipients"][0]["amount_cents"], 500)
        self.assertFalse(preview["automation_enabled"])
        self.assertNotIn("private@example.org", str(preview))
        result = self.confirm()
        self.assertEqual(result["attempts"][0]["status"], "SIMULATED_SUCCESS")
        self.assertFalse(result["real_delivery"])
        before = self.path.read_bytes()
        self.assertEqual(self.confirm(), result)
        self.assertEqual(before, self.path.read_bytes())
        self.assertEqual(SQLiteReminderStore(self.path).read("preview"), result)
        with self.assertRaises(ValueError):
            self.confirm(operation_id="resend")
        with self.assertRaises(ValueError):
            self.confirm(outcomes={100: "UNKNOWN"})

    def test_bulk_missing_invalid_and_independent_unknown_failure(self):
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE member_contacts SET email='invalid' WHERE person_id=101")
        preview = self.preview(members=(100, 101, 102))
        self.assertEqual(
            [r["eligibility"] for r in preview["recipients"]], ["ELIGIBLE", "INVALID_CONTACT", "MISSING_CONTACT"]
        )
        result = self.confirm()
        self.assertEqual(len(result["attempts"]), 1)
        self.preview("next", (100, 101))
        with self.assertRaises(ValueError):
            self.confirm("next", "next-confirm")

    def test_material_contact_or_debt_drift_requires_new_preview(self):
        self.preview()
        for sql in (
            "UPDATE member_contacts SET email='changed@example.org' WHERE person_id=100",
            "UPDATE order_lines SET quantity=1 WHERE id=100",
        ):
            with closing(sqlite3.connect(self.path)) as conn, conn:
                conn.execute(sql)
            with self.assertRaises(ValueError):
                self.confirm()
        self.assertEqual(self.store.read("preview")["attempts"], [])

    def test_independent_failure_unknown_and_no_blind_retry_even_after_cooldown(self):
        from datetime import timedelta

        self.preview(members=(100, 101))
        result = self.confirm(outcomes={100: "SIMULATED_FAILURE", 101: "UNKNOWN"})
        self.assertEqual([a["status"] for a in result["attempts"]], ["SIMULATED_FAILURE", "UNKNOWN"])
        self.assertEqual(self.confirm(outcomes={100: "SIMULATED_FAILURE", 101: "UNKNOWN"}), result)
        self.now += timedelta(days=2)
        self.preview("later", (101,))
        with self.assertRaises(ValueError):
            self.confirm("later", "later-confirm", {101: "SIMULATED_SUCCESS"})
        self.preview("failure-later", (100,))
        self.assertEqual(len(self.confirm("failure-later", "failure-confirm")["attempts"]), 1)

    def test_concurrent_replay_rollback_and_financial_preservation(self):
        def snapshot():
            with closing(sqlite3.connect(self.path)) as conn:
                return {
                    r[0]: conn.execute(f'SELECT * FROM "{r[0]}"').fetchall()
                    for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
                    if not r[0].startswith("reminder_")
                }

        before = snapshot()
        self.preview()
        for stage in ("after-intent", "after-attempt", "before-commit"):

            def fault(point, conn):
                if point == stage:
                    raise RuntimeError("Synthetic fault")

            failing = SQLiteReminderStore(self.path, clock=lambda: self.now, fault=fault)
            with self.assertRaises(RuntimeError):
                failing.confirm(
                    preview_id="preview", operation_id="confirm", confirmed=True, synthetic_outcomes={100: "UNKNOWN"}
                )
            self.assertFalse(self.store.read("preview")["confirmed"])
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.confirm(), range(8)))
        self.assertTrue(all(r == results[0] for r in results))
        self.assertEqual(snapshot(), before)
        with closing(sqlite3.connect(self.path)) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM reminder_attempts").fetchone()[0], 1)

    def test_immutability_tamper_and_returned_mutation_cannot_poison_reads(self):
        preview = self.preview()
        preview["recipients"][0]["amount_cents"] = 1
        self.assertEqual(self.store.read("preview")["recipients"][0]["amount_cents"], 500)
        result = self.confirm()
        result["attempts"][0]["status"] = "REAL_DELIVERED"
        self.assertEqual(self.store.read("preview")["attempts"][0]["status"], "SIMULATED_SUCCESS")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            for table in ("reminder_previews", "reminder_recipients", "reminder_confirmations", "reminder_attempts"):
                for sql in (
                    f"DELETE FROM {table}",
                    f"UPDATE {table} SET preview_id='changed'",
                    f"INSERT OR REPLACE INTO {table} SELECT * FROM {table}",
                ):
                    with self.assertRaises(sqlite3.IntegrityError):
                        conn.execute(sql)
            persisted = " ".join(
                r[0]
                for table in ("reminder_previews", "reminder_recipients", "reminder_confirmations", "reminder_attempts")
                for r in conn.execute(f"SELECT payload FROM {table}")
            )
            self.assertNotIn("private@example.org", persisted)
            conn.execute("DROP TRIGGER reminder_attempts_update")
            conn.execute("UPDATE reminder_attempts SET payload='{}'")
        with self.assertRaises(ValueError):
            self.store.read("preview")

    def test_bounds_confirmation_and_new_debt_drift(self):
        for members in ([], [True], [100, 100], list(range(101))):
            with self.assertRaises(ValueError):
                self.preview(members=members)
        self.preview()
        with self.assertRaises(ValueError):
            self.store.confirm(
                preview_id="preview",
                operation_id="confirm",
                confirmed=False,
                synthetic_outcomes={100: "SIMULATED_SUCCESS"},
            )
        with self.assertRaises(ValueError):
            self.confirm(outcomes={100: "DELIVERED"})
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("""INSERT INTO order_lines SELECT 103,person_id,item_id,1,8,unit_purchase_price_eur,
                item_name_snapshot,item_short_label_snapshot,admin_only_snapshot,consumed_date,event_open,created_at,
                updated_at FROM order_lines WHERE id=100""")
        with self.assertRaises(ValueError):
            self.confirm()
        self.assertEqual(self.preview("fresh")["recipients"][0]["amount_cents"], 1300)

    def test_both_import_modes(self):
        env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / "app"))
        code = "from services.reminder_store import SQLiteReminderStore; from db.reminder_schema import SQL; assert SQL"
        result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


class ReminderRouteTests(unittest.TestCase):
    def test_pin_no_store_both_runtime_import_modes_and_synthetic_only(self):
        import importlib
        import test_backend as backend
        from fastapi.testclient import TestClient

        fixture = backend.BackendFlowTests()
        fixture.setUp()
        self.addCleanup(fixture.tearDown)
        for name in ("main", "app.main"):
            module = importlib.import_module(name)
            module.DB_PATH = fixture.main.DB_PATH
            client = TestClient(module.app)
            with module.get_conn() as conn:
                before_count = conn.execute("SELECT count(*) FROM reminder_previews").fetchone()[0]
            base = dict(action="preview", operation_id="route", member_ids=[100], mode="MANUAL_NO_LINK")
            response = client.post("/api/admin/reminders/synthetic", json=base)
            self.assertEqual(response.status_code, 403)
            self.assertEqual(response.headers["cache-control"], "no-store")
            response = client.post("/api/admin/reminders/synthetic", json=dict(base, pin="wrong"))
            self.assertEqual(response.status_code, 403)
            with module.get_conn() as conn:
                self.assertEqual(conn.execute("SELECT count(*) FROM reminder_previews").fetchone()[0], before_count)
            person, item = fixture.first_person_and_item()
            with module.get_conn() as conn:
                conn.execute(
                    "INSERT OR IGNORE INTO member_contacts VALUES(?,?)", (person["id"], "route-private@example.org")
                )
                conn.execute(
                    """INSERT INTO order_lines(person_id,quantity,unit_price_eur,item_name_snapshot,
                    item_short_label_snapshot,consumed_date,created_at,updated_at)
                    VALUES(?,1,2.5,'Synthetic','S','2026-01-01','original','original')""",
                    (person["id"],),
                )
                conn.commit()
            key = "route-" + name
            payload = dict(base, pin=backend.PIN, operation_id=key, member_ids=[person["id"]])
            response = client.post("/api/admin/reminders/synthetic", json=payload)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertNotIn("route-private@example.org", response.text)
            confirmation = dict(
                action="confirm",
                pin=backend.PIN,
                preview_id=key,
                operation_id="confirm-" + name,
                confirmed=True,
                synthetic_outcomes={str(person["id"]): "UNKNOWN"},
            )
            # First runtime commits; second must respect the same durable UNKNOWN hold.
            response = client.post("/api/admin/reminders/synthetic", json=confirmation)
            self.assertEqual(response.status_code, 200 if name == "main" else 400, response.text)
            self.assertEqual(response.headers["cache-control"], "no-store")
            if name == "main":
                replay = client.post("/api/admin/reminders/synthetic", json=confirmation)
                self.assertEqual(replay.json(), response.json())
            bad = client.post("/api/admin/reminders/synthetic", json=dict(payload, email="never-echo@example.org"))
            self.assertEqual(bad.status_code, 400)
            self.assertNotIn("never-echo@example.org", bad.text)


if __name__ == "__main__":
    unittest.main()
