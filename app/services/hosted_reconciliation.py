"""Durable SYNTHETIC-ONLY lookup evidence against frozen local debt requests.

No runtime callers, credentials, links, issuance, provider creation, financial
writes or allocation. A synthetic receipt is never authentic live-payment proof.
Each explicit pass makes at most two injected lookups, outside SQLite transactions;
expired epochs cannot commit. UNKNOWN never releases the original local claim.
"""

from __future__ import annotations

import asyncio
import hashlib
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.services.payment_request_store import MAX_CENTS, SQLitePaymentRequestStore, _integer, _moment
from app.services.sumup import verify_hosted_receipt


class SyntheticHostedLookup:
    """Explicit test capability boundary, NOT a live transport adapter.

    Trusted local test code must implement these lookup-only methods. Merely passing
    a provider object/callable or setting a boolean flag does not grant capability.
    This in-process seam is not a sandbox for hostile Python code.
    """

    def lookup_checkout(self, checkout_id):
        raise NotImplementedError

    def lookup_transaction(self, transaction_id):
        raise NotImplementedError


def _identity(value, limit=128):
    # Deliberately restrict durable identifiers: no URLs, contacts, control data.
    if type(value) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_./-]*", value) or len(value) > limit:
        raise ValueError("Exact bounded nonsecret hosted identity required")
    return value


