"""DP-044 policy authorization, bulk drift and durable synthetic scheduling."""

import json
import sqlite3
import unittest
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor

import test_reminder_store as fixture_module
import test_hosted_reconciliation as hosted_fixture
from app.services.hosted_reconciliation import SQLiteHostedReconciliationStore
from app.services.reminder_store import SQLiteReminderStore, default_configuration


class ReminderPolicyStoreTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixture_module.ReminderStoreTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.store = self.fixture.store

    def configure(self, **changes):
        values = default_configuration()
        values.pop("revision")
        values.update(
            cooldown_seconds=60,
            rule=dict(
                schema_version=1, rule_id="debt", enabled=True, root=dict(field="outstanding_cents", op="gte", value=1)
            ),
        )
        values.update(changes)
        return self.store.configure(
            operation_id="config", expected_revision=0, confirmed=True, reason="Synthetic policy", values=values
        )

    def permit(self, member=100, revision=0, status="approved", operation="permission"):
        return self.store.set_permission(
            operation_id=operation,
            member_id=member,
            expected_revision=revision,
            confirmed=True,
            reason="Synthetic permission",
            status=status,
            purpose="reminder",
            legal_basis="owner-recorded",
            evidence="record-1",
        )

    def test_default_and_permission_revisions_are_member_specific_and_replay_safe(self):
        self.assertFalse(self.store.configuration()["scheduling_enabled"])
        first = self.permit()
        self.permit(101, operation="second")
        self.assertEqual(self.permit(), first)
        self.permit(revision=first["revision"], status="revoked", operation="revoke")
        self.assertEqual(self.store.permission(100)["status"], "revoked")
        self.assertEqual(self.store.permission(101)["status"], "approved")

    def test_bulk_permission_rule_and_contact_revalidation(self):
        self.configure()
        self.permit()
        preview = self.store.propose(operation_id="proposal", member_ids=[100, 101, 102])
        self.assertEqual(
            [r["eligibility"] for r in preview["recipients"]], ["ELIGIBLE", "MISSING_PERMISSION", "MISSING_CONTACT"]
        )
        result = self.store.confirm(
            preview_id="proposal", operation_id="confirm", confirmed=True, synthetic_outcomes={100: "SIMULATED_SUCCESS"}
        )
        self.assertEqual(len(result["attempts"]), 1)
        self.assertEqual(self.store.read("proposal"), result)
        self.assertNotIn("private@example.org", str(result))

    def test_revocation_after_preview_rejects_dispatch_atomically(self):
        self.configure()
        permission = self.permit()
        self.store.propose(operation_id="proposal", member_ids=[100])
        self.permit(revision=permission["revision"], status="revoked", operation="revoke")
        with self.assertRaises(ValueError):
            self.store.confirm(
                preview_id="proposal",
                operation_id="confirm",
                confirmed=True,
                synthetic_outcomes={100: "SIMULATED_SUCCESS"},
            )
        self.assertEqual(self.store.read("proposal")["attempts"], [])

    def bind_unresolved_topup(self):
        hosted = SQLiteHostedReconciliationStore(
            self.fixture.path, lookup=hosted_fixture.Lookup(), clock=lambda: self.fixture.now
        )
        hosted.bind_synthetic_topup(
            intent_id="held-topup",
            operation_id="held-funding",
            member_id=100,
            provider="sumup",
            config_revision="revision",
            merchant_code="merchant",
            checkout_id="held-checkout",
            checkout_reference="held-reference",
            amount_cents=500,
            currency="EUR",
        )
        return hosted

    def test_unknown_creation_after_local_release_still_holds_reminder(self):
        from app.services.hosted_creation import SQLiteHostedCreationStore
        from app.services.payment_request_store import SQLitePaymentRequestStore
        from app.services.sumup import SumUpConfig, SyntheticHostedCheckoutTransport

        self.configure()
        self.permit()
        requests = SQLitePaymentRequestStore(self.fixture.path, clock=lambda: self.fixture.now)
        requests.create(
            operation_id="creation-request",
            member_id=100,
            order_line_ids=(100,),
            config_revision="revision",
            provider="sumup",
            merchant_code="merchant",
        )

        class UncertainTransport(SyntheticHostedCheckoutTransport):
            def create_checkout(self, payload):
                raise TimeoutError("Synthetic uncertain creation")

        creation = SQLiteHostedCreationStore(
            self.fixture.path,
            cfg=SumUpConfig("https://unused.invalid", "SYNTHETIC_ONLY", "merchant"),
            transport=UncertainTransport(),
            reconciliation=SQLiteHostedReconciliationStore(
                self.fixture.path, lookup=hosted_fixture.Lookup(), clock=lambda: self.fixture.now
            ),
            clock=lambda: self.fixture.now,
        )
        self.assertEqual(
            creation.issue_synthetic(
                operation_id="uncertain-creation",
                request_id="creation-request",
                config_revision="revision",
                checkout_reference="creation-reference",
                owner="worker",
            )["state"],
            "UNKNOWN",
        )
        requests.invalidate("creation-request", operation_id="release", reason="Synthetic local release")
        proposal = self.store.propose(operation_id="after-release", member_ids=[100])
        self.assertEqual(proposal["recipients"][0]["eligibility"], "PROVIDER_HOLD")

    def test_funded_hosted_topup_no_longer_blocks_ordinary_debt_reminder(self):
        self.configure()
        self.permit()
        hosted = self.bind_unresolved_topup()
        hosted.lookup.fixture.queue_checkout(
            "held-checkout",
            dict(
                id="held-checkout",
                checkout_reference="held-reference",
                merchant_code="merchant",
                amount=5.0,
                currency="EUR",
                status="PAID",
                transaction_id="held-transaction",
            ),
        )
        hosted.lookup.fixture.queue_transaction(
            "held-transaction",
            dict(
                id="held-transaction",
                merchant_code="merchant",
                amount=5.0,
                currency="EUR",
                status="SUCCESSFUL",
            ),
        )
        hosted.reconcile("held-topup", owner="worker")
        hosted.fund_synthetic_topup(
            "held-topup",
            operation_id="held-funding",
            member_id=100,
            amount_cents=500,
            provider_transaction_id="held-transaction",
        )
        preview = self.store.propose(operation_id="proposal", member_ids=[100])
        self.assertEqual(preview["recipients"][0]["eligibility"], "ELIGIBLE")
        self.assertGreater(preview["recipients"][0]["amount_cents"], 0)

    def test_unresolved_hosted_topup_blocks_reminder_without_delivery(self):
        self.configure()
        self.permit()
        self.bind_unresolved_topup()
        preview = self.store.propose(operation_id="proposal", member_ids=[100])
        self.assertEqual(preview["recipients"][0]["eligibility"], "PROVIDER_HOLD")
        self.assertEqual(preview["attempts"], [])

    def test_hosted_hold_added_after_proposal_rejects_confirmation_atomically(self):
        self.configure()
        self.permit()
        self.store.propose(operation_id="proposal", member_ids=[100])
        self.bind_unresolved_topup()
        with self.assertRaises(ValueError):
            self.store.confirm(
                preview_id="proposal",
                operation_id="confirm",
                confirmed=True,
                synthetic_outcomes={100: "SIMULATED_SUCCESS"},
            )
        self.assertEqual(self.store.read("proposal")["attempts"], [])

    def test_policy_proposal_cannot_repurpose_existing_manual_identity(self):
        original = self.store.preview(operation_id="manual", member_ids=[100], mode="MANUAL_NO_LINK")
        self.configure()
        self.permit()
        with self.assertRaises(ValueError):
            self.store.propose(operation_id="manual", member_ids=[100])
        self.assertEqual(self.store.read("manual"), original)

    def test_scheduling_off_and_restart_concurrent_slot_dedup(self):
        self.assertEqual(self.store.schedule(), {"scheduled": False, "proposals": []})
        self.configure(scheduling_enabled=True, schedule_interval_seconds=60)
        self.permit()

        def run(_):
            return SQLiteReminderStore(self.fixture.path, clock=lambda: self.fixture.now).schedule()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(run, range(2)))
        self.assertEqual(results[0], results[1])
        self.assertTrue(results[0]["scheduled"])
        with closing(sqlite3.connect(self.fixture.path)) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM reminder_schedule_slots").fetchone()[0], 1)

    def test_malformed_policy_metadata_presence_fails_closed_without_manual_fallback(self):
        # ANY metadata row presence is policy evidence: an empty, null, list
        # or unparseable payload must fail reads closed with a generic
        # ValueError, never fall back to a manual view or permit dispatch.
        self.configure()
        self.permit()
        self.store.propose(operation_id="proposal", member_ids=[100])
        with closing(sqlite3.connect(self.fixture.path)) as conn:
            conn.execute("DROP TRIGGER reminder_proposal_metadata_update")
            for payload in ("{}", "null", "[]", "{not-json"):
                with self.subTest(payload=payload):
                    conn.execute("UPDATE reminder_proposal_metadata SET payload=?", (payload,))
                    conn.commit()
                    with self.assertRaises(ValueError):
                        self.store.read("proposal")
                    with self.assertRaises(ValueError):
                        self.store.list_proposals()
                    with self.assertRaises(ValueError):
                        self.store.confirm(
                            preview_id="proposal",
                            operation_id="confirm",
                            confirmed=True,
                            synthetic_outcomes={100: "SIMULATED_SUCCESS"},
                        )

    def test_malformed_persisted_policy_evidence_fails_closed(self):
        self.configure()
        self.permit()
        self.store.propose(operation_id="proposal", member_ids=[100])
        with closing(sqlite3.connect(self.fixture.path)) as conn:
            payload = json.loads(conn.execute("SELECT payload FROM reminder_proposal_metadata").fetchone()[0])
            conn.execute("DROP TRIGGER reminder_proposal_metadata_update")
            for field, value in (
                ("permission_revision", True),
                ("provider_hold", 0),
                ("request_revision", "not-a-hash"),
                ("eligibility", "INVENTED"),
                ("rule_result", "INVENTED"),
                ("unexpected", "secret"),
            ):
                with self.subTest(field=field):
                    corrupted = json.loads(json.dumps(payload))
                    corrupted["evidence"][0][field] = value
                    conn.execute("UPDATE reminder_proposal_metadata SET payload=?", (json.dumps(corrupted),))
                    conn.commit()
                    with self.assertRaises(ValueError):
                        self.store.read("proposal")


if __name__ == "__main__":
    unittest.main()
