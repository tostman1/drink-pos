"""DP-043 approved cash-up-only automation and explicit exact-cent settlement."""

import unittest

from fastapi.testclient import TestClient

import test_backend as backend
from app.services.credit_ledger import append, read


class CreditSettlementTests(unittest.TestCase):
    def setUp(self):
        self.fixture = backend.BackendFlowTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.tearDown)
        self.main = self.fixture.main
        self.person, self.item = self.fixture.first_person_and_item()
        self.person_id = self.person["id"]
        self.client = TestClient(self.main.app)

    def fund(self, amount):
        with self.main.get_conn() as conn:
            return append(
                conn,
                dict(
                    person_id=self.person_id,
                    action="adjust",
                    amount_cents=amount,
                    reason="Bestätigtes Testguthaben",
                    operation_id="fund",
                    source_entry_id=None,
                    confirmed=True,
                ),
            )

    def balance(self):
        with self.main.get_conn() as conn:
            return read(conn, self.person_id)["balance_cents"]

    def book(self, count=2):
        for _ in range(count):
            self.main.add_drink(self.main.AddDrinkRequest(person_id=self.person_id, item_id=self.item["id"]))

    def configure(self, enabled):
        response = self.client.post(
            "/api/admin/people/credit",
            json=dict(
                pin=backend.PIN,
                person_id=self.person_id,
                action="configure_auto_use",
                enabled=enabled,
                confirmed=True,
                reason="Guthaben beim Kassensturz verwenden",
                operation_id="configure",
            ),
        )
        self.assertEqual(response.status_code, 200, response.text)

    def debt_cents(self):
        return round(self.main.kassa_person(self.person_id)["total"] * 100)

    def settle_payload(self, amount=37, key="settle"):
        return dict(
            pin=backend.PIN,
            person_id=self.person_id,
            action="settle",
            amount_cents=amount,
            expected_revision=self.main.kassa_person(self.person_id)["revision"],
            expected_balance_cents=self.balance(),
            confirmed=True,
            reason="Offene Originalbuchungen ausgleichen",
            operation_id=key,
        )

    def test_partial_single_unit_remaining_cash_payment_logs_only_residual_cents(self):
        self.fund(37)
        self.book(1)
        original = self.debt_cents()
        response = self.client.post("/api/admin/people/credit", json=self.settle_payload())
        self.assertEqual(response.status_code, 200, response.text)
        current = self.main.kassa_person(self.person_id)
        result = self.main.kassa_pay(
            self.main.KassaPayRequest(pin=backend.PIN, person_id=self.person_id, expected_revision=current["revision"])
        )
        self.assertEqual(round(result["total"] * 100), original - 37)
        self.assertEqual(self.debt_cents(), 0)
        with self.main.get_conn() as conn:
            self.assertEqual(
                round(conn.execute("SELECT SUM(total) FROM transactions WHERE type='PAID_CASH'").fetchone()[0] * 100),
                original - 37,
            )
            self.assertEqual(
                conn.execute("SELECT quantity FROM transaction_items WHERE kind='CONSUME'").fetchone()[0], 1
            )

    def test_cashup_credit_excludes_attributed_round_consumption(self):
        self.fund(1000)
        self.configure(True)
        self.book(2)
        response = self.client.post("/api/round-request", json={"person_id": self.person_id, "quantity": 1})
        self.assertEqual(response.status_code, 200, response.text)
        result = self.main.admin_cashup(self.main.CashupRequest(pin=backend.PIN))
        unit_cents = round(self.item["price"] * 100)
        self.assertEqual(result["credit_used_cents"], unit_cents)
        with self.main.get_conn() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM credit_round_sources").fetchone()[0], 1)
            self.assertEqual(conn.execute("SELECT SUM(amount_cents) FROM credit_allocations").fetchone()[0], unit_cents)

    def test_partial_cash_reporting_keeps_original_cost_snapshot_not_residual_profit(self):
        self.fund(37)
        self.book(1)
        self.assertEqual(self.client.post("/api/admin/people/credit", json=self.settle_payload()).status_code, 200)
        current = self.main.kassa_person(self.person_id)
        self.main.kassa_pay(
            self.main.KassaPayRequest(pin=backend.PIN, person_id=self.person_id, expected_revision=current["revision"])
        )
        with self.main.get_conn() as conn:
            consume = conn.execute("SELECT * FROM transaction_items WHERE kind='CONSUME'").fetchone()
            paid = conn.execute("SELECT * FROM transaction_items WHERE kind='PAID_CASH'").fetchone()
            self.assertEqual(paid["purchase_total_eur"], consume["purchase_total_eur"])
            self.assertEqual(paid["profit_eur"], consume["profit_eur"])

    def test_settled_line_never_merges_newer_booking_or_allows_quantity_correction(self):
        self.fund(37)
        self.book(1)
        self.assertEqual(self.client.post("/api/admin/people/credit", json=self.settle_payload()).status_code, 200)
        before = self.debt_cents()
        self.book(1)
        with self.main.get_conn() as conn:
            rows = conn.execute(
                "SELECT id,quantity FROM order_lines WHERE person_id=? AND quantity>0 ORDER BY id", (self.person_id,)
            ).fetchall()
            self.assertEqual(len(rows), 2)
            from app.services.credit_settlement import guard_line
            from fastapi import HTTPException

            with self.assertRaises(HTTPException):
                guard_line(conn, rows[0]["id"])
        self.assertGreater(self.debt_cents(), before)

    def test_oldest_original_source_and_equal_timestamp_id_tie(self):
        self.fund(37)
        self.book(2)
        with self.main.get_conn() as conn:
            sources = conn.execute(
                "SELECT transaction_item_id FROM booking_sources ORDER BY transaction_item_id"
            ).fetchall()
        response = self.client.post("/api/admin/people/credit", json=self.settle_payload())
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["allocations"][0]["source_transaction_item_id"], sources[0][0])

    def test_sql_guards_immutable_evidence_and_unsafe_compensation(self):
        import sqlite3

        self.fund(37)
        self.book(1)
        result = self.client.post("/api/admin/people/credit", json=self.settle_payload())
        self.assertEqual(result.status_code, 200, result.text)
        with self.main.get_conn() as conn:
            for statement in (
                "UPDATE credit_allocations SET amount_cents=1",
                "DELETE FROM credit_settlements",
                "INSERT OR REPLACE INTO credit_allocations SELECT * FROM credit_allocations",
                "INSERT INTO credit_allocations(credit_entry_id,source_transaction_item_id,original_order_line_id,amount_cents) SELECT credit_entry_id,source_transaction_item_id,original_order_line_id,10000 FROM credit_allocations",
            ):
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(statement)
                conn.rollback()
            payload = dict(
                person_id=self.person_id,
                action="correct",
                amount_cents=37,
                source_entry_id=result.json()["entry_id"],
                confirmed=True,
                reason="Unsafe restoration",
                operation_id="restore",
            )
            from fastapi import HTTPException

            with self.assertRaises(HTTPException):
                append(conn, payload)
        self.assertEqual(self.balance(), 0)

    def test_statistics_separates_credit_liability_and_consumption(self):
        self.fund(100)
        self.book(1)
        self.assertEqual(self.client.post("/api/admin/people/credit", json=self.settle_payload()).status_code, 200)
        response = self.client.post("/api/admin/statistics", json={"pin": backend.PIN})
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertEqual(result["credit"]["consumed_cents"], 37)
        self.assertEqual(result["credit"]["remaining_liability_cents"], 63)
        self.assertEqual(result["kpis"]["revenue_eur"], 0)

    def test_stale_balance_revision_and_overpayment_preserve_all_state(self):
        self.fund(37)
        self.book(1)
        before = self.debt_cents()
        payload = self.settle_payload()
        for changes in ({"expected_balance_cents": 38}, {"expected_revision": "stale"}, {"amount_cents": 38}):
            response = self.client.post("/api/admin/people/credit", json=dict(payload, **changes))
            self.assertEqual(response.status_code, 409, response.text)
            self.assertEqual(self.balance(), 37)
            self.assertEqual(self.debt_cents(), before)

    def test_fault_after_ledger_debit_rolls_back_debt_audit_credit_and_receipt(self):
        self.fund(37)
        self.book(1)
        before = self.debt_cents()
        with self.main.get_conn() as conn:
            counts = [
                conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                for table in ("transactions", "credit_entries", "operation_receipts")
            ]
            conn.execute(
                "CREATE TRIGGER settlement_fault BEFORE INSERT ON credit_allocations BEGIN SELECT RAISE(ABORT,'test fault'); END"
            )
            conn.commit()
        response = self.client.post("/api/admin/people/credit", json=self.settle_payload())
        self.assertEqual(response.status_code, 500)
        self.assertEqual(self.balance(), 37)
        self.assertEqual(self.debt_cents(), before)
        with self.main.get_conn() as conn:
            self.assertEqual(
                [
                    conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                    for table in ("transactions", "credit_entries", "operation_receipts")
                ],
                counts,
            )

    def test_auto_cashup_does_not_net_historical_debt_and_keyed_replay_ignores_new_booking(self):
        self.book(1)
        self.main.admin_cashup(self.main.CashupRequest(pin=backend.PIN))
        historical = self.debt_cents()
        self.fund(1000)
        self.configure(True)
        self.book(1)
        req = self.main.CashupRequest(pin=backend.PIN, operation_id="cashup-replay")
        result = self.main.admin_cashup(req)
        self.assertEqual(self.debt_cents(), historical)
        after = self.balance()
        self.book(1)
        self.assertEqual(self.main.admin_cashup(req), result)
        self.assertEqual(self.balance(), after)

    def test_active_local_claim_and_unknown_provider_reject_before_any_debit(self):
        self.fund(37)
        self.book(1)
        from app.services.payment_request_store import SQLitePaymentRequestStore

        with self.main.get_conn() as conn:
            line = conn.execute(
                "SELECT id FROM order_lines WHERE person_id=? AND quantity>0", (self.person_id,)
            ).fetchone()[0]
            database = conn.execute("PRAGMA database_list").fetchone()[2]
        store = SQLitePaymentRequestStore(database)
        store.create(
            operation_id="claim",
            member_id=self.person_id,
            order_line_ids=[line],
            config_revision="cfg",
            provider="sumup",
            merchant_code="synthetic",
        )
        response = self.client.post("/api/admin/people/credit", json=self.settle_payload())
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(self.balance(), 37)

    def test_concurrent_settlement_same_snapshot_cannot_double_debit(self):
        from concurrent.futures import ThreadPoolExecutor

        self.fund(100)
        self.book(1)
        first = self.settle_payload(37, "first")
        second = dict(first, operation_id="second")
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(
                executor.map(lambda p: self.client.post("/api/admin/people/credit", json=p), [first, second])
            )
        self.assertEqual(sorted(r.status_code for r in results), [200, 409])
        self.assertEqual(self.balance(), 63)

    def test_concurrent_cashup_manual_settlement_conserves_credit_and_debt(self):
        from concurrent.futures import ThreadPoolExecutor

        self.fund(1000)
        self.configure(True)
        self.book(1)
        original = self.debt_cents()
        payload = self.settle_payload()
        with ThreadPoolExecutor(max_workers=2) as executor:
            manual = executor.submit(self.client.post, "/api/admin/people/credit", json=payload)
            cashup = executor.submit(self.client.post, "/api/admin/cashup", json={"pin": backend.PIN})
            results = [manual.result(), cashup.result()]
        self.assertEqual(results[1].status_code, 200, results[1].text)
        self.assertIn(results[0].status_code, (200, 409))
        self.assertEqual(self.balance(), 1000 - original)
        self.assertEqual(self.debt_cents(), 0)

    def test_concurrent_local_claim_and_credit_have_only_one_winner(self):
        from concurrent.futures import ThreadPoolExecutor
        from app.services.payment_request_store import SQLitePaymentRequestStore

        self.fund(37)
        self.book(1)
        payload = self.settle_payload()
        with self.main.get_conn() as conn:
            database = conn.execute("PRAGMA database_list").fetchone()[2]
            line = conn.execute(
                "SELECT id FROM order_lines WHERE person_id=? AND quantity>0", (self.person_id,)
            ).fetchone()[0]

        def claim():
            try:
                SQLitePaymentRequestStore(database).create(
                    operation_id="race-claim",
                    member_id=self.person_id,
                    order_line_ids=[line],
                    config_revision="cfg",
                    provider="sumup",
                    merchant_code="synthetic",
                )
                return True
            except ValueError:
                return False

        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(claim)
            second = executor.submit(self.client.post, "/api/admin/people/credit", json=payload)
            claimed, settled = first.result(), second.result().status_code == 200
        self.assertNotEqual(claimed, settled)
        self.assertEqual(self.balance(), 37 if claimed else 0)

    def test_unknown_provider_rejects_settlement_and_cashup_without_writes(self):
        self.fund(37)
        self.configure(True)
        self.book(1)
        payload = self.settle_payload()
        with self.main.get_conn() as conn:
            conn.execute(
                "INSERT INTO self_payment_sessions(person_id,client_payment_id,status,amount_eur,amount_cents,revision,created_at,updated_at) VALUES(?,'unknown-credit','UNKNOWN',1,100,'synthetic','then','then')",
                (self.person_id,),
            )
            conn.commit()
        self.assertEqual(self.client.post("/api/admin/people/credit", json=payload).status_code, 409)
        self.assertEqual(self.client.post("/api/admin/cashup", json={"pin": backend.PIN}).status_code, 409)
        self.assertEqual(self.balance(), 37)
        with self.main.get_conn() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM credit_allocations").fetchone()[0], 0)

    def test_reminder_freezes_exact_residual_and_full_quantity_claim_fails_closed(self):
        from app.services.reminder_store import SQLiteReminderStore
        from app.services.payment_request_store import SQLitePaymentRequestStore

        self.fund(37)
        self.book(1)
        original = self.debt_cents()
        self.assertEqual(self.client.post("/api/admin/people/credit", json=self.settle_payload()).status_code, 200)
        with self.main.get_conn() as conn:
            conn.execute("INSERT INTO member_contacts VALUES(?,'synthetic@example.org')", (self.person_id,))
            conn.commit()
            database = conn.execute("PRAGMA database_list").fetchone()[2]
            line = conn.execute(
                "SELECT id FROM order_lines WHERE person_id=? AND quantity>0", (self.person_id,)
            ).fetchone()[0]
        store = SQLiteReminderStore(database)
        preview = store.preview(operation_id="residual-preview", member_ids=(self.person_id,), mode="MANUAL_NO_LINK")
        self.assertEqual(preview["recipients"][0]["amount_cents"], original - 37)
        self.assertEqual(store.read("residual-preview"), preview)
        with self.assertRaises(ValueError):
            SQLitePaymentRequestStore(database).create(
                operation_id="partial-claim",
                member_id=self.person_id,
                order_line_ids=[line],
                config_revision="cfg",
                provider="sumup",
                merchant_code="synthetic",
            )

    def test_multiple_bookings_leave_credit_unchanged_and_default_cashup_does_not_settle(self):
        self.fund(500)
        self.book()
        before = self.debt_cents()
        self.assertEqual(self.balance(), 500)
        self.main.admin_cashup(self.main.CashupRequest(pin=backend.PIN))
        self.assertEqual(self.balance(), 500)
        self.assertEqual(self.debt_cents(), before)

    def test_enabled_cashup_consumes_only_current_tally_with_sufficient_credit(self):
        self.fund(1000)
        self.configure(True)
        self.book()
        before = self.debt_cents()
        self.assertEqual(self.balance(), 1000)
        self.main.admin_cashup(self.main.CashupRequest(pin=backend.PIN))
        self.assertEqual(self.balance(), 1000 - before)
        self.assertEqual(self.debt_cents(), 0)
        self.main.admin_cashup(self.main.CashupRequest(pin=backend.PIN))
        self.assertEqual(self.balance(), 1000 - before)

    def test_enabled_cashup_preserves_exact_unpaid_remainder_when_credit_is_insufficient(self):
        self.fund(37)
        self.configure(True)
        self.book()
        before = self.debt_cents()
        self.assertGreater(before, 37)
        self.main.admin_cashup(self.main.CashupRequest(pin=backend.PIN))
        self.assertEqual(self.balance(), 0)
        self.assertEqual(self.debt_cents(), before - 37)

    def test_explicitly_disabled_cashup_preserves_debt_and_credit(self):
        self.fund(500)
        self.configure(False)
        self.book()
        before = self.debt_cents()
        self.main.admin_cashup(self.main.CashupRequest(pin=backend.PIN))
        self.assertEqual(self.balance(), 500)
        self.assertEqual(self.debt_cents(), before)

    def test_explicit_partial_settlement_replays_and_preserves_original_booking_snapshots(self):
        self.fund(37)
        self.book()
        before = self.main.kassa_person(self.person_id)
        with self.main.get_conn() as conn:
            originals = [tuple(row) for row in conn.execute("SELECT * FROM transaction_items ORDER BY id")]
            prices = [tuple(row) for row in conn.execute("SELECT id,unit_price_eur FROM order_lines ORDER BY id")]
        payload = dict(
            pin=backend.PIN,
            person_id=self.person_id,
            action="settle",
            amount_cents=37,
            expected_revision=before["revision"],
            expected_balance_cents=37,
            operation_id="partial-settlement",
            confirmed=True,
            reason="Offene Getränkeposten teilweise ausgleichen",
        )
        first = self.client.post("/api/admin/people/credit", json=payload)
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(self.balance(), 0)
        self.assertEqual(self.debt_cents(), round(before["total"] * 100) - 37)
        self.assertEqual(self.client.post("/api/admin/people/credit", json=payload).json(), first.json())
        self.assertEqual(self.balance(), 0)
        changed = dict(payload, amount_cents=36)
        self.assertEqual(self.client.post("/api/admin/people/credit", json=changed).status_code, 409)
        with self.main.get_conn() as conn:
            actual = [tuple(row) for row in conn.execute("SELECT * FROM transaction_items ORDER BY id")]
            self.assertEqual(actual[: len(originals)], originals)
            self.assertEqual(
                [tuple(row) for row in conn.execute("SELECT id,unit_price_eur FROM order_lines ORDER BY id")], prices
            )


if __name__ == "__main__":
    unittest.main()
