"""DP-045/RL-14 read-only lookup contracts; no live requests or allocation."""

import unittest
from unittest import mock

from app.services import sumup


class HostedCheckoutLookupTests(unittest.TestCase):
    def setUp(self):
        self.cfg = sumup.SumUpConfig("https://api.sumup.com", "synthetic", "merchant/one")

    def test_lookup_by_exact_checkout_and_authoritative_transaction_id(self):
        with mock.patch.object(sumup, "_request", return_value={"status": "PAID"}) as request:
            result = sumup.get_hosted_checkout(self.cfg, "checkout/one")
            request.assert_called_once_with(self.cfg, "GET", "/v0.1/checkouts/checkout%2Fone", timeout=15)
            self.assertEqual(result, {"status": "PAID"})
            self.assertNotIn("paid", result)  # No invented receipt or settlement decision.
        with mock.patch.object(sumup, "_request", return_value={"status": "SUCCESSFUL"}) as request:
            sumup.get_hosted_transaction(self.cfg, "transaction/one")
            request.assert_called_once_with(
                self.cfg, "GET", "/v2.1/merchants/merchant%2Fone/transactions?id=transaction%2Fone", timeout=15
            )

    def test_invalid_identity_rejected_without_provider_request(self):
        for value in (None, True, 12, "", " ", "leading ", "a\n", "a" * 129):
            for method in (sumup.get_hosted_checkout, sumup.get_hosted_transaction):
                with self.subTest(value=value, method=method.__name__):
                    with mock.patch.object(sumup, "_request") as request:
                        with self.assertRaises(sumup.SumUpError):
                            method(self.cfg, value)
                        request.assert_not_called()

    def test_missing_or_unknown_lookup_is_not_failure_proof_and_not_retried(self):
        for method in (sumup.get_hosted_checkout, sumup.get_hosted_transaction):
            for error in (sumup.SumUpError("api_error", "missing", 404), sumup.SumUpError("unknown", "uncertain")):
                with self.subTest(method=method.__name__, category=error.category):
                    with mock.patch.object(sumup, "_request", side_effect=error) as request:
                        with self.assertRaises(sumup.SumUpError) as caught:
                            method(self.cfg, "exact-id")
                        self.assertIs(caught.exception, error)
                        self.assertEqual(request.call_count, 1)


if __name__ == "__main__":
    unittest.main()
