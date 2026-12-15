"""RL-14 DP-045 synthetic hosted checkout create/deactivation wire contracts.

Outbound creation and deactivation are tested against the explicit synthetic
transport capability only: exact POST /v0.1/checkouts payload, strict
checkout_reference/merchant/valid_until validation, one request with no retry,
neutral (non-payment, non-failure) records, exact response echo validation and
the narrow hosted-checkout-URL allowlist. No live transport, no network, no
persistence and no runtime wiring.
"""

import inspect
import json
import unittest
import urllib.parse
from datetime import datetime, timedelta, timezone
from unittest import mock

from app.services import sumup

_API_KEY = "synthetic-api-key-must-not-reflect"


def _cfg(**overrides):
    base = dict(api_base="https://api.sumup.com", api_key=_API_KEY, merchant_code="merchant-1", currency="EUR")
    base.update(overrides)
    return sumup.SumUpConfig(**base)


class _ScriptedTransport(sumup.SyntheticHostedCheckoutTransport):
    """Explicit capability implementation returning scripted mocked results only."""

    def __init__(self, results=(), errors=()):
        self.created_payloads = []
        self.deactivated_ids = []
        self._results = list(results)
        self._errors = list(errors)

    def create_checkout(self, payload):
        self.created_payloads.append(payload)
        if self._errors:
            raise self._errors.pop(0)
        return self._results.pop(0)

    def deactivate_checkout(self, escaped_checkout_id):
        self.deactivated_ids.append(escaped_checkout_id)
        if self._errors:
            raise self._errors.pop(0)
        return self._results.pop(0)


class HostedCheckoutPayloadTests(unittest.TestCase):
    def setUp(self):
        self.valid_until = datetime(2026, 12, 31, 23, 59, 59, tzinfo=timezone.utc)

    def test_payload_is_exact_wire_contract(self):
        payload = sumup.build_hosted_checkout_payload(_cfg(), 1010, "request-1", self.valid_until)
        self.assertEqual(
            json.dumps(payload, sort_keys=True),
            '{"amount": 10.1, "checkout_reference": "request-1", "currency": "EUR", '
            '"hosted_checkout": {"enabled": true}, "merchant_code": "merchant-1", '
            '"valid_until": "2026-12-31T23:59:59+00:00"}',
        )
        self.assertEqual(
            set(payload),
            {"amount", "currency", "merchant_code", "checkout_reference", "valid_until", "hosted_checkout"},
        )
        self.assertIsInstance(payload["amount"], float)
        self.assertEqual(payload["hosted_checkout"], {"enabled": True})
        self.assertIs(payload["hosted_checkout"]["enabled"], True)

    def test_amount_converts_exact_cents_to_major_units_without_rounding(self):
        for cents, literal in ((1, "0.01"), (101, "1.01"), (1010, "10.1"), (2147483647, "21474836.47")):
            with self.subTest(cents=cents):
                payload = sumup.build_hosted_checkout_payload(_cfg(), cents, "ref-1", self.valid_until)
                self.assertEqual(json.dumps(payload["amount"]), literal)

    def test_boundary_values_accepted_by_pure_builder(self):
        payload = sumup.build_hosted_checkout_payload(_cfg(), 1, "a" * 64, self.valid_until)
        self.assertEqual(json.dumps(payload["amount"]), "0.01")
        self.assertEqual(payload["checkout_reference"], "a" * 64)


