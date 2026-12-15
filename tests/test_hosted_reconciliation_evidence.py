"""RL-14/DP-045 adversarial exact-receipt evidence for durable central reconciliation.

Runs the real ``verify_hosted_receipt`` against the deterministic synthetic
lookup fixture: exact merchant/EUR/reference identity from checkout to
transaction, late exact success after UNKNOWN lookups, exact duplicate replay,
mismatch rejection, PAID-alone insufficiency, snapshot restart semantics and
lookup-only boundedness. No network, credentials, allocation or production
state; the fixture is the seam the upcoming durable reconciliation reuses.
"""

import ast
import unittest
from pathlib import Path

import hosted_checkout_fixtures as fixtures
from app.services import sumup

CHECKOUT_ID = "ch-out/2026/12/15-0001"
TRANSACTION_ID = "transaction/9001"
MERCHANT_CODE = "merchant/drink-pos"
REFERENCE = "selfpay-20261215-0001"
AMOUNT_MAJOR = 12.34
AMOUNT_CENTS = 1234

INTENT = {
    "checkout_id": CHECKOUT_ID,
    "checkout_reference": REFERENCE,
    "merchant_code": MERCHANT_CODE,
    "amount_cents": AMOUNT_CENTS,
    "currency": "EUR",
}


def checkout_payload(**overrides):
    payload = {
        "id": CHECKOUT_ID,
        "checkout_reference": REFERENCE,
        "merchant_code": MERCHANT_CODE,
        "amount": AMOUNT_MAJOR,
        "currency": "EUR",
        "status": "PAID",
        "transaction_id": TRANSACTION_ID,
    }
    payload.update(overrides)
    return payload


def transaction_payload(**overrides):
    payload = {
        "id": TRANSACTION_ID,
        "merchant_code": MERCHANT_CODE,
        "amount": AMOUNT_MAJOR,
        "currency": "EUR",
        "status": "SUCCESSFUL",
    }
    payload.update(overrides)
    return payload


def queue_exact(fixture):
    fixture.queue_checkout(CHECKOUT_ID, checkout_payload())
    fixture.queue_transaction(TRANSACTION_ID, transaction_payload())


def reconcile_once(fixture):
    """One bounded reconciliation pass against the fixture; no retry, no allocation.

    Mirrors the contract the upcoming durable central reconciliation must keep:
    uncertain lookups propagate unchanged (the caller holds and never proves
    failure), a PAID checkout without an authoritative transaction binding
    stays unresolved, and only exact evidence reaches ``verify_hosted_receipt``.
    """
    checkout = fixture.lookup_checkout(INTENT["checkout_id"])
    if type(checkout) is not dict or checkout.get("status") != "PAID":
        return None
    transaction_id = checkout.get("transaction_id")
    if type(transaction_id) is not str or not transaction_id:
        return None
    transaction = fixture.lookup_transaction(transaction_id)
    return sumup.verify_hosted_receipt(checkout, transaction, **INTENT)


class HostedReconciliationEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.HostedLookupFixture()

    def test_exact_identity_chain_from_checkout_to_transaction_verifies(self):
        queue_exact(self.fixture)
        receipt = reconcile_once(self.fixture)
        self.assertIsInstance(receipt, sumup.HostedReceipt)
        # Exact identity chain: merchant, EUR cents and reference bind the
        # checkout to its authoritative transaction without rounding.
        self.assertEqual(
            (receipt.checkout_id, receipt.checkout_reference, receipt.transaction_id),
            (CHECKOUT_ID, REFERENCE, TRANSACTION_ID),
        )
        self.assertEqual(receipt.merchant_code, MERCHANT_CODE)
        self.assertEqual(receipt.amount_cents, AMOUNT_CENTS)
        self.assertEqual(receipt.currency, "EUR")
        self.assertEqual(self.fixture.calls, [("checkout", CHECKOUT_ID), ("transaction", TRANSACTION_ID)])
        with self.assertRaises(AttributeError):
            receipt.amount_cents = 1

    def test_late_exact_success_after_unknown_lookups(self):
        self.fixture.queue_checkout(
            CHECKOUT_ID, fixtures.HostedLookupError.unknown("provider unreachable"), checkout_payload()
        )
        self.fixture.queue_transaction(TRANSACTION_ID, transaction_payload())
        with self.assertRaises(fixtures.HostedLookupError) as caught:
            reconcile_once(self.fixture)
        self.assertEqual(caught.exception.category, "unknown")
        self.assertEqual(self.fixture.calls, [("checkout", CHECKOUT_ID)])  # one call, no internal retry
        receipt = reconcile_once(self.fixture)  # later pass, exact evidence now available
        self.assertEqual(receipt.amount_cents, AMOUNT_CENTS)
        self.assertEqual(
            self.fixture.calls,
            [("checkout", CHECKOUT_ID), ("checkout", CHECKOUT_ID), ("transaction", TRANSACTION_ID)],
        )

    def test_exact_duplicate_evidence_replays_identically_without_local_dedup(self):
        self.fixture.queue_checkout(CHECKOUT_ID, checkout_payload(), checkout_payload())
        self.fixture.queue_transaction(TRANSACTION_ID, transaction_payload(), transaction_payload())
        first = reconcile_once(self.fixture)
        second = reconcile_once(self.fixture)
        self.assertEqual(first, second)  # identical evidence -> identical immutable receipt
        self.assertEqual(
            self.fixture.calls,
            [
                ("checkout", CHECKOUT_ID),
                ("transaction", TRANSACTION_ID),
                ("checkout", CHECKOUT_ID),
                ("transaction", TRANSACTION_ID),
            ],
        )
        # Neither the receipt nor the fixture marks the duplicate: allocation
        # deduplication must happen laterally in the durable layer.
        self.assertEqual(
            set(vars(first)),
            {"checkout_id", "checkout_reference", "transaction_id", "merchant_code", "amount_cents", "currency"},
        )
        self.assertEqual(self.fixture.pending("checkout", CHECKOUT_ID), 0)
        self.assertEqual(self.fixture.pending("transaction", TRANSACTION_ID), 0)

    def test_mismatched_evidence_never_verifies(self):
        cases = [
            ("checkout id mismatch", checkout_payload(id="other"), transaction_payload()),
            ("wrong checkout reference", checkout_payload(checkout_reference="other"), transaction_payload()),
            ("wrong merchant", checkout_payload(), transaction_payload(merchant_code="other")),
            ("wrong currency", checkout_payload(), transaction_payload(currency="USD")),
            ("sub-cent amount", checkout_payload(), transaction_payload(amount=12.341)),
            (
                "missing transaction id",
                checkout_payload(),
                {k: v for k, v in transaction_payload().items() if k != "id"},
            ),
            ("refunded transaction", checkout_payload(), transaction_payload(status="REFUNDED")),
        ]
        for label, checkout, transaction in cases:
            with self.subTest(label=label):
                fixture = fixtures.HostedLookupFixture()
                fixture.queue_checkout(CHECKOUT_ID, checkout)
                fixture.queue_transaction(TRANSACTION_ID, transaction)
                with self.assertRaises(sumup.SumUpError):
                    reconcile_once(fixture)
                self.assertEqual(fixture.calls, [("checkout", CHECKOUT_ID), ("transaction", TRANSACTION_ID)])

    def test_paid_checkout_alone_is_insufficient(self):
        unbound = fixtures.HostedLookupFixture()
        unbound.queue_checkout(CHECKOUT_ID, checkout_payload(transaction_id=None))
        self.assertIsNone(reconcile_once(unbound))  # PAID without transaction binding stays unresolved
        self.assertEqual(unbound.calls, [("checkout", CHECKOUT_ID)])

        uncertain = fixtures.HostedLookupFixture()
        uncertain.queue_checkout(CHECKOUT_ID, checkout_payload())
        uncertain.queue_transaction(TRANSACTION_ID, fixtures.HostedLookupError.unknown("provider unreachable"))
        with self.assertRaises(fixtures.HostedLookupError) as caught:
            reconcile_once(uncertain)
        self.assertEqual(caught.exception.category, "unknown")
        self.assertEqual(uncertain.calls, [("checkout", CHECKOUT_ID), ("transaction", TRANSACTION_ID)])
        self.assertEqual(uncertain.pending("transaction", TRANSACTION_ID), 0)  # nothing re-served

    def test_restart_preserves_original_ids_and_record_without_inventing_state(self):
        self.fixture.queue_checkout(
            CHECKOUT_ID, fixtures.HostedLookupError.unknown("provider unreachable"), checkout_payload()
        )
        self.fixture.queue_transaction(TRANSACTION_ID, transaction_payload())
        with self.assertRaises(fixtures.HostedLookupError):
            reconcile_once(self.fixture)
        state = self.fixture.snapshot()
        self.assertEqual(set(state), {"version", "queues", "calls"})  # no allocation or retry state exists
        self.assertEqual(state["calls"], [["checkout", CHECKOUT_ID]])
        self.assertEqual(list(state["queues"]["checkout"]), [CHECKOUT_ID])  # original ids preserved
        self.assertEqual(list(state["queues"]["transaction"]), [TRANSACTION_ID])

        restarted = fixtures.HostedLookupFixture.from_snapshot(state)
        self.assertEqual(restarted.calls, [("checkout", CHECKOUT_ID)])  # history preserved exactly
        receipt = reconcile_once(restarted)  # consumed unknown is not re-served; continuation works
        self.assertEqual(receipt.amount_cents, AMOUNT_CENTS)
        self.assertEqual(
            restarted.calls,
            [("checkout", CHECKOUT_ID), ("checkout", CHECKOUT_ID), ("transaction", TRANSACTION_ID)],
        )

        # Restart after full consumption invents nothing: no re-served outcome,
        # no durable allocation and no retry authorization.
        exhausted = fixtures.HostedLookupFixture()
        exhausted.queue_checkout(CHECKOUT_ID, fixtures.HostedLookupError.unknown("provider unreachable"))
        with self.assertRaises(fixtures.HostedLookupError):
            exhausted.lookup_checkout(CHECKOUT_ID)
        revived = fixtures.HostedLookupFixture.from_snapshot(exhausted.snapshot())
        self.assertEqual(revived.calls, [("checkout", CHECKOUT_ID)])
        self.assertEqual(revived.pending("checkout", CHECKOUT_ID), 0)
        with self.assertRaises(fixtures.HostedLookupError) as caught:
            revived.lookup_checkout(CHECKOUT_ID)
        self.assertEqual(caught.exception.category, "not_found")

    def test_returned_payloads_are_copies_and_fixture_state_stays_canonical(self):
        self.fixture.queue_checkout(CHECKOUT_ID, checkout_payload(), checkout_payload(), checkout_payload())
        self.fixture.queue_transaction(
            TRANSACTION_ID, transaction_payload(), transaction_payload(), transaction_payload()
        )
        first = reconcile_once(self.fixture)
        checkout = self.fixture.lookup_checkout(CHECKOUT_ID)
        checkout["amount"] = 9999.99
        checkout.pop("id")
        self.fixture.lookup_transaction(TRANSACTION_ID)["status"] = "REFUNDED"
        # The stored payloads stayed canonical: the queued continuation verifies exactly.
        second = reconcile_once(self.fixture)
        self.assertEqual(first, second)
        self.assertEqual(second.amount_cents, AMOUNT_CENTS)

    def test_fixture_is_lookup_only_bounded_and_offline(self):
        fixture = self.fixture
        public = {name for name in dir(fixture) if not name.startswith("_")}
        self.assertEqual(
            public,
            {
                "calls",
                "call_count",
                "from_snapshot",
                "lookup_checkout",
                "lookup_transaction",
                "pending",
                "queue_checkout",
                "queue_transaction",
                "snapshot",
            },
        )
        source = (Path(__file__).resolve().parent / "hosted_checkout_fixtures.py").read_text(encoding="utf-8")
        imported = set()
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        self.assertEqual(imported, {"__future__", "copy"})  # no network, clock or credentials imports

        fixture.queue_checkout(CHECKOUT_ID, checkout_payload(), checkout_payload())
        for _position in (1, 2):
            self.assertEqual(fixture.lookup_checkout(CHECKOUT_ID)["id"], CHECKOUT_ID)
        self.assertEqual(fixture.call_count, 2)
        with self.assertRaises(fixtures.HostedLookupError) as caught:
            fixture.lookup_checkout(CHECKOUT_ID)  # no re-served or invented outcome
        self.assertEqual(caught.exception.category, "not_found")
        self.assertEqual(fixture.call_count, 3)  # even failure records exactly one bounded call

    def test_numeric_and_type_boundaries_reject_through_the_real_verifier(self):
        for value in ("12.34", True, None, float("nan"), float("inf"), -12.34, 12.33, 12.35):
            with self.subTest(checkout_amount=value):
                fixture = fixtures.HostedLookupFixture()
                fixture.queue_checkout(CHECKOUT_ID, checkout_payload(amount=value))
                fixture.queue_transaction(TRANSACTION_ID, transaction_payload())
                with self.assertRaises(sumup.SumUpError):
                    reconcile_once(fixture)
        for value in (True, 1234.0, 0, -1, 1233, 1235, 2147483648):
            with self.subTest(intent_amount=value):
                fixture = fixtures.HostedLookupFixture()
                queue_exact(fixture)
                with self.assertRaises(sumup.SumUpError):
                    sumup.verify_hosted_receipt(
                        fixture.lookup_checkout(CHECKOUT_ID),
                        fixture.lookup_transaction(TRANSACTION_ID),
                        **dict(INTENT, amount_cents=value),
                    )
        with self.subTest(currency="USD"):
            fixture = fixtures.HostedLookupFixture()
            queue_exact(fixture)
            with self.assertRaises(sumup.SumUpError):
                sumup.verify_hosted_receipt(
                    fixture.lookup_checkout(CHECKOUT_ID),
                    fixture.lookup_transaction(TRANSACTION_ID),
                    **dict(INTENT, currency="USD"),
                )


if __name__ == "__main__":
    unittest.main()
