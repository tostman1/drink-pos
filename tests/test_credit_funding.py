"""DP-043 owner-approved manual funding and payout records (2026-12-14).

Distinct cashier cash/card deposits and manual payout records are ledger
entries only: a card deposit is a manual record without provider verification,
a payout record never executes or proves a transfer. No beverage revenue,
no debt change, no provider call; exact replay, action-bound operation keys,
nonnegative balances and source-linked compensation through the existing
correction contract.
"""

import importlib
import json
import sqlite3
import unittest

from fastapi import HTTPException

import test_backend as backend


class CreditFundingTests(unittest.TestCase):
    def setUp(self):
        self.fixture = backend.BackendFlowTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.tearDown)
        self.main = self.fixture.main
        self.person = self.fixture.first_person_and_item()[0]["id"]

    def apply(self, key, action, amount, reason="Explizite manuelle Buchung", **changes):
        from app.services.credit_ledger import append

        payload = dict(
            person_id=self.person,
            amount_cents=amount,
            reason=reason,
            operation_id=key,
            action=action,
            source_entry_id=None,
            confirmed=True,
        )
        payload.update(changes)
        with self.main.get_conn() as conn:
            return append(conn, payload)

    def state(self):
        from app.services.credit_ledger import read

        with self.main.get_conn() as conn:
            return read(conn, self.person)

    def snapshot(self):
        with self.main.get_conn() as conn:
            return {
                r[0]: [tuple(row) for row in conn.execute(f'SELECT * FROM "{r[0]}"')]
                for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            }

    def revenue_state(self):
        with self.main.get_conn() as conn:
            items = conn.execute("SELECT COUNT(*) FROM transaction_items WHERE person_id=?", (self.person,)).fetchone()[
                0
            ]
            lines = [
                tuple(row)
                for row in conn.execute(
                    "SELECT id,quantity,unit_price_eur FROM order_lines WHERE person_id=?", (self.person,)
                )
            ]
            types = [
                row[0]
                for row in conn.execute("SELECT type FROM transactions WHERE person_id=? ORDER BY id", (self.person,))
            ]
            sessions = conn.execute("SELECT COUNT(*) FROM self_payment_sessions").fetchone()[0]
        return items, lines, types, sessions

    def test_funding_deposits_increment_balance_with_distinct_audit_and_manual_flags(self):
        cash = self.apply("fund-cash", "fund_cash", 250)
        self.assertEqual(cash["balance_cents"], 250)
        self.assertEqual(cash["action"], "fund_cash")
        self.assertIs(cash["manual_record"], True)
        self.assertNotIn("provider_verified", cash)
        card = self.apply("fund-card", "fund_card", 150, expected_balance_cents=250)
        self.assertEqual(card["balance_cents"], 400)
        self.assertEqual(card["action"], "fund_card")
        self.assertIs(card["manual_record"], True)
        self.assertIs(card["provider_verified"], False)
        with self.main.get_conn() as conn:
            rows = [dict(r) for r in conn.execute("SELECT * FROM credit_entries ORDER BY id")]
            self.assertEqual([r["action"] for r in rows], ["adjust", "adjust"])
            self.assertEqual([r["amount_cents"] for r in rows], [250, 150])
            self.assertEqual([r["balance_cents"] for r in rows], [250, 400])
            self.assertEqual([r["operator"] for r in rows], ["sharedadmin", "sharedadmin"])
            transactions = [dict(r) for r in conn.execute("SELECT * FROM transactions ORDER BY id")]
            self.assertEqual([r["type"] for r in transactions], ["CREDIT_FUNDING_CASH", "CREDIT_FUNDING_CARD_RECORDED"])
            self.assertTrue(all(r["total"] == 0 for r in transactions))
            for row, action in zip(transactions, ("fund_cash", "fund_card")):
                audit = json.loads(row["details"])
                self.assertEqual(set(audit), {"memberID", "action", "reason", "operator"})
                self.assertEqual(audit["action"], action)
                self.assertEqual(audit["operator"], "sharedadmin")
        state = self.state()
        self.assertEqual(state["balance_cents"], 400)
        self.assertEqual([e["action"] for e in state["entries"]], ["fund_cash", "fund_card"])
        # A manual card deposit is a ledger record: no payment session, no provider trace.
        self.assertEqual(self.revenue_state()[3], 0)

    def test_payout_record_uses_positive_api_amount_and_debits_without_transfer(self):
        self.apply("fund", "fund_cash", 300)
        payout = self.apply("payout", "payout_record", 120, expected_balance_cents=300)
        self.assertEqual(payout["balance_cents"], 180)
        self.assertEqual(payout["action"], "payout_record")
        self.assertIs(payout["manual_record"], True)
        self.assertIs(payout["transfer_executed"], False)
        with self.main.get_conn() as conn:
            row = dict(conn.execute("SELECT * FROM credit_entries WHERE operation_id='payout'").fetchone())
            self.assertEqual(row["action"], "adjust")
            self.assertEqual(row["amount_cents"], -120)
            self.assertEqual(row["balance_cents"], 180)
            transaction = dict(
                conn.execute("SELECT * FROM transactions WHERE id=?", (row["transaction_id"],)).fetchone()
            )
            self.assertEqual(transaction["type"], "CREDIT_PAYOUT_RECORDED")
            self.assertEqual(transaction["total"], 0)
            self.assertEqual(json.loads(transaction["details"])["action"], "payout_record")
        state = self.state()
        self.assertEqual(state["balance_cents"], 180)
        entry = state["entries"][-1]
        self.assertEqual(entry["action"], "payout_record")
        self.assertEqual(entry["amount_cents"], -120)
        self.assertEqual(self.revenue_state()[3], 0)

    def test_funding_and_payout_validation_rejects_without_writes(self):
        self.apply("seed", "fund_cash", 100)
        invalid = (
            # non-positive or malformed amounts
            ("fund-cash-zero", "fund_cash", 0, {}),
            ("fund-cash-negative", "fund_cash", -50, {}),
            ("fund-card-float", "fund_card", 1.5, {}),
            ("fund-card-negative", "fund_card", -1, {}),
            ("payout-negative", "payout_record", -1, {}),
            ("payout-zero", "payout_record", 0, {}),
            ("payout-float", "payout_record", 0.5, {}),
            # source entries stay adjust-only, manual entries carry none
            ("fund-with-source", "fund_cash", 50, {"source_entry_id": 1}),
            ("payout-with-source", "payout_record", 50, {"source_entry_id": 1}),
            # unknown action and missing confirmation/reason
            ("unknown-action", "fund", 50, {}),
            ("unconfirmed", "fund_cash", 50, {"confirmed": False}),
            ("no-reason", "fund_cash", 50, {"reason": "  "}),
            # stale balance guard
            ("stale-balance", "fund_cash", 50, {"expected_balance_cents": 999}),
        )
        for key, action, amount, changes in invalid:
            before = self.snapshot()
            with self.subTest(key=key), self.assertRaises(HTTPException):
                self.apply(key, action, amount, **changes)
            self.assertEqual(self.snapshot(), before)
        # Payout beyond the available balance is a conflict, not a validation error.
        with self.assertRaises(HTTPException) as too_much:
            self.apply("payout-too-much", "payout_record", 101)
        self.assertEqual(too_much.exception.status_code, 409)
        # Exact full balance payout stays allowed and leaves zero, not negative.
        self.assertEqual(self.apply("payout-all", "payout_record", 100)["balance_cents"], 0)
        with self.assertRaises(HTTPException):
            self.apply("payout-below-zero", "payout_record", 1)

    def test_exact_replay_and_action_collision_on_shared_operation_key(self):
        first = self.apply("shared", "fund_cash", 200)
        before = self.snapshot()
        self.assertEqual(self.apply("shared", "fund_cash", 200), first)
        self.assertEqual(self.snapshot(), before)
        fund_id = first["entry_id"]
        conflicts = (
            ("shared", "payout_record", 200, {}),
            ("shared", "fund_card", 200, {}),
            ("shared", "adjust", 200, {}),
            ("shared", "fund_cash", 201, {}),
            ("shared", "fund_cash", 200, {"reason": "Andere Begründung"}),
            ("shared", "correct", -200, {"source_entry_id": fund_id}),
        )
        for key, action, amount, changes in conflicts:
            with self.subTest(key=key, action=action), self.assertRaises(HTTPException) as conflict:
                self.apply(key, action, amount, **changes)
            self.assertEqual(conflict.exception.status_code, 409)
        self.assertEqual(self.snapshot(), before)
        # Payout replay retains the exact original result, including the debit.
        self.apply("seed2", "fund_cash", 500, expected_balance_cents=200)
        payout = self.apply("shared-payout", "payout_record", 100, expected_balance_cents=700)
        self.assertEqual(payout["balance_cents"], 600)
        self.assertEqual(self.apply("shared-payout", "payout_record", 100), payout)
        self.assertEqual(self.state()["balance_cents"], 600)
        self.assertEqual(len(self.state()["entries"]), 3)

    def test_no_beverage_revenue_or_debt_change_from_funding_and_payout(self):
        from fastapi.testclient import TestClient

        client = TestClient(self.main.app)
        before = self.revenue_state()
        debt_before = client.get(f"/api/kassa/person/{self.person}").json()["total"]
        self.apply("fund-a", "fund_cash", 500)
        self.apply("fund-b", "fund_card", 100)
        self.apply("payout-a", "payout_record", 300)
        after = self.revenue_state()
        debt_after = client.get(f"/api/kassa/person/{self.person}").json()["total"]
        self.assertEqual(after[0], before[0])  # no new transaction_items
        self.assertEqual(after[1], before[1])  # booking lines unchanged
        self.assertEqual(
            after[2], before[2] + ["CREDIT_FUNDING_CASH", "CREDIT_FUNDING_CARD_RECORDED", "CREDIT_PAYOUT_RECORDED"]
        )
        self.assertEqual(after[3], before[3])  # no payment sessions
        self.assertEqual(debt_after, debt_before)  # outstanding debt unchanged

    def test_compensation_of_funding_and_payout_entries_uses_existing_correct_contract(self):
        fund = self.apply("cf", "fund_cash", 500)
        payout = self.apply("cp", "payout_record", 200, expected_balance_cents=500)
        # Payout entry (stored debit) is compensated by the positive correction.
        correction_payout = self.apply(
            "cc1", "correct", 200, source_entry_id=payout["entry_id"], expected_balance_cents=300
        )
        self.assertEqual(correction_payout["balance_cents"], 500)
        self.assertEqual(self.apply("cc1", "correct", 200, source_entry_id=payout["entry_id"]), correction_payout)
        # Funding entry (stored credit) is compensated by the exact negative correction.
        correction_fund = self.apply(
            "cc2", "correct", -500, source_entry_id=fund["entry_id"], expected_balance_cents=500
        )
        self.assertEqual(correction_fund["balance_cents"], 0)
        before = self.snapshot()
        for key, action, amount, source in (
            ("cc3", "correct", -100, fund["entry_id"]),
            ("cc4", "correct", -500, fund["entry_id"]),
            ("cc5", "correct", 100, payout["entry_id"]),
        ):
            with self.subTest(key=key), self.assertRaises(HTTPException):
                self.apply(key, action, amount, source_entry_id=source)
        self.assertEqual(self.snapshot(), before)
        with self.main.get_conn() as conn:
            rows = [dict(r) for r in conn.execute("SELECT * FROM credit_entries ORDER BY id")]
            self.assertEqual([r["action"] for r in rows], ["adjust", "adjust", "correct", "correct"])
            self.assertEqual([r["amount_cents"] for r in rows], [500, -200, 200, -500])
            self.assertEqual([r["balance_cents"] for r in rows], [500, 300, 500, 0])
            types = [r[0] for r in conn.execute("SELECT type FROM transactions ORDER BY id")]
        self.assertEqual(
            types, ["CREDIT_FUNDING_CASH", "CREDIT_PAYOUT_RECORDED", "CREDIT_CORRECTION", "CREDIT_CORRECTION"]
        )

    def test_faulty_insert_rolls_back_funding_and_payout_without_partial_writes(self):
        self.apply("seed", "fund_cash", 100)
        with self.main.get_conn() as conn:
            conn.execute(
                "CREATE TRIGGER funding_fault BEFORE INSERT ON transactions "
                "WHEN NEW.type IN ('CREDIT_FUNDING_CARD_RECORDED','CREDIT_PAYOUT_RECORDED') "
                "BEGIN SELECT RAISE(ABORT,'fault'); END"
            )
            conn.commit()
        before = self.snapshot()
        for key, action, amount in (("fault-card", "fund_card", 50), ("fault-payout", "payout_record", 40)):
            with self.subTest(action=action), self.assertRaises(sqlite3.IntegrityError):
                self.apply(key, action, amount, expected_balance_cents=100)
            self.assertEqual(self.snapshot(), before)
        # After the rolled-back faults the ledger stays usable and consistent.
        with self.main.get_conn() as conn:
            conn.execute("DROP TRIGGER funding_fault")
            conn.commit()
        self.assertEqual(self.apply("after", "payout_record", 30, expected_balance_cents=100)["balance_cents"], 70)
        self.assertEqual(self.state()["balance_cents"], 70)
        self.assertEqual(len(self.state()["entries"]), 2)

    def test_served_api_requires_fresh_pin_and_returns_action_specific_contracts(self):
        from fastapi.testclient import TestClient

        for module in (self.main, importlib.import_module("app.main")):
            with self.subTest(module=module.__name__):
                client = TestClient(module.app)
                path = "/api/admin/people/credit"
                for action, amount in (("fund_cash", 100), ("fund_card", 100), ("payout_record", 100)):
                    payload = dict(
                        person_id=self.person,
                        action=action,
                        amount_cents=amount,
                        reason="Served manuelle Buchung",
                        operation_id=f"served-{module.__name__}-{action}",
                        confirmed=True,
                    )
                    before = self.snapshot()
                    for pin in (None, "wrong"):
                        response = client.post(path, json={**payload, "pin": pin})
                        self.assertEqual(response.status_code, 403)
                    self.assertEqual(self.snapshot(), before)
                    response = client.post(path, json={**payload, "pin": backend.PIN})
                    self.assertEqual(response.status_code, 200, response.text)
                    self.assertEqual(response.headers["cache-control"], "no-store")
                    body = response.json()
                    self.assertEqual(body["person_id"], self.person)
                    self.assertEqual(body["currency"], "EUR")
                    self.assertEqual(body["action"], action)
                    self.assertIs(body["manual_record"], True)
                    self.assertGreaterEqual(body["balance_cents"], 0)
                    if action == "fund_card":
                        self.assertIs(body["provider_verified"], False)
                    if action == "payout_record":
                        self.assertIs(body["transfer_executed"], False)
                    # Exact replay through the served endpoint with a fresh PIN.
                    self.assertEqual(client.post(path, json={**payload, "pin": backend.PIN}).json(), body)

    def test_statistics_classifies_manual_records_and_corrections_without_revenue(self):
        from fastapi.testclient import TestClient

        client = TestClient(self.main.app)
        item = self.fixture.first_person_and_item()[1]
        self.assertEqual(
            client.post("/api/add-drink", json={"person_id": self.person, "item_id": item["id"]}).status_code, 200
        )
        self.assertEqual(client.post("/api/admin/cashup", json={"pin": backend.PIN}).status_code, 200)
        self.assertEqual(client.post("/api/pay", json={"pin": backend.PIN, "person_id": self.person}).status_code, 200)
        before = client.post("/api/admin/statistics", json={"pin": backend.PIN}).json()
        with self.main.get_conn() as conn:
            originals = [tuple(r) for r in conn.execute("SELECT * FROM transaction_items")]
            self.assertGreater(
                conn.execute("SELECT COUNT(*) FROM transaction_items WHERE kind='PAID_CASH'").fetchone()[0], 0
            )
        cash = self.apply("stats-cash", "fund_cash", 500)
        card = self.apply("stats-card", "fund_card", 100)
        payout = self.apply("stats-payout", "payout_record", 200)
        self.apply("stats-adjust", "adjust", 50)
        result = client.post("/api/admin/statistics", json={"pin": backend.PIN}).json()
        credit = result["credit"]
        self.assertEqual(credit["cash_funding_recorded_cents"], 500)
        self.assertEqual(credit["card_funding_recorded_cents"], 100)
        self.assertEqual(credit["payout_recorded_cents"], 200)
        self.assertEqual(credit["adjustments_cents"], 50)
        self.assertEqual(credit["corrections_cents"], 0)
        self.assertEqual(credit["remaining_liability_cents"], 450)
        self.assertEqual(result["kpis"], before["kpis"])
        self.assertEqual(result["open"], before["open"])
        self.apply("stats-undo-payout", "correct", 200, source_entry_id=payout["entry_id"])
        self.apply("stats-undo-cash", "correct", -500, source_entry_id=cash["entry_id"])
        self.apply("stats-undo-card", "correct", -100, source_entry_id=card["entry_id"])
        result = client.post("/api/admin/statistics", json={"pin": backend.PIN}).json()
        credit = result["credit"]
        self.assertEqual(credit["corrections_cents"], -400)
        self.assertEqual(credit["cash_funding_recorded_cents"], 500)
        self.assertEqual(credit["card_funding_recorded_cents"], 100)
        self.assertEqual(credit["payout_recorded_cents"], 200)
        self.assertEqual(credit["remaining_liability_cents"], 50)
        self.assertEqual(
            credit["remaining_liability_cents"],
            credit["cash_funding_recorded_cents"]
            + credit["card_funding_recorded_cents"]
            - credit["payout_recorded_cents"]
            + credit["adjustments_cents"]
            + credit["corrections_cents"]
            - credit["consumed_cents"],
        )
        self.assertEqual(result["kpis"], before["kpis"])
        with self.main.get_conn() as conn:
            self.assertEqual([tuple(r) for r in conn.execute("SELECT * FROM transaction_items")], originals)

    def test_served_history_shows_funding_and_payout_transaction_types(self):
        from fastapi.testclient import TestClient

        self.apply("hist-cash", "fund_cash", 110)
        self.apply("hist-card", "fund_card", 90)
        self.apply("hist-payout", "payout_record", 60)
        client = TestClient(self.main.app)
        with self.main.get_conn() as conn:
            row = conn.execute("SELECT timestamp FROM transactions WHERE type='CREDIT_FUNDING_CASH'").fetchone()
        day = row[0][:10]
        for action_type in ("CREDIT_FUNDING_CASH", "CREDIT_FUNDING_CARD_RECORDED", "CREDIT_PAYOUT_RECORDED"):
            with self.subTest(action_type=action_type):
                response = client.post(
                    "/api/admin/transactions/filter",
                    json=dict(pin=backend.PIN, action_type=action_type, date_from=day, date_to=day),
                )
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(len(response.json()["rows"]), 1)
        state = self.state()
        self.assertEqual(state["balance_cents"], 140)
        self.assertEqual([e["action"] for e in state["entries"]], ["fund_cash", "fund_card", "payout_record"])


if __name__ == "__main__":
    unittest.main()