class HostedCheckoutInputValidationTests(unittest.TestCase):
    def setUp(self):
        self.valid_until = datetime(2026, 12, 31, 23, 59, 59, tzinfo=timezone.utc)

    def _create(self, cfg, amount_cents, reference, valid_until):
        transport = _ScriptedTransport([{"id": "checkout-1"}])
        sumup.create_hosted_checkout(cfg, transport, amount_cents, reference, valid_until)
        return transport

    def test_malformed_amount_rejected_before_transport_call(self):
        for value in (None, True, False, 0, -1, 2147483648, 100.0, "100", [1], float("nan")):
            with self.subTest(amount=value):
                transport = _ScriptedTransport([{"id": "checkout-1"}])
                with self.assertRaises(sumup.SumUpError):
                    sumup.create_hosted_checkout(_cfg(), transport, value, "ref-1", self.valid_until)
                self.assertEqual(transport.created_payloads, [])

    def test_malformed_reference_rejected_before_transport_call(self):
        for value in (None, True, 12, "", " ", " lead", "trail ", "a\nb", "a" * 65, "a" * 129):
            with self.subTest(reference=value):
                transport = _ScriptedTransport([{"id": "checkout-1"}])
                with self.assertRaises(sumup.SumUpError):
                    sumup.create_hosted_checkout(_cfg(), transport, 100, value, self.valid_until)
                self.assertEqual(transport.created_payloads, [])

    def test_malformed_valid_until_rejected_before_transport_call(self):
        for value in (
            None,
            "2026-12-31T23:59:59+00:00",
            1234567890,
            datetime(2026, 12, 31, 23, 59, 59),
            datetime(2026, 12, 31, 23, 59, 59, tzinfo=timezone(timedelta(hours=2))),
            datetime(2026, 12, 31, 23, 59, 59, tzinfo=timezone(timedelta(hours=-1))),
        ):
            with self.subTest(valid_until=value):
                transport = _ScriptedTransport([{"id": "checkout-1"}])
                with self.assertRaises(sumup.SumUpError):
                    sumup.create_hosted_checkout(_cfg(), transport, 100, "ref-1", value)
                self.assertEqual(transport.created_payloads, [])

    def test_strict_merchant_and_currency_config_rejected_before_transport_call(self):
        for cfg in (
            _cfg(merchant_code=""),
            _cfg(merchant_code="bad\nmerchant"),
            _cfg(merchant_code=" lead"),
            _cfg(currency="USD"),
        ):
            transport = _ScriptedTransport([{"id": "checkout-1"}])
            with self.assertRaises(sumup.SumUpError):
                sumup.create_hosted_checkout(cfg, transport, 100, "ref-1", self.valid_until)
            self.assertEqual(transport.created_payloads, [])


class SyntheticTransportBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.valid_until = datetime(2026, 12, 31, 23, 59, 59, tzinfo=timezone.utc)

    def test_live_or_default_transport_refused_before_any_call(self):
        for transport in (None, "live", 12, object(), sumup._request, lambda payload: {"id": "checkout-1"}):
            with self.subTest(name=getattr(transport, "__name__", type(transport).__name__)):
                spy = (
                    mock.Mock(wraps=transport)
                    if not isinstance(transport, (type(None), str, int, object))
                    else mock.Mock()
                )
                with mock.patch.object(sumup, "_request") as live:
                    with self.assertRaises(sumup.SumUpError):
                        sumup.create_hosted_checkout(_cfg(), spy, 100, "ref-1", self.valid_until)
                    spy.assert_not_called()
                    live.assert_not_called()

    def test_duck_typed_non_synthetic_object_refused_before_any_call(self):
        class _Duck:
            def __init__(self):
                self.called = False

            def create_checkout(self, payload):
                self.called = True
                return {"id": "checkout-1"}

            def deactivate_checkout(self, escaped_checkout_id):
                self.called = True
                return {}

        duck = _Duck()
        with mock.patch.object(sumup, "_request") as live:
            with self.assertRaises(sumup.SumUpError):
                sumup.create_hosted_checkout(_cfg(), duck, 100, "ref-1", self.valid_until)
            with self.assertRaises(sumup.SumUpError):
                sumup.deactivate_hosted_checkout(_cfg(), duck, "exact-id")
            live.assert_not_called()
        self.assertFalse(duck.called)

    def test_transport_is_required_without_live_default(self):
        for func in (sumup.create_hosted_checkout, sumup.deactivate_hosted_checkout):
            with self.subTest(func=func.__name__):
                self.assertIs(inspect.signature(func).parameters["transport"].default, inspect.Parameter.empty)

    def test_synthetic_success_never_touches_live_request(self):
        transport = _ScriptedTransport(results=[{"id": "checkout-1"}, {"status": "DEACTIVATED"}])
        with mock.patch.object(sumup, "_request") as live:
            created = sumup.create_hosted_checkout(_cfg(), transport, 100, "ref-1", self.valid_until)
            deactivated = sumup.deactivate_hosted_checkout(_cfg(), transport, "checkout/one")
            live.assert_not_called()
        self.assertEqual(created.checkout_id, "checkout-1")
        self.assertEqual(deactivated.checkout_id, "checkout/one")
        self.assertEqual(len(transport.created_payloads), 1)
        self.assertEqual(len(transport.deactivated_ids), 1)


