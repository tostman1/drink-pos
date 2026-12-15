"""Durable SYNTHETIC-ONLY reconciliation for frozen debt or CREDIT_TOPUP targets.

No runtime callers, credentials, links, issuance or provider creation. Explicit
test-only source allocation/topup funding is not authentic live-payment proof.
Each explicit pass makes at most two injected lookups, outside SQLite transactions;
expired epochs cannot commit. UNKNOWN never releases the original local claim.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.services.payment_request_store import MAX_CENTS, SQLitePaymentRequestStore, _integer, _moment
from app.services.sumup import verify_hosted_receipt
from app.services import corrections
from app.services.payment_request_store import _json, _price
from app.services.statistics import log_transaction, log_transaction_item
from app.services import credit_ledger
from app.db.hosted_topup_schema import NAMES


class _PurposeConnection:
    """Route the existing fenced reconciliation SQL to additive purpose companions."""

    def __init__(self, raw, topup):
        self.raw, self.topup = raw, topup

    def execute(self, sql, parameters=()):
        if self.topup:
            for old, new in NAMES.items():
                sql = sql.replace(old, new)
        return self.raw.execute(sql, parameters)

    def __enter__(self):
        self.raw.__enter__()
        return self

    def __exit__(self, *args):
        return self.raw.__exit__(*args)

    def __getattr__(self, name):
        return getattr(self.raw, name)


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

    def _connect(self, intent_id=None):
        conn = sqlite3.connect(self.database.as_uri() + "?mode=rw", uri=True, timeout=5, isolation_level=None)
        conn.execute("PRAGMA foreign_keys=ON")
        conn.row_factory = sqlite3.Row
        topup = bool(
            intent_id
            and conn.execute("SELECT 1 FROM sqlite_master WHERE name='hosted_topup_intents'").fetchone()
            and conn.execute("SELECT 1 FROM hosted_topup_intents WHERE intent_id=?", (intent_id,)).fetchone()
        )
        return _PurposeConnection(conn, topup)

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

    def bind_synthetic_topup(
        self,
        *,
        intent_id,
        operation_id,
        member_id,
        provider,
        config_revision,
        merchant_code,
        checkout_id,
        checkout_reference,
        amount_cents,
        currency,
    ):
        """Explicit trusted synthetic CREDIT_TOPUP target; no local debt request."""
        for value in (intent_id, operation_id, config_revision, merchant_code, checkout_id):
            _identity(value)
        _identity(checkout_reference, 64)
        _integer(member_id, 1, MAX_CENTS)
        _integer(amount_cents, 1, MAX_CENTS)
        if provider != "sumup" or currency != "EUR":
            raise ValueError("Synthetic SumUp EUR topup required")
        now = self._now()
        values = (
            intent_id,
            operation_id,
            "CREDIT_TOPUP",
            member_id,
            "SYNTHETIC_ONLY",
            provider,
            config_revision,
            merchant_code,
            checkout_id,
            checkout_reference,
            amount_cents,
            currency,
        )
        with closing(self._connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            previous = conn.execute("SELECT * FROM hosted_topup_intents WHERE intent_id=?", (intent_id,)).fetchone()
            conn.topup = True
            if previous:
                if tuple(previous)[:-1] != values:
                    raise ValueError("Immutable synthetic topup conflict")
                return self._read(conn, intent_id, now)
            credit_ledger.member(conn, member_id)
            self._guard_topup(conn, member_id, intent_id)
            self._guard_operation(conn, operation_id)
            conn.execute(
                "INSERT INTO hosted_topup_intents VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", (*values, now.isoformat())
            )
            conn.execute(
                "INSERT INTO hosted_reconciliation_leases VALUES(?,?,?,?,?,?)",
                (intent_id, 0, "", now.isoformat(), now.isoformat(), 0),
            )
            self._event(conn, intent_id, 0, "BOUND", now)
            self.fault("before-bind-commit", conn)
            return self._read(conn, intent_id, now)

    @staticmethod
    def _guard_operation(conn, operation_id):
        if conn.execute(
            "SELECT 1 FROM credit_entries WHERE operation_id=? UNION ALL SELECT 1 FROM operation_receipts WHERE operation_id=? UNION ALL SELECT 1 FROM local_payment_operations WHERE operation_id=?",
            (operation_id, operation_id, operation_id),
        ).fetchone():
            raise ValueError("Operation identity already used")

    @staticmethod
    def _guard_topup(conn, member_id, intent_id):
        credit_ledger.member(conn, member_id)
        corrections.guard_uncertain_payment(conn, member_id)
        # Raw SQL deliberately checks BOTH purposes, not the purpose routing seam.
        if conn.raw.execute(
            "SELECT 1 FROM hosted_provider_intents i JOIN local_payment_requests p ON p.request_id=i.request_id WHERE p.member_id=? AND NOT EXISTS(SELECT 1 FROM hosted_allocations a WHERE a.intent_id=i.intent_id)",
            (member_id,),
        ).fetchone():
            raise ValueError("Unresolved hosted debt provider claim requires intervention")
        if conn.raw.execute(
            "SELECT 1 FROM hosted_topup_intents i WHERE member_id=? AND intent_id<>? AND NOT EXISTS(SELECT 1 FROM hosted_topup_fundings f WHERE f.intent_id=i.intent_id)",
            (member_id, intent_id),
        ).fetchone():
            raise ValueError("Other unresolved hosted topup requires intervention")
        if conn.execute(
            "SELECT 1 FROM change_requests WHERE person_id=? AND status='PENDING' UNION ALL SELECT 1 FROM round_requests WHERE person_id=? AND status='PENDING'",
            (member_id, member_id),
        ).fetchone():
            raise ValueError("Pending correction/round requires intervention")

    def fund_synthetic_topup(self, intent_id, *, operation_id, member_id, amount_cents, provider_transaction_id):
        """One atomic existing fund_card append from original verified-held evidence.

        provider_verified stays False: synthetic proof is NOT live settlement. Replay
        is returned before current balance/member/financial-hold checks.
        """
        for value in (intent_id, operation_id, provider_transaction_id):
            _identity(value)
        _integer(member_id, 1, MAX_CENTS)
        _integer(amount_cents, 1, MAX_CENTS)
        payload = dict(
            intent_id=intent_id,
            operation_id=operation_id,
            member_id=member_id,
            amount_cents=amount_cents,
            provider_transaction_id=provider_transaction_id,
            capability="SYNTHETIC_ONLY",
            purpose="CREDIT_TOPUP",
        )
        with closing(self._connect(intent_id)) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            if not conn.topup:
                raise ValueError("Exact synthetic topup required")
            previous = conn.execute("SELECT * FROM operation_receipts WHERE operation_id=?", (operation_id,)).fetchone()
            if previous:
                if previous["endpoint"] != "hosted-synthetic-topup" or previous[
                    "payload_json"
                ] != corrections.canonical(payload):
                    raise ValueError("Immutable topup operation conflict")
                marker = conn.execute(
                    "SELECT f.*,e.transaction_id FROM hosted_topup_fundings f JOIN credit_entries e ON e.id=f.credit_entry_id WHERE f.intent_id=? AND f.operation_id=?",
                    (intent_id, operation_id),
                ).fetchone()
                if not marker or marker["transaction_id"] != previous["transaction_id"]:
                    raise ValueError("Unsealed synthetic topup operation")
                return json.loads(previous["result_json"])
            now = self._now()
            view = self._read(conn, intent_id, now)
            intent, receipt = view["intent"], view["receipt"]
            if (intent["operation_id"], intent["member_id"], intent["amount_cents"]) != (
                operation_id,
                member_id,
                amount_cents,
            ):
                raise ValueError("Exact immutable topup target required")
            if (
                view["funded"]
                or view["state"] != "VERIFIED_HELD"
                or not receipt
                or receipt["transaction_id"] != provider_transaction_id
                or receipt["hold_reason"] != "NO_ALLOCATION"
            ):
                raise ValueError("Exact verified held synthetic receipt required")
            self._guard_topup(conn, member_id, intent_id)
            self._guard_operation(conn, operation_id)
            result = credit_ledger.append_in_transaction(
                conn,
                dict(
                    person_id=member_id,
                    amount_cents=amount_cents,
                    action="fund_card",
                    confirmed=True,
                    reason="SYNTHETISCHER verifizierter Testeingang; keine echte Zahlungsbestätigung",
                    operation_id=operation_id,
                ),
            )
            entry = conn.execute(
                "SELECT transaction_id FROM credit_entries WHERE id=?", (result["entry_id"],)
            ).fetchone()
            result.update(
                synthetic_only=True,
                intent_id=intent_id,
                purpose="CREDIT_TOPUP",
                transaction_id=entry[0],
                amount_cents=amount_cents,
                provider_transaction_id=provider_transaction_id,
            )
            self.fault("after-topup-financial", conn)
            conn.execute(
                "INSERT INTO hosted_topup_fundings VALUES(?,?,?,?,?)",
                (intent_id, operation_id, result["entry_id"], "SYNTHETIC_ONLY", now.isoformat()),
            )
            self.fault("after-topup-marker", conn)
            corrections.receipt(conn, operation_id, "hosted-synthetic-topup", payload, result, entry[0])
            self.fault("after-topup-evidence", conn)
            return result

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
        requests = SQLitePaymentRequestStore._validated(conn) if not conn.topup else None
        row = conn.execute("SELECT * FROM hosted_provider_intents WHERE intent_id=?", (intent_id,)).fetchone()
        if row is None:
            raise ValueError("Unknown hosted synthetic intent")
        intent = dict(row)
        for field in ("intent_id", "config_revision", "merchant_code", "checkout_id"):
            _identity(intent[field])
        _identity(intent["checkout_reference"], 64)
        if conn.topup:
            _identity(intent["operation_id"])
            _integer(intent["member_id"], 1, MAX_CENTS)
            _integer(intent["amount_cents"], 1, MAX_CENTS)
            if (intent["purpose"], intent["capability"], intent["provider"], intent["currency"]) != (
                "CREDIT_TOPUP",
                "SYNTHETIC_ONLY",
                "sumup",
                "EUR",
            ):
                raise ValueError("Invalid immutable synthetic topup")
        else:
            self._validate_debt_intent(conn, intent, requests)
        return self._read_evidence(conn, intent, now)

    @staticmethod
    def _validate_debt_intent(conn, intent, requests):
        _identity(intent["request_id"])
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

    def _read_evidence(self, conn, intent, now):
        intent_id = intent["intent_id"]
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
        allocation = None
        if conn.execute("SELECT 1 FROM sqlite_master WHERE name='hosted_allocations'").fetchone():
            allocation = conn.execute("SELECT * FROM hosted_allocations WHERE intent_id=?", (intent_id,)).fetchone()
        return dict(
            intent=intent,
            lease=lease,
            events=events,
            receipt=receipt,
            state=state,
            paid=False,
            allocated=allocation is not None,
            funded=bool(
                conn.topup
                and conn.execute("SELECT 1 FROM hosted_topup_fundings WHERE intent_id=?", (intent_id,)).fetchone()
            ),
            payable=False,
            reconciliation_retained=True,
        )

    def allocate_synthetic_receipt(self, intent_id, *, operation_id, request_id, provider_transaction_id):
        """Explicit disposable-test settlement only; no transport I/O or runtime wiring.

        Conservative boundary: reject any corrected/round-associated source and
        historical matching payment without exact legacy source attribution. The
        existing writers do not persist that attribution; guessing is prohibited.
        """
        for value in (intent_id, operation_id, request_id, provider_transaction_id):
            _identity(value)
        now = self._now()
        payload = dict(
            intent_id=intent_id,
            request_id=request_id,
            provider_transaction_id=provider_transaction_id,
            capability="SYNTHETIC_ONLY",
        )
        with closing(self._connect(intent_id)) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            view = self._read(conn, intent_id, now)
            if conn.topup:
                raise ValueError("Topup is not debt allocation")
            intent, receipt = view["intent"], view["receipt"]
            if (
                intent["request_id"] != request_id
                or not receipt
                or receipt["transaction_id"] != provider_transaction_id
            ):
                raise ValueError("Exact frozen synthetic receipt/request binding required")
            previous = conn.execute("SELECT * FROM operation_receipts WHERE operation_id=?", (operation_id,)).fetchone()
            if previous:
                if previous["endpoint"] != "hosted-synthetic-allocate" or previous[
                    "payload_json"
                ] != corrections.canonical(payload):
                    raise ValueError("Immutable allocation operation conflict")
                allocation = conn.execute(
                    "SELECT * FROM hosted_allocations WHERE intent_id=? AND operation_id=?", (intent_id, operation_id)
                ).fetchone()
                if not allocation or allocation["transaction_id"] != previous["transaction_id"]:
                    raise ValueError("Unsealed allocation operation")
                return json.loads(previous["result_json"])
            if view["allocated"]:
                raise ValueError("Synthetic receipt already allocated")
            request = SQLitePaymentRequestStore._validated(conn)[request_id]
            source_view = SQLitePaymentRequestStore._view(conn, request, now)
            if (
                view["state"] != "VERIFIED_HELD"
                or receipt["hold_reason"] != "NO_ALLOCATION"
                or source_view["expired"]
                or source_view["claim_drift"]
                or source_view["local_state"] != "ACTIVE"
            ):
                raise ValueError("Receipt/source held; allocation prohibited")
            member = request["inputs"]["member_id"]
            corrections.guard_uncertain_payment(conn, member)
            if (
                conn.raw.execute("SELECT 1 FROM sqlite_master WHERE name='hosted_topup_intents'").fetchone()
                and conn.raw.execute(
                    "SELECT 1 FROM hosted_topup_intents i WHERE member_id=? AND NOT EXISTS(SELECT 1 FROM hosted_topup_fundings f WHERE f.intent_id=i.intent_id)",
                    (member,),
                ).fetchone()
            ):
                raise ValueError("Unresolved hosted topup requires intervention")
            if conn.execute(
                "SELECT 1 FROM hosted_provider_intents i JOIN local_payment_requests p ON p.request_id=i.request_id WHERE p.member_id=? AND i.intent_id<>? AND NOT EXISTS(SELECT 1 FROM hosted_allocations a WHERE a.intent_id=i.intent_id)",
                (member, intent_id),
            ).fetchone():
                raise ValueError("Other unresolved hosted provider claim requires intervention")
            if conn.execute(
                "SELECT 1 FROM change_requests WHERE person_id=? AND status='PENDING' UNION ALL SELECT 1 FROM round_requests WHERE person_id=? AND status='PENDING'",
                (member, member),
            ).fetchone():
                raise ValueError("Pending correction/round request requires intervention")
            # Any available paid/open round can alter the legacy payment plan.
            if conn.execute(
                "SELECT 1 FROM paid_round_units WHERE event_open=1 UNION ALL SELECT 1 FROM round_units WHERE cancelled_operation_id IS NULL AND closed_transaction_id IS NULL"
            ).fetchone():
                raise ValueError("Unresolved round attribution requires intervention")
            if conn.execute(
                "SELECT 1 FROM credit_entries WHERE operation_id=? UNION ALL SELECT 1 FROM local_payment_operations WHERE operation_id=?",
                (operation_id, operation_id),
            ).fetchone():
                raise ValueError("Operation identity already used")
            candidates = []
            keys = (
                "person_id",
                "item_id",
                "unit_price_eur",
                "unit_purchase_price_eur",
                "item_name_snapshot",
                "item_short_label_snapshot",
                "consumed_date",
            )
            for claim in request["claims"]:
                line_id = claim["id"]
                if claim["item_name_snapshot"] == "1 Runde":
                    raise ValueError("Round debt not eligible for synthetic ordinary allocation")
                if conn.execute(
                    "SELECT 1 FROM local_payment_claims c WHERE c.order_line_id=? AND c.request_id<>? AND NOT EXISTS(SELECT 1 FROM local_payment_history h WHERE h.request_id=c.request_id AND h.state='INVALIDATED')",
                    (line_id, request_id),
                ).fetchone():
                    raise ValueError("Competing local claim")
                for table in (
                    "credit_allocations",
                    "correction_details",
                    "round_deductions",
                    "round_units",
                    "hosted_allocation_sources",
                ):
                    if conn.execute(f"SELECT 1 FROM {table} WHERE original_order_line_id=?", (line_id,)).fetchone():
                        raise ValueError(
                            "Existing credit/correction/round/allocation attribution requires intervention"
                        )
                sources = conn.execute(
                    "SELECT ti.*,bs.consumed_date FROM booking_sources bs JOIN transaction_items ti ON ti.id=bs.transaction_item_id WHERE bs.original_order_line_id=? ORDER BY bs.consumed_date,ti.timestamp,ti.id",
                    (line_id,),
                ).fetchall()
                if not sources or sum(s["quantity"] for s in sources) != claim["quantity"]:
                    raise ValueError("Original source attribution is not exact full unpaid debt")
                # Legacy paid details identify an article, not the original booking.
                # Reject matching history instead of silently treating paid sources as unpaid.
                if conn.execute(
                    "SELECT 1 FROM transaction_items WHERE person_id=? AND kind IN ('PAID','PAID_CASH','PAID_SUMUP') AND item_id IS ? AND item_name_snapshot IS ? AND unit_price_eur=?",
                    (member, claim["item_id"], claim["item_name_snapshot"], claim["unit_price_eur"]),
                ).fetchone():
                    raise ValueError("Historical payment lacks exact source attribution")
                for source in sources:
                    if source["kind"] != "CONSUME" or any(source[k] != claim[k] for k in keys):
                        raise ValueError("Original source identity drift")
                    _integer(source["quantity"], 1, MAX_CENTS)
                    cents = _price(source["unit_price_eur"])
                    purchase = _price(source["unit_purchase_price_eur"])
                    if (
                        _price(source["total_eur"]) != source["quantity"] * cents
                        or _price(source["purchase_total_eur"]) != source["quantity"] * purchase
                    ):
                        raise ValueError("Original source totals are not exact cents")
                    candidates.append((source, line_id, cents))
            candidates.sort(key=lambda c: (c[0]["consumed_date"], c[0]["timestamp"], c[0]["id"]))
            if sum(s["quantity"] * cents for s, _, cents in candidates) != receipt["amount_cents"]:
                raise ValueError("Exact source/receipt amount mismatch")
            tx = log_transaction(
                conn,
                member,
                "PAID_SUMUP",
                receipt["amount_cents"] / 100,
                "SYNTHETISCHER Testausgleich; keine echte Zahlungsbestätigung",
                now.isoformat(),
            )
            payments = []
            for source, line_id, cents in candidates:
                log_transaction_item(conn, tx, member, source, source["quantity"], "PAID_SUMUP", now.isoformat())
                payments.append((source, line_id, cents, conn.execute("SELECT last_insert_rowid()").fetchone()[0]))
            self.fault("after-allocation-financial", conn)
            conn.execute(
                "INSERT INTO hosted_allocations VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    intent_id,
                    request_id,
                    operation_id,
                    receipt["merchant_code"],
                    provider_transaction_id,
                    tx,
                    receipt["amount_cents"],
                    "SYNTHETIC_ONLY",
                    now.isoformat(),
                ),
            )
            allocations = []
            for source, line_id, cents, payment_id in payments:
                amount = source["quantity"] * cents
                conn.execute(
                    "INSERT INTO hosted_allocation_sources VALUES(?,?,?,?,?,?,?,?)",
                    (
                        intent_id,
                        source["id"],
                        line_id,
                        payment_id,
                        source["quantity"],
                        cents,
                        amount,
                        _json(dict(source)),
                    ),
                )
                allocations.append(
                    dict(
                        source_transaction_item_id=source["id"],
                        line_id=line_id,
                        quantity=source["quantity"],
                        unit_price_cents=cents,
                        amount_cents=amount,
                    )
                )
            result = dict(
                status="allocated",
                synthetic_only=True,
                intent_id=intent_id,
                request_id=request_id,
                provider_transaction_id=provider_transaction_id,
                transaction_id=tx,
                amount_cents=receipt["amount_cents"],
                allocations=allocations,
            )
            corrections.receipt(conn, operation_id, "hosted-synthetic-allocate", payload, result, tx)
            self.fault("after-allocation-evidence", conn)
            for claim in request["claims"]:
                conn.execute(
                    "UPDATE order_lines SET quantity=0,updated_at=? WHERE id=?", (now.isoformat(), claim["id"])
                )
            reason = "Synthetic exact receipt allocated; original nonpayable history retained"
            history = dict(state="INVALIDATED", at=now.isoformat(), reason=reason, operation_id=operation_id)
            conn.execute("INSERT INTO local_payment_history VALUES(?,2,'INVALIDATED',?)", (request_id, _json(history)))
            conn.execute(
                "INSERT INTO local_payment_operations VALUES(?,?,?)",
                (
                    operation_id,
                    request_id,
                    _json(dict(version=1, action="invalidate", request_id=request_id, reason=reason)),
                ),
            )
            SQLitePaymentRequestStore._validated(conn)
            self.fault("after-allocation-release", conn)
            return result

    def reconcile_pending(self, *, owner, limit=100):
        """One bounded synthetic lookup tick; existing durable leases fence writers.

        Selection is read-only and oldest-observed-first across debt and top-up.
        No payment creation, allocation or funding occurs. UNKNOWN permits later
        read-only reconciliation, never creation retry or assumed payment failure.
        A lifecycle worker may invoke this method off-loop at a bounded interval.
        """
        _identity(owner)
        _integer(limit, 1, 100)
        now = self._now().isoformat()
        candidates = []
        with closing(self._connect()) as conn:
            for intents, events, leases in (
                ("hosted_provider_intents", "hosted_reconciliation_events", "hosted_reconciliation_leases"),
                ("hosted_topup_intents", "hosted_topup_events", "hosted_topup_leases"),
            ):
                if not conn.raw.execute("SELECT 1 FROM sqlite_master WHERE name=?", (intents,)).fetchone():
                    continue
                rows = conn.raw.execute(
                    f"""SELECT i.intent_id,e.at,l.epoch FROM {intents} i
                    JOIN {events} e ON e.intent_id=i.intent_id
                    AND e.sequence=(SELECT max(sequence) FROM {events} WHERE intent_id=i.intent_id)
                    JOIN {leases} l ON l.intent_id=i.intent_id
                    WHERE e.state NOT IN ('VERIFIED_HELD','INTERVENTION')
                    AND (l.active=0 OR l.expires_at<=?)
                    ORDER BY l.epoch,e.at,i.intent_id LIMIT ?""",
                    (now, limit),
                ).fetchall()
                candidates.extend((row["epoch"], row["at"], row["intent_id"]) for row in rows)
        result = dict(processed=0, verified=0, unknown=0, intervention=0, failed=0)
        for _, _, intent_id in sorted(candidates)[:limit]:
            result["processed"] += 1
            try:
                view = self.reconcile(intent_id, owner=owner)
                state = view["state"]
                if state == "VERIFIED_HELD":
                    result["verified"] += 1
                elif state == "INTERVENTION":
                    result["intervention"] += 1
                else:
                    result["unknown"] += 1
            except Exception:
                # Isolate one malformed intent without persisting exception text,
                # provider data or granting any financial/creation permission.
                result["failed"] += 1
                try:
                    self._record_tick_failure(intent_id, owner)
                except Exception:
                    # A damaged DB/intent cannot authorize bypassing its fence.
                    # Keep the original failure isolated; repair is external.
                    pass
        return result

    def _record_tick_failure(self, intent_id, owner):
        """Advance scheduling evidence only; retain every financial hold.

        An exception before lease acquisition must not permanently monopolize
        the oldest-candidate prefix. Existing fenced UNKNOWN evidence records a
        bounded failed observation without exception text, provider I/O or new
        financial permission. Active owners and terminal evidence are untouched.
        """
        now = self._now()
        with closing(self._connect(intent_id)) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            # Failure isolation cannot authorize appending to malformed history
            # or writing timestamps earlier than the last completed observation.
            # Reuse the authoritative identity/history/fence validation before
            # making any scheduling-only write under this same reserved lock.
            view = self._read(conn, intent_id, now)
            lease = view["lease"]
            if view["receipt"] or view["state"] == "INTERVENTION":
                return
            if lease["active"] and now < datetime.fromisoformat(lease["expires_at"]):
                return
            if now < datetime.fromisoformat(lease["acquired_at"]):
                return
            epoch = lease["epoch"] + 1
            conn.execute(
                "UPDATE hosted_reconciliation_leases SET epoch=?,owner=?,acquired_at=?,expires_at=?,active=1 WHERE intent_id=?",
                (epoch, owner, now.isoformat(), (now + timedelta(seconds=60)).isoformat(), intent_id),
            )
            self._event(conn, intent_id, epoch, "LEASED", now)
            conn.execute("UPDATE hosted_reconciliation_leases SET active=0 WHERE intent_id=?", (intent_id,))
            self._event(conn, intent_id, epoch, "UNKNOWN", now)

    def read(self, intent_id):
        _identity(intent_id)
        with closing(self._connect(intent_id)) as conn:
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
        with closing(self._connect(intent_id)) as conn, conn:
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
        with closing(self._connect(intent_id)) as conn, conn:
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
                other = "hosted_verified_receipts" if conn.topup else "hosted_topup_receipts"
                if conn.raw.execute("SELECT 1 FROM sqlite_master WHERE name=?", (other,)).fetchone():
                    collision = (
                        collision
                        or conn.raw.execute(
                            f"SELECT intent_id FROM {other} WHERE merchant_code=? AND transaction_id=?",
                            (receipt.merchant_code, receipt.transaction_id),
                        ).fetchone()
                    )
                if collision:
                    state = "INTERVENTION"
                else:
                    drift = False
                    if not conn.topup:
                        request = SQLitePaymentRequestStore._validated(conn)[intent["request_id"]]
                        source = SQLitePaymentRequestStore._view(conn, request, now)
                        partial = any(
                            conn.execute(
                                "SELECT 1 FROM credit_allocations WHERE original_order_line_id=?", (c["id"],)
                            ).fetchone()
                            for c in request["claims"]
                        )
                        drift = (
                            source["claim_drift"] or source["expired"] or source["local_state"] != "ACTIVE" or partial
                        )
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
