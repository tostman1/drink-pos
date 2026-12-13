"""DP-046 Track B: optional fixed-EUR final discount for named events (RL-12).

Owner-approved bounded rules (DECISIONS.md DP-046):

- The final discount is either a percentage (legacy default) OR a fixed EUR
  amount, applied after the rounded eligible subtotal (after line discounts).
- The two forms are mutually exclusive: a nonzero percentage together with a
  fixed amount is rejected; a default/zero percentage with a fixed amount is
  allowed.
- Fixed amounts are non-negative, finite, bounded by the remaining total and
  accept German decimal commas; commercial Decimal HALF_UP cent rounding.
- A fixed discount larger than the remaining total is rejected, never applied
  as a silent over-discount; the final total is never negative.
- The summary reports an explicit ``total_discount_kind`` (``percent``/
  ``fixed``), keeps the existing ``total_discount_eur`` computed field, reports
  percent ``0`` in fixed mode and preserves the sums conservation.
- CSV columns stay monetary-correct; the PDF distinguishes a fixed final
  discount instead of printing "0%".
- Rejections leave the event ACTIVE and write no DB totals or artifacts.
- Served preview/end pass the input through the same validation before any
  artifact is created; legacy percent flow is byte-identical when omitted.
"""

import csv
import importlib
import io
import math
import os
import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

from scripts.standard_checks import test_environment


ROOT = Path(__file__).resolve().parents[1]
APP_DIR = ROOT / "app"
PIN = "1234"


def is_finite_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


class EventFixedDiscountAppImportModeTests(unittest.TestCase):
    """Served app.main import mode (ASGI runtime built by application.create_app)."""

    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.directory = Path(self.stack.enter_context(tempfile.TemporaryDirectory(prefix="drink-pos-event-fixed-")))
        self.stack.enter_context(patch.dict(os.environ, test_environment(self.directory), clear=True))
        from app import application

        app, self.legacy = application.create_app("app")
        self.client = self.stack.enter_context(TestClient(app))
        module = importlib.import_module("app.main")
        self.assertIsNotNone(module.app.state.route_registry)
        config = self.client.get("/api/config").json()
        self.item = next(i for i in config["user_items"] if i["name"] == "Limo")

    def post(self, path, payload):
        response = self.client.post(path, json=payload)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def insert_historical_line(self, event_id, quantity, unit_price_eur):
        with self.legacy.get_conn() as conn:
            now = self.legacy.now_text()
            cur = conn.execute(
                """INSERT INTO event_lines(event_id,item_id,item_name_snapshot,item_short_label_snapshot,
                    quantity,unit_price_eur,unit_purchase_price_eur,created_at,updated_at)
                    VALUES (?,?,?,?,?,?,0,?,?)""",
                (event_id, self.item["id"], "Historisches Bier", "HBI", quantity, unit_price_eur, now, now),
            )
            conn.commit()
            return int(cur.lastrowid)

    def test_preview_end_fixed_discount_over_http(self):
        event = self.post("/api/admin/event/start", {"pin": PIN, "name": "Fixed app mode"})["event"]
        self.insert_historical_line(event["id"], 3, 0.85)  # 2.55 eligible
        preview = self.post(
            "/api/admin/event/preview-end",
            {"pin": PIN, "line_discounts": {}, "total_discount_eur": "0,75"},
        )
        summary = preview["event"]
        self.assertEqual(summary["total_discount_kind"], "fixed")
        self.assertEqual(summary["total_discount_percent"], 0.0)
        self.assertEqual(summary["subtotal_eur"], 2.55)
        self.assertEqual(summary["line_discount_total_eur"], 0.0)
        self.assertEqual(summary["total_discount_eur"], 0.75)
        self.assertEqual(summary["discount_total_eur"], 0.75)
        self.assertEqual(summary["final_total_eur"], 1.8)
        self.assertEqual(summary["total_eur"], 1.8)
        self.assertAlmostEqual(
            summary["final_total_eur"],
            summary["subtotal_eur"] - summary["line_discount_total_eur"] - summary["total_discount_eur"],
            places=2,
        )
        for key in ("subtotal_eur", "line_discount_total_eur", "total_discount_eur", "final_total_eur", "total_eur"):
            self.assertTrue(is_finite_number(summary[key]), key)

    def test_preview_end_fixed_discount_rejections_leave_event_and_files_untouched(self):
        event = self.post("/api/admin/event/start", {"pin": PIN, "name": "Fixed reject app mode"})["event"]
        self.insert_historical_line(event["id"], 3, 0.85)  # 2.55 eligible
        cases = (
            {"pin": PIN, "total_discount_eur": "NaN"},
            {"pin": PIN, "total_discount_eur": "Infinity"},
            {"pin": PIN, "total_discount_eur": "-0,50"},
            {"pin": PIN, "total_discount_eur": "-0,001"},
            {"pin": PIN, "total_discount_eur": "10,00"},  # exceeds remaining 2.55
            {"pin": PIN, "total_discount_eur": "0,75", "total_discount_percent": 10},  # mixed
            {"pin": PIN, "total_discount_eur": "0,50", "total_discount_percent": "0,001"},
            {"pin": PIN, "total_discount_eur": "abc"},
        )
        for payload in cases:
            with self.subTest(payload={k: v for k, v in payload.items() if k != "pin"}):
                response = self.client.post("/api/admin/event/preview-end", json=payload)
                self.assertEqual(response.status_code, 400, response.text)
        active = self.client.get("/api/event/active").json()["event"]
        self.assertIsNotNone(active)
        self.assertEqual(active["id"], event["id"])
        self.assertEqual(active["status"], "ACTIVE")
        self.assertIsNone(active.get("csv_path"))
        events_dir = self.directory / "events"
        self.assertFalse(sorted(events_dir.iterdir()) if events_dir.exists() else [])


