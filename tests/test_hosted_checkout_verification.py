"""DP-045 exact hosted receipt verification, synthetic and without allocation."""

import unittest

from app.services import sumup


class HostedCheckoutVerificationTests(unittest.TestCase):
    def setUp(self):
        self.expected = dict(
            checkout_id="checkout-1",
            checkout_reference="request-1",
            merchant_code="merchant-1",
            amount_cents=1010,
            currency="EUR",
        )
        self.checkout = dict(
            id="checkout-1",
            checkout_reference="request-1",
            merchant_code="merchant-1",
            amount=10.10,
            currency="EUR",
            status="PAID",
            transaction_id="transaction-1",
        )
        self.transaction = dict(
            id="transaction-1", merchant_code="merchant-1", amount=10.10, currency="EUR", status="SUCCESSFUL"
        )

    def verify(self, checkout=None, transaction=None, **overrides):
        return sumup.verify_hosted_receipt(
            self.checkout if checkout is None else checkout,
            self.transaction if transaction is None else transaction,
            **(self.expected | overrides),
        )

    def test_exact_authoritative_success_returns_immutable_receipt_only(self):
        receipt = self.verify()
        self.assertEqual(receipt.amount_cents, 1010)
        self.assertEqual(receipt.transaction_id, "transaction-1")
        with self.assertRaises(AttributeError):
            receipt.amount_cents = 1
        self.assertNotIn("paid", vars(receipt))

    def test_missing_ambiguous_or_mismatched_evidence_never_verifies(self):
        mutations = dict(
            id="other",
            checkout_reference="other",
            merchant_code="other",
            amount=10.11,
            currency="USD",
            status="PENDING",
            transaction_id="other",
        )
        for key, value in mutations.items():
            with self.subTest(checkout=key), self.assertRaises(sumup.SumUpError):
                self.verify(checkout=self.checkout | {key: value})
        for key, value in dict(
            id="other", merchant_code="other", amount=10.11, currency="USD", status="REFUNDED"
        ).items():
            with self.subTest(transaction=key), self.assertRaises(sumup.SumUpError):
                self.verify(transaction=self.transaction | {key: value})
        for record in ({}, None, [], True):
            with self.subTest(record=record), self.assertRaises(sumup.SumUpError):
                sumup.verify_hosted_receipt(record, record, **self.expected)

    def test_major_unit_amounts_are_exact_not_rounded_and_intents_are_typed(self):
        for value in (True, None, "10.10", 10.101, float("nan"), float("inf"), -10.1):
            with self.subTest(amount=value), self.assertRaises(sumup.SumUpError):
                self.verify(transaction=self.transaction | {"amount": value})
        for value in (True, 1010.0, 0, -1, 2147483648):
            with self.subTest(intent=value), self.assertRaises(sumup.SumUpError):
                self.verify(amount_cents=value)
        with self.assertRaises(sumup.SumUpError):
            self.verify(currency="USD")


if __name__ == "__main__":
    unittest.main()
