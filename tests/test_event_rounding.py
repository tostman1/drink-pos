"""DP-046 Track B: event money is calculated in commercial Decimal cents.

Served-endpoint regressions for the event mode (RL-12):

- Per-line subtotals are rounded to commercial cents (ROUND_HALF_UP) before
  they are summed; the summary subtotal is the sum of the displayed lines.
- Line discounts and the final total discount are each rounded once to cents.
- Original cent-price snapshots in ``event_lines`` are never rewritten.
- CSV/PDF invoice totals match the summary monetary totals.
- Non-finite percent inputs fail safely (400) instead of producing NaN/Infinity.
- Legacy expectations (cent prices, German comma percents, line-percent and
  total-percent request shapes) are preserved.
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


class EventRoundingAppImportModeTests(unittest.TestCase):
    """Served app.main import mode (ASGI runtime built by application.create_app)."""

    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        directory = Path(self.stack.enter_context(tempfile.TemporaryDirectory(prefix="drink-pos-event-rounding-")))
        self.stack.enter_context(patch.dict(os.environ, test_environment(directory), clear=True))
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

    def test_preview_end_rounds_line_discount_half_up(self):
        event = self.post("/api/admin/event/start", {"pin": PIN, "name": "Rounding app mode"})["event"]
        line_id = str(self.insert_historical_line(event["id"], 3, 0.85))
        preview = self.post(
            "/api/admin/event/preview-end",
            {"pin": PIN, "line_discounts": {line_id: "50"}, "total_discount_percent": 0},
        )
        summary = preview["event"]
        line = summary["lines"][0]
        self.assertEqual(line["subtotal_eur"], 2.55)
        self.assertEqual(line["line_discount_eur"], 1.28)  # 1.275 -> 1.28 commercial HALF_UP
        self.assertEqual(line["line_total_eur"], 1.27)
        self.assertEqual(summary["subtotal_eur"], 2.55)
        self.assertEqual(summary["line_discount_total_eur"], 1.28)
        self.assertEqual(summary["final_total_eur"], 1.27)
        for key in ("subtotal_eur", "line_discount_total_eur", "total_discount_eur", "final_total_eur", "total_eur"):
            self.assertTrue(is_finite_number(summary[key]), key)

    def test_preview_end_rejects_nonfinite_percents(self):
        event = self.post("/api/admin/event/start", {"pin": PIN, "name": "Nonfinite app mode"})["event"]
        line_id = str(self.insert_historical_line(event["id"], 1, 1.00))
        # Non-finite values cannot be sent as JSON numbers (strict JSON), so the
        # string forms are the reachable over-the-wire cases.
        cases = (
            {"pin": PIN, "line_discounts": {line_id: "NaN"}, "total_discount_percent": 0},
            {"pin": PIN, "line_discounts": {line_id: "nan"}, "total_discount_percent": 0},
            {"pin": PIN, "line_discounts": {line_id: "inf"}, "total_discount_percent": 0},
            {"pin": PIN, "line_discounts": {}, "total_discount_percent": "NaN"},
            {"pin": PIN, "line_discounts": {}, "total_discount_percent": "Infinity"},
        )
        for payload in cases:
            with self.subTest(payload={k: v for k, v in payload.items() if k != "pin"}):
                response = self.client.post("/api/admin/event/preview-end", json=payload)
                self.assertEqual(response.status_code, 400, response.text)


class EventRoundingServedEndpointTests(unittest.TestCase):
    """Served main import mode (the container entrypoint ``main``)."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_env = dict(os.environ)
        os.environ["DRINK_POS_ENV"] = "development"
        os.environ["DRINK_POS_DB"] = str(Path(self.temp_dir.name) / "event_rounding_test.db")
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

    def start_event(self, name="Rounding Test"):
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

    def preview_end(self, line_discounts=None, total_discount_percent=0):
        return self.main.admin_event_preview_end(
            self.main.EventEndPreviewRequest(
                pin=PIN,
                line_discounts=line_discounts or {},
                total_discount_percent=total_discount_percent,
            )
        )

    def test_line_discount_half_cent_rounds_commercial(self):
        event = self.start_event()
        item = self.item_by_name("Limo")
        line_id = self.insert_historical_line(event["id"], item["id"], 3, 0.85)
        preview = self.preview_end(line_discounts={str(line_id): "50"})
        line = preview["event"]["lines"][0]
        self.assertEqual(line["subtotal_eur"], 2.55)
        self.assertEqual(line["line_discount_eur"], 1.28)  # 1.275 -> 1.28 (float round gave 1.27)
        self.assertEqual(line["line_total_eur"], 1.27)
        self.assertEqual(preview["event"]["line_discount_total_eur"], 1.28)
        self.assertEqual(preview["event"]["final_total_eur"], 1.27)

    def test_total_discount_half_cent_rounds_commercial(self):
        event = self.start_event()
        item = self.item_by_name("Limo")
        self.insert_historical_line(event["id"], item["id"], 3, 0.85)
        preview = self.preview_end(total_discount_percent="50")
        summary = preview["event"]
        self.assertEqual(summary["subtotal_eur"], 2.55)
        self.assertEqual(summary["total_discount_eur"], 1.28)  # 1.275 -> 1.28 (float round gave 1.27)
        self.assertEqual(summary["final_total_eur"], 1.27)
        self.assertEqual(summary["total_eur"], 1.27)

    def test_summary_subtotal_sums_displayed_line_subtotals(self):
        event = self.start_event()
        big = self.item_by_name("Bier gross")
        small = self.item_by_name("Bier klein")
        self.add_item(big["id"], 2)  # 2 x 2.50 = 5.00
        self.add_item(small["id"], 3)  # 3 x 1.80 = 5.40
        historical = self.insert_historical_line(event["id"], small["id"], 3, 2.35)
        preview = self.preview_end()
        summary = preview["event"]
        lines = summary["lines"]
        self.assertEqual([line["quantity"] for line in lines], [2, 3, 3])
        self.assertEqual(lines[0]["subtotal_eur"], 5.00)
        self.assertEqual(lines[1]["subtotal_eur"], 5.40)
        self.assertEqual(lines[2]["unit_price_eur"], 2.35)
        self.assertEqual(lines[2]["subtotal_eur"], 7.05)  # 3 x 2.35 rounded per line before sum
        self.assertEqual(summary["subtotal_eur"], 17.45)  # 5.00 + 5.40 + 7.05
        # The original stored snapshot is preserved untouched.
        with self.main.get_conn() as conn:
            stored = conn.execute("SELECT unit_price_eur FROM event_lines WHERE id = ?", (historical,)).fetchone()[0]
        self.assertEqual(stored, 2.35)

    def test_cents_conservation_with_line_and_total_discounts(self):
        self.start_event()
        big = self.item_by_name("Bier gross")
        small = self.item_by_name("Bier klein")
        big_line = self.add_item(big["id"], 2)["line"]  # 5.00
        self.add_item(small["id"], 3)  # 5.40
        preview = self.preview_end(line_discounts={str(big_line["line_id"]): "10"}, total_discount_percent="15")
        summary = preview["event"]
        self.assertEqual(summary["subtotal_eur"], 10.40)
        self.assertEqual(summary["line_discount_total_eur"], 0.50)
        self.assertEqual(summary["total_discount_eur"], 1.49)  # 9.90 * 15% = 1.485 -> 1.49
        self.assertEqual(summary["discount_total_eur"], 1.99)
        self.assertEqual(summary["final_total_eur"], 8.41)  # 10.40 - 0.50 - 1.49
        self.assertGreaterEqual(summary["final_total_eur"], 0)
        self.assertAlmostEqual(
            summary["final_total_eur"],
            summary["subtotal_eur"] - summary["line_discount_total_eur"] - summary["total_discount_eur"],
            places=2,
        )

    def test_close_event_csv_pdf_match_summary_totals(self):
        event = self.start_event()
        big = self.item_by_name("Bier gross")
        small = self.item_by_name("Bier klein")
        small_line = self.insert_historical_line(event["id"], small["id"], 3, 0.85)  # 2.55
        self.add_item(big["id"], 2)  # 5.00
        closed = self.main.admin_event_end(
            self.main.EventEndRequest(
                pin=PIN,
                line_discounts={str(small_line): "50"},
                total_discount_percent="20",
                create_invoice=True,
            )
        )
        self.assertEqual(closed["status"], "ok")
        summary = closed["event"]
        self.assertEqual(summary["subtotal_eur"], 7.55)
        self.assertEqual(summary["line_discount_total_eur"], 1.28)  # 1.275 -> 1.28
        self.assertEqual(summary["total_discount_eur"], 1.25)  # 6.27 * 20% = 1.254 -> 1.25
        self.assertEqual(summary["discount_total_eur"], 2.53)
        self.assertEqual(summary["final_total_eur"], 5.02)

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
        self.assertEqual([row[5] for row in data], ["0.85", "2.50"])
        self.assertEqual([row[6] for row in data], ["2.55", "5.00"])
        self.assertEqual([row[7] for row in data], ["50.00", "0.00"])
        self.assertEqual([row[8] for row in data], ["1.28", "0.00"])
        self.assertEqual([row[10] for row in data], ["1.25", "1.25"])
        self.assertEqual([row[11] for row in data], ["5.02", "5.02"])

        pdf_text = Path(closed["artifacts"]["pdf_path"]).read_bytes().decode("latin-1", errors="ignore")
        for fragment in ("EUR 7.55", "-EUR 1.28", "-EUR 1.25", "5.02"):
            self.assertIn(fragment, pdf_text)

        with self.main.get_conn() as conn:
            row = conn.execute(
                "SELECT total_eur, discount_total_eur FROM event_sessions WHERE id = ?", (event["id"],)
            ).fetchone()
        self.assertEqual(row["total_eur"], 5.02)
        self.assertEqual(row["discount_total_eur"], 2.53)

    def test_legacy_discount_compatibility_preserved(self):
        self.start_event()
        big = self.item_by_name("Bier gross")
        added = self.add_item(big["id"], 2)
        line_id = str(added["line"]["line_id"])
        preview = self.preview_end(line_discounts={line_id: "10,00"}, total_discount_percent="20,00")
        summary = preview["event"]
        self.assertEqual(summary["subtotal_eur"], 5.00)
        self.assertEqual(summary["lines"][0]["line_discount_percent"], 10.0)
        self.assertEqual(summary["line_discount_total_eur"], 0.50)
        self.assertEqual(summary["total_discount_percent"], 20.0)
        self.assertEqual(summary["total_discount_eur"], 0.90)
        self.assertEqual(summary["final_total_eur"], 3.60)

    def test_percent_input_forms_and_bounds(self):
        event = self.start_event()
        item = self.item_by_name("Limo")
        line_id = str(self.insert_historical_line(event["id"], item["id"], 1, 1.00))
        for raw, expected_percent, expected_discount in (
            ("0", 0.0, 0.0),
            (0, 0.0, 0.0),
            (None, 0.0, 0.0),
            ("", 0.0, 0.0),
            ("2,5", 2.5, 0.03),  # 1.00 * 2.5% = 0.025 -> 0.03 commercial HALF_UP
            (10, 10.0, 0.10),
            ("100", 100.0, 1.00),
        ):
            with self.subTest(raw=raw):
                preview = self.preview_end(line_discounts={line_id: raw})
                line = preview["event"]["lines"][0]
                self.assertEqual(line["line_discount_percent"], expected_percent)
                self.assertEqual(line["line_discount_eur"], expected_discount)
                self.assertGreaterEqual(line["line_total_eur"], 0)
        for raw in (-1, "100,01", "abc"):
            with self.subTest(raw=raw):
                with self.assertRaises(HTTPException) as ctx:
                    self.preview_end(line_discounts={line_id: raw})
                self.assertEqual(ctx.exception.status_code, 400)

    def test_nonfinite_percent_values_fail_safely(self):
        event = self.start_event()
        item = self.item_by_name("Limo")
        line_id = str(self.insert_historical_line(event["id"], item["id"], 1, 1.00))
        cases = (
            ({line_id: "NaN"}, 0),
            ({line_id: float("nan")}, 0),
            ({}, float("nan")),
            ({}, float("inf")),
            ({}, "Infinity"),
            ({}, 1e309),  # the same overflow float a JSON body would deliver
        )
        for line_discounts, total_percent in cases:
            with self.subTest(line_discounts=line_discounts, total_percent=total_percent):
                with self.assertRaises(HTTPException) as ctx:
                    self.preview_end(line_discounts=line_discounts, total_discount_percent=total_percent)
                self.assertEqual(ctx.exception.status_code, 400)
        preview = self.preview_end(line_discounts={line_id: "0"}, total_discount_percent=0)
        for key in (
            "subtotal_eur",
            "line_discount_total_eur",
            "total_discount_eur",
            "discount_total_eur",
            "final_total_eur",
            "total_eur",
        ):
            self.assertTrue(is_finite_number(preview["event"][key]), key)


if __name__ == "__main__":
    unittest.main()
