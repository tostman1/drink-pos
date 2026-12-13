"""RL-08 DP-033: SumUp transport stays bounded, redirect-free and secret-free.

Only the socket layer (``http.client.HTTPConnection``) is mocked. The real
urllib opener, redirect handlers and error dispatch under test run unmodified,
so redirect refusal, read bounds and error mapping are proven end to end.
"""

from __future__ import annotations

import http.client
import json
import unittest
import urllib.request
from unittest import mock

try:
    from app.services import sumup
except ImportError:  # flat import when the app directory is on sys.path
    from services import sumup

_API_KEY = "sumup-secret-key-must-not-leak"
_LIMIT = 1024 * 1024
_STATUS_PAYLOAD = {"data": {"status": "ONLINE", "state": "IDLE"}}


def _cfg():
    return sumup.SumUpConfig(
        api_base="http://127.0.0.1:8123",
        api_key=_API_KEY,
        merchant_code="merchant-1",
        reader_id="reader-1",
    )


class ProtocolBoundaryTests(unittest.TestCase):
    def test_http_error_cleanup_failure_is_secret_free_unknown(self):
        import io
        import urllib.error

        for code, read_failure in ((302, False), (500, False), (500, True)):
            with self.subTest(code=code, read_failure=read_failure):
                error = urllib.error.HTTPError("http://localhost", code, "Mock", {}, io.BytesIO())
                error.close = mock.Mock(side_effect=OSError(_API_KEY))
                if read_failure:
                    error.read = mock.Mock(side_effect=TimeoutError(_API_KEY))
                with mock.patch.object(sumup._OPENER, "open", side_effect=error) as opened:
                    with self.assertRaises(sumup.SumUpError) as caught:
                        sumup._request(_cfg(), "POST", "/checkout", {"amount": 100})
                    self.assertEqual(caught.exception.category, "unknown")
                    self.assertNotIn(_API_KEY, str(caught.exception))
                    self.assertEqual(opened.call_count, 1)

    def test_protocol_and_body_errors_are_secret_free_unknown(self):
        import io
        import urllib.error

        for stage, error in (
            ("open", http.client.BadStatusLine(_API_KEY)),
            ("success-read", OSError(_API_KEY)),
            ("error-read", TimeoutError(_API_KEY)),
        ):
            with self.subTest(stage=stage):
                response = mock.MagicMock()
                response.__enter__.return_value = response
                response.read.side_effect = error
                http_error = urllib.error.HTTPError("http://localhost", 500, "Mock", {}, io.BytesIO())
                if stage == "error-read":
                    http_error.read = mock.Mock(side_effect=error)
                with mock.patch.object(sumup._OPENER, "open") as opened:
                    if stage == "open":
                        opened.side_effect = error
                    elif stage == "error-read":
                        opened.side_effect = http_error
                    else:
                        opened.return_value = response
                    with self.assertRaises(sumup.SumUpError) as caught:
                        sumup._request(_cfg(), "POST", "/checkout", {"amount": 100})
                    self.assertEqual(caught.exception.category, "unknown")
                    self.assertNotIn(_API_KEY, str(caught.exception))
                    self.assertEqual(caught.exception.raw_response, {})
                    self.assertEqual(opened.call_count, 1)


class _FakeResponse:
    def __init__(self, status, headers, body):
        self.status = status
        self.code = status
        self.reason = "Mock"
        self.msg = "Mock"
        self.headers = http.client.HTTPMessage()
        for key, value in headers.items():
            self.headers[key] = value
        self._body = body
        self.reads = []

    def info(self):
        return self.headers

    def read(self, amt=None):
        self.reads.append(amt)
        if amt is None:
            data, self._body = self._body, b""
        else:
            data, self._body = self._body[:amt], self._body[amt:]
        return data

    def readline(self):
        return b""

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


class _FakeConnection:
    debuglevel = 0
    instances = []
    canned = []
    responses = []
    request_error = None

    def __init__(self, host, *args, **kwargs):
        self.host = host
        self.requests = []
        self.sock = None
        _FakeConnection.instances.append(self)

    def set_debuglevel(self, level):
        pass

    @staticmethod
    def _get_content_length(body, method):
        if body is None:
            return None
        try:
            return len(body)
        except TypeError:
            return None

    def request(self, method, selector, data, headers, **kwargs):
        self.requests.append({"method": method, "selector": selector, "data": data, "headers": headers})
        if _FakeConnection.request_error is not None:
            raise _FakeConnection.request_error

    def getresponse(self):
        status, headers, body = _FakeConnection.canned.pop(0)
        response = _FakeResponse(status, headers, body)
        _FakeConnection.responses.append(response)
        return response

    def close(self):
        pass