class HostedCheckoutCreationTests(unittest.TestCase):
    def setUp(self):
        self.valid_until = datetime(2026, 12, 31, 23, 59, 59, tzinfo=timezone.utc)
        self.response = {
            "id": "checkout-1",
            "checkout_reference": "ref-1",
            "merchant_code": "merchant-1",
            "currency": "EUR",
            "amount": 1.01,
            "status": "CREATED",
            "hosted_checkout": {"enabled": True, "url": "https://checkout.sumup.com/checkout/checkout-1?locale=de"},
        }

    def test_exact_response_returns_neutral_single_request_record(self):
        transport = _ScriptedTransport([self.response])
        result = sumup.create_hosted_checkout(_cfg(), transport, 101, "ref-1", self.valid_until)
        self.assertEqual(len(transport.created_payloads), 1)
        self.assertEqual(
            json.dumps(transport.created_payloads[0], sort_keys=True),
            json.dumps(
                {
                    "amount": 1.01,
                    "currency": "EUR",
                    "merchant_code": "merchant-1",
                    "checkout_reference": "ref-1",
                    "valid_until": "2026-12-31T23:59:59+00:00",
                    "hosted_checkout": {"enabled": True},
                },
                sort_keys=True,
            ),
        )
        self.assertIsInstance(result, sumup.HostedCheckoutCreation)
        self.assertEqual(result.checkout_id, "checkout-1")
        self.assertIs(result.provider_response, self.response)
        self.assertEqual(set(vars(result)), {"checkout_id", "provider_response"})  # No invented paid/failed field.

    def test_one_request_only_and_uncertain_or_conflict_never_retried(self):
        for error in (
            sumup.SumUpError("unknown", "SumUp API nicht erreichbar."),
            sumup.SumUpError("api_error", "SumUp API Fehler 409", 409),
            sumup.SumUpError("timeout", "SumUp API Fehler 408", 408),
        ):
            with self.subTest(category=error.category):
                transport = _ScriptedTransport(errors=[error])
                with self.assertRaises(sumup.SumUpError) as caught:
                    sumup.create_hosted_checkout(_cfg(), transport, 101, "ref-1", self.valid_until)
                self.assertIs(caught.exception, error)
                self.assertEqual(len(transport.created_payloads), 1)

    def test_response_fields_validated_exactly_where_present(self):
        for key, value in (
            ("id", "bad\nid"),
            ("id", True),
            ("checkout_reference", "other"),
            ("merchant_code", "other-merchant"),
            ("currency", "USD"),
            ("amount", 1.02),
            ("amount", "1.01"),
            ("amount", True),
            ("amount", 1.011),
            ("amount", float("nan")),
            ("hosted_checkout", "https://checkout.sumup.com/checkout/checkout-1"),
        ):
            with self.subTest(key=key):
                transport = _ScriptedTransport([self.response | {key: value}])
                with self.assertRaises(sumup.SumUpError):
                    sumup.create_hosted_checkout(_cfg(), transport, 101, "ref-1", self.valid_until)
                self.assertEqual(len(transport.created_payloads), 1)

    def test_missing_checkout_identity_is_unknown_not_created(self):
        response = {key: value for key, value in self.response.items() if key != "id"}
        transport = _ScriptedTransport([response])
        with self.assertRaises(sumup.SumUpError) as caught:
            sumup.create_hosted_checkout(_cfg(), transport, 101, "ref-1", self.valid_until)
        self.assertEqual(caught.exception.category, "unknown")
        self.assertEqual(len(transport.created_payloads), 1)

    def test_non_dict_response_rejected_unknown(self):
        for response in (None, [], "checkout-1", True):
            with self.subTest(response=response):
                with self.assertRaises(sumup.SumUpError) as caught:
                    sumup.create_hosted_checkout(_cfg(), _ScriptedTransport([response]), 101, "ref-1", self.valid_until)
                self.assertEqual(caught.exception.category, "unknown")

    def test_response_hosted_checkout_url_must_pass_allowlist(self):
        for url in (
            "http://checkout.sumup.com/checkout/checkout-1",
            "https://checkout.sumup.com.evil.example/checkout/checkout-1",
            "https://evil.example/checkout.sumup.com",
            "https://user:pass@checkout.sumup.com/checkout/checkout-1",
            "https://checkout.sumup.com:8443/checkout/checkout-1",
            "https://checkout.sumup.com/checkout/checkout-1#fragment",
            "https://checkout.sumup.com/checkout/checkout-1?api_key=abc",
            "https://checkout.sumup.com/checkout/checkout-1?state=" + _API_KEY,
        ):
            with self.subTest(url=url):
                response = self.response | {"hosted_checkout": {"enabled": True, "url": url}}
                transport = _ScriptedTransport([response])
                with self.assertRaises(sumup.SumUpError):
                    sumup.create_hosted_checkout(_cfg(), transport, 101, "ref-1", self.valid_until)
                self.assertEqual(len(transport.created_payloads), 1)

    def test_response_top_level_hosted_checkout_url_must_pass_allowlist(self):
        # Official create response contract carries hosted_checkout_url at TOP LEVEL.
        for url in (
            "http://checkout.sumup.com/pay/checkout-1",
            "https://evil.example/pay/checkout-1",
            "https://checkout.sumup.com.evil.example/pay/checkout-1",
            "https://user:pass@checkout.sumup.com/pay/checkout-1",
            "https://checkout.sumup.com:8443/pay/checkout-1",
            "https://checkout.sumup.com/pay/checkout-1#fragment",
            "https://checkout.sumup.com/pay/checkout-1?api_key=abc",
            "https://checkout.sumup.com/pay/checkout-1?state=" + _API_KEY,
            "https://checkout.sumup.com/pay/checkout-1?%2574oken=abc",
            "https://checkout.sumup.com/pay/checkout-1?%252561uth=abc",
        ):
            with self.subTest(url=url):
                response = self.response | {"hosted_checkout_url": url}
                transport = _ScriptedTransport([response])
                with self.assertRaises(sumup.SumUpError):
                    sumup.create_hosted_checkout(_cfg(), transport, 101, "ref-1", self.valid_until)
                self.assertEqual(len(transport.created_payloads), 1)

    def test_response_top_level_official_url_accepted_when_valid(self):
        response = self.response | {"hosted_checkout_url": "https://checkout.sumup.com/pay/checkout-1"}
        transport = _ScriptedTransport([response])
        result = sumup.create_hosted_checkout(_cfg(), transport, 101, "ref-1", self.valid_until)
        self.assertEqual(result.checkout_id, "checkout-1")
        self.assertIs(result.provider_response, response)
        self.assertEqual(set(vars(result)), {"checkout_id", "provider_response"})  # Still no paid/expired/failed field.

    def test_absent_hosted_checkout_urls_stay_acceptable(self):
        # Official docs fields are optional: absent top-level and nested URLs are no error.
        for hosted in (None, {"enabled": True}):
            with self.subTest(hosted=hosted):
                response = {
                    key: value
                    for key, value in self.response.items()
                    if key not in ("hosted_checkout", "hosted_checkout_url")
                }
                if hosted is not None:
                    response["hosted_checkout"] = hosted
                transport = _ScriptedTransport([response])
                result = sumup.create_hosted_checkout(_cfg(), transport, 101, "ref-1", self.valid_until)
                self.assertEqual(result.checkout_id, "checkout-1")


