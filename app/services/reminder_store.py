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
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from app.services.member_contacts import normalize_email
    from app.services.payment_request_store import MAX_CENTS, SOURCE_KEYS, _integer, _json, _moment, _price, _text
except ImportError:
    from services.member_contacts import normalize_email
    from services.payment_request_store import MAX_CENTS, SOURCE_KEYS, _integer, _json, _moment, _price, _text

MODE = "MANUAL_NO_LINK"
STATUSES = {"SIMULATED_SUCCESS", "SIMULATED_FAILURE", "UNKNOWN"}
COOLDOWN_SECONDS = 86400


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
            claims.append(claim)
            if len(claims) > 1000:
                raise ValueError("Reminder debt exceeds bounded snapshot")
        amount = sum(c["quantity"] * _price(c["unit_price_eur"]) for c in claims)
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

    def preview(self, *, operation_id, member_ids, mode):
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
        with closing(self._connect()) as conn, conn:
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

    def confirm(self, *, preview_id, operation_id, confirmed, synthetic_outcomes):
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
        with closing(self._connect()) as conn, conn:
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
            eligible = {r["member_id"] for r in preview["recipients"] if r["eligibility"] == "ELIGIBLE"}
            if set(synthetic_outcomes) != eligible:
                raise ValueError("Outcomes must match exact eligible preview members")
            for recipient in preview["recipients"]:
                if self._snapshot(conn, recipient["member_id"]) != recipient:
                    raise ValueError("Reminder debt/contact drift; create and confirm a NEW preview")
            for old in previews.values():
                for attempt in old["attempts"]:
                    if attempt["member_id"] in eligible and (
                        attempt["status"] == "UNKNOWN"
                        or now < _timestamp(attempt["at"]) + timedelta(seconds=COOLDOWN_SECONDS)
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
        return dict(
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
                        if set(c) != SOURCE_KEYS or c["person_id"] != member:
                            raise ValueError("Malformed reminder debt claim")
                        _integer(c["person_id"], 1, 2147483647)
                        _integer(c["id"], 1, 2147483647)
                        _integer(c["quantity"], 1, MAX_CENTS)
                        ids.append(c["id"])
                        amount += c["quantity"] * _price(c["unit_price_eur"])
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
                result[p["preview_id"]] = p
        except (KeyError, TypeError, json.JSONDecodeError, OverflowError) as exc:
            raise ValueError("Malformed persisted reminder evidence") from exc
        return result
