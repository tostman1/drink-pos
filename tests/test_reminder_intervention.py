"""DP-044 explicit synthetic UNKNOWN intervention, not live SMTP authorization."""

import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import test_reminder_policy_store as policy_fixture


class ReminderInterventionTests(unittest.TestCase):
    def setUp(self):
        self.policy = policy_fixture.ReminderPolicyStoreTests()
        self.policy.setUp()
        self.addCleanup(self.policy.doCleanups)
        self.store = self.policy.store
        self.policy.configure()
        self.policy.permit()
        self.store.propose(operation_id="original", member_ids=[100])
        self.original = self.store.confirm(
            preview_id="original", operation_id="unknown", confirmed=True, synthetic_outcomes={100: "UNKNOWN"}
        )
        self.policy.fixture.now += timedelta(seconds=61)

    def resend(self, **changes):
        arguments = dict(
            operation_id="intervention",
            preview_id="original",
            member_id=100,
            confirmed=True,
            reason="Authorized synthetic review",
            outcome="SIMULATED_SUCCESS",
        )
        arguments.update(changes)
        return self.store.intentional_resend(**arguments)

    def test_explicit_resend_preserves_unknown_and_does_not_unblock_automatic_dispatch(self):
        result = self.resend()
        self.assertEqual(result["attempts"][0]["status"], "SIMULATED_SUCCESS")
        self.assertEqual(self.resend(), result)
        self.assertEqual(self.store.read("original"), self.original)
        automatic = self.store.propose(operation_id="later", member_ids=[100])
        self.assertEqual(automatic["recipients"][0]["eligibility"], "UNKNOWN_HOLD")
        with self.assertRaises(ValueError):
            self.resend(operation_id="second")

    def test_confirmation_reason_permission_and_cooldown_remain_required(self):
        for changes in ({"confirmed": False}, {"reason": ""}, {"outcome": "invented"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.resend(**changes)
        self.policy.fixture.now -= timedelta(seconds=61)
        with self.assertRaises(ValueError):
            self.resend()
        self.policy.fixture.now += timedelta(seconds=61)
        self.policy.permit(revision=1, status="revoked", operation="revoke")
        with self.assertRaises(ValueError):
            self.resend()

    def test_unknown_resend_is_held_and_never_replayed_as_another_attempt(self):
        result = self.resend(outcome="UNKNOWN")
        self.assertEqual(self.resend(outcome="UNKNOWN"), result)
        with self.assertRaises(ValueError):
            self.resend(outcome="SIMULATED_SUCCESS")

    def test_new_hosted_hold_blocks_intervention_without_changing_original(self):
        self.policy.bind_unresolved_topup()
        with self.assertRaises(ValueError):
            self.resend()
        self.assertEqual(self.store.read("original"), self.original)
        self.assertEqual(len(self.store.list_proposals()), 1)

    def test_replay_preserves_result_after_new_permission_and_financial_holds(self):
        result = self.resend()
        self.policy.permit(revision=1, status="revoked", operation="later-revoke")
        self.policy.bind_unresolved_topup()
        self.assertEqual(self.resend(), result)
        self.assertEqual(self.store.read("original"), self.original)
        self.assertEqual(len(self.store.list_proposals()), 2)

    def test_concurrent_resend_and_lost_response_create_exactly_one_attempt(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.resend(), range(2)))
        self.assertEqual(results[0], results[1])
        self.assertEqual(len(results[0]["attempts"]), 1)
        self.assertEqual(self.store.read("original"), self.original)

    def test_fault_rolls_back_intervention_and_preserves_original_unknown(self):
        def fail(stage, conn):
            if stage == "after-attempt":
                raise RuntimeError("synthetic failure")

        self.store.fault = fail
        with self.assertRaises(RuntimeError):
            self.resend()
        self.store.fault = lambda *_: None
        self.assertEqual(self.store.read("original"), self.original)
        self.assertEqual(self.resend()["attempts"][0]["status"], "SIMULATED_SUCCESS")