class EventFixedDiscountServedEndpointTests(unittest.TestCase):
    """Served main import mode (the container entrypoint ``main``)."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_env = dict(os.environ)
        os.environ["DRINK_POS_ENV"] = "development"
        os.environ["DRINK_POS_DB"] = str(Path(self.temp_dir.name) / "event_fixed_test.db")
        os.environ["DRINK_POS_PIN"] = PIN
        os.environ.pop("DRINK_POS_MESSAGES", None)
        os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
        sys.modules.pop("main", None)
        sys.path.insert(0, str(APP_DIR))
        self.main = importlib.import_module("main")
        self.main.init_db()

    def tearDown(self):
        sys.modules.pop("main", None)
        try:
            sys.path.remove(str(APP_DIR))
        except ValueError:
            pass
        for key in list(os.environ):
            if key not in self.original_env:
                os.environ.pop(key, None)
        for key, value in self.original_env.items():
            os.environ[key] = value
        self.temp_dir.cleanup()

    def start_event(self, name="Fixed Discount Test"):
        started = self.main.admin_event_start(self.main.EventStartRequest(pin=PIN, name=name))
        self.assertEqual(started["status"], "ok")
        return started["event"]

    def add_item(self, item_id, quantity=1):
        result = self.main.event_add_drink(self.main.EventAddDrinkRequest(item_id=item_id, quantity=quantity))
        self.assertEqual(result["status"], "ok")
        return result

    def item_by_name(self, name):
        return next(i for i in self.main.config()["user_items"] if i["name"] == name)

    def insert_historical_line(self, event_id, item_id, quantity, unit_price_eur):
        """Insert a synthetic booked cent-price snapshot without changing item masters."""
        with self.main.get_conn() as conn:
            now = self.main.now_text()
            cur = conn.execute(
                """INSERT INTO event_lines(event_id,item_id,item_name_snapshot,item_short_label_snapshot,
                    quantity,unit_price_eur,unit_purchase_price_eur,created_at,updated_at)
                    VALUES (?,?,?,?,?,?,0,?,?)""",
                (event_id, item_id, "Historisches Bier", "HBI", quantity, unit_price_eur, now, now),
            )
            conn.commit()
            return int(cur.lastrowid)

    def preview_end(self, line_discounts=None, total_discount_percent=0, total_discount_eur=None):
        return self.main.admin_event_preview_end(
            self.main.EventEndPreviewRequest(
                pin=PIN,
                line_discounts=line_discounts or {},
                total_discount_percent=total_discount_percent,
                total_discount_eur=total_discount_eur,
            )
        )

    def event_dir(self):
        return Path(self.main.DB_PATH).resolve().parent / "events"

    def event_artifacts(self):
        directory = self.event_dir()
        return sorted(directory.iterdir()) if directory.exists() else []

    def event_row(self, event_id):
        with self.main.get_conn() as conn:
            return conn.execute(
                "SELECT status, total_eur, discount_total_eur, csv_path FROM event_sessions WHERE id = ?",
                (event_id,),
            ).fetchone()

    def test_fixed_discount_preview_half_cent_and_german_comma(self):
        event = self.start_event()
        item = self.item_by_name("Limo")
        self.insert_historical_line(event["id"], item["id"], 3, 0.85)  # 2.55 eligible
        preview = self.preview_end(total_discount_eur="1,275")
        summary = preview["event"]
        self.assertEqual(summary["total_discount_kind"], "fixed")
        self.assertEqual(summary["total_discount_percent"], 0.0)
        self.assertEqual(summary["total_discount_eur"], 1.28)  # 1.275 -> 1.28 commercial HALF_UP
        self.assertEqual(summary["final_total_eur"], 1.27)
        self.assertEqual(summary["total_eur"], 1.27)

    def test_fixed_discount_comma_and_dot_forms(self):
        event = self.start_event()
        item = self.item_by_name("Limo")
        self.insert_historical_line(event["id"], item["id"], 3, 0.85)  # 2.55 eligible
        for raw, expected in (("0,75", 0.75), ("0.75", 0.75), ("2,55", 2.55), ("2.55", 2.55), (2.55, 2.55)):
            with self.subTest(raw=raw):
                summary = self.preview_end(total_discount_eur=raw)["event"]
                self.assertEqual(summary["total_discount_kind"], "fixed")
                self.assertEqual(summary["total_discount_eur"], expected)
                self.assertAlmostEqual(summary["final_total_eur"], 2.55 - expected, places=2)

    def test_fixed_discount_exactly_remaining_allows_zero_final(self):
        event = self.start_event()
        item = self.item_by_name("Limo")
        self.insert_historical_line(event["id"], item["id"], 3, 0.85)  # 2.55 eligible
        summary = self.preview_end(total_discount_eur="2,55")["event"]
        self.assertEqual(summary["total_discount_eur"], 2.55)
        self.assertEqual(summary["final_total_eur"], 0.0)
        self.assertGreaterEqual(summary["final_total_eur"], 0)

    def test_fixed_discount_exceeding_remaining_rejected_without_mutation(self):
        event = self.start_event()
        item = self.item_by_name("Limo")
        self.insert_historical_line(event["id"], item["id"], 3, 0.85)  # 2.55 eligible
        with self.assertRaises(HTTPException) as ctx:
            self.preview_end(total_discount_eur="2,56")
        self.assertEqual(ctx.exception.status_code, 400)
        row = self.event_row(event["id"])
        self.assertEqual(row["status"], "ACTIVE")
        self.assertEqual(row["total_eur"], 0)
        self.assertEqual(row["csv_path"], None)
        self.assertFalse(self.event_artifacts())

    def test_mixed_percent_and_fixed_rejected_but_zero_percent_allowed(self):
        event = self.start_event()
        item = self.item_by_name("Limo")
        self.insert_historical_line(event["id"], item["id"], 3, 0.85)  # 2.55 eligible
        for percent in (10, "10", "10,0", 0.1, "0,001", 0.004):
            with self.subTest(percent=percent):
                with self.assertRaises(HTTPException) as ctx:
                    self.preview_end(total_discount_percent=percent, total_discount_eur="0,50")
                self.assertEqual(ctx.exception.status_code, 400)
                with self.assertRaises(HTTPException) as close_error:
                    self.main.admin_event_end(
                        self.main.EventEndRequest(
                            pin=PIN, total_discount_percent=percent, total_discount_eur="0,50", create_invoice=True
                        )
                    )
                self.assertEqual(close_error.exception.status_code, 400)
                self.assertEqual(self.event_row(event["id"])["status"], "ACTIVE")
                self.assertFalse(self.event_artifacts())
        for percent in (0, "0", None, ""):
            with self.subTest(percent=percent):
                summary = self.preview_end(total_discount_percent=percent, total_discount_eur="0,50")["event"]
                self.assertEqual(summary["total_discount_kind"], "fixed")
                self.assertEqual(summary["total_discount_percent"], 0.0)
                self.assertEqual(summary["total_discount_eur"], 0.5)
                self.assertEqual(summary["final_total_eur"], 2.05)

    def test_fixed_discount_invalid_and_nonfinite_rejected(self):
        event = self.start_event()
        item = self.item_by_name("Limo")
        self.insert_historical_line(event["id"], item["id"], 3, 0.85)
        for raw in (
            "NaN",
            "nan",
            "Infinity",
            "-Infinity",
            float("nan"),
            float("inf"),
            "abc",
            "",
            "-0,50",
            "-0,001",
            -0.001,
        ):
            with self.subTest(raw=raw):
                with self.assertRaises(HTTPException) as ctx:
                    self.preview_end(total_discount_eur=raw)
                self.assertEqual(ctx.exception.status_code, 400)
        row = self.event_row(event["id"])
        self.assertEqual(row["status"], "ACTIVE")
        self.assertEqual(row["total_eur"], 0)

    def test_fixed_discount_zero_allowed(self):
        event = self.start_event()
        item = self.item_by_name("Limo")
        self.insert_historical_line(event["id"], item["id"], 3, 0.85)  # 2.55 eligible
        summary = self.preview_end(total_discount_eur=0)["event"]
        self.assertEqual(summary["total_discount_kind"], "fixed")
        self.assertEqual(summary["total_discount_eur"], 0.0)
        self.assertEqual(summary["final_total_eur"], 2.55)

    def test_legacy_percent_flow_unchanged_when_fixed_omitted(self):
        event = self.start_event()
        item = self.item_by_name("Limo")
        self.insert_historical_line(event["id"], item["id"], 3, 0.85)  # 2.55 eligible
        summary = self.preview_end(total_discount_percent="20")["event"]
        self.assertEqual(summary["total_discount_kind"], "percent")
        self.assertEqual(summary["total_discount_percent"], 20.0)
        self.assertEqual(summary["total_discount_eur"], 0.51)  # 2.55 * 20% = 0.51
        self.assertEqual(summary["final_total_eur"], 2.04)

    def test_positional_callers_preserved_at_signature_end(self):
        event = self.start_event()
        item = self.item_by_name("Limo")
        self.insert_historical_line(event["id"], item["id"], 3, 0.85)
        with self.main.get_conn() as conn:
            lines = self.main.event_service.event_lines(conn, int(event["id"]))
        # Legacy two-argument positional call still works.
        legacy_summary = self.main.event_service.build_event_summary(dict(event), lines)
        self.assertEqual(legacy_summary["total_discount_kind"], "percent")
        self.assertEqual(legacy_summary["final_total_eur"], 2.55)
        # New keyword sits at the very end of the signature.
        fixed_summary = self.main.event_service.build_event_summary(
            dict(event), lines, {}, 0, self.main.now_text(), "0,50"
        )
        self.assertEqual(fixed_summary["total_discount_kind"], "fixed")
        self.assertEqual(fixed_summary["total_discount_eur"], 0.5)
        self.assertEqual(fixed_summary["final_total_eur"], 2.05)

    def test_close_event_fixed_discount_csv_pdf_persisted_consistent(self):
        event = self.start_event()
        big = self.item_by_name("Bier gross")
        small = self.item_by_name("Bier klein")
        small_line = self.insert_historical_line(event["id"], small["id"], 3, 0.85)  # 2.55
        self.add_item(big["id"], 2)  # 5.00
        closed = self.main.admin_event_end(
            self.main.EventEndRequest(
                pin=PIN,
                line_discounts={str(small_line): "50"},
                total_discount_eur="1,50",
                create_invoice=True,
            )
        )
        self.assertEqual(closed["status"], "ok")
        summary = closed["event"]
        self.assertEqual(summary["total_discount_kind"], "fixed")
        self.assertEqual(summary["total_discount_percent"], 0.0)
        self.assertEqual(summary["subtotal_eur"], 7.55)
        self.assertEqual(summary["line_discount_total_eur"], 1.28)  # 1.275 -> 1.28
        self.assertEqual(summary["total_discount_eur"], 1.5)
        self.assertEqual(summary["discount_total_eur"], 2.78)
        self.assertEqual(summary["final_total_eur"], 4.77)  # 7.55 - 1.28 - 1.50

        csv_text = Path(closed["artifacts"]["csv_path"]).read_text(encoding="utf-8-sig")
        rows = list(csv.reader(io.StringIO(csv_text), delimiter=";"))
        self.assertEqual(
            rows[0],
            [
                "Veranstaltungsname",
                "Startzeit",
                "Endzeit",
                "Getraenkename",
                "Verkaufte Menge",
                "Einzelpreis",
                "Positionssumme",
                "Positionsrabatt %",
                "Positionsrabatt Betrag",
                "Gesamtrabatt %",
                "Gesamtrabatt Betrag",
                "Endsumme",
            ],
        )
        data = rows[1:]
        self.assertEqual([row[6] for row in data], ["2.55", "5.00"])
        self.assertEqual([row[7] for row in data], ["50.00", "0.00"])
        self.assertEqual([row[8] for row in data], ["1.28", "0.00"])
        self.assertEqual([row[9] for row in data], ["0.00", "0.00"])
        self.assertEqual([row[10] for row in data], ["1.50", "1.50"])
        self.assertEqual([row[11] for row in data], ["4.77", "4.77"])

        pdf_text = Path(closed["artifacts"]["pdf_path"]).read_bytes().decode("latin-1", errors="ignore")
        # PDF text escaping renders the parentheses as \( / \).
        for fragment in ("Gesamtrabatt \\(fest\\)", "EUR 7.55", "-EUR 1.28", "-EUR 1.50", "4.77"):
            self.assertIn(fragment, pdf_text)
        self.assertNotIn("Gesamtrabatt 0.00%", pdf_text)

        row = self.event_row(event["id"])
        self.assertEqual(row["status"], "CLOSED")
        self.assertEqual(row["total_eur"], 4.77)
        self.assertEqual(row["discount_total_eur"], 2.78)

    def test_close_event_excess_fixed_rejected_without_artifacts(self):
        event = self.start_event()
        item = self.item_by_name("Limo")
        self.insert_historical_line(event["id"], item["id"], 3, 0.85)  # 2.55 eligible
        with self.assertRaises(HTTPException) as ctx:
            self.main.admin_event_end(
                self.main.EventEndRequest(pin=PIN, total_discount_eur="10,00", create_invoice=True)
            )
        self.assertEqual(ctx.exception.status_code, 400)
        row = self.event_row(event["id"])
        self.assertEqual(row["status"], "ACTIVE")
        self.assertEqual(row["total_eur"], 0)
        self.assertEqual(row["csv_path"], None)
        self.assertFalse(self.event_artifacts())


if __name__ == "__main__":
    unittest.main()
