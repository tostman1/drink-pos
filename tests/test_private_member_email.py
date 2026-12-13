"""DP-042 served private contact boundary and additive schema regressions.

The same regressions run through both production import modes: the ``app.main``
package bootstrap and the legacy top-level ``main`` entrypoint. Financial
history (orders, transactions, named events, self-pay sessions) must survive a
contact clear unchanged, and public kassa/self-pay/agent/export responses must
never carry the private address.
"""

import os
import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from scripts.standard_checks import test_environment

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = ROOT / "app"
PIN = "1234"
AGENT_TOKEN = "dp042-agent-token"
FINANCIAL_TABLES = (
    "order_lines",
    "transactions",
    "transaction_items",
    "event_sessions",
    "event_lines",
    "self_payment_sessions",
    "paid_round_units",
    "round_events",
    "client_operations",
)


class PrivateMemberEmailTests:
    """Shared DP-042 served regressions; concrete subclasses bind the import mode."""

    MODE = "app"

    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory(prefix="drink-pos-dp042-")))
        self.stack.enter_context(patch.dict(os.environ, test_environment(self.root), clear=True))
        os.environ["DRINK_POS_AGENT_TOKEN"] = AGENT_TOKEN
        os.environ["PAYMENT_PROVIDER"] = "test"
        from app import application
        from app.db import schema

        if self.MODE == "main":
            sys.path.insert(0, str(APP_DIR))
            self.stack.callback(self._remove_app_path)
            import db.schema as top_level_schema

            self.stack.callback(
                top_level_schema.configure_runtime,
                top_level_schema.DB_PATH,
                top_level_schema.ENV_PIN_CODE,
                top_level_schema.ENV_PIN_FROM_ENV,
                top_level_schema.get_conn,
            )
        self.stack.callback(
            schema.configure_runtime, schema.DB_PATH, schema.ENV_PIN_CODE, schema.ENV_PIN_FROM_ENV, schema.get_conn
        )
        app, self.legacy = application.create_app(None if self.MODE == "main" else "app")
        self.client = self.stack.enter_context(TestClient(app))
        self.person = self.client.get("/api/people").json()[0]["id"]

    @staticmethod
    def _remove_app_path() -> None:
        try:
            sys.path.remove(str(APP_DIR))
        except ValueError:
            pass

    def contact(self, **changes):
        return self.client.post("/api/admin/people/contact", json={"pin": PIN, "person_id": self.person, **changes})

    def assert_public_responses_hide_email(self, marker: str) -> None:
        headers = {"Authorization": f"Bearer {AGENT_TOKEN}"}
        responses = [
            self.client.get("/api/kassa/people"),
            self.client.get(f"/api/kassa/person/{self.person}"),
            self.client.get(f"/api/kassa/person/{self.person}/history"),
            self.client.get("/api/self-pay/config"),
            self.client.get("/api/self-pay/people"),
            self.client.get(f"/api/self-pay/person/{self.person}"),
            self.client.get("/api/agent/state", headers=headers),
            self.client.post("/api/agent/person", json={"person_id": self.person}, headers=headers),
            self.client.post("/api/admin/export/transactions", json={"pin": PIN}),
            self.client.post("/api/admin/export/report", json={"pin": PIN}),
            self.client.post("/api/admin/export/open-balances", json={"pin": PIN}),
            self.client.post("/api/admin/export/open-lines", json={"pin": PIN}),
            self.client.post("/api/admin/export/item-summary", json={"pin": PIN}),
        ]
        for response in responses:
            self.assertEqual(response.status_code, 200, f"{response.request.method} {response.request.url}")
            self.assertNotIn(marker, response.text)

    def test_normalize_noop_clear_and_private_audit(self):
        private = "Local.Case@EXAMPLE.ORG"
        response = self.contact(email="  " + private + "  ")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["email"], "Local.Case@example.org")
        self.assertEqual(response.headers["cache-control"], "no-store")
        with self.legacy.get_conn() as conn:
            before = [tuple(r) for r in conn.execute("SELECT * FROM transactions")]
        self.assertEqual(self.contact().json()["email"], "Local.Case@example.org")
        self.contact(email="Local.Case@example.org")
        with self.legacy.get_conn() as conn:
            self.assertEqual(before, [tuple(r) for r in conn.execute("SELECT * FROM transactions")])
        for path, method in [("/api/people", "get"), ("/api/admin/overview", "post")]:
            response = getattr(self.client, method)(path, **({"json": {"pin": PIN}} if method == "post" else {}))
            self.assertNotIn("Local.Case", response.text)
        self.assertEqual(self.contact(email="").json()["email"], None)
        with self.legacy.get_conn() as conn:
            rows = [tuple(r) for r in conn.execute("SELECT * FROM transactions")]
            self.assertEqual(rows[:-1], before)
            self.assertNotIn("Local.Case", str(rows))
            self.assertIn("admin", str(rows))

    def test_auth_and_validation_never_echo_private_input(self):
        for pin in (None, "wrong"):
            response = self.contact(pin=pin, email="Secret@example.org")
            self.assertIn(response.status_code, (400, 403))
            self.assertNotIn("Secret", response.text)
            self.assertEqual(response.headers["cache-control"], "no-store")
        for value in (
            "Secret",
            "Secret@@example.org",
            "Secret@example",
            "Secret\n@example.org",
            "Secret @example.org",
            "Secret@-example.org",
            "Secret@exam_ple.org",
            "Secret" * 50 + "@example.org",
            123,
            ["Secret@example.org"],
        ):
            with self.subTest(value_type=type(value).__name__):
                response = self.contact(email=value)
                self.assertEqual(response.status_code, 400, response.text)
                self.assertNotIn("Secret", response.text)
                self.assertEqual(response.headers["cache-control"], "no-store")
        response = self.client.post("/api/admin/people/contact", content='{"email":"Secret@example.org",')
        self.assertEqual(response.status_code, 400)
        self.assertNotIn("Secret", response.text)

    def test_duplicates_and_financial_rows_survive_clear(self):
        second = self.client.post("/api/admin/people/create", json={"pin": PIN, "name": "Contact Two"}).json()["id"]
        for person in (self.person, second):
            self.assertEqual(self.contact(person_id=person, email="Shared@example.org").status_code, 200)
        with self.legacy.get_conn() as conn:
            snapshots = {
                table: [tuple(r) for r in conn.execute(f"SELECT * FROM {table}")]
                for table in ("order_lines", "transaction_items", "event_lines", "self_payment_sessions")
            }
        self.contact(email=None)
        with self.legacy.get_conn() as conn:
            for table, rows in snapshots.items():
                self.assertEqual(rows, [tuple(r) for r in conn.execute(f"SELECT * FROM {table}")])
        self.assertEqual(self.contact(person_id=second).json()["email"], "Shared@example.org")

    def test_populated_history_survives_clear_and_public_responses_hide_email(self):
        marker = "HistoryProbe@example.org"
        self.assertEqual(self.contact(email=marker).status_code, 200, "seed contact")
        config = self.client.get("/api/config").json()
        item = next(entry for entry in config["user_items"] if entry["name"] != "1 Runde")
        added = self.client.post("/api/add-drink", json={"person_id": self.person, "item_id": item["id"]})
        self.assertEqual(added.status_code, 200, added.text)
        self.assertEqual(
            self.client.post("/api/pay", json={"pin": PIN, "person_id": self.person}).json()["status"], "paid"
        )
        started = self.client.post("/api/admin/event/start", json={"pin": PIN, "name": "DP042 History"})
        self.assertEqual(started.status_code, 200, started.text)
        event_line = self.client.post("/api/event/add-drink", json={"item_id": item["id"], "quantity": 1})
        self.assertEqual(event_line.status_code, 200, event_line.text)
        selfpay_line = self.client.post("/api/add-drink", json={"person_id": self.person, "item_id": item["id"]})
        self.assertEqual(selfpay_line.status_code, 200, selfpay_line.text)
        preview = self.client.get(f"/api/self-pay/person/{self.person}").json()
        self.assertTrue(preview["can_self_pay"], preview)
        self_pay = self.client.post(
            "/api/self-pay/pay",
            json={
                "person_id": self.person,
                "expected_revision": preview["revision"],
                "client_payment_id": "dp042-history-selfpay-1",
            },
        )
        self.assertEqual(self_pay.json()["status"], "paid", self_pay.text)
        # While the address is stored, every public surface must stay clean.
        self.assert_public_responses_hide_email(marker)
        with self.legacy.get_conn() as conn:
            snapshots = {
                table: [tuple(r) for r in conn.execute(f"SELECT * FROM {table}")] for table in FINANCIAL_TABLES
            }
        self.assertNotIn(marker, str(snapshots))
        self.assertEqual(self.contact(email=None).json()["email"], None)
        with self.legacy.get_conn() as conn:
            for table, rows in snapshots.items():
                after = [tuple(r) for r in conn.execute(f"SELECT * FROM {table}")]
                if table == "transactions":
                    # Only the secret-free clear audit may be appended.
                    self.assertEqual(after[:-1], rows)
                    self.assertEqual(after[-1][2], "MEMBER_EMAIL_CLEARED")
                else:
                    self.assertEqual(after, rows)
                self.assertNotIn(marker, str(after))

    def test_audit_failure_returns_generic_500_without_private_details(self):
        self.assertEqual(self.contact(email="PreExisting@example.org").status_code, 200, "seed contact")
        marker = "AuditFailureLeak@example.org"
        with self.legacy.get_conn() as conn:
            before = [tuple(r) for r in conn.execute("SELECT * FROM transactions")]

        def failing_audit(conn, *args, **kwargs):
            raise RuntimeError(f"unexpected DB failure {marker}")

        with patch.object(self.legacy, "log_transaction", side_effect=failing_audit):
            response = self.contact(email=f"New.{marker}")
        self.assertEqual(response.status_code, 500, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.json()["detail"], "Kontaktanfrage konnte nicht verarbeitet werden")
        self.assertNotIn(marker, response.text)
        # Contact and audit writes roll back together; the old address survives.
        self.assertEqual(self.contact().json()["email"], "PreExisting@example.org")
        with self.legacy.get_conn() as conn:
            after = [tuple(r) for r in conn.execute("SELECT * FROM transactions")]
        self.assertEqual(after, before)
        self.assertNotIn(marker, str(after))


class AppMainImportModeTests(PrivateMemberEmailTests, unittest.TestCase):
    """Served through the ``app.main`` package entrypoint."""

    MODE = "app"


class MainImportModeTests(PrivateMemberEmailTests, unittest.TestCase):
    """Served through the legacy top-level ``main`` entrypoint."""

    MODE = "main"


if __name__ == "__main__":
    unittest.main()
