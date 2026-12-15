from __future__ import annotations

import http.client
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

_RESPONSE_LIMIT_BYTES = 1024 * 1024


@dataclass(frozen=True)
class SumUpConfig:
    api_base: str
    api_key: str
    merchant_code: str
    reader_id: str = ""
    currency: str = "EUR"
    timeout_seconds: int = 120
    affiliate_key: str = ""
    affiliate_app_id: str = ""


class SumUpError(Exception):
    def __init__(self, category: str, message: str, status_code: int | None = None, raw_response: dict | None = None):
        super().__init__(message)
        self.category = category
        self.message = message
        self.status_code = status_code
        self.raw_response = raw_response or {}


@dataclass(frozen=True)
class HostedReceipt:
    """Verified exact provider evidence only; not a debt/credit allocation."""

    checkout_id: str
    checkout_reference: str
    transaction_id: str
    merchant_code: str
    amount_cents: int
    currency: str


def verify_hosted_receipt(
    checkout: dict,
    transaction: dict,
    *,
    checkout_id: str,
    checkout_reference: str,
    merchant_code: str,
    amount_cents: int,
    currency: str,
) -> HostedReceipt:
    """Require exact successful lookup evidence; uncertainty never proves failure.

    Caller supplies an immutable server-owned intent and the authoritative transaction
    fetched by the checkout's transaction_id. No network, replay or financial writes.
    """

    def reject():
        raise SumUpError("unknown", "SumUp Zahlungsnachweis ist nicht eindeutig.")

    if type(checkout) is not dict or type(transaction) is not dict:
        reject()
    if type(amount_cents) is not int or not 1 <= amount_cents <= 2147483647 or currency != "EUR":
        reject()
    for identity in (checkout_id, checkout_reference, merchant_code):
        _hosted_identity(identity)
    if len(checkout_reference) > 64:
        reject()
    expected = dict(
        id=checkout_id,
        checkout_reference=checkout_reference,
        merchant_code=merchant_code,
        currency=currency,
        status="PAID",
    )
    if any(type(checkout.get(key)) is not str or checkout[key] != value for key, value in expected.items()):
        reject()
    transaction_id = _hosted_identity(checkout.get("transaction_id"))
    expected_transaction = dict(id=transaction_id, merchant_code=merchant_code, currency=currency, status="SUCCESSFUL")
    if any(
        type(transaction.get(key)) is not str or transaction[key] != value
        for key, value in expected_transaction.items()
    ):
        reject()
    for record in (checkout, transaction):
        value = record.get("amount")
        if type(value) not in (int, float):
            reject()
        try:
            cents = Decimal(str(value)) * 100
            if not cents.is_finite() or cents != Decimal(amount_cents):
                reject()
        except (InvalidOperation, ValueError, OverflowError):
            reject()
    return HostedReceipt(checkout_id, checkout_reference, transaction_id, merchant_code, amount_cents, currency)


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Verweigert alle HTTP-Redirects, damit Zahlungs-Requests nie weitergeleitet oder wiederholt werden."""

    def http_error_302(self, req, fp, code, msg, headers):
        raise urllib.error.HTTPError(req.full_url, code, "HTTP-Redirect", headers, fp)

    http_error_301 = http_error_302
    http_error_303 = http_error_302
    http_error_307 = http_error_302
    http_error_308 = http_error_302


_OPENER = urllib.request.build_opener(_NoRedirectHandler())


def _read_bounded(source) -> bytes:
    data = source.read(_RESPONSE_LIMIT_BYTES + 1)
    if len(data) > _RESPONSE_LIMIT_BYTES:
        raise SumUpError("unknown", "SumUp Antwort ist zu groess.")
    return data


def _parse_json_object(data: bytes) -> dict:
    if not data:
        return {}
    try:
        parsed = json.loads(data.decode("utf-8"))
    except Exception:
        raise SumUpError("unknown", "SumUp Antwort ist ungueltig.")
    if not isinstance(parsed, dict):
        raise SumUpError("unknown", "SumUp Antwort ist ungueltig.")
    return parsed


def _map_http_error(status_code: int) -> str:
    if status_code == 401:
        return "invalid_api_key"
    if status_code == 404:
        return "reader_offline"
    if status_code == 409:
        return "reader_busy"
    if status_code == 408:
        return "timeout"
    if status_code == 422:
        return "api_error"
    return "api_error"


def _request(cfg: SumUpConfig, method: str, path: str, body: dict | None = None, timeout: int = 15) -> dict:
    base = cfg.api_base.rstrip("/")
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(
        f"{base}{path}",
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {cfg.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    try:
        with _OPENER.open(request, timeout=timeout) as response:
            return _parse_json_object(_read_bounded(response))
    except urllib.error.HTTPError as exc:
        try:
            _read_bounded(exc)
        except (OSError, http.client.HTTPException):
            raise SumUpError("unknown", "SumUp API nicht erreichbar.") from None
        finally:
            try:
                exc.close()
            except (OSError, http.client.HTTPException):
                raise SumUpError("unknown", "SumUp API nicht erreichbar.") from None
        raise SumUpError(_map_http_error(exc.code), f"SumUp API Fehler {exc.code}", exc.code) from exc
    except (urllib.error.URLError, OSError, http.client.HTTPException):
        raise SumUpError("unknown", "SumUp API nicht erreichbar.") from None


def _response_data(payload: dict) -> dict:
    data = payload.get("data")
    return data if isinstance(data, dict) else payload


def list_readers(cfg: SumUpConfig) -> dict:
    path = f"/v0.1/merchants/{urllib.parse.quote(cfg.merchant_code)}/readers"
    return _request(cfg, "GET", path, timeout=min(15, max(5, cfg.timeout_seconds)))


def pair_reader(cfg: SumUpConfig, pairing_code: str, name: str = "Drink POS") -> dict:
    code = "".join(ch for ch in str(pairing_code or "").strip().upper() if ch.isalnum())
    if not code:
        raise SumUpError("api_error", "Pairing-Code fehlt")
    path = f"/v0.1/merchants/{urllib.parse.quote(cfg.merchant_code)}/readers"
    return _request(
        cfg,
        "POST",
        path,
        {"pairing_code": code, "name": (name or "Drink POS")[:120]},
        timeout=min(20, max(5, cfg.timeout_seconds)),
    )


def reader_status(cfg: SumUpConfig) -> dict:
    path = f"/v0.1/merchants/{urllib.parse.quote(cfg.merchant_code)}/readers/{urllib.parse.quote(cfg.reader_id)}/status"
    return _request(cfg, "GET", path, timeout=min(15, max(5, cfg.timeout_seconds)))


def terminate_reader_checkout(cfg: SumUpConfig) -> dict:
    path = (
        f"/v0.1/merchants/{urllib.parse.quote(cfg.merchant_code)}/readers/{urllib.parse.quote(cfg.reader_id)}/terminate"
    )
    return _request(cfg, "POST", path, timeout=min(20, max(5, cfg.timeout_seconds)))


def create_reader_checkout(
    cfg: SumUpConfig,
    amount_cents: int,
    description: str = "",
    foreign_transaction_id: str | None = None,
) -> dict:
    if amount_cents <= 0:
        raise SumUpError("api_error", "Betrag muss groesser als 0 sein")

    status_response = reader_status(cfg)
    status = _response_data(status_response)
    if str(status.get("status") or "").upper() == "OFFLINE":
        raise SumUpError(
            "reader_offline", "SumUp Solo ist offline oder nicht erreichbar.", raw_response=status_response
        )
    state = str(status.get("state") or "IDLE").upper()
    if state and state != "IDLE":
        raise SumUpError("reader_busy", f"SumUp Solo ist beschaeftigt ({state}).", raw_response=status_response)

    path = (
        f"/v0.1/merchants/{urllib.parse.quote(cfg.merchant_code)}/readers/{urllib.parse.quote(cfg.reader_id)}/checkout"
    )
    payload: dict[str, object] = {
        "total_amount": {
            "currency": cfg.currency,
            "minor_unit": 2,
            "value": int(amount_cents),
        }
    }
    if cfg.affiliate_key and cfg.affiliate_app_id:
        payload["affiliate"] = {
            "app_id": cfg.affiliate_app_id,
            "foreign_transaction_id": (foreign_transaction_id or description or str(time.time()))[:120],
            "key": cfg.affiliate_key,
        }
    if description:
        payload["description"] = description[:128]
    result = _request(cfg, "POST", path, payload, timeout=min(20, max(5, cfg.timeout_seconds)))
    data = _response_data(result)
    checkout_id = str(data.get("client_transaction_id") or data.get("id") or data.get("checkout_id") or "").strip()
    if not checkout_id:
        raise SumUpError("unknown", "SumUp hat keine Checkout-ID geliefert.", raw_response=result)
    return {
        "provider_checkout_id": checkout_id,
        "status": "sent_to_reader",
        "reader_status": status_response,
        "raw_response": result,
    }


def get_transaction(cfg: SumUpConfig, client_transaction_id: str) -> dict | None:
    query = urllib.parse.urlencode({"client_transaction_id": client_transaction_id})
    path = f"/v2.1/merchants/{urllib.parse.quote(cfg.merchant_code)}/transactions?{query}"
    try:
        return _request(cfg, "GET", path, timeout=min(15, max(5, cfg.timeout_seconds)))
    except SumUpError as exc:
        if exc.status_code == 404:
            return None
        raise


def _hosted_identity(value: object) -> str:
    if (
        type(value) is not str
        or not 1 <= len(value) <= 128
        or value.strip() != value
        or any(ord(character) < 32 or ord(character) == 127 for character in value)
    ):
        raise SumUpError("api_error", "Ungueltige SumUp Referenz.")
    return value


def get_hosted_checkout(cfg: SumUpConfig, checkout_id: str) -> dict:
    """Read only; PAID is not authoritative receipt/allocation evidence.

    Missing or uncertain results propagate unchanged and never authorize a new
    checkout, release a claim, or prove cancellation. No retry is performed.
    """
    identity = urllib.parse.quote(_hosted_identity(checkout_id), safe="")
    return _request(cfg, "GET", f"/v0.1/checkouts/{identity}", timeout=min(15, max(5, cfg.timeout_seconds)))


def get_hosted_transaction(cfg: SumUpConfig, transaction_id: str) -> dict:
    """Retrieve the authoritative transaction by its id, not a reader client id.

    This raw server-only response still requires exact merchant/currency/amount
    and checkout ownership verification before any financial writer may use it.
    """
    query = urllib.parse.urlencode({"id": _hosted_identity(transaction_id)})
    merchant = urllib.parse.quote(_hosted_identity(cfg.merchant_code), safe="")
    path = f"/v2.1/merchants/{merchant}/transactions?{query}"
    return _request(cfg, "GET", path, timeout=min(15, max(5, cfg.timeout_seconds)))


class SyntheticHostedCheckoutTransport:
    """Explicit test-only capability boundary for outbound hosted-checkout calls.

    This is NOT a live transport adapter. Trusted local test code must subclass
    this boundary and implement the two outbound methods, each of which returns
    one explicitly mocked provider result (a dict). Merely passing a provider
    object, callable or boolean flag does not grant capability, and no function
    in this module ever falls back to the live ``_request`` transport for these
    mutations. The in-process seam is not a sandbox for hostile Python code.
    """

    def create_checkout(self, payload: dict):
        """Return one mocked provider creation response. No network."""
        raise NotImplementedError

    def deactivate_checkout(self, escaped_checkout_id: str):
        """Return one mocked provider deactivation acknowledgement. No network."""
        raise NotImplementedError


def _synthetic_transport(transport: object) -> SyntheticHostedCheckoutTransport:
    if not isinstance(transport, SyntheticHostedCheckoutTransport):
        raise SumUpError(
            "api_error", "Expliziter synthetischer SumUp-Transport erforderlich; Live-Transport verweigert."
        )
    return transport


def _hosted_cents(value: object) -> int:
    if type(value) is not int or not 1 <= value <= 2147483647:
        raise SumUpError("api_error", "Betrag muss positive ganze EUR-Cents (1..2147483647) sein.")
    return value


def _major_unit_value(cents: int) -> float:
    # Exact two-decimal conversion: the nearest double of the exact Decimal
    # value round-trips through json.dumps/loads unchanged in the supported
    # range, so the wire number carries no silent rounding.
    return float(Decimal(cents) / Decimal(100))


def _major_unit_matches(value: object, cents: int) -> bool:
    if type(value) not in (int, float):
        return False
    try:
        major = Decimal(str(value)) * 100
        return major.is_finite() and major == Decimal(cents)
    except (InvalidOperation, ValueError, OverflowError):
        return False


def _hosted_valid_until(value: object) -> str:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise SumUpError("api_error", "valid_until muss ein Zeitstempel mit UTC-Timezone sein.")
    return value.isoformat()


_HOSTED_CHECKOUT_URL_HOST = "checkout.sumup.com"
_QUERY_CREDENTIAL_MARKERS = (
    "key",
    "token",
    "secret",
    "password",
    "passwd",
    "credential",
    "authorization",
    "auth",
    "signature",
)


_HOSTED_CHECKOUT_URL_MAX_LENGTH = 4096

# Bounded percent-decode depth for the reflected-secret and character checks.
# Inputs that still change in the final bounded round are ambiguous repeated
# encodings and are rejected instead of decoded indefinitely.
_HOSTED_URL_DECODE_ROUNDS = 4


def _hosted_url_forbidden_character(text: str) -> bool:
    return "\\" in text or any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in text)


def _hosted_url_decode_levels(value: str) -> tuple[str, ...] | None:
    """Return *value* plus its percent-decoded levels, bounded.

    Decoding stops as soon as a round changes nothing. If the value still
    decodes further after the bounded rounds, the input is an ambiguous
    repeated encoding and ``None`` is returned so the caller rejects it
    instead of looping indefinitely.
    """
    levels = [value]
    current = value
    for _ in range(_HOSTED_URL_DECODE_ROUNDS):
        decoded = urllib.parse.unquote(current)
        if decoded == current:
            return tuple(levels)
        levels.append(decoded)
        current = decoded
    if urllib.parse.unquote(current) != current:
        return None
    return tuple(levels)


def validate_hosted_checkout_url(value: object, *, secrets: tuple = ()) -> str:
    """Validate a provider-returned hosted checkout URL against a narrow allowlist.

    No network access is performed. Accepted only: at most 4096 characters,
    HTTPS on exactly ``checkout.sumup.com`` (hostnames are case-insensitive), no
    credentials, no percent-encoded host confusion, no explicit port (including
    an empty port after the delimiter), no fragment, no backslash, whitespace or
    control characters, no credential-looking query key at any bounded
    percent-decoded level of the key and none of the given configured secrets
    reflected anywhere in the URL, whether raw or at any bounded percent-decoded
    level of the path, query and query values.
    Malformed or ambiguous parser forms are rejected with the same fixed,
    echo-free error as everything else, so an unsafe URL can never be used or
    followed.
    """

    def reject():
        raise SumUpError("api_error", "Hosted-Checkout-URL ist nicht zulaessig.")

    def check_secret_free(text: str) -> None:
        for secret in secrets:
            if secret and secret in text:
                reject()

    def check_decoded_text(text: str) -> None:
        if _hosted_url_forbidden_character(text):
            reject()
        check_secret_free(text)

    def check_component(component: str) -> None:
        levels = _hosted_url_decode_levels(component)
        if levels is None:
            reject()
        for level in levels:
            check_decoded_text(level)

    def check_query_key(key: str) -> None:
        # The credential denylist must hold at every bounded percent-decoded
        # level of the key, not only after parse_qsl's single decode, so an
        # encoded credential name can never survive a further downstream decode.
        levels = _hosted_url_decode_levels(key)
        if levels is None:
            reject()
        for level in levels:
            check_decoded_text(level)
            if any(marker in level.casefold() for marker in _QUERY_CREDENTIAL_MARKERS):
                reject()

    if type(value) is not str or len(value) > _HOSTED_CHECKOUT_URL_MAX_LENGTH:
        reject()
    if _hosted_url_forbidden_character(value):
        reject()
    try:
        parts = urllib.parse.urlsplit(value)
    except ValueError:
        reject()
    if parts.scheme != "https" or parts.username is not None or parts.password is not None:
        reject()
    if "%" in parts.netloc:
        reject()
    if parts.hostname is None or parts.hostname.casefold() != _HOSTED_CHECKOUT_URL_HOST:
        reject()
    if ":" in parts.netloc:
        # Explicit port delimiter: the host must stand alone, so any port is
        # rejected, including an empty one such as ``host:/pay``.
        reject()
    try:
        port = parts.port
    except ValueError:
        reject()
    if port is not None or parts.fragment:
        reject()
    check_component(parts.path)
    check_component(parts.query)
    for key, val in urllib.parse.parse_qsl(parts.query, keep_blank_values=True):
        check_query_key(key)
        check_component(val)
    return value


@dataclass(frozen=True)
class HostedCheckoutCreation:
    """Acknowledged provider creation response only.

    This is NOT payment, failure, expiry or retry proof: the checkout may still
    be pending, duplicated or unreconciled, and no debt or credit may change
    from it. Reconcile with exact provider evidence before any financial effect.
    Server-only neutral record for the unwired synthetic interface:
    ``provider_response`` is raw provider data and is NOT a safe browser, CSV,
    receipt or log response by itself.
    """

    checkout_id: str
    provider_response: dict


def build_hosted_checkout_payload(
    cfg: SumUpConfig, amount_cents: int, checkout_reference: str, valid_until: datetime
) -> dict:
    """Pure exact wire payload for POST /v0.1/checkouts. No network, no transport."""
    cents = _hosted_cents(amount_cents)
    reference = _hosted_identity(checkout_reference)
    if len(reference) > 64:
        raise SumUpError("api_error", "Ungueltige SumUp Referenz.")
    merchant = _hosted_identity(cfg.merchant_code)
    if cfg.currency != "EUR":
        raise SumUpError("api_error", "Waehrung muss EUR sein.")
    return {
        "amount": _major_unit_value(cents),
        "currency": cfg.currency,
        "merchant_code": merchant,
        "checkout_reference": reference,
        "valid_until": _hosted_valid_until(valid_until),
        "hosted_checkout": {"enabled": True},
    }


def _validate_hosted_checkout_response(
    response: object, cfg: SumUpConfig, *, amount_cents: int, checkout_reference: str
) -> HostedCheckoutCreation:
    if type(response) is not dict:
        raise SumUpError("unknown", "SumUp Antwort ist ungueltig.")

    def mismatch():
        raise SumUpError("api_error", "SumUp-Antwort weicht von der Anfrage ab.")

    identity = response.get("id")
    if identity is None:
        raise SumUpError("unknown", "SumUp hat keine Checkout-ID geliefert.")
    _hosted_identity(identity)
    reference = response.get("checkout_reference")
    if reference is not None and reference != checkout_reference:
        mismatch()
    merchant = response.get("merchant_code")
    if merchant is not None and merchant != cfg.merchant_code:
        mismatch()
    currency = response.get("currency")
    if currency is not None and currency != "EUR":
        mismatch()
    amount = response.get("amount")
    if amount is not None and not _major_unit_matches(amount, amount_cents):
        mismatch()
    # Official create response contract: hosted_checkout_url is a TOP-LEVEL field.
    url = response.get("hosted_checkout_url")
    if url is not None:
        validate_hosted_checkout_url(url, secrets=(cfg.api_key,))
    # Backward-compatible nested echo; it may not replace the top-level field above.
    hosted = response.get("hosted_checkout")
    if hosted is not None:
        if type(hosted) is not dict:
            mismatch()
        nested_url = hosted.get("url")
        if nested_url is not None:
            validate_hosted_checkout_url(nested_url, secrets=(cfg.api_key,))
    return HostedCheckoutCreation(checkout_id=identity, provider_response=response)


def create_hosted_checkout(
    cfg: SumUpConfig, transport: object, amount_cents: int, checkout_reference: str, valid_until: datetime
) -> HostedCheckoutCreation:
    """Create exactly one hosted checkout over the explicit synthetic transport.

    The live ``_request`` transport is never used or defaulted. Exactly one
    outbound request is made; a conflict (409), timeout or any uncertain result
    propagates unchanged and is never retried or treated as failure. When the
    official top-level ``hosted_checkout_url`` is present it must pass the
    narrow allowlist (a legacy nested echo is additionally checked, never as a
    replacement). The returned creation is not payment or failure proof.
    """
    capability = _synthetic_transport(transport)
    payload = build_hosted_checkout_payload(cfg, amount_cents, checkout_reference, valid_until)
    response = capability.create_checkout(payload)
    return _validate_hosted_checkout_response(
        response, cfg, amount_cents=amount_cents, checkout_reference=checkout_reference
    )


@dataclass(frozen=True)
class HostedCheckoutDeactivation:
    """Acknowledgement of one deactivation request only.

    This is NOT deactivation proof: an already processed checkout cannot be
    deactivated, and late activity after local invalidation or a cancellation
    attempt must be reconciled. It releases no claim and changes no debt or
    credit.
    """

    checkout_id: str
    provider_response: dict


def deactivate_hosted_checkout(cfg: SumUpConfig, transport: object, checkout_id: str) -> HostedCheckoutDeactivation:
    """Request deactivation of exactly one hosted checkout, synthetic transport only.

    The live ``_request`` transport is never used or defaulted. Exactly one
    DELETE request to /v0.1/checkouts/{escaped id} is made; any error, including
    a conflict for an already processed checkout, propagates unchanged and is
    never retried. The acknowledgement is not failure or deactivation proof and
    releases no claim.
    """
    capability = _synthetic_transport(transport)
    identity = _hosted_identity(checkout_id)
    escaped = urllib.parse.quote(identity, safe="")
    response = capability.deactivate_checkout(escaped)
    if type(response) is not dict:
        raise SumUpError("unknown", "SumUp Antwort ist ungueltig.")
    return HostedCheckoutDeactivation(checkout_id=identity, provider_response=response)


def _amount_to_cents(value: object) -> int | None:
    try:
        return int(round(float(value) * 100))
    except (TypeError, ValueError):
        return None


def poll_checkout_status(cfg: SumUpConfig, client_transaction_id: str, timeout_seconds: int | None = None) -> dict:
    deadline = time.monotonic() + max(1, int(timeout_seconds or cfg.timeout_seconds))
    last_response: dict | None = None
    while time.monotonic() < deadline:
        transaction = get_transaction(cfg, client_transaction_id)
        if transaction:
            last_response = transaction
            status = str(transaction.get("status") or "").upper()
            if status == "SUCCESSFUL":
                return {
                    "status": "paid",
                    "provider_checkout_id": client_transaction_id,
                    "transaction_id": transaction.get("id") or transaction.get("transaction_id"),
                    "transaction_code": transaction.get("transaction_code"),
                    "auth_code": transaction.get("auth_code"),
                    "currency": transaction.get("currency"),
                    "amount_cents": _amount_to_cents(transaction.get("amount")),
                    "raw_response": transaction,
                }
            if status in {"FAILED", "FAILURE", "UNSUCCESSFUL"}:
                return {"status": "failed", "provider_checkout_id": client_transaction_id, "raw_response": transaction}
            if status in {"CANCELLED", "CANCELED"}:
                return {
                    "status": "cancelled",
                    "provider_checkout_id": client_transaction_id,
                    "raw_response": transaction,
                }
        time.sleep(2)

    return {
        "status": "timeout",
        "provider_checkout_id": client_transaction_id,
        "raw_response": last_response or {},
        "message": "Zeitlimit fuer SumUp-Zahlung ueberschritten.",
    }
