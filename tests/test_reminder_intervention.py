"""DP-044 explicit synthetic UNKNOWN intervention, not live SMTP authorization."""

import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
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

    def test_advancing_clock_uses_one_sealed_attempt_timestamp(self):
        def advancing_clock():
            self.policy.fixture.now += timedelta(microseconds=1)
            return self.policy.fixture.now

        self.store.clock = advancing_clock
        result = self.resend()
        self.assertTrue(result["confirmed"])
        self.assertEqual(self.resend(), result)

    def test_incomplete_sealed_result_cannot_authorize_private_exemption(self):
        self.assert_forged_seal_rejected(False)

    def test_complete_seal_cannot_authorize_unrelated_confirmation_operation(self):
        self.assert_forged_seal_rejected(True)

    def assert_forged_seal_rejected(self, complete):
        import hashlib
        import json

        import app.services.reminder_store as reminder_module

        self.policy.permit(member=101, operation="permit-second")
        self.store.propose(operation_id="source-second", member_ids=[101])
        operation = "forged-seal"
        identity = "resend:" + hashlib.sha256(operation.encode()).hexdigest()
        self.store.propose(operation_id=identity, member_ids=[101])
        self.store.confirm(
            preview_id="source-second",
            operation_id="second-unknown",
            confirmed=True,
            synthetic_outcomes={101: "UNKNOWN"},
        )
        self.policy.fixture.now += timedelta(seconds=61)
        context = reminder_module._InterventionContext(
            source_preview_id="source-second", member_id=101, identity=identity, reason="Reviewed"
        )
        inputs = dict(
            operation_id=operation,
            preview_id="source-second",
            member_id=101,
            reason="Reviewed",
            outcome="SIMULATED_SUCCESS",
        )
        key = "synthetic-intervention:" + hashlib.sha256(b"source-second:101").hexdigest()
        with closing(self.store._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            target = self.store._validated(conn)[identity]
            target["confirmation"] = dict(inputs={}, at=self.policy.fixture.now.isoformat())
            target["attempts"] = [
                dict(member_id=101, status="SIMULATED_SUCCESS", at=self.policy.fixture.now.isoformat())
            ]
            complete_seal = self.store._view(target)
            conn.execute(
                "INSERT INTO reminder_schedule_slots VALUES(?,?)",
                (key, json.dumps(dict(inputs=inputs, result=complete_seal if complete else dict(preview_id=identity)))),
            )
            reminder_module._register_intervention(conn, context)
            try:
                with self.assertRaises(ValueError):
                    self.store.confirm(
                        preview_id=identity,
                        operation_id="unrelated-confirmation" if complete else identity + ":confirm",
                        confirmed=True,
                        synthetic_outcomes={101: "SIMULATED_SUCCESS"},
                        _conn=conn,
                    )
            finally:
                reminder_module._unregister_intervention(conn)
                conn.rollback()
        self.assertEqual(self.store.read(identity)["attempts"], [])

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

    def test_direct_confirm_source_override_is_rejected_without_writes(self):
        # A freely supplied source override must not exempt the source
        # preview's UNKNOWN hold for an unreviewed MANUAL preview, even after
        # the fixed synthetic cooldown has elapsed.
        self.policy.fixture.now += timedelta(hours=24, seconds=1)
        self.store.preview(operation_id="manual", member_ids=[100], mode="MANUAL_NO_LINK")
        with self.assertRaises((TypeError, ValueError)):
            self.store.confirm(
                preview_id="manual",
                operation_id="manual-confirm",
                confirmed=True,
                synthetic_outcomes={100: "SIMULATED_SUCCESS"},
                _resend_source="original",
            )
        self.assertEqual(self.store.read("manual")["attempts"], [])
        self.assertEqual(self.store.read("original"), self.original)

    def test_self_forged_intervention_context_is_rejected_without_writes(self):
        # The UNKNOWN exemption requires provenance: a context is established
        # only within intentional_resend for its exact connection. A self
        # computed valid-digest context, even registered through the private
        # mechanism, must fail closed against the persisted evidence without
        # any attempt or intervention receipt.
        import app.services.reminder_store as reminder_module

        context_class = getattr(reminder_module, "_InterventionContext", None)
        register = getattr(reminder_module, "_register_intervention", None)
        unregister = getattr(reminder_module, "_unregister_intervention", None)
        self.assertIsNotNone(context_class, "UNKNOWN exemption must be a private validated context")
        self.assertIsNotNone(register, "exemption context must be established per active connection")
        self.assertIsNotNone(unregister, "exemption context must be scoped to one transaction")
        self.policy.fixture.now += timedelta(hours=24, seconds=1)
        self.store.preview(operation_id="manual", member_ids=[100], mode="MANUAL_NO_LINK")
        # A forger with only the public API can at best create a fresh policy
        # proposal; its recorded evidence cannot carry the exemption.
        forged_policy_id = "resend:" + "0" * 64
        self.store.propose(operation_id=forged_policy_id, member_ids=[100])

        def context_with(identity="manual", member_id=100, tamper=False):
            context = context_class(
                source_preview_id="original", member_id=member_id, identity=identity, reason="Forged intervention"
            )
            if tamper:
                context.reason = "tampered"
            return context

        def run(preview_id, context):
            conn = self.store._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                register(conn, context)
                try:
                    with self.assertRaises(ValueError):
                        self.store.confirm(
                            preview_id=preview_id,
                            operation_id="forged-confirm",
                            confirmed=True,
                            synthetic_outcomes={100: "SIMULATED_SUCCESS"},
                            _conn=conn,
                        )
                finally:
                    unregister(conn)
            finally:
                try:
                    conn.rollback()
                finally:
                    conn.close()

        for preview_id, context in (
            ("manual", context_with()),
            ("manual", context_with(member_id=101)),
            ("manual", context_with(tamper=True)),
            (forged_policy_id, context_with(identity=forged_policy_id)),
        ):
            with self.subTest(preview_id=preview_id):
                run(preview_id, context)
        self.assertEqual(self.store.read("manual")["attempts"], [])
        self.assertEqual(self.store.read(forged_policy_id)["attempts"], [])
        self.assertEqual(self.store.read("original"), self.original)
        with closing(sqlite3.connect(self.policy.fixture.path)) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM reminder_schedule_slots").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM reminder_attempts").fetchone()[0], 1)

    def test_preexisting_policy_target_cannot_use_forged_registry_without_audit(self):
        import app.services.reminder_store as reminder_module

        self.policy.permit(member=101, operation="permit-second")
        self.store.propose(operation_id="source-second", member_ids=[101])
        self.store.propose(operation_id="preexisting-target", member_ids=[101])
        self.store.confirm(
            preview_id="source-second",
            operation_id="second-unknown",
            confirmed=True,
            synthetic_outcomes={101: "UNKNOWN"},
        )
        self.policy.fixture.now += timedelta(seconds=61)
        with closing(self.store._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            context = reminder_module._InterventionContext(
                source_preview_id="source-second",
                member_id=101,
                identity="preexisting-target",
                reason="Forged clean reason",
            )
            reminder_module._register_intervention(conn, context)
            try:
                with self.assertRaises(ValueError):
                    self.store.confirm(
                        preview_id="preexisting-target",
                        operation_id="forged-preexisting",
                        confirmed=True,
                        synthetic_outcomes={101: "SIMULATED_SUCCESS"},
                        _conn=conn,
                    )
            finally:
                reminder_module._unregister_intervention(conn)
                conn.rollback()
        self.assertEqual(self.store.read("preexisting-target")["attempts"], [])
        with closing(sqlite3.connect(self.policy.fixture.path)) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM reminder_schedule_slots").fetchone()[0], 0)

    def test_reason_with_contact_value_or_link_is_rejected_without_any_write(self):
        for reason in ("private@example.org", "https://secret.invalid/token"):
            with self.subTest(reason=reason), self.assertRaises(ValueError):
                self.resend(reason=reason)
        self.assertEqual(self.store.read("original"), self.original)
        self.assertEqual(len(self.store.list_proposals()), 1)
        with closing(sqlite3.connect(self.policy.fixture.path)) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM reminder_schedule_slots").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM reminder_attempts").fetchone()[0], 1)
        # The audited clean intervention remains possible afterwards.
        self.assertEqual(self.resend()["attempts"][0]["status"], "SIMULATED_SUCCESS")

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