class HostedCheckoutUrlAllowlistTests(unittest.TestCase):
    def test_narrow_allowlist_accepts_exact_https_checkout_host_only(self):
        for url in (
            "https://checkout.sumup.com/checkout/checkout-1",
            "https://checkout.sumup.com/checkout/checkout-1?locale=de",
            "HTTPS://CHECKOUT.SUMUP.COM/checkout/checkout-1",
        ):
            with self.subTest(url=url):
                self.assertEqual(sumup.validate_hosted_checkout_url(url), url)

    def test_narrow_allowlist_rejects_credentials_ports_fragments_and_host_confusion(self):
        for url in (
            None,
            12,
            True,
            "",
            "http://checkout.sumup.com/checkout/checkout-1",
            "ftp://checkout.sumup.com/checkout/checkout-1",
            "https://api.sumup.com/checkout/checkout-1",
            "https://checkout.sumup.com.evil.example/checkout/checkout-1",
            "https://evil.example/checkout.sumup.com",
            "https://checkout.sumup.com@evil.example/checkout/checkout-1",
            "https://user@checkout.sumup.com/checkout/checkout-1",
            "https://user:pass@checkout.sumup.com/checkout/checkout-1",
            "https://checkout.sumup.com:443/checkout/checkout-1",
            "https://checkout.sumup.com:8443/checkout/checkout-1",
            "https://checkout.sumup.com:notaport/checkout/checkout-1",
            "https://checkout.sumup.com:/checkout/checkout-1",
            "HTTPS://CHECKOUT.SUMUP.COM:/pay/checkout-1",
            "https://checkout.sumup.com/checkout/checkout-1#fragment",
            "https://checkout.sumup.com/checkout\\checkout-1",
            "https://checkout.sumup.com/checkout/checkout-1\n",
            "https://checkout.sumup.com/checkout/checkout-1?token=abc",
            "https://checkout.sumup.com/checkout/checkout-1?access_token=abc&locale=de",
            "https://checkout.sumup.com/checkout/checkout-1?api-key=abc",
            "https://checkout.sumup.com/checkout/checkout-1?password=abc",
            "https://checkout.sumup.com/checkout/checkout-1?secret=abc",
            "https://checkout%2Esumup.com/checkout/checkout-1",
        ):
            with self.subTest(url=url):
                with self.assertRaises(sumup.SumUpError):
                    sumup.validate_hosted_checkout_url(url)

    def test_configured_secret_reflection_rejected(self):
        url = "https://checkout.sumup.com/checkout/checkout-1?state=abc"
        self.assertEqual(sumup.validate_hosted_checkout_url(url), url)
        with self.assertRaises(sumup.SumUpError):
            sumup.validate_hosted_checkout_url(url + "&s=" + _API_KEY, secrets=(_API_KEY,))
        with self.assertRaises(sumup.SumUpError):
            sumup.validate_hosted_checkout_url(
                "https://checkout.sumup.com/checkout/checkout-1?x=" + _API_KEY, secrets=(_API_KEY,)
            )
        self.assertEqual(sumup.validate_hosted_checkout_url(url, secrets=(_API_KEY,)), url)

    def test_explicit_empty_port_delimiter_rejected_with_fixed_message(self):
        for url in (
            "https://checkout.sumup.com:/pay/checkout-1",
            "https://checkout.sumup.com:/",
            "https://CHECKOUT.SUMUP.COM:/pay/checkout-1?locale=de",
        ):
            with self.subTest(url=url):
                with self.assertRaises(sumup.SumUpError) as caught:
                    sumup.validate_hosted_checkout_url(url)
                # Fixed message: no raw URL or secret echo.
                self.assertEqual(caught.exception.message, "Hosted-Checkout-URL ist nicht zulaessig.")

    def test_repeatedly_encoded_credential_name_keys_rejected_at_every_decode_level(self):
        # parse_qsl percent-decodes only once, so e.g. %2574oken arrives as
        # %74oken and passes a single-decode marker check, while any further
        # decoder reaches the credential name token. The denylist must hold at
        # every bounded percent-decoded level of the query key.
        for url in (
            "https://checkout.sumup.com/checkout/checkout-1?%2574oken=abc",
            "https://checkout.sumup.com/checkout/checkout-1?%2561uth=abc",
            "https://checkout.sumup.com/checkout/checkout-1?%2573ecret=abc",
            "https://checkout.sumup.com/checkout/checkout-1?%2570assword=abc",
            "https://checkout.sumup.com/checkout/checkout-1?%252574oken=abc",
            "https://checkout.sumup.com/checkout/checkout-1?%252561uth=abc",
            "https://checkout.sumup.com/checkout/checkout-1?t%256fken=abc",
            "https://checkout.sumup.com/checkout/checkout-1?aut%2568=abc",
            "https://checkout.sumup.com/checkout/checkout-1?%2554OKEN=abc",
            # Beyond the bounded decode rounds the key stays ambiguous and is
            # rejected by the fixed-point rule, not by the marker denylist.
            "https://checkout.sumup.com/checkout/checkout-1?%2525252574oken=abc",
        ):
            with self.subTest(url=url):
                with self.assertRaises(sumup.SumUpError) as caught:
                    sumup.validate_hosted_checkout_url(url)
                self.assertEqual(caught.exception.message, "Hosted-Checkout-URL ist nicht zulaessig.")
        # A repeatedly encoded benign key (locale) must stay accepted: the
        # denylist targets credential names, not arbitrary percent sequences.
        self.assertEqual(
            sumup.validate_hosted_checkout_url(
                "https://checkout.sumup.com/checkout/checkout-1?lo%2563ale=de", secrets=(_API_KEY,)
            ),
            "https://checkout.sumup.com/checkout/checkout-1?lo%2563ale=de",
        )

    def test_percent_encoded_secret_reflection_rejected_in_query_and_path(self):
        # A configured key with characters that percent-encoding must escape;
        # the raw string check alone cannot see through the encoded reflection.
        secret = "synthetic/secret:key?must~not=reflect"
        encoded_once = urllib.parse.quote(secret, safe="")
        encoded_twice = urllib.parse.quote(encoded_once, safe="")
        self.assertNotEqual(encoded_once, secret)
        self.assertNotEqual(encoded_twice, encoded_once)
        for url in (
            "https://checkout.sumup.com/checkout/checkout-1?state=" + encoded_once,
            "https://checkout.sumup.com/checkout/checkout-1?state=" + encoded_twice,
            "https://checkout.sumup.com/checkout/" + encoded_once,
            "https://checkout.sumup.com/checkout/" + encoded_twice,
        ):
            with self.subTest(url=url[:64]):
                with self.assertRaises(sumup.SumUpError) as caught:
                    sumup.validate_hosted_checkout_url(url, secrets=(secret,))
                self.assertEqual(caught.exception.message, "Hosted-Checkout-URL ist nicht zulaessig.")

    def test_plus_encoded_space_secret_in_query_value_rejected(self):
        secret = "synthetic secret key"
        url = "https://checkout.sumup.com/checkout/checkout-1?state=synthetic+secret+key"
        with self.assertRaises(sumup.SumUpError) as caught:
            sumup.validate_hosted_checkout_url(url, secrets=(secret,))
        self.assertEqual(caught.exception.message, "Hosted-Checkout-URL ist nicht zulaessig.")

    def test_repeated_encoding_beyond_bounded_decode_is_rejected(self):
        secret = "synthetic/secret:key?must~not=reflect"
        encoded = secret
        for _ in range(5):
            encoded = urllib.parse.quote(encoded, safe="")
        url = "https://checkout.sumup.com/checkout/checkout-1?state=" + encoded
        with self.assertRaises(sumup.SumUpError) as caught:
            sumup.validate_hosted_checkout_url(url, secrets=(secret,))
        self.assertEqual(caught.exception.message, "Hosted-Checkout-URL ist nicht zulaessig.")

    def test_benign_percent_encoded_path_stays_accepted(self):
        for url in (
            "https://checkout.sumup.com/pay/checkout%2D1",
            "https://checkout.sumup.com/pay/checkout-1?locale=de&ref=ab%2Dcd",
        ):
            with self.subTest(url=url):
                self.assertEqual(sumup.validate_hosted_checkout_url(url, secrets=(_API_KEY,)), url)

    def test_url_parser_bounded_length_and_rejects_whitespace_and_malformed_forms(self):
        base = "https://checkout.sumup.com/pay/"
        exact = base + "a" * (4096 - len(base))
        self.assertEqual(len(exact), 4096)
        self.assertEqual(sumup.validate_hosted_checkout_url(exact), exact)  # Bound is inclusive.
        for url in (
            exact + "a",
            "https://checkout.sumup.com/pay/ checkout-1",
            "https://checkout.sumup.com/pay/checkout-1 ",
            " https://checkout.sumup.com/pay/checkout-1",
            "https://checkout.sumup.com/pay/\tcheckout-1",
            "https://[::1/pay/checkout-1",
            "https://[::1",
        ):
            with self.subTest(url=url[:50]):
                with self.assertRaises(sumup.SumUpError) as caught:
                    sumup.validate_hosted_checkout_url(url)
                # Fixed message: no raw URL or secret echo.
                self.assertEqual(caught.exception.message, "Hosted-Checkout-URL ist nicht zulaessig.")


