"""DP-046: revision-bound named-event preview/finalization (not payment)."""

import sys
import tempfile
import unittest
from contextlib import ExitStack, closing
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from scripts.standard_checks import test_environment

PIN = "1234"
ROOT = Path(__file__).resolve().parents[1]


class EventInvoiceRevisionTests(unittest.TestCase):
    package = "app"

    def setUp(self):
        import os

        from app import application

        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.directory = Path(self.stack.enter_context(tempfile.TemporaryDirectory(prefix="drink-pos-revision-")))
        self.stack.enter_context(patch.dict(os.environ, test_environment(self.directory), clear=True))
        if self.package is None:
            sys.path.insert(0, str(ROOT / "app"))
            self.addCleanup(lambda: sys.path.remove(str(ROOT / "app")))
        app, self.legacy = application.create_app(self.package)
        self.client = self.stack.enter_context(TestClient(app))
        self.item = self.client.get("/api/config").json()["user_items"][0]
        self.event = self.post("start", name="Revisionstest")["event"]
        self.add_drink()

    def post(self, action, **values):
        response = self.client.post(f"/api/admin/event/{action}", json={"pin": PIN, **values})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def add_drink(self):
        response = self.client.post(
            "/api/event/add-drink", json={"item_id": self.item["id"], "event_id": self.event["id"], "quantity": 2}
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["line"]

    def bound(self, preview, **values):
        return {"expected_event_id": preview["event"]["id"], "expected_revision": preview["revision"], **values}

    def assert_rejected(self, payload):
        with self.legacy.get_conn() as conn:
            before = [tuple(row) for row in conn.execute("SELECT * FROM transactions ORDER BY id")]
            events = [tuple(row) for row in conn.execute("SELECT * FROM event_sessions ORDER BY id")]
        with (
            patch.object(self.legacy.event_service, "save_event_csv") as csv,
            patch.object(self.legacy.event_service, "generate_event_invoice_pdf") as pdf,
            patch.object(self.legacy.event_service, "send_event_invoice_email") as mail,
        ):
            response = self.client.post("/api/admin/event/end", json={"pin": PIN, **payload})
            self.assertEqual(response.status_code, 409, response.text)
            csv.assert_not_called()
            pdf.assert_not_called()
            mail.assert_not_called()
        with self.legacy.get_conn() as conn:
            self.assertEqual(before, [tuple(row) for row in conn.execute("SELECT * FROM transactions ORDER BY id")])
            self.assertEqual(events, [tuple(row) for row in conn.execute("SELECT * FROM event_sessions ORDER BY id")])
        output = self.directory / "events"
        self.assertFalse(list(output.iterdir()) if output.exists() else [])
        self.assertEqual(self.client.get("/api/event/active").json()["event"]["status"], "ACTIVE")

    def test_stale_booking_rejected_without_any_side_effect(self):
        preview = self.post("preview-end")
        self.add_drink()
        self.assert_rejected(self.bound(preview, create_invoice=True, email_invoice=True))

    def test_stale_quantity_revision_even_when_quantity_restored(self):
        preview = self.post("preview-end")
        line = preview["event"]["lines"][0]
        for revision, quantity in enumerate((0, 2)):
            self.post(
                "adjust-quantity",
                event_id=self.event["id"],
                line_id=line["line_id"],
                quantity=quantity,
                expected_revision=revision,
                reason="Korrektur",
                operation_id=f"revision-{revision}",
            )
        self.assert_rejected(self.bound(preview))

    def test_stale_manual_position(self):
        preview = self.post("preview-end")
        self.post(
            "manual-position",
            event_id=self.event["id"],
            description="Raum",
            unit="Stk",
            quantity="1,25",
            unit_price_eur="2,345",
            operation_id="manual-revision",
        )
        self.assert_rejected(self.bound(preview))

    def test_zero_effective_originals_remain_revision_bound(self):
        line = self.client.get("/api/event/active").json()["event"]["lines"][0]
        self.post(
            "adjust-quantity",
            event_id=self.event["id"],
            line_id=line["line_id"],
            quantity=0,
            expected_revision=0,
            reason="Nicht konsumiert",
            operation_id="zero-original",
        )
        preview = self.post("preview-end")
        self.assertEqual(preview["event"]["lines"], [])
        self.post(
            "adjust-quantity",
            event_id=self.event["id"],
            line_id=line["line_id"],
            quantity=1,
            expected_revision=1,
            reason="Korrektur",
            operation_id="restore-original",
        )
        self.post(
            "adjust-quantity",
            event_id=self.event["id"],
            line_id=line["line_id"],
            quantity=0,
            expected_revision=2,
            reason="Erneute Korrektur",
            operation_id="zero-original-again",
        )
        self.assertEqual(self.post("preview-end")["event"]["lines"], [])
        self.assert_rejected(self.bound(preview))

    def test_bound_comparison_holds_existing_immediate_writer_lock(self):
        import sqlite3

        preview = self.post("preview-end")
        original = self.legacy.event_service.event_invoice_preview

        def checked(conn, *args, **kwargs):
            self.assertTrue(conn.in_transaction)
            with closing(sqlite3.connect(self.legacy.DB_PATH, timeout=0)) as competitor:
                with self.assertRaisesRegex(sqlite3.OperationalError, "locked"):
                    competitor.execute("BEGIN IMMEDIATE")
            return original(conn, *args, **kwargs)

        with patch.object(self.legacy.event_service, "event_invoice_preview", side_effect=checked) as comparison:
            result = self.post("end", **self.bound(preview))
            comparison.assert_called_once()
        self.assertEqual(result["event"]["status"], "CLOSED")

    def test_foreign_event_and_missing_binding_half(self):
        preview = self.post("preview-end")
        self.assert_rejected({"expected_event_id": self.event["id"]})
        self.assert_rejected({"expected_revision": preview["revision"]})
        self.assert_rejected(self.bound(preview, expected_event_id=self.event["id"] + 1))
        self.post("end")  # explicitly preserve unbound legacy compatibility
        self.event = self.post("start", name="Ersatzveranstaltung")["event"]
        self.add_drink()
        # Existing earlier artifacts are not the subject of the rejection assertion.
        with patch.object(self.legacy.event_service, "close_event") as close:
            response = self.client.post("/api/admin/event/end", json={"pin": PIN, **self.bound(preview)})
            self.assertEqual(response.status_code, 409, response.text)
            close.assert_not_called()
        active = self.client.get("/api/event/active").json()["event"]
        self.assertEqual(active["id"], self.event["id"])
        response = self.client.post(
            "/api/admin/event/preview-end", json={"pin": PIN, "expected_event_id": preview["event"]["id"]}
        )
        self.assertEqual(response.status_code, 409, response.text)

    def test_monetary_and_invoice_options_bound(self):
        preview = self.post("preview-end")
        for values in (
            {"total_discount_percent": 10},
            {"total_discount_eur": "0,50"},
            {"line_discounts": {"1": 10}},
            {"create_invoice": True},
            {"email_invoice": True},
            {"copy_invoice_to_sender": True},
            {"include_invoice_qr": True},
            {"external_recipient": True, "external_recipient_name": "Gast"},
        ):
            with self.subTest(values=values):
                self.assert_rejected(self.bound(preview, **values))

    def test_invoice_settings_drift_bound(self):
        preview = self.post("preview-end")
        response = self.client.post(
            "/api/admin/invoice-settings/update", json={"pin": PIN, "invoice_iban": "DE89370400440532013000"}
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assert_rejected(self.bound(preview))

    def test_deterministic_serialization_and_unchanged_success(self):
        self.add_drink()
        first = self.post("preview-end", line_discounts={"1": "10,00", "2": 5}, total_discount_eur="0,50")
        second = self.post("preview-end", line_discounts={"2": "5.0", "1": 10}, total_discount_eur="0.500")
        self.assertEqual(first["revision"], second["revision"])
        self.assertRegex(first["revision"], r"^event-invoice-v1:[0-9a-f]{64}$")
        result = self.post("end", **self.bound(second, line_discounts={"1": 10, "2": 5}, total_discount_eur="0,50"))
        self.assertEqual(result["event"]["final_total_eur"], second["event"]["final_total_eur"])
        self.assertTrue(Path(result["artifacts"]["csv_path"]).is_file())
        self.assertIsNone(self.client.get("/api/event/active").json()["event"])


class EventInvoiceRevisionMainTests(EventInvoiceRevisionTests):
    package = None
