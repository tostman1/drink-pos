"""DP-044 durable MANUAL_NO_LINK previews and synthetic delivery, no SMTP capability.

Service callers must authorize private access. No contact value/message is persisted
here or returned. Fingerprints are domain-separated SHA256, not anonymization or
authentication. The fixed 24h cooldown is a conservative SYNTHETIC technical guard,
not an approved live resend policy. UNKNOWN holds the member without an override.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from contextlib import closing, nullcontext
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from app.services.member_contacts import normalize_email
    from app.services.reminder_rules import disabled_default_record, evaluate_rule, parse_rule_record
    from app.services.payment_request_store import MAX_CENTS, SOURCE_KEYS, _integer, _json, _moment, _price, _text
except ImportError:
    from services.member_contacts import normalize_email
    from services.reminder_rules import disabled_default_record, evaluate_rule, parse_rule_record
    from services.payment_request_store import MAX_CENTS, SOURCE_KEYS, _integer, _json, _moment, _price, _text

MODE = "MANUAL_NO_LINK"
STATUSES = {"SIMULATED_SUCCESS", "SIMULATED_FAILURE", "UNKNOWN"}
COOLDOWN_SECONDS = 86400


class ReminderConflict(ValueError):
    """Stale revision or changed operation intent."""


def _intervention_digest(source_preview_id, member_id, identity, reason):
    return hashlib.sha256(
        (f"drink-pos:reminder-intervention:v1\0{source_preview_id}\0{member_id}\0{identity}\0{reason}").encode("utf-8")
    ).hexdigest()


class _InterventionContext:
    """Private UNKNOWN-exemption token for one active intervention transaction.

    The token fields alone are NOT provenance: a freely constructed valid
    token must never be honored. Only intentional_resend establishes a token
    for its own connection in the module-level active registry (and only for
    the duration of that transaction), and confirm accepts the exemption only
    for that exact registered connection. Every field is additionally
    re-validated against persisted evidence in the same transaction; ordinary
    service calls cannot establish or reuse a token to bypass the audit
    contract.
    """

    __slots__ = ("source_preview_id", "member_id", "identity", "reason", "token")

    def __init__(self, *, source_preview_id, member_id, identity, reason):
        self.source_preview_id = source_preview_id
        self.member_id = member_id
        self.identity = identity
        self.reason = reason
        self.token = _intervention_digest(source_preview_id, member_id, identity, reason)

    def verify(self):
        return self.token == _intervention_digest(self.source_preview_id, self.member_id, self.identity, self.reason)


# Active provenance registry: id(conn) -> (conn, context). The strong conn
# reference pins the identity while registered; registration is scoped to one
# intentional_resend transaction via try/finally. No arbitrary connection
# attributes are used.
_ACTIVE_INTERVENTIONS = {}
_ACTIVE_INTERVENTIONS_LOCK = threading.Lock()


def _register_intervention(conn, context):
    with _ACTIVE_INTERVENTIONS_LOCK:
        _ACTIVE_INTERVENTIONS[id(conn)] = (conn, context)


def _unregister_intervention(conn):
    with _ACTIVE_INTERVENTIONS_LOCK:
        entry = _ACTIVE_INTERVENTIONS.get(id(conn))
        if entry is not None and entry[0] is conn:
            del _ACTIVE_INTERVENTIONS[id(conn)]


def _lookup_intervention(conn):
    with _ACTIVE_INTERVENTIONS_LOCK:
        entry = _ACTIVE_INTERVENTIONS.get(id(conn))
        if entry is not None and entry[0] is conn:
            return entry[1]
    return None


def default_configuration():
    # No owner-approved threshold/time interval is inferred. Inactive nullable
    # settings require explicit values before activation; no environment overlay.
    return dict(
        schema_version=1,
        revision=0,
        dispatch_mode="approval",
        scheduling_enabled=False,
        direct_dispatch_enabled=False,
        cooldown_seconds=None,
        schedule_interval_seconds=None,
        schedule_timezone="UTC",
        rule_mode="simple",
        rule=disabled_default_record(),
    )


def _configuration_values(record):
    expected = set(default_configuration()) - {"revision"}
    if (
        type(record) is not dict
        or set(record) != expected
        or type(record["schema_version"]) is not int
        or record["schema_version"] != 1
    ):
        raise ValueError("Invalid versioned reminder configuration")
    if record["dispatch_mode"] not in ("approval", "direct") or record["rule_mode"] not in ("simple", "advanced"):
        raise ValueError("Invalid dispatch or rule mode")
    for key in ("scheduling_enabled", "direct_dispatch_enabled"):
        if type(record[key]) is not bool:
            raise ValueError("Explicit boolean required")
    for key, low, high in (("cooldown_seconds", 60, 31536000), ("schedule_interval_seconds", 60, 2592000)):
        if record[key] is not None:
            _integer(record[key], low, high)
    # UTC is portable without installing an external timezone database. This
    # fixed-interval scheduler never infers local wall-clock/DST schedule policy.
    if record["schedule_timezone"] != "UTC":
        raise ValueError("Only explicit UTC interval scheduling supported")
    rule = parse_rule_record(record["rule"])
    if record["rule_mode"] == "simple" and rule.root.is_group:
        raise ValueError("Simple mode requires one numeric condition")
    if record["direct_dispatch_enabled"] and record["dispatch_mode"] != "direct":
        raise ValueError("Direct activation requires direct mode")
    if record["scheduling_enabled"] or record["direct_dispatch_enabled"]:
        if record["cooldown_seconds"] is None or not rule.enabled:
            raise ValueError("Activation requires explicit cooldown and enabled rule")
    if record["scheduling_enabled"] and record["schedule_interval_seconds"] is None:
        raise ValueError("Scheduling requires explicit interval")
    return json.loads(_json(record))


def _fingerprint(email):
    return hashlib.sha256(("drink-pos:reminder-contact:v1\0" + email).encode("utf-8")).hexdigest()


def _timestamp(value):
    moment = _moment(datetime.fromisoformat(value))
    if moment.isoformat() != value:
        raise ValueError("Noncanonical reminder timestamp")
    return moment


class SQLiteReminderStore:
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
    def _config(conn):
        current = default_configuration()
        for row in conn.execute("SELECT * FROM reminder_policy_events ORDER BY revision"):
            event = json.loads(row["payload"])
            values = _configuration_values(event["values"])
            if row["revision"] != current["revision"] + 1 or event["expected_revision"] != current["revision"]:
                raise ValueError("Invalid policy revision history")
            if (
                row["operation_id"] != event["operation_id"]
                or event["action"] != "configure"
                or event["actor"] != "admin-pin"
            ):
                raise ValueError("Invalid policy identity")
            _text(event["reason"])
            _timestamp(event["at"])
            current = dict(values, revision=row["revision"])
        return current

    @staticmethod
    def _config_view(current):
        return dict(
            current,
            rule_description=parse_rule_record(current["rule"]).description,
            synthetic=True,
            capability="SYNTHETIC_NO_LINK",
            live_delivery_ready=False,
            live_readiness=dict(
                ready=False,
                sending_enabled=False,
                blockers=[
                    dict(code="PROTECTED_SMTP_SECRETS", message="Geschützte serverseitige SMTP-Zugangsdaten fehlen."),
                    dict(
                        code="INDEPENDENT_SECRET_RECOVERY",
                        message="Unabhängige sichere Schlüsselwiederherstellung fehlt.",
                    ),
                    dict(code="LEGAL_SENDING_VALIDATION", message="Rechtliche Freigabe für echten Versand fehlt."),
                    dict(code="LIVE_ACCEPTANCE", message="Separat freigegebene SMTP-Betriebsabnahme fehlt."),
                ],
            ),
            retention_months_after_settlement=12,
            retention_deletion_enabled=False,
            effective_cooldown_seconds=current["cooldown_seconds"],
            payment_link=None,
        )

    def configuration(self):
        with closing(self._connect()) as conn:
            return self._config_view(self._config(conn))

    def configure(self, *, operation_id, expected_revision, confirmed, reason, values):
        _text(operation_id)
        _text(reason)
        _integer(expected_revision, 0, 2147483647)
        if confirmed is not True:
            raise ValueError("Explicit configuration confirmation required")
        values = _configuration_values(values)
        inputs = dict(
            action="configure",
            operation_id=operation_id,
            expected_revision=expected_revision,
            reason=reason,
            values=values,
            actor="admin-pin",
        )
        with closing(self._connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            current = self._config(conn)
            old = conn.execute("SELECT * FROM reminder_policy_events WHERE operation_id=?", (operation_id,)).fetchone()
            if old:
                event = json.loads(old["payload"])
                if {k: event[k] for k in inputs} != inputs:
                    raise ReminderConflict("Configuration operation conflict")
                return self._config_view(dict(event["values"], revision=old["revision"]))
            if current["revision"] != expected_revision:
                raise ReminderConflict("Stale reminder configuration")
            event = dict(inputs, at=_moment(self.clock()).isoformat())
            conn.execute(
                "INSERT INTO reminder_policy_events VALUES(?,?,?)", (expected_revision + 1, operation_id, _json(event))
            )
            self.fault("before-commit", conn)
            return self._config_view(dict(values, revision=expected_revision + 1))

    @staticmethod
    def _permission(conn, member):
        current = dict(
            member_id=member, revision=0, status="missing", purpose="reminder", legal_basis=None, evidence=None
        )
        for row in conn.execute(
            "SELECT * FROM reminder_permission_events WHERE member_id=? ORDER BY revision", (member,)
        ):
            event = json.loads(row["payload"])
            if (
                event["member_id"] != member
                or event["operation_id"] != row["operation_id"]
                or event["action"] != "permission"
            ):
                raise ValueError("Invalid permission identity")
            if event["expected_revision"] != current["revision"] or event["actor"] != "admin-pin":
                raise ValueError("Invalid permission revision")
            if event["purpose"] != "reminder" or event["status"] not in ("approved", "revoked"):
                raise ValueError("Invalid permission policy")
            for key in ("legal_basis", "evidence", "reason"):
                _text(event[key])
            _timestamp(event["at"])
            current = dict(
                member_id=member,
                revision=row["revision"],
                status=event["status"],
                purpose=event["purpose"],
                legal_basis=event["legal_basis"],
                evidence=event["evidence"],
            )
        return current

    def permission(self, member_id):
        _integer(member_id, 1, 2147483647)
        with closing(self._connect()) as conn:
            if not conn.execute("SELECT 1 FROM people WHERE id=?", (member_id,)).fetchone():
                raise ValueError("Unknown member")
            return self._permission(conn, member_id)

    def set_permission(
        self, *, operation_id, member_id, expected_revision, confirmed, reason, status, purpose, legal_basis, evidence
    ):
        for value in (operation_id, reason, legal_basis, evidence):
            _text(value)
            # Minimal coded/reference evidence, not contact values or secrets.
            if "@" in value or "://" in value:
                raise ValueError("Contact values and links forbidden in permission evidence")
        _integer(member_id, 1, 2147483647)
        _integer(expected_revision, 0, 2147483647)
        if confirmed is not True or status not in ("approved", "revoked") or purpose != "reminder":
            raise ValueError("Explicit purpose permission confirmation required")
        inputs = dict(
            action="permission",
            operation_id=operation_id,
            member_id=member_id,
            expected_revision=expected_revision,
            reason=reason,
            status=status,
            purpose=purpose,
            legal_basis=legal_basis,
            evidence=evidence,
            actor="admin-pin",
        )
        with closing(self._connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            if not conn.execute("SELECT 1 FROM people WHERE id=?", (member_id,)).fetchone():
                raise ValueError("Unknown member")
            current = self._permission(conn, member_id)
            old = conn.execute(
                "SELECT * FROM reminder_permission_events WHERE operation_id=?", (operation_id,)
            ).fetchone()
            if old:
                event = json.loads(old["payload"])
                if {k: event[k] for k in inputs} != inputs:
                    raise ReminderConflict("Permission operation conflict")
                return dict(
                    member_id=member_id,
                    revision=old["revision"],
                    status=status,
                    purpose=purpose,
                    legal_basis=legal_basis,
                    evidence=evidence,
                )
            if expected_revision != current["revision"]:
                raise ReminderConflict("Stale reminder permission")
            revision = conn.execute("SELECT COALESCE(MAX(revision),0)+1 FROM reminder_permission_events").fetchone()[0]
            conn.execute(
                "INSERT INTO reminder_permission_events VALUES(?,?,?,?)",
                (revision, member_id, operation_id, _json(dict(inputs, at=_moment(self.clock()).isoformat()))),
            )
            self.fault("before-commit", conn)
            return dict(
                member_id=member_id,
                revision=revision,
                status=status,
                purpose=purpose,
                legal_basis=legal_basis,
                evidence=evidence,
            )

    def _policy_snapshot(self, conn, member, config, now, exempt_preview_id=None):
        snapshot = self._snapshot(conn, member)
        permission = self._permission(conn, member)
        # Only outstanding amount has a proven authoritative source here. Payment
        # age/overdue policy has no complete evidence and intentionally fails closed.
        rule = evaluate_rule(parse_rule_record(config["rule"]), {"outstanding_cents": snapshot["amount_cents"]})
        try:
            from app.services.payment_request_store import SQLitePaymentRequestStore
        except ImportError:
            from services.payment_request_store import SQLitePaymentRequestStore
        requests = SQLitePaymentRequestStore._validated(conn)
        claims = [r for r in requests.values() if r["inputs"]["member_id"] == member]
        provider_hold = any(r["history"][-1]["state"] == "ACTIVE" for r in claims)
        # Hosted evidence may remain unresolved after its local reservation was
        # invalidated. Neither that release nor a synthetic lookup proves payment.
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if {"hosted_creation_attempts", "hosted_allocations"} <= tables:
            provider_hold = provider_hold or bool(
                conn.execute(
                    "SELECT 1 FROM hosted_creation_attempts c JOIN local_payment_requests r ON r.request_id=c.request_id "
                    "WHERE r.member_id=? AND NOT EXISTS(SELECT 1 FROM hosted_allocations a WHERE a.intent_id=c.operation_id)",
                    (member,),
                ).fetchone()
            )
        if {"hosted_provider_intents", "hosted_allocations"} <= tables:
            provider_hold = provider_hold or bool(
                conn.execute(
                    "SELECT 1 FROM hosted_provider_intents i JOIN local_payment_requests r ON r.request_id=i.request_id "
                    "WHERE r.member_id=? AND NOT EXISTS(SELECT 1 FROM hosted_allocations a WHERE a.intent_id=i.intent_id)",
                    (member,),
                ).fetchone()
            )
        if {"hosted_topup_intents", "hosted_topup_fundings"} <= tables:
            provider_hold = provider_hold or bool(
                conn.execute(
                    "SELECT 1 FROM hosted_topup_intents i WHERE i.member_id=? "
                    "AND NOT EXISTS(SELECT 1 FROM hosted_topup_fundings f WHERE f.intent_id=i.intent_id)",
                    (member,),
                ).fetchone()
            )
        if conn.execute("SELECT 1 FROM sqlite_master WHERE name='payment_sessions'").fetchone():
            # Retained unresolved sessions are a conservative hold. Never infer
            # provider success from a reminder's synthetic outcome.
            provider_hold = provider_hold or bool(
                conn.execute(
                    "SELECT 1 FROM payment_sessions WHERE person_id=? AND status NOT IN ('SUCCESS','FAILED','CANCELLED')",
                    (member,),
                ).fetchone()
            )
        attempts = conn.execute(
            "SELECT preview_id,payload FROM reminder_attempts WHERE member_id=?", (member,)
        ).fetchall()
        cooldown = config["cooldown_seconds"]
        unknown = any(a[0] != exempt_preview_id and json.loads(a[1])["status"] == "UNKNOWN" for a in attempts)
        cooling = any(
            cooldown is not None and now < _timestamp(json.loads(a[1])["at"]) + timedelta(seconds=cooldown)
            for a in attempts
        )
        code = snapshot["eligibility"]
        if code == "ELIGIBLE":
            if permission["status"] != "approved":
                code = "MISSING_PERMISSION"
            elif provider_hold:
                code = "PROVIDER_HOLD"
            elif unknown:
                code = "UNKNOWN_HOLD"
            elif cooldown is None:
                code = "COOLDOWN_UNCONFIGURED"
            elif cooling:
                code = "COOLDOWN"
            elif not rule.eligible:
                code = "RULE_" + rule.code.upper()
        return dict(
            snapshot=snapshot,
            permission_revision=permission["revision"],
            rule_result=rule.code,
            eligibility=code,
            request_revision=hashlib.sha256(_json(claims).encode()).hexdigest(),
            provider_hold=provider_hold,
        )

    @staticmethod
    def _snapshot(conn, member):
        if conn.execute("SELECT id FROM people WHERE id=?", (member,)).fetchone() is None:
            raise ValueError("Unknown reminder member")
        row = conn.execute("SELECT email FROM member_contacts WHERE person_id=?", (member,)).fetchone()
        eligibility = "ELIGIBLE"
        fingerprint = None
        try:
            email = normalize_email(row[0] if row else None)
            if email is None:
                eligibility = "MISSING_CONTACT"
            else:
                fingerprint = _fingerprint(email)
        except ValueError:
            eligibility = "INVALID_CONTACT"
        claims = []
        # Ordinary member debt only; named event lines, event_open tally, credit and
        # payment requests are NOT alternative debt sources. event_open is merely
        # one frozen source column, not a selection predicate.
        for row in conn.execute("SELECT * FROM order_lines WHERE person_id=? AND quantity>0 ORDER BY id", (member,)):
            claim = dict(row)
            if set(claim) != SOURCE_KEYS:
                raise ValueError("Unsupported reminder debt schema")
            _integer(claim["id"], 1, 2147483647)
            _integer(claim["quantity"], 1, MAX_CENTS)
            _price(claim["unit_price_eur"])
            if conn.execute("SELECT 1 FROM sqlite_master WHERE name='credit_allocations'").fetchone():
                allocated = conn.execute(
                    "SELECT COALESCE(SUM(amount_cents),0) FROM credit_allocations WHERE original_order_line_id=?",
                    (row["id"],),
                ).fetchone()[0]
                if allocated:
                    _integer(allocated, 0, claim["quantity"] * _price(claim["unit_price_eur"]))
                    claim["credit_settled_cents"] = allocated
            claims.append(claim)
            if len(claims) > 1000:
                raise ValueError("Reminder debt exceeds bounded snapshot")
        amount = sum(c["quantity"] * _price(c["unit_price_eur"]) - c.get("credit_settled_cents", 0) for c in claims)
        _integer(amount, 0, MAX_CENTS)
        if amount == 0 and eligibility == "ELIGIBLE":
            eligibility = "NO_DEBT"
        return dict(
            member_id=member,
            contact_fingerprint=fingerprint,
            claims=claims,
            amount_cents=amount,
            currency="EUR",
            eligibility=eligibility,
        )

    def propose(self, *, operation_id, member_ids, _conn=None):
        """Policy-bound private preview, retaining the frozen v9 source snapshot."""
        with (
            closing(self._connect()) if _conn is None else nullcontext(_conn) as conn,
            conn if _conn is None else nullcontext(),
        ):
            if _conn is None:
                conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute("SELECT 1 FROM reminder_previews WHERE preview_id=?", (operation_id,)).fetchone()
            bound = conn.execute(
                "SELECT 1 FROM reminder_proposal_metadata WHERE preview_id=?", (operation_id,)
            ).fetchone()
            if existing and not bound:
                raise ReminderConflict("Manual preview identity cannot become a policy proposal")
            self.preview(operation_id=operation_id, member_ids=member_ids, mode=MODE, _conn=conn)
            row = conn.execute(
                "SELECT payload FROM reminder_proposal_metadata WHERE preview_id=?", (operation_id,)
            ).fetchone()
            if not row:
                config = self._config(conn)
                members = sorted(member_ids)
                metadata = dict(
                    configuration=config,
                    member_ids=members,
                    evidence=[self._policy_snapshot(conn, m, config, _moment(self.clock())) for m in members],
                )
                conn.execute("INSERT INTO reminder_proposal_metadata VALUES(?,?)", (operation_id, _json(metadata)))
            previews = self._validated(conn)
            self.fault("before-commit", conn)
            return self._view(previews[operation_id])

    def schedule(self):
        """Run one durable UTC interval slot; deterministic synthetic transport only."""
        with closing(self._connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            config = self._config(conn)
            if not config["scheduling_enabled"]:
                return dict(scheduled=False, proposals=[])
            now = _moment(self.clock())
            slot = int(now.timestamp()) // config["schedule_interval_seconds"]
            key = f"reminder-slot:{config['revision']}:{slot}"
            previous = conn.execute("SELECT payload FROM reminder_schedule_slots WHERE slot_key=?", (key,)).fetchone()
            if previous:
                return json.loads(previous[0])
            members = [
                r[0]
                for r in conn.execute(
                    "SELECT DISTINCT person_id FROM order_lines WHERE quantity>0 ORDER BY person_id LIMIT 1001"
                )
            ]
            if len(members) > 1000:
                raise ValueError("Schedule exceeds bounded membership")
            proposals = [
                self.propose(operation_id=f"{key}:{i // 100}", member_ids=members[i : i + 100], _conn=conn)
                for i in range(0, len(members), 100)
            ]
            direct = config["dispatch_mode"] == "direct" and config["direct_dispatch_enabled"]
            eligible_ids = [
                p["preview_id"] for p in proposals if any(r["eligibility"] == "ELIGIBLE" for r in p["recipients"])
            ]
            if direct and eligible_ids:
                dispatched = self.dispatch_batch(
                    preview_ids=eligible_ids, operation_id=f"direct:{key}", confirmed=True, _conn=conn
                )
                updates = {p["preview_id"]: p for p in dispatched}
                proposals = [updates.get(p["preview_id"], p) for p in proposals]
            result = dict(
                scheduled=True,
                proposals=proposals,
                dispatch_mode=config["dispatch_mode"],
                direct_dispatch_held=config["dispatch_mode"] == "direct" and not direct,
                real_delivery=False,
            )
            conn.execute("INSERT INTO reminder_schedule_slots VALUES(?,?)", (key, _json(result)))
            self.fault("before-commit", conn)
            return result

    def list_proposals(self):
        """Private bounded policy proposal list for administrator approval."""
        with closing(self._connect()) as conn:
            conn.execute("BEGIN")
            previews = self._validated(conn)
            return [self._view(p) for p in list(previews.values())[-100:] if p.get("policy_metadata")]

    def dispatch_batch(self, *, preview_ids, operation_id, confirmed, outcome="SIMULATED_SUCCESS", _conn=None):
        """Atomic selected batch intent and deterministic synthetic outcomes; never an SMTP adapter.

        Batch receipts use the existing immutable slot evidence table with a
        separate namespace. Replays return the original outcome, including UNKNOWN.
        No external side effect occurs, so all intent/outcome writes commit together.
        """
        _text(operation_id)
        if confirmed is not True or type(outcome) is not str or outcome not in STATUSES:
            raise ValueError("Explicit synthetic batch approval required")
        if not isinstance(preview_ids, list) or not 1 <= len(preview_ids) <= 100:
            raise ValueError("Bounded selected proposals required")
        for identity in preview_ids:
            _text(identity)
        if len(set(preview_ids)) != len(preview_ids):
            raise ValueError("Duplicate selected proposal")
        inputs = dict(preview_ids=sorted(preview_ids), outcome=outcome)
        key = "synthetic-batch:" + hashlib.sha256(operation_id.encode()).hexdigest()
        with (
            closing(self._connect()) if _conn is None else nullcontext(_conn) as conn,
            conn if _conn is None else nullcontext(),
        ):
            if _conn is None:
                conn.execute("BEGIN IMMEDIATE")
            previous = conn.execute("SELECT payload FROM reminder_schedule_slots WHERE slot_key=?", (key,)).fetchone()
            if previous:
                receipt = json.loads(previous[0])
                if type(receipt) is not dict or set(receipt) != {"inputs", "results"} or receipt["inputs"] != inputs:
                    raise ReminderConflict("Synthetic batch identity conflict")
                current = self._validated(conn)
                if receipt["results"] != [self._view(current[p]) for p in inputs["preview_ids"]]:
                    raise ReminderConflict("Malformed synthetic batch receipt")
                return receipt["results"]
            previews = self._validated(conn)
            results = []
            for index, identity in enumerate(inputs["preview_ids"]):
                p = previews.get(identity)
                if p is None or not p.get("policy_metadata"):
                    raise ValueError("Policy proposal required")
                view = self._view(p)
                outcomes = {r["member_id"]: outcome for r in view["recipients"] if r["eligibility"] == "ELIGIBLE"}
                results.append(
                    self.confirm(
                        preview_id=identity,
                        operation_id=f"batch:{hashlib.sha256(operation_id.encode()).hexdigest()}:{index}",
                        confirmed=True,
                        synthetic_outcomes=outcomes,
                        _conn=conn,
                    )
                )
            conn.execute(
                "INSERT INTO reminder_schedule_slots VALUES(?,?)", (key, _json(dict(inputs=inputs, results=results)))
            )
            self.fault("before-commit", conn)
            return results

    def preview(self, *, operation_id, member_ids, mode, _conn=None):
        _text(operation_id)
        if mode != MODE:
            raise ValueError("Explicit manual no-link mode required")
        if not isinstance(member_ids, (tuple, list)) or not 1 <= len(member_ids) <= 100:
            raise ValueError("Explicit 1..100 reminder members required")
        for member in member_ids:
            _integer(member, 1, 2147483647)
        if len(set(member_ids)) != len(member_ids):
            raise ValueError("Duplicate reminder member")
        inputs = dict(version=1, mode=MODE, member_ids=sorted(member_ids))
        now = _moment(self.clock())
        with (
            closing(self._connect()) if _conn is None else nullcontext(_conn) as conn,
            conn if _conn is None else nullcontext(),
        ):
            if _conn is None:
                conn.execute("BEGIN IMMEDIATE")
            previews = self._validated(conn)
            if conn.execute("SELECT 1 FROM reminder_confirmations WHERE operation_id=?", (operation_id,)).fetchone():
                raise ValueError("Reminder operation identity conflict")
            if operation_id in previews:
                if previews[operation_id]["inputs"] != inputs:
                    raise ValueError("Reminder preview payload conflict")
                return self._view(previews[operation_id])
            preview = dict(
                preview_id=operation_id,
                inputs=inputs,
                created_at=now.isoformat(),
                recipients=[self._snapshot(conn, m) for m in inputs["member_ids"]],
            )
            conn.execute("INSERT INTO reminder_previews VALUES(?,?)", (operation_id, _json(preview)))
            for recipient in preview["recipients"]:
                conn.execute(
                    "INSERT INTO reminder_recipients VALUES(?,?,?)",
                    (operation_id, recipient["member_id"], _json(recipient)),
                )
            self.fault("after-preview", conn)
            preview["confirmation"] = None
            preview["attempts"] = []
            self.fault("before-commit", conn)
            return self._view(preview)

    @staticmethod
    def _intervention_context_valid(conn, context, previews, preview, synthetic_outcomes, operation_id, now):
        """Re-validate an active exemption against persisted evidence.

        The caller is responsible for provenance (the context must be the one
        registered for this exact connection by intentional_resend). Here the
        exemption is additionally bound to the deterministic single-member
        policy preview created by that intervention, whose source policy
        preview still carries the member's UNKNOWN attempt. Every field is
        checked before any write; anything else fails closed.
        """
        if type(context) is not _InterventionContext or not context.verify():
            return False
        if (
            type(context.source_preview_id) is not str
            or type(context.identity) is not str
            or type(context.reason) is not str
            or not context.reason.strip()
            or len(context.reason) > 128
            or "@" in context.reason
            or "://" in context.reason
            or context.identity != preview["preview_id"]
            or operation_id != context.identity + ":confirm"
            or preview["inputs"]["member_ids"] != [context.member_id]
            or context.member_id not in synthetic_outcomes
        ):
            return False
        try:
            _integer(context.member_id, 1, 2147483647)
            _text(context.source_preview_id)
        except ValueError:
            return False
        source = previews.get(context.source_preview_id)
        if source is None or not source.get("policy_metadata"):
            return False
        if not any(
            attempt["member_id"] == context.member_id and attempt["status"] == "UNKNOWN"
            for attempt in source["attempts"]
        ):
            return False
        key = (
            "synthetic-intervention:"
            + hashlib.sha256(f"{context.source_preview_id}:{context.member_id}".encode()).hexdigest()
        )
        row = conn.execute("SELECT payload FROM reminder_schedule_slots WHERE slot_key=?", (key,)).fetchone()
        if row is None:
            return False
        try:
            record = json.loads(row[0])
            inputs = record["inputs"]
            if type(record) is not dict or set(record) != {"inputs", "result"}:
                return False
            if type(inputs) is not dict or set(inputs) != {
                "operation_id",
                "preview_id",
                "member_id",
                "reason",
                "outcome",
            }:
                return False
            sealed = record["result"]
            at = sealed["attempts"][0]["at"]
            moment = _timestamp(at)
            if moment < _timestamp(preview["created_at"]) or moment > now:
                return False
            target = dict(preview)
            target["confirmation"] = dict(
                inputs=dict(
                    preview_id=context.identity,
                    operation_id=operation_id,
                    outcomes={str(m): synthetic_outcomes[m] for m in sorted(synthetic_outcomes)},
                ),
                at=at,
            )
            target["attempts"] = [
                dict(member_id=m, status=synthetic_outcomes[m], at=at) for m in sorted(synthetic_outcomes)
            ]
            if sealed != SQLiteReminderStore._view(target):
                return False
            return bool(preview.get("policy_metadata")) and (
                "resend:" + hashlib.sha256(inputs["operation_id"].encode()).hexdigest() == context.identity
                and inputs["preview_id"] == context.source_preview_id
                and inputs["member_id"] == context.member_id
                and inputs["reason"] == context.reason
                and synthetic_outcomes == {context.member_id: inputs["outcome"]}
                and record["result"]["preview_id"] == context.identity
            )
        except (KeyError, TypeError, ValueError, AttributeError, IndexError):
            return False

    def confirm(self, *, preview_id, operation_id, confirmed, synthetic_outcomes, _conn=None):
        for value in (preview_id, operation_id):
            _text(value)
        if confirmed is not True:
            raise ValueError("Explicit reminder confirmation required")
        if not isinstance(synthetic_outcomes, dict) or not 1 <= len(synthetic_outcomes) <= 100:
            raise ValueError("Explicit synthetic recipient outcomes required")
        for member, status in synthetic_outcomes.items():
            _integer(member, 1, 2147483647)
            if not isinstance(status, str) or status not in STATUSES:
                raise ValueError("Unsupported synthetic reminder result")
        inputs = dict(
            preview_id=preview_id,
            operation_id=operation_id,
            outcomes={str(m): synthetic_outcomes[m] for m in sorted(synthetic_outcomes)},
        )
        now = _moment(self.clock())
        with (
            closing(self._connect()) if _conn is None else nullcontext(_conn) as conn,
            conn if _conn is None else nullcontext(),
        ):
            if _conn is None:
                conn.execute("BEGIN IMMEDIATE")
            previews = self._validated(conn)
            preview = previews.get(preview_id)
            if preview is None:
                raise ValueError("Unknown reminder preview")
            previous = conn.execute(
                "SELECT preview_id FROM reminder_confirmations WHERE operation_id=?", (operation_id,)
            ).fetchone()
            if previous:
                if previous[0] != preview_id or preview["confirmation"]["inputs"] != inputs:
                    raise ValueError("Reminder confirmation payload conflict")
                return self._view(preview)
            if operation_id in previews or preview["confirmation"] is not None:
                raise ValueError("Reminder already confirmed or operation conflict; no resend")
            if now < _timestamp(preview["created_at"]):
                raise ValueError("Reminder clock regressed")
            # The exemption is provenance-gated: only the context registered
            # for this exact connection by intentional_resend is considered,
            # then re-validated against persisted evidence before any write.
            context = _lookup_intervention(conn) if _conn is not None else None
            if context is not None:
                if not self._intervention_context_valid(
                    conn, context, previews, preview, synthetic_outcomes, operation_id, now
                ):
                    raise ValueError("Invalid reminder intervention context; no override")
                key = (
                    "synthetic-intervention:"
                    + hashlib.sha256(f"{context.source_preview_id}:{context.member_id}".encode()).hexdigest()
                )
                sealed = json.loads(
                    conn.execute("SELECT payload FROM reminder_schedule_slots WHERE slot_key=?", (key,)).fetchone()[0]
                )
                # One sealed transaction timestamp, verified against the current
                # clock above, is shared by the audit and recipient attempt.
                now = _timestamp(sealed["result"]["attempts"][0]["at"])
                resend_source = context.source_preview_id
            else:
                resend_source = None
            metadata_row = conn.execute(
                "SELECT payload FROM reminder_proposal_metadata WHERE preview_id=?", (preview_id,)
            ).fetchone()
            cooldown = COOLDOWN_SECONDS
            if metadata_row:
                metadata = json.loads(metadata_row[0])
                config = self._config(conn)
                if metadata["configuration"] != config:
                    raise ReminderConflict("Configuration drift; create and confirm a NEW preview")
                actual = [self._policy_snapshot(conn, m, config, now, resend_source) for m in metadata["member_ids"]]
                if actual != metadata["evidence"]:
                    raise ReminderConflict("Permission/rule/request/cooldown drift; NEW preview required")
                cooldown = config["cooldown_seconds"]
            eligible = {r["member_id"] for r in preview["recipients"] if r["eligibility"] == "ELIGIBLE"}
            if metadata_row:
                eligible = {r["snapshot"]["member_id"] for r in actual if r["eligibility"] == "ELIGIBLE"}
            if set(synthetic_outcomes) != eligible:
                raise ValueError("Outcomes must match exact eligible preview members")
            for recipient in preview["recipients"]:
                if self._snapshot(conn, recipient["member_id"]) != recipient:
                    raise ValueError("Reminder debt/contact drift; create and confirm a NEW preview")
            for old in previews.values():
                for attempt in old["attempts"]:
                    if attempt["member_id"] in eligible and (
                        (attempt["status"] == "UNKNOWN" and old["preview_id"] != resend_source)
                        or now < _timestamp(attempt["at"]) + timedelta(seconds=cooldown)
                    ):
                        raise ValueError("Reminder UNKNOWN hold or synthetic cooldown; no override")
            confirmation = dict(inputs=inputs, at=now.isoformat())
            conn.execute(
                "INSERT INTO reminder_confirmations VALUES(?,?,?)", (preview_id, operation_id, _json(confirmation))
            )
            self.fault("after-intent", conn)
            attempts = []
            for member in sorted(eligible):
                # The only adapter is this deterministic synthetic mapping; there
                # is no injectable sender, SMTP import, address or message body.
                attempt = dict(member_id=member, status=synthetic_outcomes[member], at=now.isoformat())
                conn.execute(
                    "INSERT INTO reminder_attempts VALUES(?,?,?,?)",
                    (preview_id, member, attempt["status"], _json(attempt)),
                )
                attempts.append(attempt)
                self.fault("after-attempt", conn)
            preview["confirmation"] = confirmation
            preview["attempts"] = attempts
            self.fault("before-commit", conn)
            return self._view(preview)

    def intentional_resend(self, *, operation_id, preview_id, member_id, confirmed, reason, outcome):
        """One audited synthetic intervention per UNKNOWN; never releases its automatic hold."""
        _text(operation_id)
        _text(preview_id)
        _text(reason)
        # Minimal coded/referenced evidence, not contact values or secrets.
        if "@" in reason or "://" in reason:
            raise ValueError("Contact values and links forbidden in intervention reason")
        _integer(member_id, 1, 2147483647)
        if confirmed is not True or type(outcome) is not str or outcome not in STATUSES:
            raise ValueError("Explicit synthetic intervention required")
        inputs = dict(
            operation_id=operation_id, preview_id=preview_id, member_id=member_id, reason=reason, outcome=outcome
        )
        key = "synthetic-intervention:" + hashlib.sha256(f"{preview_id}:{member_id}".encode()).hexdigest()
        identity = "resend:" + hashlib.sha256(operation_id.encode()).hexdigest()
        with closing(self._connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            previous = conn.execute("SELECT payload FROM reminder_schedule_slots WHERE slot_key=?", (key,)).fetchone()
            previews = self._validated(conn)
            if previous:
                record = json.loads(previous[0])
                if type(record) is not dict or set(record) != {"inputs", "result"} or record["inputs"] != inputs:
                    raise ReminderConflict("Synthetic intervention identity conflict")
                if identity not in previews or self._view(previews[identity]) != record["result"]:
                    raise ValueError("Malformed intervention evidence")
                return record["result"]
            original = previews.get(preview_id)
            if (
                original is None
                or not original.get("policy_metadata")
                or not any(a["member_id"] == member_id and a["status"] == "UNKNOWN" for a in original["attempts"])
            ):
                raise ValueError("Policy UNKNOWN intervention required")
            now = _moment(self.clock())
            config = self._config(conn)
            evidence = self._policy_snapshot(conn, member_id, config, now, preview_id)
            if evidence["eligibility"] != "ELIGIBLE":
                raise ValueError("Current permission, debt, holds, rules and cooldown must permit intervention")
            self.preview(operation_id=identity, member_ids=[member_id], mode=MODE, _conn=conn)
            metadata = dict(configuration=config, member_ids=[member_id], evidence=[evidence])
            conn.execute("INSERT INTO reminder_proposal_metadata VALUES(?,?)", (identity, _json(metadata)))
            # Seal the audit relationship BEFORE allowing the UNKNOWN exemption.
            # This and the confirmation commit atomically; a failed dispatch rolls
            # back the audit too. Registry membership alone is never authorization.
            target = self._validated(conn)[identity]
            now = _moment(self.clock())
            if now < _timestamp(target["created_at"]):
                raise ValueError("Reminder clock regressed")
            target["confirmation"] = dict(
                inputs=dict(
                    preview_id=identity, operation_id=identity + ":confirm", outcomes={str(member_id): outcome}
                ),
                at=now.isoformat(),
            )
            target["attempts"] = [dict(member_id=member_id, status=outcome, at=now.isoformat())]
            expected_result = self._view(target)
            conn.execute(
                "INSERT INTO reminder_schedule_slots VALUES(?,?)",
                (key, _json(dict(inputs=inputs, result=expected_result))),
            )
            context = _InterventionContext(
                source_preview_id=preview_id, member_id=member_id, identity=identity, reason=reason
            )
            _register_intervention(conn, context)
            try:
                result = self.confirm(
                    preview_id=identity,
                    operation_id=identity + ":confirm",
                    confirmed=True,
                    synthetic_outcomes={member_id: outcome},
                    _conn=conn,
                )
            finally:
                _unregister_intervention(conn)
            if result != expected_result:
                raise ValueError("Intervention audit result mismatch")
            self.fault("before-commit", conn)
            return result

    def read(self, preview_id):
        _text(preview_id)
        with closing(self._connect()) as conn:
            conn.execute("BEGIN")
            previews = self._validated(conn)
            if preview_id not in previews:
                raise ValueError("Unknown reminder preview")
            return self._view(previews[preview_id])

    @staticmethod
    def _view(preview):
        # Financial snapshots are private admin data. Contact fingerprints and
        # all source detail remain server-only; no names/contact/message/link.
        result = dict(
            preview_id=preview["preview_id"],
            mode=MODE,
            automation_enabled=False,
            synthetic=True,
            real_delivery=False,
            cooldown_seconds=COOLDOWN_SECONDS,
            cooldown_policy="SYNTHETIC_TECHNICAL_ONLY",
            created_at=preview["created_at"],
            confirmed=preview["confirmation"] is not None,
            recipients=[
                {k: r[k] for k in ("member_id", "amount_cents", "currency", "eligibility")}
                for r in preview["recipients"]
            ],
            attempts=[dict(a) for a in preview["attempts"]],
        )
        metadata = preview.get("policy_metadata")
        if metadata:
            config = metadata["configuration"]
            codes = {r["snapshot"]["member_id"]: r["eligibility"] for r in metadata["evidence"]}
            for recipient in result["recipients"]:
                recipient["eligibility"] = codes[recipient["member_id"]]
            result.update(
                mode="POLICY_NO_LINK",
                cooldown_seconds=config["cooldown_seconds"],
                cooldown_policy="CONFIGURED",
                configuration_revision=config["revision"],
                dispatch_mode=config["dispatch_mode"],
            )
        return result

    @staticmethod
    def _validated(conn):
        result = {}
        try:
            if conn.execute("PRAGMA foreign_key_check").fetchall():
                raise ValueError("Invalid reminder ownership")
            for row in conn.execute("SELECT * FROM reminder_previews ORDER BY preview_id"):
                p = json.loads(row["payload"])
                if set(p) != {"preview_id", "inputs", "created_at", "recipients"}:
                    raise ValueError("Malformed reminder preview")
                _text(p["preview_id"])
                created = _timestamp(p["created_at"])
                inputs = p["inputs"]
                if set(inputs) != {"version", "mode", "member_ids"} or type(inputs["version"]) is not int:
                    raise ValueError("Malformed reminder inputs")
                if inputs["version"] != 1 or inputs["mode"] != MODE:
                    raise ValueError("Unsupported reminder domain")
                members = inputs["member_ids"]
                if not isinstance(members, list) or not 1 <= len(members) <= 100:
                    raise ValueError("Invalid reminder members")
                for m in members:
                    _integer(m, 1, 2147483647)
                if members != sorted(set(members)) or tuple(row) != (p["preview_id"], _json(p)):
                    raise ValueError("Reminder preview identity mismatch")
                if not isinstance(p["recipients"], list) or len(p["recipients"]) != len(members):
                    raise ValueError("Invalid reminder recipients")
                expected = []
                for member, r in zip(members, p["recipients"]):
                    if set(r) != {
                        "member_id",
                        "contact_fingerprint",
                        "claims",
                        "amount_cents",
                        "currency",
                        "eligibility",
                    }:
                        raise ValueError("Malformed reminder recipient")
                    _integer(r["member_id"], 1, 2147483647)
                    _integer(r["amount_cents"], 0, MAX_CENTS)
                    if r["member_id"] != member or r["currency"] != "EUR":
                        raise ValueError("Foreign reminder recipient")
                    f = r["contact_fingerprint"]
                    if f is not None and (
                        not isinstance(f, str) or len(f) != 64 or any(c not in "0123456789abcdef" for c in f)
                    ):
                        raise ValueError("Invalid reminder fingerprint")
                    if r["eligibility"] not in {"ELIGIBLE", "NO_DEBT", "MISSING_CONTACT", "INVALID_CONTACT"}:
                        raise ValueError("Invalid reminder eligibility")
                    if (f is None) != (r["eligibility"] in {"MISSING_CONTACT", "INVALID_CONTACT"}):
                        raise ValueError("Reminder contact eligibility mismatch")
                    claims = r["claims"]
                    if not isinstance(claims, list) or len(claims) > 1000:
                        raise ValueError("Invalid reminder claims")
                    ids, amount = [], 0
                    for c in claims:
                        if (
                            set(c) not in (SOURCE_KEYS, SOURCE_KEYS | {"credit_settled_cents"})
                            or c["person_id"] != member
                        ):
                            raise ValueError("Malformed reminder debt claim")
                        _integer(c["person_id"], 1, 2147483647)
                        _integer(c["id"], 1, 2147483647)
                        _integer(c["quantity"], 1, MAX_CENTS)
                        ids.append(c["id"])
                        gross = c["quantity"] * _price(c["unit_price_eur"])
                        settled = c.get("credit_settled_cents", 0)
                        _integer(settled, 0, gross)
                        amount += gross - settled
                    if ids != sorted(set(ids)) or amount != r["amount_cents"]:
                        raise ValueError("Reminder claim total mismatch")
                    if r["eligibility"] == "ELIGIBLE" and not amount or r["eligibility"] == "NO_DEBT" and amount:
                        raise ValueError("Reminder debt eligibility mismatch")
                    expected.append((p["preview_id"], member, _json(r)))
                actual = [
                    tuple(r)
                    for r in conn.execute(
                        "SELECT * FROM reminder_recipients WHERE preview_id=? ORDER BY member_id", (p["preview_id"],)
                    )
                ]
                if actual != expected:
                    raise ValueError("Reminder recipient evidence mismatch")
                metadata_row = conn.execute(
                    "SELECT payload FROM reminder_proposal_metadata WHERE preview_id=?", (p["preview_id"],)
                ).fetchone()
                metadata = None
                if metadata_row is not None:
                    metadata = json.loads(metadata_row[0])
                    # Presence of any metadata row is policy evidence; empty,
                    # null, list or unparseable payloads fail closed instead
                    # of silently downgrading the preview to a manual view.
                    if (
                        type(metadata) is not dict
                        or set(metadata) != {"configuration", "member_ids", "evidence"}
                        or metadata["member_ids"] != members
                    ):
                        raise ValueError("Invalid policy proposal identity")
                    values = dict(metadata["configuration"])
                    _integer(values.pop("revision"), 0, 2147483647)
                    _configuration_values(values)
                    if len(metadata["evidence"]) != len(members) or any(
                        e["snapshot"] != r for e, r in zip(metadata["evidence"], p["recipients"])
                    ):
                        raise ValueError("Invalid policy proposal source")
                    rule_codes = {"eligible", "not_eligible", "rule_disabled", "missing_evidence", "invalid_evidence"}
                    policy_codes = {
                        "ELIGIBLE",
                        "NO_DEBT",
                        "MISSING_CONTACT",
                        "INVALID_CONTACT",
                        "MISSING_PERMISSION",
                        "PROVIDER_HOLD",
                        "UNKNOWN_HOLD",
                        "COOLDOWN_UNCONFIGURED",
                        "COOLDOWN",
                    }
                    policy_codes.update("RULE_" + code.upper() for code in rule_codes)
                    for evidence in metadata["evidence"]:
                        if set(evidence) != {
                            "snapshot",
                            "permission_revision",
                            "rule_result",
                            "eligibility",
                            "request_revision",
                            "provider_hold",
                        }:
                            raise ValueError("Invalid policy evidence fields")
                        _integer(evidence["permission_revision"], 0, 2147483647)
                        digest = evidence["request_revision"]
                        if (
                            type(evidence["provider_hold"]) is not bool
                            or evidence["rule_result"] not in rule_codes
                            or evidence["eligibility"] not in policy_codes
                            or not isinstance(digest, str)
                            or len(digest) != 64
                            or any(c not in "0123456789abcdef" for c in digest)
                        ):
                            raise ValueError("Invalid policy evidence values")
                confirmation_row = conn.execute(
                    "SELECT * FROM reminder_confirmations WHERE preview_id=?", (p["preview_id"],)
                ).fetchone()
                attempts = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT * FROM reminder_attempts WHERE preview_id=? ORDER BY member_id", (p["preview_id"],)
                    )
                ]
                confirmation, validated_attempts = None, []
                if confirmation_row:
                    confirmation = json.loads(confirmation_row["payload"])
                    if set(confirmation) != {"inputs", "at"} or _timestamp(confirmation["at"]) < created:
                        raise ValueError("Invalid reminder confirmation")
                    ci = confirmation["inputs"]
                    if set(ci) != {"preview_id", "operation_id", "outcomes"}:
                        raise ValueError("Malformed reminder confirmation inputs")
                    _text(ci["operation_id"])
                    if (
                        ci["operation_id"] in result
                        or conn.execute(
                            "SELECT 1 FROM reminder_previews WHERE preview_id=?", (ci["operation_id"],)
                        ).fetchone()
                    ):
                        raise ValueError("Conflicting reminder operation identity")
                    if ci["preview_id"] != p["preview_id"] or tuple(confirmation_row) != (
                        p["preview_id"],
                        ci["operation_id"],
                        _json(confirmation),
                    ):
                        raise ValueError("Reminder confirmation identity mismatch")
                    eligible = [r["member_id"] for r in p["recipients"] if r["eligibility"] == "ELIGIBLE"]
                    if metadata is not None:
                        eligible = [
                            e["snapshot"]["member_id"] for e in metadata["evidence"] if e["eligibility"] == "ELIGIBLE"
                        ]
                    if (
                        not eligible
                        or not isinstance(ci["outcomes"], dict)
                        or set(ci["outcomes"]) != {str(m) for m in eligible}
                    ):
                        raise ValueError("Reminder outcome ownership mismatch")
                    if any(not isinstance(s, str) or s not in STATUSES for s in ci["outcomes"].values()):
                        raise ValueError("Invalid synthetic reminder outcome")
                    expected_attempts = []
                    for member in eligible:
                        a = dict(member_id=member, status=ci["outcomes"][str(member)], at=confirmation["at"])
                        expected_attempts.append(
                            dict(preview_id=p["preview_id"], member_id=member, status=a["status"], payload=_json(a))
                        )
                        validated_attempts.append(a)
                    if attempts != expected_attempts:
                        raise ValueError("Reminder attempt evidence mismatch")
                elif attempts:
                    raise ValueError("Unconfirmed reminder attempts")
                p["confirmation"], p["attempts"] = confirmation, validated_attempts
                if metadata is not None:
                    p["policy_metadata"] = metadata
                result[p["preview_id"]] = p
        except (KeyError, TypeError, json.JSONDecodeError, OverflowError) as exc:
            raise ValueError("Malformed persisted reminder evidence") from exc
        return result