def _digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class SQLiteHostedReconciliationStore:
    def __init__(self, database: Path, *, lookup, clock=None, fault=None):
        if not isinstance(lookup, SyntheticHostedLookup):
            raise ValueError("Explicit synthetic lookup capability required; live transports prohibited")
        self.database = Path(database).absolute()
        self.lookup = lookup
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
        except (OverflowError, TypeError) as exc:
            raise ValueError("Supported aware UTC clock required") from exc

    @staticmethod
    def _event(conn, intent_id, epoch, state, now):
        sequence = conn.execute(
            "SELECT coalesce(max(sequence),0)+1 FROM hosted_reconciliation_events WHERE intent_id=?", (intent_id,)
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO hosted_reconciliation_events VALUES(?,?,?,?,?)",
            (intent_id, sequence, epoch, state, now.isoformat()),
        )

    def bind_synthetic_intent(
        self,
        *,
        intent_id,
        request_id,
        provider,
        config_revision,
        merchant_code,
        checkout_id,
        checkout_reference,
        amount_cents,
        currency,
    ):
        for value in (intent_id, request_id, config_revision, merchant_code, checkout_id):
            _identity(value)
        _identity(checkout_reference, 64)
        _integer(amount_cents, 1, MAX_CENTS)
        if provider != "sumup" or currency != "EUR":
            raise ValueError("Synthetic SumUp EUR intent required")
        now = self._now()
        with closing(self._connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            requests = SQLitePaymentRequestStore._validated(conn)
            request = requests.get(request_id)
            if request is None:
                raise ValueError("Existing exact local request required")
            inputs = request["inputs"]
            if (provider, config_revision, merchant_code, amount_cents, currency) != (
                inputs["provider"],
                inputs["config_revision"],
                inputs["merchant_code"],
                request["amount_cents"],
                request["currency"],
            ):
                raise ValueError("Hosted identity differs from frozen local request")
            if now < datetime.fromisoformat(request["history"][-1]["at"]):
                raise ValueError("Hosted clock regressed")
            payload = conn.execute(
                "SELECT payload FROM local_payment_requests WHERE request_id=?", (request_id,)
            ).fetchone()[0]
            values = (
                intent_id,
                request_id,
                "SYNTHETIC_ONLY",
                provider,
                config_revision,
                merchant_code,
                checkout_id,
                checkout_reference,
                amount_cents,
                currency,
                _digest(payload),
            )
            previous = conn.execute("SELECT * FROM hosted_provider_intents WHERE intent_id=?", (intent_id,)).fetchone()
            if previous:
                if tuple(previous)[:-1] != values:
                    raise ValueError("Immutable synthetic intent conflict")
                return self._read(conn, intent_id, now)
            conn.execute(
                "INSERT INTO hosted_provider_intents VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", (*values, now.isoformat())
            )
            conn.execute(
                "INSERT INTO hosted_reconciliation_leases VALUES(?,?,?,?,?,?)",
                (intent_id, 0, "", now.isoformat(), now.isoformat(), 0),
            )
            self._event(conn, intent_id, 0, "BOUND", now)
            self.fault("before-bind-commit", conn)
            return self._read(conn, intent_id, now)

    def _read(self, conn, intent_id, now):
        requests = SQLitePaymentRequestStore._validated(conn)
        row = conn.execute("SELECT * FROM hosted_provider_intents WHERE intent_id=?", (intent_id,)).fetchone()
        if row is None:
            raise ValueError("Unknown hosted synthetic intent")
        intent = dict(row)
        for field in ("intent_id", "request_id", "config_revision", "merchant_code", "checkout_id"):
            _identity(intent[field])
        _identity(intent["checkout_reference"], 64)
        request = requests[intent["request_id"]]
        payload = conn.execute(
            "SELECT payload FROM local_payment_requests WHERE request_id=?", (intent["request_id"],)
        ).fetchone()[0]
        if (
            intent["capability"],
            intent["provider"],
            intent["config_revision"],
            intent["merchant_code"],
            intent["amount_cents"],
            intent["currency"],
            intent["request_sha256"],
        ) != (
            "SYNTHETIC_ONLY",
            request["inputs"]["provider"],
            request["inputs"]["config_revision"],
            request["inputs"]["merchant_code"],
            request["amount_cents"],
            "EUR",
            _digest(payload),
        ):
            raise ValueError("Hosted/local immutable identity mismatch")
        lease_row = conn.execute(
            "SELECT * FROM hosted_reconciliation_leases WHERE intent_id=?", (intent_id,)
        ).fetchone()
        if lease_row is None:
            raise ValueError("Missing hosted fence")
        lease = dict(lease_row)
        events = [
            dict(e)
            for e in conn.execute(
                "SELECT * FROM hosted_reconciliation_events WHERE intent_id=? ORDER BY sequence", (intent_id,)
            )
        ]
        previous_at = _moment(datetime.fromisoformat(intent["created_at"]))
        previous_epoch = 0
        previous_state = None
        for sequence, event in enumerate(events, 1):
            at = _moment(datetime.fromisoformat(event["at"]))
            if (
                event["sequence"] != sequence
                or not previous_epoch <= event["epoch"] <= lease["epoch"]
                or at < previous_at
            ):
                raise ValueError("Malformed hosted event history")
            if sequence == 1:
                valid = event["state"] == "BOUND" and event["epoch"] == 0 and at == previous_at
            elif event["state"] == "LEASED":
                valid = previous_state in {"BOUND", "UNKNOWN", "LEASED"} and event["epoch"] == previous_epoch + 1
            else:
                valid = (
                    event["state"] in {"UNKNOWN", "VERIFIED_HELD", "INTERVENTION"}
                    and previous_state == "LEASED"
                    and event["epoch"] == previous_epoch
                )
            if not valid:
                raise ValueError("Malformed hosted event transition")
            previous_at, previous_epoch = at, event["epoch"]
            previous_state = event["state"]
        if not events or events[0]["state"] != "BOUND" or events[0]["epoch"] != 0:
            raise ValueError("Unsealed hosted intent")
        if now < previous_at:
            raise ValueError("Hosted clock regressed")
        acquired = _moment(datetime.fromisoformat(lease["acquired_at"]))
        expires = _moment(datetime.fromisoformat(lease["expires_at"]))
        if lease["epoch"] != events[-1]["epoch"] or expires < acquired or expires - acquired > timedelta(seconds=300):
            raise ValueError("Malformed hosted lease")
        if lease["epoch"]:
            _identity(lease["owner"])
        leased_events = [e for e in events if e["state"] == "LEASED"]
        if (
            lease["active"] not in (0, 1)
            or bool(lease["active"]) != (events[-1]["state"] == "LEASED")
            or (leased_events and leased_events[-1]["at"] != lease["acquired_at"])
        ):
            raise ValueError("Hosted lease/event mismatch")
        receipt_row = conn.execute("SELECT * FROM hosted_verified_receipts WHERE intent_id=?", (intent_id,)).fetchone()
        receipt = dict(receipt_row) if receipt_row else None
        if receipt:
            for field in ("provider", "merchant_code", "checkout_id", "checkout_reference", "amount_cents", "currency"):
                if receipt[field] != intent[field]:
                    raise ValueError("Hosted receipt identity mismatch")
            _identity(receipt["transaction_id"])
            if (
                events[-1]["state"] != "VERIFIED_HELD"
                or receipt["observed_at"] != events[-1]["at"]
                or lease["active"]
                or receipt["hold_reason"] not in {"NO_ALLOCATION", "SOURCE_DRIFT"}
                or not acquired <= _moment(datetime.fromisoformat(receipt["observed_at"])) < expires
            ):
                raise ValueError("Unsealed hosted receipt")
        elif events[-1]["state"] == "VERIFIED_HELD":
            raise ValueError("Missing hosted receipt")
        state = events[-1]["state"]
        if state == "LEASED" and now >= expires:
            state = "UNKNOWN"
        return dict(
            intent=intent,
            lease=lease,
            events=events,
            receipt=receipt,
            state=state,
            paid=False,
            allocated=False,
            payable=False,
            reconciliation_retained=True,
        )

    def read(self, intent_id):
        _identity(intent_id)
        with closing(self._connect()) as conn:
            conn.execute("BEGIN")
            return self._read(conn, intent_id, self._now())

    def reconcile(self, intent_id, *, owner, lease_seconds=60):
        _identity(intent_id)
        _identity(owner)
        _integer(lease_seconds, 1, 300)
        now = self._now()
        try:
            expires = now + timedelta(seconds=lease_seconds)
        except OverflowError as exc:
            raise ValueError("Unsupported lease clock range") from exc
        with closing(self._connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            view = self._read(conn, intent_id, now)
            if (
                view["receipt"]
                or view["state"] == "INTERVENTION"
                or (view["lease"]["active"] and now < datetime.fromisoformat(view["lease"]["expires_at"]))
            ):
                return view
            intent = view["intent"]
            epoch = view["lease"]["epoch"] + 1
            conn.execute(
                "UPDATE hosted_reconciliation_leases SET epoch=?,owner=?,acquired_at=?,expires_at=?,active=1 WHERE intent_id=?",
                (epoch, owner, now.isoformat(), expires.isoformat(), intent_id),
            )
            self._event(conn, intent_id, epoch, "LEASED", now)
            self.fault("after-lease", conn)
        # The lease is DURABLE before any injected I/O. No provider calls in a DB transaction.
        receipt = None
        try:
            checkout = self.lookup.lookup_checkout(intent["checkout_id"])
            if type(checkout) is dict and checkout.get("status") == "PAID":
                transaction_id = _identity(checkout.get("transaction_id"))
                transaction = self.lookup.lookup_transaction(transaction_id)
                receipt = verify_hosted_receipt(
                    checkout,
                    transaction,
                    **{
                        field: intent[field]
                        for field in ("checkout_id", "checkout_reference", "merchant_code", "amount_cents", "currency")
                    },
                )
        except (Exception, asyncio.CancelledError):
            # Never store raw payload/error text. Cancellation and 404 are NOT failure evidence.
            receipt = None
        self.fault("after-lookup", None)
        now = self._now()
        with closing(self._connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            current = self._read(conn, intent_id, now)
            lease = current["lease"]
            if current["intent"] != intent:
                raise ValueError("Hosted intent changed during lookup")
            if (
                lease["epoch"] != epoch
                or lease["owner"] != owner
                or not lease["active"]
                or now >= datetime.fromisoformat(lease["expires_at"])
            ):
                return current
            state = "UNKNOWN"
            if receipt is not None:
                collision = conn.execute(
                    "SELECT intent_id FROM hosted_verified_receipts WHERE merchant_code=? AND transaction_id=?",
                    (receipt.merchant_code, receipt.transaction_id),
                ).fetchone()
                if collision:
                    state = "INTERVENTION"
                else:
                    request = SQLitePaymentRequestStore._validated(conn)[intent["request_id"]]
                    source = SQLitePaymentRequestStore._view(conn, request, now)
                    partial = any(
                        conn.execute(
                            "SELECT 1 FROM credit_allocations WHERE original_order_line_id=?", (c["id"],)
                        ).fetchone()
                        for c in request["claims"]
                    )
                    drift = source["claim_drift"] or source["expired"] or source["local_state"] != "ACTIVE" or partial
                    conn.execute(
                        "INSERT INTO hosted_verified_receipts VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (
                            intent_id,
                            intent["provider"],
                            receipt.merchant_code,
                            receipt.checkout_id,
                            receipt.checkout_reference,
                            receipt.transaction_id,
                            receipt.amount_cents,
                            receipt.currency,
                            now.isoformat(),
                            "SOURCE_DRIFT" if drift else "NO_ALLOCATION",
                        ),
                    )
                    self.fault("after-receipt", conn)
                    state = "VERIFIED_HELD"
            conn.execute(
                "UPDATE hosted_reconciliation_leases SET active=0 WHERE intent_id=? AND epoch=?", (intent_id, epoch)
            )
            self._event(conn, intent_id, epoch, state, now)
            self.fault("before-result-commit", conn)
            return self._read(conn, intent_id, now)
