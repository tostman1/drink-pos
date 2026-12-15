"""DP-043 durable credit foundation; no debt/payment inference or provider calls."""

import json
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
import importlib

from fastapi import HTTPException

import test_backend as backend


class CreditLedgerTests(unittest.TestCase):
    def setUp(self):
        self.fixture = backend.BackendFlowTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.tearDown)
        self.main = self.fixture.main
        self.person = self.fixture.first_person_and_item()[0]["id"]

    def apply(self, key="one", amount=100, **changes):
        from app.services.credit_ledger import append

        payload = dict(
            person_id=self.person,
            amount_cents=amount,
            reason="Explizite Anpassung",
            operation_id=key,
            action="adjust",
            source_entry_id=None,
            confirmed=True,
        )
        payload.update(changes)
        with self.main.get_conn() as conn:
            return append(conn, payload)

    def snapshot(self):
        with self.main.get_conn() as conn:
            return {
                r[0]: [tuple(row) for row in conn.execute(f'SELECT * FROM "{r[0]}"')]
                for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            }

    def test_zero_opening_and_exact_replay_after_intervening_entries(self):
        from app.services.credit_ledger import read

        with self.main.get_conn() as conn:
            self.assertEqual(read(conn, self.person)["balance_cents"], 0)
        before = self.snapshot()
        first = self.apply()
        self.apply("two", -40)
        self.assertEqual(self.apply(), first)
        after = self.snapshot()
        for table in before:
            if table not in {"credit_entries", "transactions", "sqlite_sequence"}:
                self.assertEqual(after[table], before[table], table)
        self.assertEqual(first["balance_cents"], 100)
        self.assertEqual(len(after["credit_entries"]), 2)
        with self.main.get_conn() as conn:
            details = json.loads(
                conn.execute("SELECT details FROM transactions ORDER BY id DESC LIMIT 1").fetchone()[0]
            )
        self.assertEqual(set(details), {"memberID", "action", "reason", "operator"})
        self.assertEqual(details["operator"], "sharedadmin")

    def test_invalid_negative_overflow_conflict_no_writes(self):
        self.apply()
        for changes in (
            {"amount_cents": True},
            {"amount_cents": 1.0},
            {"amount_cents": 0},
            {"amount_cents": -101},
            {"amount_cents": 2**63},
            {"reason": " "},
            {"reason": "x" * 501},
            {"confirmed": False},
            {"person_id": True},
            {"expected_balance_cents": 99},
            {"source_entry_id": 1},
            {"reason": "different", "operation_id": "one"},
        ):
            before = self.snapshot()
            with self.subTest(changes=changes), self.assertRaises(HTTPException):
                self.apply("invalid", **changes)
            self.assertEqual(self.snapshot(), before)
        self.apply("maximum", 2**63 - 1 - 100)
        with self.assertRaises(HTTPException):
            self.apply("overflow", 1)

    def test_compensation_exact_source_once_and_replay(self):
        first = self.apply()
        correction = dict(action="correct", source_entry_id=first["entry_id"])
        result = self.apply("correction", -100, **correction)
        self.assertEqual(result["balance_cents"], 0)
        self.assertEqual(self.apply("correction", -100, **correction), result)
        before = self.snapshot()
        for amount in (-99, -100):
            with self.assertRaises(HTTPException):
                self.apply("another", amount, **correction)
        with self.assertRaises(HTTPException):
            self.apply("recursive", 100, action="correct", source_entry_id=result["entry_id"])
        self.assertEqual(self.snapshot(), before)

    def test_sql_immutability_source_constraints_and_fault_rollback(self):
        self.apply()
        with self.main.get_conn() as conn:
            audit = conn.execute("SELECT transaction_id FROM credit_entries").fetchone()[0]
            for sql in (
                "UPDATE credit_entries SET reason='changed'",
                "DELETE FROM credit_entries",
                "UPDATE credit_entries SET amount_cents=200",
                "INSERT OR REPLACE INTO credit_entries SELECT * FROM credit_entries",
                f"UPDATE transactions SET details='changed' WHERE id={audit}",
                f"DELETE FROM transactions WHERE id={audit}",
                f"INSERT OR REPLACE INTO transactions SELECT * FROM transactions WHERE id={audit}",
            ):
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(sql)
            conn.rollback()
            conn.execute(
                "CREATE TRIGGER credit_fault BEFORE INSERT ON credit_entries BEGIN SELECT RAISE(ABORT,'fault'); END"
            )
            conn.commit()
        before = self.snapshot()
        with self.assertRaises(sqlite3.IntegrityError):
            self.apply("fault", 10)
        self.assertEqual(self.snapshot(), before)

    def test_audit_insert_fault_rolls_back_and_sql_rejects_forged_source_and_balance(self):
        self.apply()
        with self.main.get_conn() as conn:
            row = dict(conn.execute("SELECT * FROM credit_entries").fetchone())
            for changes in (
                {"balance_cents": -1},
                {"amount_cents": 50, "balance_cents": 149},
                {"action": "correct", "source_entry_id": row["id"], "amount_cents": -99, "balance_cents": 1},
                {"action": "correct", "source_entry_id": 999, "amount_cents": -100, "balance_cents": 0},
            ):
                fake = dict(row, operation_id="forged", transaction_id=999, id=999)
                fake.update(changes)
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(
                        "INSERT INTO credit_entries("
                        + ",".join(fake)
                        + ") VALUES("
                        + ",".join("?" for _ in fake)
                        + ")",
                        tuple(fake.values()),
                    )
            conn.rollback()
            conn.execute(
                "CREATE TRIGGER credit_audit_fault BEFORE INSERT ON transactions WHEN NEW.type='CREDIT_ADJUSTMENT' BEGIN SELECT RAISE(ABORT,'fault'); END"
            )
            conn.commit()
        before = self.snapshot()
        with self.assertRaises(sqlite3.IntegrityError):
            self.apply("audit-fault", 10)
        self.assertEqual(self.snapshot(), before)

    def test_competing_double_debit_serializes(self):
        self.apply(amount=100)

        def debit(key):
            try:
                return self.apply(key, -80)["balance_cents"]
            except HTTPException as exc:
                return exc.status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(debit, ["debit-a", "debit-b"]))
        self.assertEqual(sorted(results), [20, 409])

    def test_concurrent_identical_replay_and_spent_credit_correction_block(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.apply("same", 100), range(2)))
        self.assertEqual(results[0], results[1])
        self.apply("spent", -80)
        before = self.snapshot()
        with self.assertRaises(HTTPException):
            self.apply("compensate-spent", -100, action="correct", source_entry_id=results[0]["entry_id"])
        self.assertEqual(self.snapshot(), before)

    def test_cross_member_source_and_changed_payload_binding(self):
        original = self.apply()
        other = self.main.list_people()[1]["id"]
        for changes in (
            {"person_id": other},
            {"amount_cents": 101},
            {"reason": "Andere Begründung"},
            {"action": "correct", "source_entry_id": original["entry_id"], "amount_cents": -100},
        ):
            before = self.snapshot()
            with self.assertRaises(HTTPException) as conflict:
                self.apply("one", **changes)
            self.assertEqual(conflict.exception.status_code, 409)
            self.assertEqual(self.snapshot(), before)
        with self.assertRaises(HTTPException):
            self.apply("cross-member", -100, person_id=other, action="correct", source_entry_id=original["entry_id"])

    def test_served_both_imports_auth_fresh_pin_and_no_contacts(self):
        from fastapi.testclient import TestClient

        # Earlier full-suite cases may retain app.main with a disposed fixture DB.
        # Reassemble both import modes against this test's current environment.
        packaged = importlib.reload(importlib.import_module("app.main"))
        for module in (self.main, packaged):
            with self.subTest(module=module.__name__):
                # Both assembled runtime modes register the actual handler.
                client = TestClient(module.app)
                payload = dict(person_id=self.person, action="read", pin=backend.PIN)
                response = client.post("/api/admin/people/credit", json=payload)
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.headers["cache-control"], "no-store")
                self.assertEqual(
                    set(response.json()), {"person_id", "currency", "balance_cents", "entries", "auto_use_at_cashup"}
                )
                before = self.snapshot()
                for pin in (None, "wrong"):
                    request = dict(
                        payload,
                        action="adjust",
                        amount_cents=100,
                        confirmed=True,
                        reason="Anpassung",
                        operation_id="auth",
                        pin=pin,
                    )
                    self.assertEqual(client.post("/api/admin/people/credit", json=request).status_code, 403)
                self.assertEqual(self.snapshot(), before)
                request = dict(
                    payload,
                    action="adjust",
                    amount_cents=100,
                    confirmed=True,
                    reason="Anpassung",
                    operation_id="endpoint-" + module.__name__,
                )
                response = client.post("/api/admin/people/credit", json=request)
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(client.post("/api/admin/people/credit", json=request).json(), response.json())
                request["pin"] = "wrong"
                self.assertEqual(client.post("/api/admin/people/credit", json=request).status_code, 403)

    def test_explicit_nonpositive_sql_ids_cannot_corrupt_balance_order(self):
        self.apply()
        before = self.snapshot()
        for identity in (-1, -2, 0):
            with self.subTest(identity=identity), self.main.get_conn() as conn:
                original = dict(conn.execute("SELECT * FROM credit_entries").fetchone())
                audit = conn.execute(
                    "INSERT INTO transactions(person_id,type,total,details,timestamp) VALUES(?,'CREDIT_ADJUSTMENT',0,'test','2026-12-13 12:00:00')",
                    (self.person,),
                ).lastrowid
                forged = dict(
                    original,
                    id=identity,
                    amount_cents=50,
                    balance_cents=150,
                    operation_id="negative-id",
                    transaction_id=audit,
                )
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(
                        "INSERT INTO credit_entries("
                        + ",".join(forged)
                        + ") VALUES("
                        + ",".join("?" for _ in forged)
                        + ")",
                        tuple(forged.values()),
                    )
                conn.rollback()
            self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.apply("after-rejection", 50)["balance_cents"], 150)

    def test_credit_audit_is_visible_in_served_same_day_history(self):
        from fastapi.testclient import TestClient

        self.apply()
        with self.main.get_conn() as conn:
            timestamp = conn.execute("SELECT timestamp FROM transactions WHERE type='CREDIT_ADJUSTMENT'").fetchone()[0]
        payload = dict(
            pin=backend.PIN, action_type="CREDIT_ADJUSTMENT", date_from=timestamp[:10], date_to=timestamp[:10]
        )
        response = TestClient(self.main.app).post("/api/admin/transactions/filter", json=payload)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(len(response.json()["rows"]), 1)


if __name__ == "__main__":
    unittest.main()
