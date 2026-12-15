"""DP-045 durable LOCAL NONPAYABLE claims, never a payment or provider request.

No provider readiness, URLs, receipts, allocation or execution. Legacy debt writers
remain unchanged: drift is exposed, never silently resnapshotted. Expiry alone does
not release reservations; explicit local invalidation retains all evidence. Future
issuance must integrate every writer and verified provider limits before becoming
payable. Each mutation owns a separate BEGIN IMMEDIATE/commit (no caller transaction).
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

MAX_CENTS = 99999999
SOURCE_KEYS = {
    "id",
    "person_id",
    "item_id",
    "quantity",
    "unit_price_eur",
    "unit_purchase_price_eur",
    "item_name_snapshot",
    "item_short_label_snapshot",
    "admin_only_snapshot",
    "consumed_date",
    "event_open",
    "created_at",
    "updated_at",
}


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _text(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 128 or any(ord(c) < 32 for c in value):
        raise ValueError("Exact bounded identifier/reason required")
    return value


def _integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("Integer outside local request bounds")
    return value


def _moment(value):
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Aware timestamp required")
    return value.astimezone(timezone.utc)


def _price(value):
    # No new rounding policy: refuse legacy sub-cent prices rather than infer cents.
    try:
        cents = Decimal(str(value)) * 100
        if not cents.is_finite() or cents != cents.to_integral_value() or not 0 <= cents <= MAX_CENTS:
            raise ValueError("Source price must be exact bounded EUR cents")
        return int(cents)
    except InvalidOperation as exc:
        raise ValueError("Invalid source price") from exc


class SQLitePaymentRequestStore:
    def __init__(self, database: Path, *, clock=None, fault=None):
        self.database = Path(database).absolute()
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.fault = fault or (lambda point, conn: None)

    def _connect(self):
        conn = sqlite3.connect(self.database.as_uri() + "?mode=rw", uri=True, timeout=5, isolation_level=None)
        conn.execute("PRAGMA foreign_keys=ON")
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def _source(conn, line_id, member_id):
        if (
            conn.execute("SELECT 1 FROM sqlite_master WHERE name='credit_allocations'").fetchone()
            and conn.execute("SELECT 1 FROM credit_allocations WHERE original_order_line_id=?", (line_id,)).fetchone()
        ):
            raise ValueError("Partially credit-settled source is not a full-quantity payment claim")
        row = conn.execute("SELECT * FROM order_lines WHERE id=?", (line_id,)).fetchone()
        if row is None or row["person_id"] != member_id:
            raise ValueError("Missing or foreign source booking")
        snapshot = dict(row)
        if set(snapshot) != SOURCE_KEYS:
            raise ValueError("Unsupported source booking schema")
        _integer(snapshot["quantity"], 1, MAX_CENTS)
        _price(snapshot["unit_price_eur"])
        _json(snapshot)
        return snapshot

    def create(
        self,
        *,
        operation_id,
        member_id,
        order_line_ids,
        config_revision,
        provider,
        merchant_code,
        validity_days=14,
        reconciliation_minutes=60,
    ):
        _text(operation_id)
        _integer(member_id, 1, 2147483647)
        for value in (config_revision, provider, merchant_code):
            _text(value)
        _integer(validity_days, 1, 90)
        _integer(reconciliation_minutes, 5, 1440)
        if not isinstance(order_line_ids, (tuple, list)) or not 1 <= len(order_line_ids) <= 1000:
            raise ValueError("Explicit bounded exact booking IDs required")
        for value in order_line_ids:
            _integer(value, 1, 2147483647)
        if len(set(order_line_ids)) != len(order_line_ids):
            raise ValueError("Duplicate claim")
        inputs = dict(
            version=1,
            action="create",
            member_id=member_id,
            order_line_ids=sorted(order_line_ids),
            config_revision=config_revision,
            provider=provider,
            merchant_code=merchant_code,
            validity_days=validity_days,
            reconciliation_minutes=reconciliation_minutes,
        )
        payload = _json(inputs)
        now = _moment(self.clock())
        with closing(self._connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            requests = self._validated(conn)
            previous = conn.execute(
                "SELECT * FROM local_payment_operations WHERE operation_id=?", (operation_id,)
            ).fetchone()
            if previous:
                if previous["payload"] != payload:
                    raise ValueError("Local request operation payload conflict")
                return self._view(conn, requests[previous["request_id"]], now)
            claims = [self._source(conn, i, member_id) for i in inputs["order_line_ids"]]
            amount = sum(c["quantity"] * _price(c["unit_price_eur"]) for c in claims)
            _integer(amount, 1, MAX_CENTS)
            equivalent = None
            for request in requests.values():
                if request["history"][-1]["state"] != "ACTIVE":
                    continue
                overlaps = set(inputs["order_line_ids"]) & {c["id"] for c in request["claims"]}
                if not overlaps:
                    continue
                if (
                    request["inputs"] == inputs
                    and request["claims"] == claims
                    and now < datetime.fromisoformat(request["expires_at"])
                ):
                    equivalent = request
                else:
                    raise ValueError("Overlapping local request reservation; invalidate original explicitly")
            if equivalent is None:
                request = dict(
                    request_id=operation_id,
                    inputs=inputs,
                    amount_cents=amount,
                    currency="EUR",
                    claims=claims,
                    created_at=now.isoformat(),
                    expires_at=(now + timedelta(days=validity_days)).isoformat(),
                )
                conn.execute(
                    "INSERT INTO local_payment_requests VALUES(?,?,?,?,?)",
                    (operation_id, member_id, amount, "EUR", _json(request)),
                )
                for claim in claims:
                    conn.execute(
                        "INSERT INTO local_payment_claims VALUES(?,?,?,?,?)",
                        (operation_id, claim["id"], claim["quantity"], _price(claim["unit_price_eur"]), _json(claim)),
                    )
                self.fault("after-claims", conn)
                history = dict(
                    state="ACTIVE",
                    at=now.isoformat(),
                    reason="Local nonpayable intent created",
                    operation_id=operation_id,
                )
                conn.execute(
                    "INSERT INTO local_payment_history VALUES(?,?,?,?)", (operation_id, 1, "ACTIVE", _json(history))
                )
                request["history"] = [history]
            else:
                request = equivalent
            conn.execute(
                "INSERT INTO local_payment_operations VALUES(?,?,?)", (operation_id, request["request_id"], payload)
            )
            self.fault("before-commit", conn)
            return self._view(conn, request, now)

    def invalidate(self, request_id, *, operation_id, reason):
        for value in (request_id, operation_id, reason):
            _text(value)
        payload = _json(dict(version=1, action="invalidate", request_id=request_id, reason=reason))
        now = _moment(self.clock())
        with closing(self._connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            requests = self._validated(conn)
            previous = conn.execute(
                "SELECT * FROM local_payment_operations WHERE operation_id=?", (operation_id,)
            ).fetchone()
            if previous:
                if previous["payload"] != payload or previous["request_id"] != request_id:
                    raise ValueError("Local request operation payload conflict")
                return self._view(conn, requests[request_id], now)
            if request_id not in requests:
                raise ValueError("Unknown local request")
            request = requests[request_id]
            if request["history"][-1]["state"] != "ACTIVE":
                raise ValueError("Local request already invalidated")
            if now < datetime.fromisoformat(request["history"][-1]["at"]):
                raise ValueError("Local request clock regressed")
            history = dict(state="INVALIDATED", at=now.isoformat(), reason=reason, operation_id=operation_id)
            conn.execute(
                "INSERT INTO local_payment_history VALUES(?,?,?,?)", (request_id, 2, "INVALIDATED", _json(history))
            )
            conn.execute("INSERT INTO local_payment_operations VALUES(?,?,?)", (operation_id, request_id, payload))
            self.fault("before-commit", conn)
            request["history"].append(history)
            return self._view(conn, request, now)

    def read(self, request_id):
        _text(request_id)
        with closing(self._connect()) as conn:
            conn.execute("BEGIN")
            requests = self._validated(conn)
            if request_id not in requests:
                raise ValueError("Unknown local request")
            return self._view(conn, requests[request_id], _moment(self.clock()))

    @staticmethod
    def _view(conn, request, now):
        drift = []
        for claim in request["claims"]:
            current = conn.execute("SELECT * FROM order_lines WHERE id=?", (claim["id"],)).fetchone()
            if current is None or dict(current) != claim:
                drift.append(claim["id"])
        return dict(
            request,
            local_state=request["history"][-1]["state"],
            expired=now >= datetime.fromisoformat(request["expires_at"]),
            claim_drift=drift,
            payable=False,
            provider_state="NOT_ISSUED",
            reconciliation_retained=True,
        )

    @staticmethod
    def _validated(conn):
        """Read fail-closed: canonical payloads, columns, ownership and history agree."""
        result = {}
        try:
            if conn.execute("PRAGMA foreign_key_check").fetchall():
                raise ValueError("Corrupt request ownership")
            for row in conn.execute("SELECT * FROM local_payment_requests ORDER BY request_id"):
                r = json.loads(row["payload"])
                if set(r) != {"request_id", "inputs", "amount_cents", "currency", "claims", "created_at", "expires_at"}:
                    raise ValueError("Malformed local request")
                inputs = r["inputs"]
                if set(inputs) != {
                    "version",
                    "action",
                    "member_id",
                    "order_line_ids",
                    "config_revision",
                    "provider",
                    "merchant_code",
                    "validity_days",
                    "reconciliation_minutes",
                }:
                    raise ValueError("Malformed local request inputs")
                _text(r["request_id"])
                for field in ("config_revision", "provider", "merchant_code"):
                    _text(inputs[field])
                _integer(inputs["version"], 1, 1)
                _integer(inputs["member_id"], 1, 2147483647)
                _integer(inputs["validity_days"], 1, 90)
                _integer(inputs["reconciliation_minutes"], 5, 1440)
                if inputs["action"] != "create" or r["currency"] != "EUR":
                    raise ValueError("Invalid local request domain")
                created = _moment(datetime.fromisoformat(r["created_at"]))
                expires = _moment(datetime.fromisoformat(r["expires_at"]))
                if expires != created + timedelta(days=inputs["validity_days"]):
                    raise ValueError("Local request expiry mismatch")
                claims = r["claims"]
                if not isinstance(claims, list) or not 1 <= len(claims) <= 1000:
                    raise ValueError("Invalid local claims")
                ids = []
                amount = 0
                expected_claims = []
                for c in claims:
                    if set(c) != SOURCE_KEYS:
                        raise ValueError("Malformed source snapshot")
                    _integer(c["id"], 1, 2147483647)
                    _integer(c["quantity"], 1, MAX_CENTS)
                    if c["person_id"] != inputs["member_id"]:
                        raise ValueError("Foreign local claim")
                    ids.append(c["id"])
                    price = _price(c["unit_price_eur"])
                    amount += c["quantity"] * price
                    expected_claims.append((r["request_id"], c["id"], c["quantity"], price, _json(c)))
                _integer(amount, 1, MAX_CENTS)
                _integer(r["amount_cents"], 1, MAX_CENTS)
                if ids != sorted(set(ids)) or ids != inputs["order_line_ids"] or amount != r["amount_cents"]:
                    raise ValueError("Local claim amount/identity mismatch")
                if tuple(row) != (r["request_id"], inputs["member_id"], amount, "EUR", _json(r)):
                    raise ValueError("Local request columns/payload mismatch")
                actual = [
                    tuple(c)
                    for c in conn.execute(
                        "SELECT * FROM local_payment_claims WHERE request_id=? ORDER BY order_line_id",
                        (r["request_id"],),
                    )
                ]
                if actual != expected_claims:
                    raise ValueError("Local claim columns/payload mismatch")
                history = []
                for h in conn.execute(
                    "SELECT * FROM local_payment_history WHERE request_id=? ORDER BY sequence", (r["request_id"],)
                ):
                    record = json.loads(h["payload"])
                    if set(record) != {"state", "at", "reason", "operation_id"}:
                        raise ValueError("Malformed local history")
                    _text(record["reason"])
                    _text(record["operation_id"])
                    at = _moment(datetime.fromisoformat(record["at"]))
                    state = "ACTIVE" if not history else "INVALIDATED"
                    if (
                        len(history) >= 2
                        or tuple(h) != (r["request_id"], len(history) + 1, state, _json(record))
                        or record["state"] != state
                    ):
                        raise ValueError("Local history mismatch")
                    if at < created or (history and at < datetime.fromisoformat(history[-1]["at"])):
                        raise ValueError("Local history timestamp regressed")
                    if not history and (
                        at != created
                        or record["operation_id"] != r["request_id"]
                        or record["reason"] != "Local nonpayable intent created"
                    ):
                        raise ValueError("Local creation history mismatch")
                    operation = conn.execute(
                        "SELECT * FROM local_payment_operations WHERE operation_id=?", (record["operation_id"],)
                    ).fetchone()
                    expected = (
                        inputs
                        if not history
                        else dict(version=1, action="invalidate", request_id=r["request_id"], reason=record["reason"])
                    )
                    if operation is None or tuple(operation) != (
                        record["operation_id"],
                        r["request_id"],
                        _json(expected),
                    ):
                        raise ValueError("Local history operation mismatch")
                    history.append(record)
                if not history:
                    raise ValueError("Unsealed local request")
                r["history"] = history
                result[r["request_id"]] = r
            reserved = set()
            for r in result.values():
                if r["history"][-1]["state"] == "ACTIVE":
                    ids = {c["id"] for c in r["claims"]}
                    if ids & reserved:
                        raise ValueError("Overlapping persisted local claims")
                    reserved.update(ids)
            for operation in conn.execute("SELECT * FROM local_payment_operations"):
                _text(operation["operation_id"])
                target = result[operation["request_id"]]
                payload = json.loads(operation["payload"])
                valid = payload == target["inputs"] or any(
                    h["operation_id"] == operation["operation_id"]
                    and h["state"] == "INVALIDATED"
                    and payload
                    == dict(version=1, action="invalidate", request_id=target["request_id"], reason=h["reason"])
                    for h in target["history"]
                )
                if not valid or _json(payload) != operation["payload"]:
                    raise ValueError("Malformed local operation")
        except (KeyError, TypeError, json.JSONDecodeError, OverflowError) as exc:
            raise ValueError("Malformed persisted local request evidence") from exc
        return result
