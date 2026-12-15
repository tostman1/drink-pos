"""Durable PRE-CREATION for explicit trusted synthetic debt checkouts only.

No runtime callers, live default, payment writer, second ledger or reconciler.
The committed immutable attempt is a permanent fence: no owner/restart can acquire
another creation attempt. A crashed/lost response requires explicit safe recovery
outside this interface. A committed sanitized result can attach to the existing
central binding after restart without invoking the provider again.
"""

from __future__ import annotations

import asyncio
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from app.services.hosted_reconciliation import (
    SQLiteHostedReconciliationStore,
    _PurposeConnection,
    _digest,
    _identity,
)
from app.services.payment_request_store import MAX_CENTS, SQLitePaymentRequestStore, _integer, _moment
from app.services.sumup import (
    SumUpConfig,
    SumUpError,
    SyntheticHostedCheckoutTransport,
    build_hosted_checkout_payload,
    create_hosted_checkout,
    validate_hosted_checkout_url,
)


class SQLiteHostedCreationStore:
    def __init__(self, database: Path, *, cfg, transport, reconciliation, clock=None, fault=None):
        if not isinstance(cfg, SumUpConfig) or not isinstance(transport, SyntheticHostedCheckoutTransport):
            raise ValueError("Explicit synthetic hosted creation capability required")
        self.database = Path(database).absolute()
        if not isinstance(reconciliation, SQLiteHostedReconciliationStore) or reconciliation.database != self.database:
            raise ValueError("Existing same-database synthetic reconciliation store required")
        self.cfg, self.transport, self.reconciliation = cfg, transport, reconciliation
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.fault = fault or (lambda point, conn: None)

    def _connect(self):
        conn = sqlite3.connect(self.database.as_uri() + "?mode=rw", uri=True, timeout=5, isolation_level=None)
        conn.execute("PRAGMA foreign_keys=ON")
        conn.row_factory = sqlite3.Row
        return conn

    def _now(self):
        try:
            return _moment(self.clock())
        except (OverflowError, TypeError, ValueError):
            raise ValueError("Supported aware UTC clock required") from None

    def _identifier(self, value, limit=128):
        _identity(value, limit)
        if self.cfg.api_key and self.cfg.api_key in value:
            raise ValueError("Nonsecret hosted identity required")
        return value

    @staticmethod
    def _event(conn, operation_id, state, now):
        sequence = conn.execute(
            "SELECT coalesce(max(sequence),0)+1 FROM hosted_creation_events WHERE operation_id=?", (operation_id,)
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO hosted_creation_events VALUES(?,?,?,?)", (operation_id, sequence, state, now.isoformat())
        )

    def _read(self, conn, operation_id, now):
        """Authoritative identity/history validation, always before a write."""
        try:
            requests = SQLitePaymentRequestStore._validated(conn)
            row = conn.execute(
                "SELECT * FROM hosted_creation_attempts WHERE operation_id=?", (operation_id,)
            ).fetchone()
            if row is None:
                raise ValueError("Unknown synthetic creation attempt")
            attempt = dict(row)
            for key in ("operation_id", "request_id", "merchant_code", "config_revision", "owner", "fence"):
                self._identifier(attempt[key])
            self._identifier(attempt["checkout_reference"], 64)
            _integer(attempt["amount_cents"], 1, MAX_CENTS)
            request = requests[attempt["request_id"]]
            payload = conn.execute(
                "SELECT payload FROM local_payment_requests WHERE request_id=?", (attempt["request_id"],)
            ).fetchone()[0]
            inputs = request["inputs"]
            if (
                attempt["provider"],
                attempt["merchant_code"],
                attempt["config_revision"],
                attempt["amount_cents"],
                attempt["currency"],
                attempt["expires_at"],
                attempt["request_sha256"],
            ) != (
                "sumup",
                inputs["merchant_code"],
                inputs["config_revision"],
                request["amount_cents"],
                "EUR",
                request["expires_at"],
                _digest(payload),
            ) or inputs["provider"] != "sumup":
                raise ValueError("Immutable creation/local identity mismatch")
            previous = _moment(datetime.fromisoformat(attempt["created_at"]))
            if previous < _moment(datetime.fromisoformat(request["created_at"])):
                raise ValueError("Creation timestamp precedes request")
            events = [
                dict(e)
                for e in conn.execute(
                    "SELECT * FROM hosted_creation_events WHERE operation_id=? ORDER BY sequence", (operation_id,)
                )
            ]
            states = [e["state"] for e in events]
            if states not in (
                ["ATTEMPTED"],
                ["ATTEMPTED", "UNKNOWN"],
                ["ATTEMPTED", "RESULT_HELD"],
                ["ATTEMPTED", "RESULT_HELD", "BOUND"],
            ):
                raise ValueError("Malformed creation transitions")
            for sequence, event in enumerate(events, 1):
                at = _moment(datetime.fromisoformat(event["at"]))
                if event["sequence"] != sequence or at < previous or (sequence == 1 and at != previous):
                    raise ValueError("Malformed creation history")
                previous = at
            if now < previous or now < _moment(datetime.fromisoformat(request["history"][-1]["at"])):
                raise ValueError("Creation clock regressed")
            result_row = conn.execute(
                "SELECT * FROM hosted_creation_results WHERE operation_id=?", (operation_id,)
            ).fetchone()
            result = dict(result_row) if result_row else None
            if bool(result) != ("RESULT_HELD" in states):
                raise ValueError("Unsealed creation result")
            if result:
                self._identifier(result["checkout_id"])
                if (
                    result["checkout_reference"] != attempt["checkout_reference"]
                    or result["observed_at"] != events[1]["at"]
                ):
                    raise ValueError("Creation result identity/history mismatch")
                validate_hosted_checkout_url(result["checkout_url"], secrets=(self.cfg.api_key,))
            binding = conn.execute(
                "SELECT * FROM hosted_provider_intents WHERE intent_id=?", (operation_id,)
            ).fetchone()
            if binding:
                expected = (
                    operation_id,
                    attempt["request_id"],
                    "SYNTHETIC_ONLY",
                    "sumup",
                    attempt["config_revision"],
                    attempt["merchant_code"],
                    result["checkout_id"] if result else None,
                    attempt["checkout_reference"],
                    attempt["amount_cents"],
                    "EUR",
                    attempt["request_sha256"],
                )
                if not result or tuple(binding)[:-1] != expected:
                    raise ValueError("Creation central binding conflict")
                self.reconciliation._read(_PurposeConnection(conn, False), operation_id, now)
            if states[-1] == "BOUND" and not binding:
                raise ValueError("Unsealed creation binding")
            source = SQLitePaymentRequestStore._view(conn, request, now)
            partial = any(
                conn.execute("SELECT 1 FROM credit_allocations WHERE original_order_line_id=?", (c["id"],)).fetchone()
                for c in request["claims"]
            )
            link = bool(
                states[-1] == "BOUND"
                and source["local_state"] == "ACTIVE"
                and not source["expired"]
                and not source["claim_drift"]
                and not partial
            )
            safe_result = {k: v for k, v in result.items() if k != "checkout_url"} if result else None
            return dict(
                attempt=attempt,
                result=safe_result,
                events=events,
                state="UNKNOWN" if states[-1] == "ATTEMPTED" else states[-1],
                checkout_url=result["checkout_url"] if link else None,
                synthetic_only=True,
                provider_verified=False,
                paid=False,
                payable=False,
                creation_held=True,
                reconciliation_retained=True,
            )
        except (KeyError, TypeError, OverflowError, ValueError, sqlite3.IntegrityError):
            raise ValueError("Invalid synthetic creation evidence or clock") from None

    def read(self, operation_id):
        self._identifier(operation_id)
        with closing(self._connect()) as conn:
            conn.execute("BEGIN")
            return self._read(conn, operation_id, self._now())

    def issue_synthetic(self, *, operation_id, request_id, config_revision, checkout_reference, owner):
        try:
            return self._issue_synthetic(
                operation_id=operation_id,
                request_id=request_id,
                config_revision=config_revision,
                checkout_reference=checkout_reference,
                owner=owner,
            )
        except (ValueError, TypeError, OverflowError, SumUpError):
            raise ValueError("Invalid synthetic creation input, evidence or clock") from None

    def _issue_synthetic(self, *, operation_id, request_id, config_revision, checkout_reference, owner):
        for value in (operation_id, request_id, config_revision, owner, self.cfg.merchant_code):
            self._identifier(value)
        self._identifier(checkout_reference, 64)
        now = self._now()
        existing = None
        with closing(self._connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            if conn.execute("SELECT 1 FROM hosted_creation_attempts WHERE operation_id=?", (operation_id,)).fetchone():
                existing = self._read(conn, operation_id, now)
                a = existing["attempt"]
                if (
                    a["request_id"],
                    a["config_revision"],
                    a["checkout_reference"],
                    a["merchant_code"],
                    a["currency"],
                ) != (request_id, config_revision, checkout_reference, self.cfg.merchant_code, self.cfg.currency):
                    raise ValueError("Immutable creation operation conflict")
            else:
                for previous in conn.execute("SELECT operation_id FROM hosted_creation_attempts").fetchall():
                    self._read(conn, previous[0], now)
                requests = SQLitePaymentRequestStore._validated(conn)
                request = requests.get(request_id)
                if request is None:
                    raise ValueError("Existing exact local request required")
                source = SQLitePaymentRequestStore._view(conn, request, now)
                if (
                    source["local_state"] != "ACTIVE"
                    or source["expired"]
                    or source["claim_drift"]
                    or now < _moment(datetime.fromisoformat(request["history"][-1]["at"]))
                ):
                    raise ValueError("Active unexpired unchanged local claims required")
                inputs = request["inputs"]
                if conn.execute(
                    """SELECT 1 FROM hosted_creation_attempts a
                    JOIN local_payment_requests p ON p.request_id=a.request_id
                    WHERE p.member_id=? AND NOT EXISTS(
                        SELECT 1 FROM hosted_allocations f WHERE f.intent_id=a.operation_id)""",
                    (inputs["member_id"],),
                ).fetchone():
                    raise ValueError("Unresolved synthetic creation requires intervention")
                if conn.execute(
                    """SELECT 1 FROM hosted_provider_intents i
                    JOIN local_payment_requests p ON p.request_id=i.request_id
                    WHERE p.member_id=? AND NOT EXISTS(SELECT 1 FROM hosted_allocations f WHERE f.intent_id=i.intent_id)
                    UNION ALL SELECT 1 FROM hosted_topup_intents i WHERE member_id=?
                    AND NOT EXISTS(SELECT 1 FROM hosted_topup_fundings f WHERE f.intent_id=i.intent_id)""",
                    (inputs["member_id"], inputs["member_id"]),
                ).fetchone():
                    raise ValueError("Unresolved central synthetic provider hold")
                if (inputs["provider"], inputs["merchant_code"], inputs["config_revision"], request["currency"]) != (
                    "sumup",
                    self.cfg.merchant_code,
                    config_revision,
                    self.cfg.currency,
                ):
                    raise ValueError("Exact frozen SumUp EUR configuration required")
                # Reuse full source validation, including newly partial credit-settled claims.
                for claim in request["claims"]:
                    if SQLitePaymentRequestStore._source(conn, claim["id"], inputs["member_id"]) != claim:
                        raise ValueError("Exact unchanged source required")
                expiry = _moment(datetime.fromisoformat(request["expires_at"]))
                build_hosted_checkout_payload(self.cfg, request["amount_cents"], checkout_reference, expiry)
                payload = conn.execute(
                    "SELECT payload FROM local_payment_requests WHERE request_id=?", (request_id,)
                ).fetchone()[0]
                fence = uuid.uuid4().hex
                try:
                    conn.execute(
                        "INSERT INTO hosted_creation_attempts VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (
                            operation_id,
                            request_id,
                            "sumup",
                            self.cfg.merchant_code,
                            config_revision,
                            checkout_reference,
                            request["amount_cents"],
                            "EUR",
                            request["expires_at"],
                            _digest(payload),
                            owner,
                            fence,
                            now.isoformat(),
                        ),
                    )
                except sqlite3.IntegrityError:
                    raise ValueError("Synthetic creation namespace conflict") from None
                self._event(conn, operation_id, "ATTEMPTED", now)
                attempted = self._read(conn, operation_id, now)
                self.fault("before-attempt-commit", conn)
        if existing is not None:
            return self._attach(operation_id) if existing["result"] and existing["state"] != "BOUND" else existing
        # Commit happens before this fault and before the ONE adapter call. This fence
        # is never reacquired; concurrent/replayed owners can only observe/recover.
        self.fault("after-attempt-commit", None)
        result = None
        try:
            a = attempted["attempt"]
            response = create_hosted_checkout(self.cfg, self.transport, a["amount_cents"], checkout_reference, expiry)
            checkout_id = self._identifier(response.checkout_id)
            url = validate_hosted_checkout_url(
                response.provider_response.get("hosted_checkout_url"), secrets=(self.cfg.api_key,)
            )
            nested = response.provider_response.get("hosted_checkout")
            if nested and nested.get("url") is not None and nested["url"] != url:
                raise ValueError("Conflicting hosted result URLs")
            result = (checkout_id, checkout_reference, url)
        except (Exception, asyncio.CancelledError):
            # No raw result, exception text, credentials or failure/cancel claim persists.
            result = None
        self.fault("after-provider", None)
        now = self._now()
        with closing(self._connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            current = self._read(conn, operation_id, now)
            if current["attempt"] != attempted["attempt"] or current["attempt"]["fence"] != fence:
                raise ValueError("Stale synthetic creation completion")
            if len(current["events"]) != 1:
                return current
            if result:
                try:
                    conn.execute(
                        "INSERT INTO hosted_creation_results VALUES(?,?,?,?,?)",
                        (operation_id, *result, now.isoformat()),
                    )
                except sqlite3.IntegrityError:
                    result = None
            self._event(conn, operation_id, "RESULT_HELD" if result else "UNKNOWN", now)
            self._read(conn, operation_id, now)
            self.fault("before-result-commit", conn)
        self.fault("after-result-commit", None)
        return self._attach(operation_id) if result else self.read(operation_id)

    def _attach(self, operation_id):
        view = self.read(operation_id)
        if not view["result"] or view["state"] == "BOUND":
            return view
        self.fault("before-binding", None)
        a, r = view["attempt"], view["result"]
        try:
            self.reconciliation.bind_synthetic_intent(
                intent_id=operation_id,
                request_id=a["request_id"],
                provider=a["provider"],
                config_revision=a["config_revision"],
                merchant_code=a["merchant_code"],
                checkout_id=r["checkout_id"],
                checkout_reference=a["checkout_reference"],
                amount_cents=a["amount_cents"],
                currency=a["currency"],
            )
        except (Exception, asyncio.CancelledError):
            # Committed result remains held; only idempotent attachment may retry.
            return self.read(operation_id)
        self.fault("after-binding", None)
        now = self._now()
        with closing(self._connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            current = self._read(conn, operation_id, now)
            if current["state"] != "BOUND":
                self._event(conn, operation_id, "BOUND", now)
                self.fault("before-binding-commit", conn)
            return self._read(conn, operation_id, now)
