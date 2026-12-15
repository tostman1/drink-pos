"""DP-045 bounded restart-safe central synthetic reconciliation ticks."""

import unittest
import asyncio
import threading
from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
import test_hosted_reconciliation as harness


class HostedReconciliationWorkerTests(unittest.TestCase):
    def setUp(self):
        self.fixture = harness.HostedReconciliationTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def test_tick_verifies_once_then_restart_has_no_provider_calls(self):
        self.fixture.exact()
        result = self.fixture.store.reconcile_pending(owner="central", limit=10)
        self.assertEqual(result, {"processed": 1, "verified": 1, "unknown": 0, "intervention": 0, "failed": 0})
        self.assertEqual(self.fixture.lookup.fixture.call_count, 2)
        before = self.fixture.path.read_bytes()
        restarted = self.fixture.new_store()
        self.assertEqual(restarted.reconcile_pending(owner="restart", limit=10)["processed"], 0)
        self.assertEqual(self.fixture.path.read_bytes(), before)
        self.assertEqual(self.fixture.lookup.fixture.call_count, 2)
        self.assertEqual(self.fixture.counts(), (1, 0, 0))

    def test_unknown_is_retained_and_bounded_later_lookup_can_verify(self):
        self.assertEqual(self.fixture.store.reconcile_pending(owner="central", limit=1)["unknown"], 1)
        self.fixture.exact()
        self.assertEqual(self.fixture.store.reconcile_pending(owner="restart", limit=1)["verified"], 1)
        self.assertFalse(self.fixture.store.read("intent")["paid"])

    def test_invalid_tick_bounds_reject_before_lookup(self):
        for limit in (True, 0, 101, 1.0, "1", None):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                self.fixture.store.reconcile_pending(owner="central", limit=limit)
        self.assertEqual(self.fixture.lookup.fixture.call_count, 0)

    def test_persistent_oldest_failure_does_not_starve_later_intent_after_restart(self):
        import sqlite3

        with sqlite3.connect(self.fixture.path) as conn:
            conn.execute("INSERT INTO people(id,name) VALUES(101,'Other synthetic member')")
        self.fixture.store.bind_synthetic_topup(
            intent_id="later",
            operation_id="later-topup",
            member_id=101,
            provider="sumup",
            config_revision="revision",
            merchant_code="merchant",
            checkout_id="later-checkout",
            checkout_reference="later-reference",
            amount_cents=500,
            currency="EUR",
        )
        visited = []
        for _ in range(4):
            restarted = self.fixture.new_store()

            def fail(intent_id, **kwargs):
                visited.append(intent_id)
                raise ValueError("persistent secret-free test failure")

            with patch.object(restarted, "reconcile", side_effect=fail):
                self.assertEqual(restarted.reconcile_pending(owner="central", limit=1)["failed"], 1)
            self.fixture.base.now += timedelta(seconds=60)
        self.assertEqual(set(visited), {"intent", "later"})
        self.assertEqual(self.fixture.counts(), (0, 0, 0))

    def test_competing_ticks_commit_at_most_one_exact_receipt(self):
        self.fixture.exact()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(
                pool.map(lambda owner: self.fixture.new_store().reconcile_pending(owner=owner, limit=1), ("a", "b"))
            )
        self.assertTrue(all(result["failed"] == 0 for result in results))
        self.assertEqual(self.fixture.counts(), (1, 0, 0))
        self.assertEqual(self.fixture.lookup.fixture.call_count, 2)

    def test_clock_regression_does_not_append_invalid_failure_history(self):
        initial = self.fixture.base.now

        def uncertain_lookup(checkout_id):
            self.fixture.base.now = initial + timedelta(seconds=10)
            raise ValueError("synthetic uncertain lookup")

        with patch.object(self.fixture.lookup, "lookup_checkout", side_effect=uncertain_lookup):
            self.assertEqual(self.fixture.store.reconcile("intent", owner="first")["state"], "UNKNOWN")
        before = self.fixture.path.read_bytes()
        self.fixture.base.now = initial + timedelta(seconds=5)
        self.assertEqual(self.fixture.store.reconcile_pending(owner="central", limit=1)["failed"], 1)
        self.assertEqual(self.fixture.path.read_bytes(), before)
        self.fixture.base.now = initial + timedelta(seconds=11)
        self.assertEqual(self.fixture.store.read("intent")["state"], "UNKNOWN")
        self.fixture.exact()
        self.assertEqual(self.fixture.store.reconcile_pending(owner="restart", limit=1)["verified"], 1)

    def test_failure_is_secret_free_and_does_not_manufacture_payment(self):
        with patch.object(self.fixture.store, "reconcile", side_effect=ValueError("secret provider payload")):
            result = self.fixture.store.reconcile_pending(owner="central", limit=1)
        self.assertEqual(result["failed"], 1)
        self.assertNotIn("secret", str(result))
        self.assertEqual(self.fixture.counts(), (0, 0, 0))

    def test_active_lease_is_skipped_until_expiry_then_recovered(self):
        def fault(point, conn):
            if point == "before-result-commit":
                raise RuntimeError("synthetic interrupted owner")

        with self.assertRaises(RuntimeError):
            self.fixture.new_store(fault=fault).reconcile("intent", owner="interrupted")
        self.assertEqual(self.fixture.store.reconcile_pending(owner="central")["processed"], 0)
        self.assertEqual(self.fixture.lookup.fixture.call_count, 1)
        self.fixture.base.now += timedelta(seconds=60)
        self.fixture.exact()
        self.assertEqual(self.fixture.store.reconcile_pending(owner="restart")["verified"], 1)
        self.assertEqual(self.fixture.store.read("intent")["lease"]["epoch"], 2)
        self.assertEqual(self.fixture.counts(), (1, 0, 0))

    def test_topup_tick_verifies_but_never_funds_credit(self):
        import test_hosted_topup as topup_harness

        topup = topup_harness.HostedTopupTests()
        topup.setUp()
        self.addCleanup(topup.doCleanups)
        topup.exact()
        self.assertEqual(topup.base.store.reconcile_pending(owner="central")["verified"], 1)
        result = topup.base.store.read("topup")
        self.assertFalse(result["paid"])
        self.assertEqual(result["state"], "VERIFIED_HELD")
        import sqlite3
        from contextlib import closing

        with closing(sqlite3.connect(topup.path)) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM credit_entries").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT count(*) FROM hosted_topup_fundings").fetchone()[0], 0)
        self.assertEqual(topup.base.store.reconcile_pending(owner="restart")["processed"], 0)
        self.assertEqual(topup.base.lookup.fixture.call_count, 2)

    def test_explicit_worker_starts_drains_and_restarts_without_creation(self):
        from app.services.hosted_reconciliation_worker import HostedReconciliationWorker

        self.fixture.exact()

        async def exercise():
            worker = HostedReconciliationWorker(self.fixture.store, owner="central", wakeup_seconds=60)
            completed = threading.Event()
            original = self.fixture.store.reconcile_pending

            def tick(**kwargs):
                try:
                    return original(**kwargs)
                finally:
                    completed.set()

            with patch.object(self.fixture.store, "reconcile_pending", side_effect=tick):
                worker.start()
                self.assertTrue(await asyncio.to_thread(completed.wait, 5))
                self.assertEqual((await worker.stop())["state"], "stopped")
                self.assertEqual(worker.status()["ticks"], 1)
            worker.start()
            self.assertEqual((await worker.stop())["state"], "stopped")

        asyncio.run(exercise())
        self.assertEqual(self.fixture.counts(), (1, 0, 0))
        self.assertEqual(self.fixture.lookup.fixture.call_count, 2)