class HostedCheckoutDeactivationTests(unittest.TestCase):
    def test_single_delete_acknowledgement_is_not_deactivation_proof(self):
        acknowledgement = {"status": "DEACTIVATED"}
        transport = _ScriptedTransport([acknowledgement])
        with mock.patch.object(sumup, "_request") as live:
            result = sumup.deactivate_hosted_checkout(_cfg(), transport, "checkout/one")
            live.assert_not_called()
        self.assertEqual(transport.deactivated_ids, ["checkout%2Fone"])
        self.assertEqual(len(transport.deactivated_ids), 1)
        self.assertIsInstance(result, sumup.HostedCheckoutDeactivation)
        self.assertEqual(result.checkout_id, "checkout/one")
        self.assertIs(result.provider_response, acknowledgement)
        self.assertEqual(set(vars(result)), {"checkout_id", "provider_response"})  # No claim release or status field.

    def test_deactivation_invalid_identity_rejected_before_transport_call(self):
        for value in (None, True, 12, "", " ", "a\nb", "a" * 129):
            with self.subTest(value=value):
                transport = _ScriptedTransport([{}])
                with self.assertRaises(sumup.SumUpError):
                    sumup.deactivate_hosted_checkout(_cfg(), transport, value)
                self.assertEqual(transport.deactivated_ids, [])

    def test_deactivation_one_call_and_uncertain_or_conflict_never_retried(self):
        for error in (
            sumup.SumUpError("api_error", "SumUp API Fehler 409", 409),
            sumup.SumUpError("unknown", "SumUp API nicht erreichbar."),
        ):
            with self.subTest(category=error.category):
                transport = _ScriptedTransport(errors=[error])
                with self.assertRaises(sumup.SumUpError) as caught:
                    sumup.deactivate_hosted_checkout(_cfg(), transport, "exact-id")
                self.assertIs(caught.exception, error)
                self.assertEqual(transport.deactivated_ids, ["exact-id"])

    def test_deactivation_non_dict_acknowledgement_rejected_unknown(self):
        for response in (None, [], "ack", True):
            with self.subTest(response=response):
                with self.assertRaises(sumup.SumUpError) as caught:
                    sumup.deactivate_hosted_checkout(_cfg(), _ScriptedTransport([response]), "exact-id")
                self.assertEqual(caught.exception.category, "unknown")


if __name__ == "__main__":
    unittest.main()
