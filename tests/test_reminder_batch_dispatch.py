"""DP-044 durable synthetic batch approval and direct scheduling."""

import unittest
from concurrent.futures import ThreadPoolExecutor

import test_reminder_policy_store as fixtures
from app.services.reminder_store import SQLiteReminderStore


class ReminderBatchDispatchTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.ReminderPolicyStoreTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.store = self.fixture.store

    def test_selected_batch_replay_and_unknown_never_resends(self):
        self.fixture.configure()
        self.fixture.permit()
        self.store.propose(operation_id="one", member_ids=[100])
        self.store.propose(operation_id="two", member_ids=[101])
        result = self.store.dispatch_batch(preview_ids=["one"], operation_id="batch", confirmed=True, outcome="UNKNOWN")
        self.assertEqual(result[0]["attempts"][0]["status"], "UNKNOWN")
        self.assertEqual(
            self.store.dispatch_batch(preview_ids=["one"], operation_id="batch", confirmed=True, outcome="UNKNOWN"),
            result,
        )
        self.assertFalse(self.store.read("two")["confirmed"])
        with self.assertRaises(ValueError):
            self.store.dispatch_batch(preview_ids=["one"], operation_id="new", confirmed=True)

    def test_batch_revocation_rolls_back_all_selected_proposals(self):
        self.fixture.configure()
        self.fixture.permit()
        second = self.fixture.permit(101, operation="other")
        self.store.propose(operation_id="one", member_ids=[100])
        self.store.propose(operation_id="two", member_ids=[101])
        self.fixture.permit(101, revision=second["revision"], status="revoked", operation="revoke")
        with self.assertRaises(ValueError):
            self.store.dispatch_batch(preview_ids=["two", "one"], operation_id="batch", confirmed=True)
        self.assertEqual(self.store.read("two")["attempts"], [])
        self.assertEqual(self.store.read("one")["attempts"], [])
        self.assertFalse(self.store.read("one")["confirmed"])

    def test_direct_schedule_restart_and_concurrent_dedup(self):
        self.fixture.configure(
            scheduling_enabled=True, schedule_interval_seconds=60, dispatch_mode="direct", direct_dispatch_enabled=True
        )
        self.fixture.permit()

        def run(_):
            return SQLiteReminderStore(self.fixture.fixture.path, clock=lambda: self.fixture.fixture.now).schedule()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(run, range(2)))
        self.assertEqual(results[0], results[1])
        self.assertFalse(results[0]["direct_dispatch_held"])
        eligible = [p for p in results[0]["proposals"] if p["attempts"]]
        self.assertEqual(len(eligible), 1)
        self.assertEqual(eligible[0]["attempts"][0]["status"], "SIMULATED_SUCCESS")
        self.assertFalse(results[0]["real_delivery"])

    def test_unconfirmed_and_duplicate_selection_rejected(self):
        for values in (dict(preview_ids=["one"], confirmed=False), dict(preview_ids=["one", "one"], confirmed=True)):
            with self.assertRaises(ValueError):
                self.store.dispatch_batch(operation_id="batch", **values)

    def test_failure_after_intent_rolls_back_and_restart_can_retry_exact_batch(self):
        self.fixture.configure()
        self.fixture.permit()
        self.store.propose(operation_id="one", member_ids=[100])

        def fault(stage, conn):
            if stage == "after-intent":
                raise RuntimeError("synthetic crash")

        broken = SQLiteReminderStore(self.fixture.fixture.path, clock=lambda: self.fixture.fixture.now, fault=fault)
        with self.assertRaises(RuntimeError):
            broken.dispatch_batch(preview_ids=["one"], operation_id="batch", confirmed=True)
        self.assertEqual(self.store.read("one")["attempts"], [])
        self.assertEqual(
            len(self.store.dispatch_batch(preview_ids=["one"], operation_id="batch", confirmed=True)[0]["attempts"]), 1
        )


if __name__ == "__main__":
    unittest.main()
