"""RL-14/DP-045 synthetic-only durable evidence; never financial allocation."""

import asyncio
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta, timezone

import hosted_checkout_fixtures as fixtures
from app.services.hosted_reconciliation import SQLiteHostedReconciliationStore, SyntheticHostedLookup
import test_payment_request_store as local_requests


class Lookup(SyntheticHostedLookup):
    def __init__(self, fixture=None):
        self.fixture = fixture or fixtures.HostedLookupFixture()

    def lookup_checkout(self, identifier):
        return self.fixture.lookup_checkout(identifier)

    def lookup_transaction(self, identifier):
        return self.fixture.lookup_transaction(identifier)


class HostedReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.base = local_requests.PaymentRequestStoreTests()
        self.base.setUp()
        self.addCleanup(self.base.doCleanups)
        self.path = self.base.path
        self.base.create()
        self.lookup = Lookup()
        self.store = self.new_store()
        self.bind()

    def new_store(self, lookup=None, fault=None):
        return SQLiteHostedReconciliationStore(
            self.path, lookup=lookup or self.lookup, clock=lambda: self.base.now, fault=fault
        )

    def bind(self, intent_id="intent", request_id="op", checkout_id="checkout", **overrides):
        values = dict(
            intent_id=intent_id,
            request_id=request_id,
            provider="sumup",
            config_revision="revision",
            merchant_code="merchant",
            checkout_id=checkout_id,
            checkout_reference=intent_id,
            amount_cents=500,
            currency="EUR",
        )
        values.update(overrides)
        return self.store.bind_synthetic_intent(**values)

    def exact(self, checkout="checkout", reference="intent", transaction="transaction"):
        self.lookup.fixture.queue_checkout(
            checkout,
            dict(
                id=checkout,
                checkout_reference=reference,
                merchant_code="merchant",
                amount=5.0,
                currency="EUR",
                status="PAID",
                transaction_id=transaction,
            ),
        )
        self.lookup.fixture.queue_transaction(
            transaction, dict(id=transaction, merchant_code="merchant", amount=5.0, currency="EUR", status="SUCCESSFUL")
        )

    def counts(self):
        with closing(sqlite3.connect(self.path)) as conn:
            return tuple(
                conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                for table in ("hosted_verified_receipts", "transactions", "credit_entries")
            )

    def test_unknown_then_late_restart_success_and_exact_replay(self):
        result = self.store.reconcile("intent", owner="worker")
        self.assertEqual(result["state"], "UNKNOWN")
        self.assertFalse(result["paid"])
        self.assertEqual(self.lookup.fixture.call_count, 1)
        self.exact()
        self.store = self.new_store(Lookup(fixtures.HostedLookupFixture.from_snapshot(self.lookup.fixture.snapshot())))
        result = self.store.reconcile("intent", owner="restart")
        self.assertEqual(result["state"], "VERIFIED_HELD")
        self.assertEqual(result["receipt"]["transaction_id"], "transaction")
        before = self.path.read_bytes()
        self.assertEqual(self.store.reconcile("intent", owner="again"), result)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.counts(), (1, 0, 0))
        self.assertEqual(self.base.store.read("op")["provider_state"], "NOT_ISSUED")

    def test_binding_replay_exact_identity_conflicts_and_no_issuance_inference(self):
        before = self.path.read_bytes()
        self.bind()
        self.assertEqual(self.path.read_bytes(), before)
        for override in (
            dict(amount_cents=501),
            dict(config_revision="other"),
            dict(provider="fake"),
            dict(merchant_code="other"),
            dict(checkout_reference="other"),
            dict(currency="USD"),
        ):
            with self.subTest(override=override), self.assertRaises(ValueError):
                self.bind(**override)
        self.assertFalse(self.store.read("intent")["paid"])
        self.assertFalse(self.base.store.read("op")["payable"])

    def test_nonpaid_timeout_cancel_and_mismatch_remain_unknown(self):
        outcomes = [
            TimeoutError("secret PIN payload"),
            asyncio.CancelledError("secret"),
            dict(status="FAILED"),
            dict(status="PAID", transaction_id=None),
        ]
        for outcome in outcomes:
            # Fixture accepts Exception, not BaseException; cancellation uses a seam below.
            if isinstance(outcome, asyncio.CancelledError):

                class Cancel(Lookup):
                    def lookup_checkout(self, identifier):
                        raise asyncio.CancelledError("secret")

                store = self.new_store(Cancel())
            else:
                self.lookup.fixture.queue_checkout("checkout", outcome)
                store = self.store
            self.assertEqual(store.reconcile("intent", owner="worker")["state"], "UNKNOWN")
        self.exact(transaction="bad")
        self.lookup.fixture._queues["transaction"]["bad"][0]["amount"] = 5.01
        self.assertEqual(self.store.reconcile("intent", owner="worker")["state"], "UNKNOWN")
        with closing(sqlite3.connect(self.path)) as conn:
            evidence = str(conn.execute("SELECT * FROM hosted_reconciliation_events").fetchall())
            self.assertNotIn("secret", evidence)
        self.assertEqual(self.counts(), (0, 0, 0))

    def test_late_invalidated_and_drift_receipt_is_held_without_source_writes(self):
        self.base.store.invalidate("op", operation_id="invalidate", reason="Local history")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE order_lines SET quantity=1 WHERE id=100")
        self.exact()
        result = self.store.reconcile("intent", owner="worker")
        self.assertEqual(result["receipt"]["hold_reason"], "SOURCE_DRIFT")
        self.assertEqual(self.base.store.read("op")["local_state"], "INVALIDATED")
        self.assertEqual(self.counts(), (1, 0, 0))

    def test_explicit_binding_after_historical_invalidation_still_never_issues(self):
        self.base.store.invalidate("op", operation_id="invalidate", reason="Local history")
        # No automatic reinterpretation: remove nothing, bind a separate historical request explicitly.
        self.base.create("later")
        self.base.store.invalidate("later", operation_id="invalidate-later", reason="Local history")
        self.bind("late", "later", "late-checkout")
        self.exact("late-checkout", "late", "late-transaction")
        self.assertEqual(self.store.reconcile("late", owner="worker")["receipt"]["hold_reason"], "SOURCE_DRIFT")
        self.assertFalse(self.base.store.read("later")["payable"])

    def test_merchant_transaction_collision_never_attaches_to_second_intent(self):
        self.exact()
        self.store.reconcile("intent", owner="worker")
        self.base.store.invalidate("op", operation_id="invalidate", reason="Local history")
        self.base.create("second")
        self.bind("second-intent", "second", "second-checkout")
        self.exact("second-checkout", "second-intent")
        result = self.store.reconcile("second-intent", owner="worker")
        self.assertEqual(result["state"], "INTERVENTION")
        self.assertIsNone(result["receipt"])
        self.assertEqual(self.counts(), (1, 0, 0))

    def test_network_outside_transaction_concurrent_owner_and_expired_fence(self):
        original = self.store
        seen = []

        class Racing(Lookup):
            def lookup_checkout(inner, identifier):
                seen.append(original.reconcile("intent", owner="other")["state"])
                with closing(sqlite3.connect(self.path, timeout=0)) as conn, conn:
                    conn.execute("UPDATE order_lines SET updated_at='concurrent' WHERE id=100")
                self.base.now += timedelta(seconds=31)
                self.exact()
                seen.append(original.reconcile("intent", owner="takeover")["state"])
                return dict(status="FAILED")

        result = self.new_store(Racing()).reconcile("intent", owner="old", lease_seconds=30)
        self.assertEqual(seen, ["LEASED", "VERIFIED_HELD"])
        self.assertEqual(result["state"], "VERIFIED_HELD")
        self.assertEqual(self.counts(), (1, 0, 0))
        self.assertEqual(len([e for e in result["events"] if e["state"] == "VERIFIED_HELD"]), 1)

    def test_concurrent_replay_only_one_lookup_and_receipt(self):
        self.exact()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda owner: self.new_store().reconcile("intent", owner=owner), ["a", "b"]))
        self.assertTrue(all(r["state"] in {"LEASED", "VERIFIED_HELD"} for r in results))
        self.assertEqual(self.lookup.fixture.call_count, 2)
        self.assertEqual(self.counts(), (1, 0, 0))

    def test_faults_rollback_lease_and_receipt_and_restart_preserves_unknown_hold(self):
        def prepare_fault(point, conn):
            if point == "after-lease":
                raise sqlite3.OperationalError("fault")

        before = self.path.read_bytes()
        with self.assertRaises(sqlite3.OperationalError):
            self.new_store(fault=prepare_fault).reconcile("intent", owner="worker")
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.lookup.fixture.call_count, 0)
        self.exact()

        def receipt_fault(point, conn):
            if point == "after-receipt":
                raise sqlite3.OperationalError("fault")

        with self.assertRaises(sqlite3.OperationalError):
            self.new_store(fault=receipt_fault).reconcile("intent", owner="worker")
        self.assertEqual(self.counts(), (0, 0, 0))
        self.assertEqual(self.store.read("intent")["state"], "LEASED")
        self.base.now += timedelta(seconds=61)
        self.assertEqual(self.new_store().reconcile("intent", owner="restart")["state"], "UNKNOWN")
        self.exact()
        self.assertEqual(self.store.reconcile("intent", owner="retry-lookup")["state"], "VERIFIED_HELD")

    def test_live_transport_and_invalid_typed_bounds_rejected_before_io(self):
        with self.assertRaises(ValueError):
            self.new_store(lookup=fixtures.HostedLookupFixture())
        for values in (
            dict(lease_seconds=True),
            dict(lease_seconds=0),
            dict(lease_seconds=301),
            dict(owner="https://secret"),
            dict(owner=" bad "),
        ):
            with self.subTest(values=values), self.assertRaises(ValueError):
                self.store.reconcile("intent", **dict(dict(owner="worker"), **values))
        self.base.now = self.base.now.replace(tzinfo=None)
        with self.assertRaises(ValueError):
            self.store.reconcile("intent", owner="worker")
        self.assertEqual(self.lookup.fixture.call_count, 0)

    def test_immutable_sql_evidence_and_replace_guards(self):
        self.exact()
        self.store.reconcile("intent", owner="worker")
        with closing(sqlite3.connect(self.path)) as conn:
            for table in ("hosted_provider_intents", "hosted_reconciliation_events", "hosted_verified_receipts"):
                for statement in (
                    f"DELETE FROM {table}",
                    f"UPDATE {table} SET intent_id=intent_id",
                    f"INSERT OR REPLACE INTO {table} SELECT * FROM {table}",
                ):
                    with self.subTest(statement=statement), self.assertRaises(sqlite3.IntegrityError):
                        conn.execute(statement)
                    conn.rollback()
        self.assertEqual(self.counts(), (1, 0, 0))

    def test_post_lookup_io_fault_and_expiry_never_commits_unfenced_receipt(self):
        self.exact()

        def fault(point, conn):
            if point == "after-lookup":
                raise OSError("synthetic interruption")

        with self.assertRaises(OSError):
            self.new_store(fault=fault).reconcile("intent", owner="worker")
        self.assertEqual(self.counts(), (0, 0, 0))
        self.assertEqual(self.store.read("intent")["state"], "LEASED")
        self.base.now += timedelta(seconds=60)
        self.assertEqual(self.store.read("intent")["state"], "UNKNOWN")
        self.exact()
        self.assertEqual(self.store.reconcile("intent", owner="new")["state"], "VERIFIED_HELD")

    def test_lookup_returning_after_lease_expiry_without_takeover_stays_unknown(self):
        test = self
        self.exact()

        class Slow(Lookup):
            def lookup_transaction(inner, identifier):
                result = test.lookup.lookup_transaction(identifier)
                test.base.now += timedelta(seconds=60)
                return result

        result = self.new_store(Slow(self.lookup.fixture)).reconcile("intent", owner="slow")
        self.assertEqual(result["state"], "UNKNOWN")
        self.assertEqual(self.counts(), (0, 0, 0))
        self.exact()
        self.assertEqual(self.store.reconcile("intent", owner="new")["state"], "VERIFIED_HELD")

    def test_clock_regression_and_overflow_reject_before_lookup(self):
        self.base.now -= timedelta(seconds=1)
        with self.assertRaises(ValueError):
            self.store.reconcile("intent", owner="worker")
        self.base.now = datetime.max.replace(tzinfo=timezone.utc)
        with self.assertRaises(ValueError):
            self.store.reconcile("intent", owner="worker")
        self.assertEqual(self.lookup.fixture.call_count, 0)

    def test_binding_fault_rollback_and_database_ownership_guard(self):
        self.base.store.invalidate("op", operation_id="invalidate", reason="Local history")
        self.base.create("second")

        def fault(point, conn):
            if point == "before-bind-commit":
                raise OSError("synthetic fault")

        self.store = self.new_store(fault=fault)
        before = self.path.read_bytes()
        with self.assertRaises(OSError):
            self.bind("new", "second", "new-checkout")
        self.assertEqual(self.path.read_bytes(), before)
        with closing(sqlite3.connect(self.path)) as conn:
            conn.execute("PRAGMA foreign_keys=ON")
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("INSERT INTO hosted_reconciliation_events VALUES('foreign',1,0,'BOUND','now')")
            conn.rollback()
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("UPDATE hosted_reconciliation_leases SET epoch=epoch+2 WHERE intent_id='intent'")

    def test_isolated_sqlite_backup_retains_original_receipt_and_replay(self):
        self.exact()
        original = self.store.reconcile("intent", owner="worker")
        restored_path = self.path.with_name("restored.db")
        with closing(sqlite3.connect(self.path)) as source, closing(sqlite3.connect(restored_path)) as target:
            source.backup(target)
        restored = SQLiteHostedReconciliationStore(restored_path, lookup=Lookup(), clock=lambda: self.base.now)
        self.assertEqual(restored.reconcile("intent", owner="restart"), original)
        self.assertEqual(restored.lookup.fixture.call_count, 0)

    def test_before_result_commit_fault_rolls_back_unknown_event_and_fence_release(self):
        def fault(point, conn):
            if point == "before-result-commit":
                raise sqlite3.OperationalError("synthetic commit fault")

        with self.assertRaises(sqlite3.OperationalError):
            self.new_store(fault=fault).reconcile("intent", owner="worker")
        view = self.store.read("intent")
        self.assertEqual(view["state"], "LEASED")
        self.assertEqual([event["state"] for event in view["events"]], ["BOUND", "LEASED"])
        self.assertEqual(view["lease"]["active"], 1)
        self.base.now += timedelta(seconds=60)
        self.assertEqual(self.store.reconcile("intent", owner="restart")["state"], "UNKNOWN")
        self.assertFalse(self.base.store.read("op")["claim_drift"])
        with self.assertRaises(ValueError):
            self.base.store.create(
                operation_id="different",
                member_id=100,
                order_line_ids=[100],
                config_revision="other",
                provider="sumup",
                merchant_code="merchant",
            )

    def test_existing_request_and_unique_checkout_and_reference_binding_required(self):
        with self.assertRaises(ValueError):
            self.bind("missing", "absent", "new-checkout")
        self.base.store.invalidate("op", operation_id="invalidate", reason="Local history")
        self.base.create("second")
        for checkout, reference in (("checkout", "new-reference"), ("new-checkout", "intent")):
            with self.subTest(checkout=checkout), self.assertRaises(sqlite3.IntegrityError):
                self.bind("second-intent", "second", checkout, checkout_reference=reference)
        with self.assertRaises(sqlite3.IntegrityError):
            self.bind("same-request", "op", "other-checkout")
        self.assertEqual(self.lookup.fixture.call_count, 0)

    def test_old_owner_completion_after_takeover_unknown_cannot_replace_new_epoch(self):
        test = self
        self.exact()

        class Racing(Lookup):
            def lookup_transaction(inner, identifier):
                receipt = test.lookup.lookup_transaction(identifier)
                test.base.now += timedelta(seconds=60)
                takeover = test.store.reconcile("intent", owner="new")
                test.assertEqual(takeover["state"], "UNKNOWN")
                return receipt

        result = self.new_store(Racing(self.lookup.fixture)).reconcile("intent", owner="old")
        self.assertEqual(result["state"], "UNKNOWN")
        self.assertEqual(result["lease"]["epoch"], 2)
        self.assertEqual(result["lease"]["owner"], "new")
        self.assertEqual(self.counts(), (0, 0, 0))
        self.assertEqual([e["state"] for e in result["events"]], ["BOUND", "LEASED", "LEASED", "UNKNOWN"])
