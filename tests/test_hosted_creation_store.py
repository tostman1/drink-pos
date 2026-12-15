"""RL-14/DP-045 irreversible synthetic creation, not live payment proof."""

import asyncio
import sqlite3
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import timedelta

import test_payment_request_store as local
from test_hosted_reconciliation import Lookup
from app.services.hosted_creation import SQLiteHostedCreationStore
from app.services.hosted_reconciliation import SQLiteHostedReconciliationStore
from app.services.sumup import SumUpConfig, SumUpError, SyntheticHostedCheckoutTransport
from app.services.statistics import log_transaction, log_transaction_item


class Transport(SyntheticHostedCheckoutTransport):
    def __init__(self, callback=None):
        self.calls = []
        self.callback = callback

    def create_checkout(self, payload):
        self.calls.append(payload)
        if self.callback:
            return self.callback(payload)
        return dict(id="checkout", hosted_checkout_url="https://checkout.sumup.com/pay/checkout", **payload)


class HostedCreationStoreTests(unittest.TestCase):
    def setUp(self):
        self.base = local.PaymentRequestStoreTests()
        self.base.setUp()
        self.addCleanup(self.base.doCleanups)
        self.path = self.base.path
        self.request = self.base.create()
        self.cfg = SumUpConfig("https://unused.invalid", "SYNTHETIC_SECRET", "merchant")
        self.lookup = Lookup()
        self.central = SQLiteHostedReconciliationStore(self.path, lookup=self.lookup, clock=lambda: self.base.now)
        self.transport = Transport()

    def store(self, fault=None, transport=None):
        return SQLiteHostedCreationStore(
            self.path,
            cfg=self.cfg,
            transport=transport or self.transport,
            reconciliation=self.central,
            clock=lambda: self.base.now,
            fault=fault,
        )

    def issue(self, store=None, **overrides):
        values = dict(
            operation_id="creation",
            request_id="op",
            config_revision="revision",
            checkout_reference="reference",
            owner="worker",
        )
        values.update(overrides)
        return (store or self.store()).issue_synthetic(**values)

    def test_durable_before_io_outside_write_lock_and_exact_replay(self):
        def call(payload):
            with closing(sqlite3.connect(self.path, timeout=0)) as conn:
                conn.execute("BEGIN IMMEDIATE")
                self.assertEqual(conn.execute("SELECT count(*) FROM hosted_creation_attempts").fetchone()[0], 1)
                self.assertEqual(conn.execute("SELECT count(*) FROM hosted_creation_results").fetchone()[0], 0)
                conn.rollback()
            self.assertEqual(payload["valid_until"], self.request["expires_at"])
            return dict(id="checkout", hosted_checkout_url="https://checkout.sumup.com/pay/checkout", **payload)

        self.transport.callback = call
        result = self.issue()
        self.assertEqual(result["state"], "BOUND")
        self.assertIsNotNone(result["checkout_url"])
        self.assertFalse(result["paid"])
        self.assertFalse(result["provider_verified"])
        raw = self.path.read_bytes()
        self.assertEqual(self.issue(owner="restart"), result)
        self.assertEqual(raw, self.path.read_bytes())
        self.assertEqual(len(self.transport.calls), 1)
        self.assertEqual(self.base.store.read("op")["provider_state"], "NOT_ISSUED")
        self.assertNotIn("SYNTHETIC_SECRET", repr(result))

    def test_unknown_timeout_conflict_cancel_corrupt_and_unsafe_url_never_retry(self):
        outcomes = [
            TimeoutError("SYNTHETIC_SECRET"),
            SumUpError("unknown", "secret", 409),
            asyncio.CancelledError(),
            None,
            dict(id="checkout", hosted_checkout_url="https://evil.invalid"),
            dict(id="checkout", checkout_reference="wrong"),
        ]
        for index, outcome in enumerate(outcomes):
            with self.subTest(index=index):
                target = self.path.with_name(f"unknown-{index}.db")
                with closing(sqlite3.connect(self.path)) as src, closing(sqlite3.connect(target)) as dest:
                    src.backup(dest)

                def call(payload):
                    if isinstance(outcome, BaseException):
                        raise outcome
                    return outcome

                transport = Transport(call)
                central = SQLiteHostedReconciliationStore(target, lookup=self.lookup, clock=lambda: self.base.now)
                store = SQLiteHostedCreationStore(
                    target, cfg=self.cfg, transport=transport, reconciliation=central, clock=lambda: self.base.now
                )
                result = self.issue(store)
                self.assertEqual(result["state"], "UNKNOWN")
                self.assertIsNone(result["checkout_url"])
                self.base.now += timedelta(seconds=1)
                self.assertEqual(self.issue(store)["state"], "UNKNOWN")
                self.assertEqual(len(transport.calls), 1)
                with closing(sqlite3.connect(target)) as conn:
                    self.assertEqual(conn.execute("SELECT count(*) FROM local_payment_history").fetchone()[0], 1)
                    self.assertEqual(conn.execute("SELECT count(*) FROM hosted_provider_intents").fetchone()[0], 0)
                self.assertNotIn("SYNTHETIC_SECRET", repr(result))

    def test_concurrent_owner_cannot_recreate_or_complete_another_attempt(self):
        entered, release = threading.Event(), threading.Event()

        def call(payload):
            entered.set()
            self.assertTrue(release.wait(5))
            return dict(id="checkout", hosted_checkout_url="https://checkout.sumup.com/pay/checkout", **payload)

        self.transport.callback = call
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(self.issue)
            self.assertTrue(entered.wait(5))
            second = self.issue(owner="other")
            self.assertEqual(second["state"], "UNKNOWN")
            release.set()
            self.assertEqual(first.result()["state"], "BOUND")
        self.assertEqual(len(self.transport.calls), 1)

    def test_fault_boundaries_rollback_or_permanent_hold_and_result_recovery(self):
        for stage in (
            "before-attempt-commit",
            "after-attempt-commit",
            "after-provider",
            "before-result-commit",
            "after-result-commit",
            "before-binding",
            "after-binding",
            "before-binding-commit",
        ):
            with self.subTest(stage=stage):
                target = self.path.with_name(stage + ".db")
                with closing(sqlite3.connect(self.path)) as src, closing(sqlite3.connect(target)) as dest:
                    src.backup(dest)
                transport = Transport()
                central = SQLiteHostedReconciliationStore(target, lookup=self.lookup, clock=lambda: self.base.now)

                def fault(point, conn):
                    if point == stage:
                        raise OSError("synthetic fault")

                def new(fault=None):
                    return SQLiteHostedCreationStore(
                        target,
                        cfg=self.cfg,
                        transport=transport,
                        reconciliation=central,
                        clock=lambda: self.base.now,
                        fault=fault,
                    )

                before = target.read_bytes()
                with self.assertRaises(OSError):
                    self.issue(new(fault))
                if stage == "before-attempt-commit":
                    self.assertEqual(target.read_bytes(), before)
                replay = self.issue(new())
                held = stage in {"after-attempt-commit", "after-provider", "before-result-commit"}
                self.assertEqual(replay["state"], "UNKNOWN" if held else "BOUND")
                self.assertEqual(len(transport.calls), 0 if stage == "after-attempt-commit" else 1)

    def test_expired_invalidated_drift_and_revision_reject_before_attempt(self):
        for mutation in ("expiry", "invalidate", "drift", "revision"):
            target = self.path.with_name(mutation + ".db")
            with closing(sqlite3.connect(self.path)) as src, closing(sqlite3.connect(target)) as dest:
                src.backup(dest)
            now = self.base.now + timedelta(days=15) if mutation == "expiry" else self.base.now
            if mutation == "invalidate":
                local.SQLitePaymentRequestStore(target, clock=lambda: now).invalidate(
                    "op", operation_id="invalid", reason="test"
                )
            if mutation == "drift":
                with closing(sqlite3.connect(target)) as conn, conn:
                    conn.execute("UPDATE order_lines SET quantity=1 WHERE id=100")
            central = SQLiteHostedReconciliationStore(target, lookup=self.lookup, clock=lambda: now)
            transport = Transport()
            store = SQLiteHostedCreationStore(
                target, cfg=self.cfg, transport=transport, reconciliation=central, clock=lambda: now
            )
            before = target.read_bytes()
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.issue(store, config_revision="other" if mutation == "revision" else "revision")
            self.assertEqual(target.read_bytes(), before)
            self.assertEqual(transport.calls, [])

    def test_operation_request_reference_namespace_conflicts(self):
        self.issue()
        for override in (
            dict(request_id="missing"),
            dict(checkout_reference="other"),
            dict(config_revision="other"),
            dict(operation_id="different"),
            dict(operation_id="op"),
        ):
            before = self.path.read_bytes()
            with self.subTest(override=override), self.assertRaises(ValueError):
                self.issue(**override)
            self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(len(self.transport.calls), 1)

    def test_clock_regression_before_result_leaves_durable_attempt_unchanged(self):
        def call(payload):
            self.base.now -= timedelta(seconds=1)
            return dict(id="checkout", hosted_checkout_url="https://checkout.sumup.com/pay/checkout", **payload)

        self.transport.callback = call
        with self.assertRaises(ValueError):
            self.issue()
        with closing(sqlite3.connect(self.path)) as conn:
            self.assertEqual(conn.execute("SELECT state FROM hosted_creation_events").fetchall(), [("ATTEMPTED",)])
            self.assertEqual(conn.execute("SELECT count(*) FROM hosted_creation_results").fetchone()[0], 0)
        self.base.now += timedelta(seconds=2)
        self.assertEqual(self.issue()["state"], "UNKNOWN")
        self.assertEqual(len(self.transport.calls), 1)

    def test_strict_capability_identity_and_unrepresentable_clock_no_secret_echo(self):
        with self.assertRaises(ValueError):
            self.store(transport=object())
        for override in (dict(operation_id=True), dict(owner=False), dict(checkout_reference="https://secret")):
            with self.assertRaises(ValueError):
                self.issue(**override)
        self.base.now = None
        with self.assertRaises(ValueError):
            self.issue()
        self.assertEqual(self.transport.calls, [])

    def test_existing_central_reconciliation_and_allocation_end_to_end(self):
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.row_factory = sqlite3.Row
            line = conn.execute("SELECT * FROM order_lines WHERE id=100").fetchone()
            tx = log_transaction(conn, 100, "DRINK_ADDED", 5, "Synthetic original", "2026-01-01")
            log_transaction_item(conn, tx, 100, line, 2, "CONSUME", "2026-01-01")
            source = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
            conn.execute("INSERT INTO booking_sources VALUES(?,100,'2026-01-01')", (source,))
        self.issue()
        self.lookup.fixture.queue_checkout(
            "checkout",
            dict(
                id="checkout",
                checkout_reference="reference",
                merchant_code="merchant",
                amount=5,
                currency="EUR",
                status="PAID",
                transaction_id="transaction",
            ),
        )
        self.lookup.fixture.queue_transaction(
            "transaction",
            dict(id="transaction", merchant_code="merchant", amount=5, currency="EUR", status="SUCCESSFUL"),
        )
        self.assertEqual(self.central.reconcile("creation", owner="lookup")["state"], "VERIFIED_HELD")
        result = self.central.allocate_synthetic_receipt(
            "creation", operation_id="allocate", request_id="op", provider_transaction_id="transaction"
        )
        self.assertEqual(result["amount_cents"], 500)
        self.assertEqual(self.issue()["state"], "BOUND")
        self.assertIsNone(self.issue()["checkout_url"])
        self.assertEqual(len(self.transport.calls), 1)

    def test_binding_failure_preserves_sanitized_result_without_link_then_recovers(self):
        def fault(point, conn):
            if point == "before-bind-commit":
                raise OSError("synthetic central crash")

        self.central.fault = fault
        view = self.issue()
        self.assertEqual(view["state"], "RESULT_HELD")
        self.assertIsNone(view["checkout_url"])
        self.assertNotIn("checkout_url", view["result"])
        self.central.fault = lambda point, conn: None
        self.assertEqual(self.issue(owner="restart")["state"], "BOUND")
        self.assertEqual(len(self.transport.calls), 1)

    def test_result_and_history_are_immutable_including_replace(self):
        self.issue()
        statements = (
            "UPDATE hosted_creation_results SET checkout_id='different'",
            "DELETE FROM hosted_creation_results",
            "INSERT OR REPLACE INTO hosted_creation_results SELECT * FROM hosted_creation_results",
            "UPDATE hosted_creation_attempts SET owner='different'",
            "DELETE FROM hosted_creation_events",
            "INSERT OR REPLACE INTO hosted_creation_events SELECT * FROM hosted_creation_events",
        )
        for statement in statements:
            before = self.path.read_bytes()
            with (
                self.subTest(statement=statement),
                closing(sqlite3.connect(self.path)) as conn,
                self.assertRaises(sqlite3.IntegrityError),
            ):
                conn.execute(statement)
            self.assertEqual(self.path.read_bytes(), before)

    def test_held_attempt_reserves_central_debt_topup_namespace_without_io(self):
        def fault(point, conn):
            if point == "after-attempt-commit":
                raise OSError("synthetic death")

        with self.assertRaises(OSError):
            self.issue(self.store(fault))
        before = self.path.read_bytes()
        with self.assertRaises(sqlite3.IntegrityError):
            self.central.bind_synthetic_intent(
                intent_id="creation",
                request_id="op",
                provider="sumup",
                config_revision="revision",
                merchant_code="merchant",
                checkout_id="invented",
                checkout_reference="reference",
                amount_cents=500,
                currency="EUR",
            )
        with self.assertRaises(sqlite3.IntegrityError):
            self.central.bind_synthetic_topup(
                intent_id="creation",
                operation_id="topup",
                member_id=100,
                provider="sumup",
                config_revision="revision",
                merchant_code="merchant",
                checkout_id="invented",
                checkout_reference="reference",
                amount_cents=500,
                currency="EUR",
            )
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.transport.calls, [])

    def test_conflicting_urls_and_secret_reflection_are_unknown_and_never_persisted(self):
        self.transport.callback = lambda payload: dict(
            id="checkout",
            hosted_checkout_url="https://checkout.sumup.com/pay/checkout",
            hosted_checkout=dict(url="https://checkout.sumup.com/other"),
        )
        self.assertEqual(self.issue()["state"], "UNKNOWN")
        self.assertEqual(len(self.transport.calls), 1)
        self.assertNotIn(b"checkout.sumup.com/other", self.path.read_bytes())

    def test_before_binding_clock_regression_does_not_write_and_restart_only_attaches(self):
        def fault(point, conn):
            if point == "after-result-commit":
                self.base.now -= timedelta(seconds=1)

        with self.assertRaises(ValueError):
            self.issue(self.store(fault))
        with closing(sqlite3.connect(self.path)) as conn:
            self.assertEqual(
                conn.execute("SELECT state FROM hosted_creation_events ORDER BY sequence").fetchall(),
                [("ATTEMPTED",), ("RESULT_HELD",)],
            )
            self.assertEqual(conn.execute("SELECT count(*) FROM hosted_provider_intents").fetchone()[0], 0)
        self.base.now += timedelta(seconds=2)
        self.assertEqual(self.issue()["state"], "BOUND")
        self.assertEqual(len(self.transport.calls), 1)

    def test_different_operation_same_request_cannot_create_while_owner_blocked(self):
        entered, release = threading.Event(), threading.Event()

        def call(payload):
            entered.set()
            self.assertTrue(release.wait(5))
            return dict(id="checkout", hosted_checkout_url="https://checkout.sumup.com/pay/checkout", **payload)

        self.transport.callback = call
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(self.issue)
            self.assertTrue(entered.wait(5))
            with self.assertRaises(ValueError):
                self.issue(operation_id="different")
            release.set()
            self.assertEqual(first.result()["state"], "BOUND")
        self.assertEqual(len(self.transport.calls), 1)

    def test_corrupt_attempt_history_fails_without_additional_writes_or_io(self):
        def fault(point, conn):
            if point == "after-attempt-commit":
                raise OSError("synthetic crash")

        with self.assertRaises(OSError):
            self.issue(self.store(fault))
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("DROP TRIGGER creation_hosted_creation_events_update")
            conn.execute("UPDATE hosted_creation_events SET at='9999-12-31T23:59:59-01:00'")
        before = self.path.read_bytes()
        with self.assertRaises(ValueError) as error:
            self.issue()
        self.assertNotIn("9999", str(error.exception))
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.transport.calls, [])

    def test_unknown_creation_hold_survives_explicit_local_invalidation_and_new_request(self):
        self.transport.callback = lambda payload: None
        self.assertEqual(self.issue()["state"], "UNKNOWN")
        self.base.store.invalidate("op", operation_id="invalidate", reason="synthetic local only")
        self.base.create(operation_id="new-local")
        before = self.path.read_bytes()
        with self.assertRaises(ValueError):
            self.issue(operation_id="new-creation", request_id="new-local", checkout_reference="new-reference")
        self.assertEqual(before, self.path.read_bytes())
        self.assertEqual(len(self.transport.calls), 1)
