"""DP-046 / RL-12 source-linked pre-close quantities at the served runtime."""

import os
import sqlite3
import sys
import tempfile
import unittest
from contextlib import ExitStack
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from scripts.standard_checks import test_environment


class EventQuantityTests(unittest.TestCase):
    package = "app"

    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.stack.enter_context(patch.dict(os.environ, test_environment(self.root), clear=True))
        if self.package is None:
            self.stack.enter_context(
                patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "app"), *sys.path])
            )
        from app.application import create_app

        app, self.runtime = create_app(self.package)
        self.client = self.stack.enter_context(TestClient(app))
        self.item = self.client.get("/api/config").json()["user_items"][0]
        self.event = self.post("/api/admin/event/start", {"pin": "1234", "name": "Mengen"})["event"]
        self.line = self.post("/api/event/add-drink", {"item_id": self.item["id"], "quantity": 3})["line"]
        self.payload = dict(
            pin="1234",
            event_id=self.event["id"],
            line_id=self.line["id"],
            quantity=1,
            expected_revision=0,
            reason="Fehlbuchung",
            operation_id="adjust-1",
        )

    def post(self, path, payload):
        response = self.client.post(path, json=payload)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def snapshot(self):
        with self.runtime.get_conn() as conn:
            return tuple(conn.execute("SELECT * FROM event_lines WHERE id=?", (self.line["id"],)).fetchone())

    def test_effective_original_replay_and_legacy_remove(self):
        original = self.snapshot()
        result = self.post("/api/admin/event/adjust-quantity", self.payload)
        self.assertEqual(result["line"]["quantity"], 1)
        self.assertEqual(result["line"]["original_quantity"], 3)
        self.assertEqual(result["line"]["revision"], 1)
        self.assertEqual(result, self.post("/api/admin/event/adjust-quantity", self.payload))
        self.assertEqual(self.snapshot(), original)
        removed = self.post("/api/event/remove-drink", {"item_id": self.item["id"]})
        self.assertEqual(removed["line"]["quantity"], 0)
        self.assertEqual(self.snapshot(), original)
        added = self.post("/api/event/add-drink", {"item_id": self.item["id"]})
        self.assertNotEqual(added["line"]["id"], self.line["id"])
        preview = self.post("/api/admin/event/preview-end", {"pin": "1234"})["event"]
        self.assertEqual(sum(line["quantity"] for line in preview["lines"]), 1)

    def test_new_source_bounds_fail_closed(self):
        for quantity in (2147483648, -1, True, 1.5):
            response = self.client.post("/api/event/add-drink", json={"item_id": self.item["id"], "quantity": quantity})
            self.assertIn(response.status_code, (400, 422), response.text)
        from app.services import events

        with self.runtime.get_conn() as conn:
            for quantity in (-1, 1.5, 2147483648):
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(
                        "INSERT INTO event_lines(event_id,item_id,item_name_snapshot,item_short_label_snapshot,quantity,unit_price_eur,unit_purchase_price_eur,created_at,updated_at) VALUES(?,?,'Invalid','I',?,1,0,'now','now')",
                        (self.event["id"], self.item["id"], quantity),
                    )
                conn.rollback()
            with self.assertRaises(ValueError):
                events.add_event_item(conn, self.item["id"], 2147483648)

    def test_validation_stale_conflict_closed_and_sql_guards(self):
        for changes in (
            {"quantity": -1},
            {"quantity": True},
            {"quantity": 1.5},
            {"expected_revision": True},
            {"line_id": 99999},
            {"pin": "bad"},
        ):
            response = self.client.post("/api/admin/event/adjust-quantity", json={**self.payload, **changes})
            self.assertIn(response.status_code, (400, 403, 409, 422), response.text)
        self.post("/api/admin/event/adjust-quantity", self.payload)
        for changes in ({"quantity": 2}, {"operation_id": "stale"}):
            response = self.client.post("/api/admin/event/adjust-quantity", json={**self.payload, **changes})
            self.assertEqual(response.status_code, 409, response.text)
        with self.runtime.get_conn() as conn:
            for sql in (
                "UPDATE event_lines SET quantity=9",
                "DELETE FROM event_lines",
                "UPDATE event_quantity_adjustments SET delta=9",
                "DELETE FROM event_quantity_adjustments",
                "UPDATE transactions SET details='tampered' WHERE type='EVENT_QUANTITY_ADJUSTED'",
            ):
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(sql)
                conn.rollback()
            conn.execute("UPDATE event_sessions SET status='CLOSED' WHERE id=?", (self.event["id"],))
            conn.commit()
        response = self.client.post(
            "/api/admin/event/adjust-quantity", json={**self.payload, "operation_id": "closed", "expected_revision": 1}
        )
        self.assertEqual(response.status_code, 400, response.text)

    def test_serialized_competing_adjustments_and_duplicate_replay(self):
        def adjust(payload):
            return self.client.post("/api/admin/event/adjust-quantity", json=payload)

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(
                pool.map(adjust, [self.payload, {**self.payload, "operation_id": "competitor", "quantity": 2}])
            )
        self.assertEqual(sorted(r.status_code for r in responses), [200, 409])
        successful_payload = (
            self.payload
            if responses[0].status_code == 200
            else {**self.payload, "operation_id": "competitor", "quantity": 2}
        )
        with ThreadPoolExecutor(max_workers=2) as pool:
            replay = list(pool.map(adjust, [successful_payload, successful_payload]))
        self.assertEqual([r.status_code for r in replay], [200, 200])
        self.assertEqual(replay[0].json(), replay[1].json())
        with self.runtime.get_conn() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM event_quantity_adjustments").fetchone()[0], 1)
            audit = conn.execute(
                "SELECT timestamp,details FROM transactions WHERE type='EVENT_QUANTITY_ADJUSTED'"
            ).fetchone()
            self.assertEqual(audit["timestamp"][:10], self.runtime.now_text()[:10])
            self.assertNotIn("1234", audit["details"])
            self.assertIn("sharedadmin", audit["details"])

    def test_foreign_source_rollback_and_report_projection(self):
        with self.runtime.get_conn() as conn:
            now = self.runtime.now_text()
            other = conn.execute(
                "INSERT INTO event_sessions(name,status,start_time,created_at,updated_at) VALUES('Other','CLOSED',?,?,?)",
                (now, now, now),
            ).lastrowid
            source = conn.execute(
                """INSERT INTO event_lines(event_id,item_id,item_name_snapshot,item_short_label_snapshot,
                quantity,unit_price_eur,unit_purchase_price_eur,created_at,updated_at) VALUES(?,?,'Other','O',1,1,0,?,?)""",
                (other, self.item["id"], now, now),
            ).lastrowid
            conn.commit()
        response = self.client.post("/api/admin/event/adjust-quantity", json={**self.payload, "line_id": source})
        self.assertEqual(response.status_code, 400)
        from app.services import events

        with self.runtime.get_conn() as conn:
            conn.execute("BEGIN IMMEDIATE")
            with patch.object(events, "build_event_summary", side_effect=ValueError("late fault")):
                with self.assertRaises(ValueError):
                    events.adjust_event_quantity(conn, {k: v for k, v in self.payload.items() if k != "pin"})
            conn.rollback()
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM event_quantity_adjustments").fetchone()[0], 0)
            self.assertEqual(
                conn.execute("SELECT COUNT(*) FROM transactions WHERE type='EVENT_QUANTITY_ADJUSTED'").fetchone()[0], 0
            )
        result = self.post("/api/admin/event/adjust-quantity", self.payload)
        summary = result["event"]
        self.assertEqual(summary["quantity"], 1)
        self.assertEqual(events.csv_rows_for_event(summary)[0][4], 1)
        with self.runtime.get_conn() as conn:
            settings = events.get_invoice_settings(conn)
        pdf = self.root / "quantity.pdf"
        events.write_simple_invoice_pdf(pdf, summary, settings)
        self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))


class EventQuantityMainTests(EventQuantityTests):
    package = None


if __name__ == "__main__":
    unittest.main()