class SumUpTransportTests(unittest.TestCase):
    def _reset(self):
        _FakeConnection.instances = []
        _FakeConnection.canned = []
        _FakeConnection.responses = []
        _FakeConnection.request_error = None

    def setUp(self):
        self._reset()

    def call(self, func, *args, **kwargs):
        with mock.patch("http.client.HTTPConnection", _FakeConnection):
            return func(*args, **kwargs)

    def assert_no_secret(self, exc):
        self.assertNotIn(_API_KEY, exc.message)
        self.assertNotIn(_API_KEY, str(exc))
        self.assertNotIn(_API_KEY, json.dumps(exc.raw_response, default=str))


class RedirectRefusalTests(SumUpTransportTests):
    REDIRECT_CODES = (301, 302, 303, 307, 308)

    def test_checkout_payment_post_redirect_refused_no_follow_no_retry(self):
        for code in self.REDIRECT_CODES:
            with self.subTest(code=code):
                self._reset()
                _FakeConnection.canned = [
                    (200, {}, json.dumps(_STATUS_PAYLOAD).encode()),
                    (code, {"Location": "http://127.0.0.1:8123/redirected-checkout"}, b""),
                ]
                with self.assertRaises(sumup.SumUpError) as caught:
                    self.call(sumup.create_reader_checkout, _cfg(), 150)
                exc = caught.exception
                self.assertEqual(exc.status_code, code)
                self.assertEqual(exc.category, "api_error")
                self.assertEqual(exc.message, f"SumUp API Fehler {code}")
                self.assertEqual(exc.raw_response, {})
                self.assertEqual(len(_FakeConnection.instances), 2)  # status + checkout, no follow-up
                self.assertEqual(_FakeConnection.instances[1].requests[0]["method"], "POST")
                self.assert_no_secret(exc)

    def test_pair_reader_post_redirect_refused_no_retry(self):
        for code in self.REDIRECT_CODES:
            with self.subTest(code=code):
                self._reset()
                _FakeConnection.canned = [(code, {"Location": "http://127.0.0.1:8123/pair"}, b"")]
                with self.assertRaises(sumup.SumUpError) as caught:
                    self.call(sumup.pair_reader, _cfg(), "AB12CD34EF56")
                exc = caught.exception
                self.assertEqual(exc.status_code, code)
                self.assertEqual(exc.category, "api_error")
                self.assertEqual(exc.message, f"SumUp API Fehler {code}")
                self.assertEqual(exc.raw_response, {})
                self.assertEqual(len(_FakeConnection.instances), 1)
                request = _FakeConnection.instances[0].requests[0]
                self.assertEqual(request["method"], "POST")
                self.assertEqual(request["headers"].get("Authorization"), f"Bearer {_API_KEY}")
                self.assert_no_secret(exc)

    def test_get_redirect_refused(self):
        _FakeConnection.canned = [(302, {"Location": "http://127.0.0.1:8123/elsewhere"}, b"")]
        with self.assertRaises(sumup.SumUpError) as caught:
            self.call(sumup.list_readers, _cfg())
        exc = caught.exception
        self.assertEqual(exc.status_code, 302)
        self.assertEqual(exc.category, "api_error")
        self.assertEqual(exc.message, "SumUp API Fehler 302")
        self.assertEqual(exc.raw_response, {})
        self.assertEqual(len(_FakeConnection.instances), 1)
        self.assertEqual(_FakeConnection.instances[0].requests[0]["method"], "GET")
        self.assert_no_secret(exc)

    def test_dedicated_opener_leaves_global_defaults_untouched(self):
        before = urllib.request._opener
        _FakeConnection.canned = [(200, {}, b'{"data": {}}')]
        self.call(sumup.list_readers, _cfg())
        self.assertIs(urllib.request._opener, before)
        self.assertIsInstance(sumup._OPENER, urllib.request.OpenerDirector)
        self.assertIsNot(sumup._OPENER, before)
        custom = [h for h in sumup._OPENER.handlers if isinstance(h, sumup._NoRedirectHandler)]
        self.assertEqual(len(custom), 1)
        default_redirects = [
            h
            for h in sumup._OPENER.handlers
            if isinstance(h, urllib.request.HTTPRedirectHandler) and not isinstance(h, sumup._NoRedirectHandler)
        ]
        self.assertEqual(default_redirects, [])

    def test_default_opener_still_follows_redirects(self):
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        _FakeConnection.canned = [
            (302, {"Location": "http://127.0.0.1:8123/target"}, b""),
            (200, {}, b'{"ok": true}'),
        ]
        with mock.patch("http.client.HTTPConnection", _FakeConnection):
            with opener.open("http://127.0.0.1:8123/start", timeout=5) as response:
                self.assertEqual(json.loads(response.read()), {"ok": True})
        self.assertEqual(len(_FakeConnection.instances), 2)


