"""DP-045 disposable exact synthetic top-up; not live provider evidence."""

import sqlite3
import asyncio
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import timedelta

import test_hosted_reconciliation as hosted
import test_payment_request_store as local_requests
from app.services import credit_ledger
from fastapi import HTTPException


class HostedTopupTests(unittest.TestCase):
    def setUp(self):
        self.base = hosted.HostedReconciliationTests()
        self.base.base = local_requests.PaymentRequestStoreTests()
        self.base.base.setUp()
        self.addCleanup(self.base.base.doCleanups)
        self.base.path = self.base.base.path
        self.base.lookup = hosted.Lookup()
        self.base.store = self.base.new_store()
        self.path = self.base.path
        # No local request or hosted debt intent is fabricated for a topup.
        self.bind()

    def bind(self, **overrides):
        values = dict(
            intent_id="topup",
            operation_id="fund",
            member_id=100,
            provider="sumup",
            config_revision="revision",
            merchant_code="merchant",
            checkout_id="topup-checkout",
            checkout_reference="topup",
            amount_cents=500,
            currency="EUR",
        )
        values.update(overrides)
        return self.base.store.bind_synthetic_topup(**values)

    def exact(self, transaction="topup-transaction"):
        self.base.exact("topup-checkout", "topup", transaction)

    def fund(self, store=None, **overrides):
        values = dict(operation_id="fund", member_id=100, amount_cents=500, provider_transaction_id="topup-transaction")
        values.update(overrides)
        return (store or self.base.store).fund_synthetic_topup("topup", **values)

    def test_exact_funding_once_replay_original_and_separation(self):
        self.exact()
        self.base.store.reconcile("topup", owner="worker")
        result = self.fund()
        self.assertEqual(result["balance_cents"], 500)
        self.assertTrue(result["synthetic_only"])
        self.assertFalse(result["provider_verified"])
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.row_factory = sqlite3.Row
            credit_ledger.append_in_transaction(
                conn,
                dict(
                    person_id=100,
                    amount_cents=100,
                    action="adjust",
                    confirmed=True,
                    reason="Later independent entry",
                    operation_id="later",
                ),
            )
            self.assertEqual(
                conn.execute("SELECT type,total FROM transactions WHERE id=?", (result["transaction_id"],)).fetchone()[
                    "total"
                ],
                0,
            )
            self.assertEqual(conn.execute("SELECT count(*) FROM transaction_items").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT quantity FROM order_lines WHERE id=100").fetchone()[0], 2)
            self.assertEqual(conn.execute("SELECT sum(amount_cents) FROM credit_entries").fetchone()[0], 600)
        before = self.path.read_bytes()
        self.assertEqual(self.fund(store=self.base.new_store()), result)
        self.assertEqual(self.path.read_bytes(), before)
        for change in (
            dict(operation_id="other"),
            dict(member_id=101),
            dict(amount_cents=501),
            dict(provider_transaction_id="other"),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.fund(**change)

    def test_unknown_late_restart_and_two_funders(self):
        self.assertEqual(self.base.store.reconcile("topup", owner="worker")["state"], "UNKNOWN")
        with self.assertRaises(ValueError):
            self.fund()
        self.base.base.now += timedelta(days=30)
        self.exact()
        self.base.new_store().reconcile("topup", owner="restart")
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.fund(store=self.base.new_store()), range(2)))
        self.assertEqual(results[0], results[1])
        with closing(sqlite3.connect(self.path)) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM credit_entries").fetchone()[0], 1)

    def test_immutable_binding_and_typed_positive_bounds(self):
        before = self.path.read_bytes()
        self.bind()
        self.assertEqual(self.path.read_bytes(), before)
        for change in (
            dict(amount_cents=True),
            dict(amount_cents=0),
            dict(amount_cents=5.01),
            dict(currency="USD"),
            dict(member_id=999),
            dict(operation_id="other"),
            dict(checkout_id="other"),
            dict(provider="fake"),
        ):
            with self.subTest(change=change), self.assertRaises((ValueError, HTTPException)):
                self.bind(**change)

    def test_faults_financial_marker_and_receipt_rollback(self):
        self.exact()
        self.base.store.reconcile("topup", owner="worker")
        for stage in ("after-topup-financial", "after-topup-marker", "after-topup-evidence"):

            def fault(point, conn):
                if point == stage:
                    raise OSError("synthetic fault")

            before = self.path.read_bytes()
            with self.subTest(stage=stage), self.assertRaises(OSError):
                self.fund(store=self.base.new_store(fault=fault))
            self.assertEqual(self.path.read_bytes(), before)

    def test_uncertain_and_mismatched_receipts_never_fund(self):
        for outcome in (TimeoutError("secret"), dict(status="FAILED"), dict(status="PAID", transaction_id=None)):
            self.base.lookup.fixture.queue_checkout("topup-checkout", outcome)
            self.assertEqual(self.base.store.reconcile("topup", owner="worker")["state"], "UNKNOWN")
            with self.assertRaises(ValueError):
                self.fund()

        class Cancel(hosted.Lookup):
            def lookup_checkout(self, identifier):
                raise asyncio.CancelledError("secret")

        self.assertEqual(self.base.new_store(lookup=Cancel()).reconcile("topup", owner="worker")["state"], "UNKNOWN")
        self.exact()
        self.base.lookup.fixture._queues["transaction"]["topup-transaction"][0]["amount"] = 5.01
        self.assertEqual(self.base.store.reconcile("topup", owner="worker")["state"], "UNKNOWN")
        with closing(sqlite3.connect(self.path)) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM credit_entries").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT count(*) FROM hosted_topup_receipts").fetchone()[0], 0)

    def test_concurrent_lookup_fence_and_expired_old_owner(self):
        seen = []

        class Racing(hosted.Lookup):
            def lookup_checkout(inner, identifier):
                seen.append(self.base.store.reconcile("topup", owner="busy")["state"])
                with closing(sqlite3.connect(self.path, timeout=0)) as conn, conn:
                    conn.execute("UPDATE order_lines SET updated_at='unrelated' WHERE id=100")
                self.base.base.now += timedelta(seconds=31)
                self.exact()
                seen.append(self.base.store.reconcile("topup", owner="takeover")["state"])
                return dict(status="FAILED")

        view = self.base.new_store(lookup=Racing()).reconcile("topup", owner="old", lease_seconds=30)
        self.assertEqual(seen, ["LEASED", "VERIFIED_HELD"])
        self.assertEqual(view["receipt"]["transaction_id"], "topup-transaction")
        self.assertEqual(len([e for e in view["events"] if e["state"] == "VERIFIED_HELD"]), 1)
        self.fund()

    def test_lookup_commit_faults_leave_no_credit_and_restart_safe(self):
        for stage in ("after-lease", "after-receipt", "before-result-commit"):
            self.exact()

            def fault(point, conn):
                if point == stage:
                    raise OSError("synthetic fault")

            before = self.path.read_bytes()
            with self.subTest(stage=stage), self.assertRaises(OSError):
                self.base.new_store(fault=fault).reconcile("topup", owner="worker")
            if stage == "after-lease":
                self.assertEqual(self.path.read_bytes(), before)
            with closing(sqlite3.connect(self.path)) as conn:
                self.assertEqual(conn.execute("SELECT count(*) FROM hosted_topup_receipts").fetchone()[0], 0)
                self.assertEqual(conn.execute("SELECT count(*) FROM credit_entries").fetchone()[0], 0)
            self.base.base.now += timedelta(seconds=61)
        self.exact()
        self.base.new_store().reconcile("topup", owner="restart")
        self.fund()

    def test_financial_holds_before_funding_and_replay_before_holds(self):
        self.exact()
        self.base.store.reconcile("topup", owner="worker")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute(
                "INSERT INTO self_payment_sessions(person_id,status,amount_eur,amount_cents,revision,created_at,updated_at) VALUES(100,'UNKNOWN',5,500,'synthetic','synthetic','synthetic')"
            )
        before = self.path.read_bytes()
        with self.assertRaises(HTTPException):
            self.fund()
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.base.store.read("topup")["state"], "VERIFIED_HELD")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("DELETE FROM self_payment_sessions")
        result = self.fund()
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("INSERT INTO round_requests(person_id,requested_at) VALUES(100,'synthetic')")
        self.assertEqual(self.fund(), result)

    def test_receipt_collision_cross_debt_and_other_topup_both_directions(self):
        self.exact()
        self.base.store.reconcile("topup", owner="worker")
        self.fund()
        self.bind(
            intent_id="second", operation_id="second-fund", checkout_id="second-checkout", checkout_reference="second"
        )
        self.base.exact("second-checkout", "second", "topup-transaction")
        self.assertEqual(self.base.store.reconcile("second", owner="worker")["state"], "INTERVENTION")
        self.base.base.create()
        self.base.bind()
        self.base.exact(transaction="topup-transaction")
        self.assertEqual(self.base.store.reconcile("intent", owner="worker")["state"], "INTERVENTION")
        # Cross-purpose ID/checkout/reference collisions are guarded even with SQL.
        with closing(sqlite3.connect(self.path)) as conn:
            for field in ("intent_id", "checkout_id", "checkout_reference"):
                with self.subTest(field=field), self.assertRaises(sqlite3.IntegrityError):
                    columns = [
                        "'collision'",
                        "'collision-op'",
                        "'CREDIT_TOPUP'",
                        "100",
                        "capability",
                        "provider",
                        "config_revision",
                        "merchant_code",
                        "'collision-checkout'",
                        "'collision-reference'",
                        "amount_cents",
                        "currency",
                        "created_at",
                    ]
                    columns[{"intent_id": 0, "checkout_id": 8, "checkout_reference": 9}[field]] = field
                    conn.execute(
                        "INSERT INTO hosted_topup_intents SELECT " + ",".join(columns) + " FROM hosted_provider_intents"
                    )
                conn.rollback()

    def test_immutable_evidence_and_no_compensation_abuse(self):
        self.exact()
        self.base.store.reconcile("topup", owner="worker")
        result = self.fund()
        with closing(sqlite3.connect(self.path)) as conn:
            conn.row_factory = sqlite3.Row
            for table in (
                "hosted_topup_intents",
                "hosted_topup_events",
                "hosted_topup_receipts",
                "hosted_topup_fundings",
            ):
                for statement in (
                    f"DELETE FROM {table}",
                    f"UPDATE {table} SET intent_id=intent_id",
                    f"INSERT OR REPLACE INTO {table} SELECT * FROM {table}",
                ):
                    with self.subTest(statement=statement), self.assertRaises(sqlite3.IntegrityError):
                        conn.execute(statement)
                    conn.rollback()
            with self.assertRaises(sqlite3.IntegrityError):
                credit_ledger.append_in_transaction(
                    conn,
                    dict(
                        person_id=100,
                        amount_cents=-500,
                        action="correct",
                        source_entry_id=result["entry_id"],
                        confirmed=True,
                        reason="Not authorized refund",
                        operation_id="abuse",
                    ),
                )

    def test_debt_receipt_cannot_be_reused_for_topup(self):
        self.base.base.create()
        self.base.bind()
        self.base.exact(transaction="topup-transaction")
        self.base.store.reconcile("intent", owner="debt-worker")
        self.exact()
        view = self.base.store.reconcile("topup", owner="topup-worker")
        self.assertEqual(view["state"], "INTERVENTION")
        self.assertIsNone(view["receipt"])
        with self.assertRaises(ValueError):
            self.fund()

    def test_no_debt_required_and_missing_member_fails_closed(self):
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("DELETE FROM order_lines")
        self.exact()
        self.base.store.reconcile("topup", owner="worker")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            # Simulate forbidden legacy writer damage with FK enforcement absent.
            conn.execute("DELETE FROM people WHERE id=100")
        before = self.path.read_bytes()
        with self.assertRaises(HTTPException):
            self.fund()
        self.assertEqual(self.path.read_bytes(), before)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("INSERT INTO people(id,name) VALUES(100,'Synthetic member')")
        self.assertEqual(self.fund()["balance_cents"], 500)

    def test_concurrent_distinct_members_same_receipt_credit_only_one(self):
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("INSERT INTO people(id,name) VALUES(101,'Other synthetic member')")
        self.bind(
            intent_id="other",
            operation_id="other-fund",
            member_id=101,
            checkout_id="other-checkout",
            checkout_reference="other",
        )
        self.exact()
        self.base.exact("other-checkout", "other", "topup-transaction")
        # Separate injected fixtures share only the same immutable provider evidence.
        with ThreadPoolExecutor(max_workers=2) as pool:
            views = list(
                pool.map(lambda intent: self.base.new_store().reconcile(intent, owner=intent), ["topup", "other"])
            )
        self.assertEqual(sorted(v["state"] for v in views), ["INTERVENTION", "VERIFIED_HELD"])
        winner = next(v["intent"] for v in views if v["receipt"])
        self.base.store.fund_synthetic_topup(
            winner["intent_id"],
            operation_id=winner["operation_id"],
            member_id=winner["member_id"],
            amount_cents=500,
            provider_transaction_id="topup-transaction",
        )
        with closing(sqlite3.connect(self.path)) as conn:
            self.assertEqual(conn.execute("SELECT count(*),sum(amount_cents) FROM credit_entries").fetchone(), (1, 500))


if __name__ == "__main__":
    unittest.main()
