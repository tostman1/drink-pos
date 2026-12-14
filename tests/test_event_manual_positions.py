"""DP-046 additive manual invoice positions, both served import modes."""

import csv
import io
import random
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from unittest.mock import patch

import test_event_quantity_adjustments as quantity


class EventManualTests(unittest.TestCase):
    package = "app"
    setUp = quantity.EventQuantityTests.setUp
    post = quantity.EventQuantityTests.post
    snapshot = quantity.EventQuantityTests.snapshot

    def manual_payload(self, **changes):
        return dict(
            dict(
                pin="1234",
                event_id=self.event["id"],
                description="Saalmiete",
                quantity="1,25",
                unit="Stunden",
                unit_price_eur="2,004",
                operation_id="manual-1",
            ),
            **changes,
        )

    def financial_rows(self):
        with self.runtime.get_conn() as conn:
            return {
                table: [tuple(r) for r in conn.execute(f'SELECT * FROM "{table}"')]
                for table in (
                    "order_lines",
                    "transaction_items",
                    "self_payment_sessions",
                    "event_lines",
                    "credit_entries",
                )
            }

    def test_manual_exact_additive_replay(self):
        payload = dict(
            pin="1234",
            event_id=self.event["id"],
            description="Saalmiete",
            quantity="1,25",
            unit="Stunden",
            unit_price_eur="2,004",
            operation_id="manual-1",
        )
        original = self.snapshot()
        result = self.post("/api/admin/event/manual-position", payload)
        self.assertEqual(result["line"]["quantity"], "1.25")
        self.assertEqual(result["line"]["subtotal_eur"], 2.51)
        self.assertEqual(result, self.post("/api/admin/event/manual-position", payload))
        self.assertEqual(self.snapshot(), original)
        self.assertEqual(result["event"]["quantity"], 3)
        self.assertEqual(len(result["event"]["lines"]), 2)

    def test_validation_authorization_and_closed_replay(self):
        person = self.post("/api/admin/people/create", dict(pin="1234", name="Manual isolation"))
        self.post("/api/add-drink", dict(person_id=person["id"], item_id=self.item["id"]))
        original = self.financial_rows()
        for field, values in {
            "quantity": (True, False, "NaN", "Infinity", "1e999999999", "1" * 10000, "0", "-1", "0.0000001", "1000000"),
            "unit_price_eur": (True, "NaN", "Inf", "-0.0001", -1, "1e-99999", "2.0000001"),
            "description": ("", "  ", "x" * 181, "a\nb"),
            "unit": ("", " ", "x" * 41),
            "operation_id": ("", " ", "x" * 129),
            "pin": ("bad",),
            "event_id": (True, 0, 9999),
        }.items():
            for value in values:
                with self.subTest(field=field, value=str(value)[:40]):
                    response = self.client.post(
                        "/api/admin/event/manual-position", json=self.manual_payload(**{field: value})
                    )
                    self.assertIn(response.status_code, (400, 403, 422), response.text)
        self.assertEqual(self.financial_rows(), original)
        result = self.post("/api/admin/event/manual-position", self.manual_payload())
        response = self.client.post("/api/admin/event/manual-position", json=self.manual_payload(quantity="2"))
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.financial_rows(), original)
        with self.runtime.get_conn() as conn:
            conn.execute("UPDATE event_sessions SET status='CLOSED'")
            conn.commit()
        self.assertEqual(result, self.post("/api/admin/event/manual-position", self.manual_payload()))
        response = self.client.post("/api/admin/event/manual-position", json=self.manual_payload(operation_id="closed"))
        self.assertEqual(response.status_code, 400)
        self.post("/api/admin/event/start", {"pin": "1234", "name": "New"})
        response = self.client.post("/api/admin/event/manual-position", json=self.manual_payload(operation_id="stale"))
        self.assertEqual(response.status_code, 400)

    def test_atomic_rollback_concurrent_replay_and_immutable_sql(self):
        from app.services import events

        with self.runtime.get_conn() as conn:
            conn.execute("BEGIN IMMEDIATE")
            with patch.object(events, "build_event_summary", side_effect=ValueError("late failure")):
                with self.assertRaises(ValueError):
                    events.add_manual_position(conn, {k: v for k, v in self.manual_payload().items() if k != "pin"})
            conn.rollback()
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM event_manual_positions").fetchone()[0], 0)
            self.assertEqual(
                conn.execute("SELECT COUNT(*) FROM transactions WHERE type='EVENT_MANUAL_POSITION_ADDED'").fetchone()[
                    0
                ],
                0,
            )

        def post(payload):
            return self.client.post("/api/admin/event/manual-position", json=payload)

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(post, [self.manual_payload(), self.manual_payload()]))
        self.assertEqual([r.status_code for r in results], [200, 200])
        self.assertEqual(results[0].json(), results[1].json())
        self.assertEqual(results[0].headers["cache-control"], "no-store")
        with ThreadPoolExecutor(max_workers=2) as pool:
            conflicts = list(
                pool.map(
                    post,
                    [
                        self.manual_payload(operation_id="compete"),
                        self.manual_payload(operation_id="compete", quantity="2"),
                    ],
                )
            )
        self.assertEqual(sorted(r.status_code for r in conflicts), [200, 409])
        with self.runtime.get_conn() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM event_manual_positions").fetchone()[0], 2)
            for sql in (
                "UPDATE event_manual_positions SET quantity='9'",
                "DELETE FROM event_manual_positions",
                "INSERT OR REPLACE INTO event_manual_positions SELECT * FROM event_manual_positions",
                "UPDATE transactions SET total=9 WHERE type='EVENT_MANUAL_POSITION_ADDED'",
                "DELETE FROM transactions WHERE type='EVENT_MANUAL_POSITION_ADDED'",
                "INSERT OR REPLACE INTO transactions SELECT * FROM transactions WHERE type='EVENT_MANUAL_POSITION_ADDED'",
            ):
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(sql)
                conn.rollback()

    def test_summary_discounts_csv_pdf_and_exact_prices(self):
        from app.services import events

        first = self.post("/api/admin/event/manual-position", self.manual_payload())["line"]
        self.post(
            "/api/admin/event/manual-position",
            self.manual_payload(operation_id="second", quantity="0.5", unit_price_eur="0.01"),
        )
        preview = self.post(
            "/api/admin/event/preview-end",
            dict(pin="1234", line_discounts={first["id"]: 10}, total_discount_eur="0.02"),
        )["event"]
        manuals = [line for line in preview["lines"] if line.get("kind") == "manual"]
        self.assertEqual([r["subtotal_eur"] for r in manuals], [2.51, 0.01])
        self.assertEqual(manuals[0]["line_discount_eur"], 0.25)
        self.assertEqual(preview["quantity"], 3)
        self.assertAlmostEqual(preview["final_total_eur"], self.line["subtotal_eur"] + 2.25)
        percent = self.post("/api/admin/event/preview-end", dict(pin="1234", total_discount_percent=10))["event"]
        self.assertEqual(percent["total_discount_kind"], "percent")
        with self.runtime.get_conn() as conn:
            settings = events.get_invoice_settings(conn)
            stored = conn.execute(
                "SELECT quantity,unit_price_eur,subtotal_cents FROM event_manual_positions ORDER BY id"
            ).fetchall()
            self.assertEqual([tuple(r) for r in stored], [("1.25", "2.004", 251), ("0.5", "0.01", 1)])
        path = events.save_event_csv(self.runtime.DB_PATH, self.event, preview)
        raw = Path(path).read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig")), delimiter=";"))
        self.assertEqual(rows[2][3:7], ["Manuell: Saalmiete [Stunden]", "1.25", "2.004", "2.51"])
        pdf = self.root / "manual.pdf"
        events.write_simple_invoice_pdf(pdf, preview, settings)
        self.assertIn(b"Manuell: Saalmiete", pdf.read_bytes())
        self.assertIn(b"1.25 Stunden", pdf.read_bytes())
        self.assertIn(b"EUR 2.004", pdf.read_bytes())
        closed = self.post("/api/admin/event/end", dict(pin="1234", create_invoice=True))["event"]
        self.assertEqual(len(closed["lines"]), 3)

    def test_close_serializes_append_before_csv(self):
        service = self.runtime.event_service
        original = service.save_event_csv
        attempts = []

        def during_csv(*args, **kwargs):
            from fastapi.testclient import TestClient

            # A separate request enters precisely after the close projection.
            second = TestClient(self.client.app, raise_server_exceptions=False)
            try:
                response = second.post("/api/admin/event/manual-position", json=self.manual_payload())
            finally:
                second.close()
            attempts.append(response.status_code)
            return original(*args, **kwargs)

        with patch.object(service, "save_event_csv", side_effect=during_csv):
            closed = self.post("/api/admin/event/end", dict(pin="1234"))["event"]
        self.assertNotEqual(attempts, [200])
        with self.runtime.get_conn() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM event_manual_positions").fetchone()[0], 0)
            self.assertEqual(
                conn.execute("SELECT total_eur FROM event_sessions WHERE id=?", (self.event["id"],)).fetchone()[0],
                closed["final_total_eur"],
            )

    def test_direct_sql_manual_numeric_domains_and_exact_subtotal(self):
        with self.runtime.get_conn() as conn:
            audit = conn.execute(
                "INSERT INTO transactions(type,total,details,timestamp) VALUES('SQL',0,'test','now')"
            ).lastrowid
            sql = """INSERT INTO event_manual_positions(event_id,description,quantity,unit,unit_price_eur,
                subtotal_cents,operator,operation_id,payload,result,transaction_id,created_at)
                VALUES(?,'SQL',?,'Stunden',?,?,'sharedadmin','sql-test','{}','{}',?,'now')"""
            for qty, price, cents in (
                ("0", "1", 0),
                ("abc", "1", 0),
                ("1", "-2", 0),
                ("1", "abc", 0),
                ("1.25", "2.004", 250),
                ("01", "1", 100),
                ("1.0", "1", 100),
                ("1", "1e2", 10000),
                ("1\x00abc", "1", 100),
                ("1", "1\x00abc", 100),
            ):
                conn.execute("SAVEPOINT numeric_test")
                with self.subTest(qty=qty, price=price, cents=cents), self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(sql, (self.event["id"], qty, price, cents, audit))
                conn.execute("ROLLBACK TO numeric_test")
                conn.execute("RELEASE numeric_test")
            rng = random.Random(46)
            pairs = [
                ("0.5", "0.01"),
                ("999999.999999", "999999.999999"),
                ("0.000001", "0"),
                ("1.25", "2.004"),
                ("123456.789123", "234567.891234"),
            ]
            for _ in range(100):
                pairs.append(
                    tuple(
                        format(Decimal(rng.randrange(1, 999999999999)) / 1000000, "f").rstrip("0").rstrip(".")
                        for _ in range(2)
                    )
                )
            for qty, price in pairs:
                cents = int((Decimal(qty) * Decimal(price)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) * 100)
                conn.execute("SAVEPOINT exact_test")
                conn.execute(sql, (self.event["id"], qty, price, cents, audit))
                conn.execute("ROLLBACK TO exact_test")
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(sql, (self.event["id"], qty, price, cents + 1, audit))
                conn.execute("RELEASE exact_test")
            conn.rollback()


class EventManualMainTests(EventManualTests):
    package = None


if __name__ == "__main__":
    unittest.main()