class ResponseBoundTests(SumUpTransportTests):
    def _json_body(self, total):
        prefix, suffix = b'{"pad": "', b'"}'
        return prefix + b" " * (total - len(prefix) - len(suffix)) + suffix

    def test_successful_dict_response_unchanged_and_bounded_read(self):
        payload = {"data": {"client_transaction_id": "txn-1", "status": "SUCCESSFUL"}}
        _FakeConnection.canned = [(200, {}, json.dumps(payload).encode())]
        result = self.call(sumup.list_readers, _cfg())
        self.assertEqual(result, payload)
        self.assertEqual(_FakeConnection.responses[0].reads, [_LIMIT + 1])

    def test_create_checkout_wraps_success_unchanged(self):
        checkout_payload = {"data": {"client_transaction_id": "txn-1"}}
        _FakeConnection.canned = [
            (200, {}, json.dumps(_STATUS_PAYLOAD).encode()),
            (200, {}, json.dumps(checkout_payload).encode()),
        ]
        result = self.call(sumup.create_reader_checkout, _cfg(), 250, description="Runde")
        self.assertEqual(result["status"], "sent_to_reader")
        self.assertEqual(result["provider_checkout_id"], "txn-1")
        self.assertEqual(result["raw_response"], checkout_payload)

    def test_empty_success_body_stays_empty_dict(self):
        _FakeConnection.canned = [(200, {}, b"")]
        self.assertEqual(self.call(sumup.list_readers, _cfg()), {})

    def test_exact_limit_response_accepted(self):
        body = self._json_body(_LIMIT)
        self.assertEqual(len(body), _LIMIT)
        _FakeConnection.canned = [(200, {}, body)]
        self.assertEqual(self.call(sumup.list_readers, _cfg()), json.loads(body))

    def test_oversize_success_response_rejected_unknown(self):
        _FakeConnection.canned = [(200, {}, self._json_body(_LIMIT + 4))]
        with self.assertRaises(sumup.SumUpError) as caught:
            self.call(sumup.list_readers, _cfg())
        exc = caught.exception
        self.assertEqual(exc.category, "unknown")
        self.assertIsNone(exc.status_code)
        self.assertEqual(exc.message, "SumUp Antwort ist zu groess.")
        self.assertEqual(exc.raw_response, {})
        self.assertEqual(_FakeConnection.responses[0].reads, [_LIMIT + 1])
        self.assert_no_secret(exc)

    def test_oversize_error_body_rejected_unknown(self):
        _FakeConnection.canned = [(500, {}, b"x" * (_LIMIT + 4))]
        with self.assertRaises(sumup.SumUpError) as caught:
            self.call(sumup.list_readers, _cfg())
        exc = caught.exception
        self.assertEqual(exc.category, "unknown")
        self.assertIsNone(exc.status_code)
        self.assertEqual(exc.message, "SumUp Antwort ist zu groess.")
        self.assertEqual(exc.raw_response, {})
        self.assert_no_secret(exc)

    def test_malformed_or_non_object_success_unknown_without_raw_echo(self):
        for body in (b"not json at all", b'["list", "not", "object"]', b'"scalar"'):
            with self.subTest(body=body):
                self._reset()
                _FakeConnection.canned = [(200, {}, body)]
                with self.assertRaises(sumup.SumUpError) as caught:
                    self.call(sumup.list_readers, _cfg())
                exc = caught.exception
                self.assertEqual(exc.category, "unknown")
                self.assertIsNone(exc.status_code)
                self.assertEqual(exc.message, "SumUp Antwort ist ungueltig.")
                self.assertEqual(exc.raw_response, {})
                self.assert_no_secret(exc)


class ErrorMappingTests(SumUpTransportTests):
    def test_http_errors_keep_mapping_status_and_fixed_message(self):
        for code, category in (
            (401, "invalid_api_key"),
            (404, "reader_offline"),
            (409, "reader_busy"),
            (408, "timeout"),
            (422, "api_error"),
            (500, "api_error"),
        ):
            with self.subTest(code=code):
                self._reset()
                body = json.dumps({"message": f"LeakMe {_API_KEY}"}).encode()
                _FakeConnection.canned = [(code, {}, body)]
                with self.assertRaises(sumup.SumUpError) as caught:
                    self.call(sumup.list_readers, _cfg())
                exc = caught.exception
                self.assertEqual(exc.category, category)
                self.assertEqual(exc.status_code, code)
                self.assertEqual(exc.message, f"SumUp API Fehler {code}")
                self.assertEqual(exc.raw_response, {})
                self.assert_no_secret(exc)

    def test_network_error_generic_unknown_without_repr_or_retry(self):
        _FakeConnection.request_error = OSError("Connection refused (fake socket error) at http://127.0.0.1:8123/")
        with self.assertRaises(sumup.SumUpError) as caught:
            self.call(sumup.list_readers, _cfg())
        exc = caught.exception
        self.assertEqual(exc.category, "unknown")
        self.assertIsNone(exc.status_code)
        self.assertEqual(exc.message, "SumUp API nicht erreichbar.")
        self.assertEqual(exc.raw_response, {})
        self.assertEqual(len(_FakeConnection.instances), 1)
        self.assertEqual(len(_FakeConnection.instances[0].requests), 1)
        self.assert_no_secret(exc)


if __name__ == "__main__":
    unittest.main()
