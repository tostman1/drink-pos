"""Durable RL-08 store-only boundary. Never calls or verifies a provider.

The caller must supply independently verified definitive evidence; a typed
record does not establish provider authenticity or live authorization. Intent
must be committed before any future checkout. No caller transaction is accepted:
each mutation owns BEGIN IMMEDIATE and its durable commit on a separate connection.
Audit history is load_observations; load_evidence is the validated reconciliation
projection for pure policy. Reports/activation/live orchestration remain absent.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .payment_acceptance import (
    AcceptanceConfigIdentity,
    AcceptanceEvidence,
    AcceptanceKind,
    ObservedOutcome,
)


def _text(value, field):
    if not isinstance(value, str) or not value.strip() or len(value) > 128 or any(ord(c) < 32 for c in value):
        raise ValueError(f"Invalid {field}")
    return value


def _time(value):
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Aware timestamp required")
    if value > datetime.now(timezone.utc):
        raise ValueError("Future timestamp rejected")
    return value.astimezone(timezone.utc).isoformat()


def _receipt(value):
    if not isinstance(value, str) or len(value) > 128 or any(not 33 <= ord(c) <= 126 for c in value):
        raise ValueError("Receipt must be an exact visible ASCII identifier")
    return value


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


@dataclass(frozen=True)
class AcceptanceOperation:
    operation_id: str
    config: AcceptanceConfigIdentity
    kind: AcceptanceKind
    created_at: datetime
    synthetic: bool = False
    amount_cents: int = 100
    currency: str = "EUR"
    version: int = 1

    def to_record(self):
        _text(self.operation_id, "operation_id")
        if not isinstance(self.config, AcceptanceConfigIdentity) or not isinstance(self.kind, AcceptanceKind):
            raise ValueError("Typed acceptance identity/kind required")
        for field, value in vars(self.config).items():
            _text(value, field)
        if type(self.synthetic) is not bool or type(self.amount_cents) is not int or self.amount_cents != 100:
            raise ValueError("Acceptance requires fixed 100 cents and explicit synthetic boolean")
        if self.currency != "EUR" or type(self.version) is not int or self.version != 1:
            raise ValueError("Acceptance requires EUR, payload version 1")
        return dict(
            operation_id=self.operation_id,
            **vars(self.config),
            kind=self.kind.value,
            created_at=_time(self.created_at),
            synthetic=self.synthetic,
            amount_cents=self.amount_cents,
            currency=self.currency,
            version=self.version,
        )


class SQLiteAcceptanceStore:
    def __init__(self, database: Path, *, fault=None):
        self.database = Path(database).absolute()
        self.fault = fault or (lambda point, conn: None)

    def _connect(self):
        conn = sqlite3.connect(self.database.as_uri() + "?mode=rw", uri=True, timeout=5, isolation_level=None)
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def begin(self, operation: AcceptanceOperation) -> AcceptanceOperation:
        if not isinstance(operation, AcceptanceOperation):
            raise ValueError("Typed acceptance operation required")
        record = operation.to_record()
        payload = _json(record)
        with closing(self._connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            previous = conn.execute(
                "SELECT payload FROM acceptance_operations WHERE operation_id=?", (operation.operation_id,)
            ).fetchone()
            if previous:
                if previous[0] != payload:
                    raise ValueError("Acceptance operation payload conflict")
                return operation
            conn.execute(
                "INSERT INTO acceptance_operations VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    operation.operation_id,
                    1,
                    record["config_revision"],
                    record["provider"],
                    record["merchant_code"],
                    record["reader_id"],
                    record["kind"],
                    100,
                    "EUR",
                    int(operation.synthetic),
                    record["created_at"],
                    payload,
                ),
            )
            self.fault("after-operation", conn)
        return operation

    def save_evidence(self, evidence: AcceptanceEvidence) -> None:
        if not isinstance(evidence, AcceptanceEvidence):
            raise ValueError("Typed evidence required")
        key = hashlib.sha256(_json(evidence.to_record()).encode()).hexdigest()
        self.append_observation(key, evidence)

    def append_observation(self, observation_id: str, evidence: AcceptanceEvidence) -> None:
        _text(observation_id, "observation_id")
        if not isinstance(evidence, AcceptanceEvidence):
            raise ValueError("Typed evidence required")
        # Revalidate even forged/deserialized dataclasses; exact schema has no secret slots.
        evidence = AcceptanceEvidence.from_record(evidence.to_record())
        _time(evidence.observed_at)
        _receipt(evidence.provider_transaction_ref)
        payload = _json(dict(version=1, evidence=evidence.to_record()))
        with closing(self._connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            previous = conn.execute(
                "SELECT payload FROM acceptance_observations WHERE observation_id=?", (observation_id,)
            ).fetchone()
            if previous:
                if previous[0] != payload:
                    raise ValueError("Acceptance observation payload conflict")
                return
            row = conn.execute(
                "SELECT payload FROM acceptance_operations WHERE operation_id=?", (evidence.operation_id,)
            ).fetchone()
            if not row:
                raise ValueError("Acceptance intent must be committed before evidence")
            operation = json.loads(row[0])
            record = evidence.to_record()
            if any(
                operation[field] != record[field]
                for field in (
                    "operation_id",
                    "config_revision",
                    "provider",
                    "merchant_code",
                    "reader_id",
                    "kind",
                    "synthetic",
                    "currency",
                )
            ):
                raise ValueError("Acceptance evidence identity mismatch")
            if evidence.observed_at < datetime.fromisoformat(operation["created_at"]):
                raise ValueError("Evidence predates intent")
            if evidence.outcome is ObservedOutcome.SUCCESS and evidence.amount_cents != 100:
                raise ValueError("Acceptance verified amount mismatch")
            history = conn.execute(
                "SELECT payload FROM acceptance_observations WHERE operation_id=? ORDER BY sequence",
                (evidence.operation_id,),
            ).fetchall()
            for prior in history:
                old = self._decode(prior[0])
                if evidence.observed_at < old.observed_at:
                    raise ValueError("Reconciliation timestamp regressed")
                if old.provider_transaction_ref and old.provider_transaction_ref != evidence.provider_transaction_ref:
                    raise ValueError("Acceptance provider receipt mismatch")
            sequence = conn.execute(
                "SELECT coalesce(max(sequence),0)+1 FROM acceptance_observations WHERE operation_id=?",
                (evidence.operation_id,),
            ).fetchone()[0]
            try:
                conn.execute(
                    "INSERT INTO acceptance_observations VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        observation_id,
                        evidence.operation_id,
                        1,
                        sequence,
                        evidence.outcome.value,
                        evidence.amount_cents,
                        evidence.currency,
                        evidence.provider_transaction_ref,
                        int(evidence.holds_preserved),
                        record["observed_at"],
                        payload,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError("Acceptance reconciliation/receipt conflict") from exc
            self.fault("after-observation", conn)

    @staticmethod
    def _decode(payload):
        record = json.loads(payload)
        if set(record) != {"version", "evidence"} or type(record["version"]) is not int or record["version"] != 1:
            raise ValueError("Unknown acceptance evidence version")
        evidence = AcceptanceEvidence.from_record(record["evidence"])
        _receipt(evidence.provider_transaction_ref)
        _time(evidence.observed_at)
        return evidence

    def load_observations(self, operation_id: str) -> tuple:
        _text(operation_id, "operation_id")
        return next(
            (history for intent, history in self._validated_histories() if intent.operation_id == operation_id), ()
        )

    def load_evidence(self, config: AcceptanceConfigIdentity) -> tuple:
        """Validated terminal projection, not full history (which pure policy rejects).

        Only UNKNOWN/ACK may precede an exact definitive result. SQL forbids a
        different receipt or rewriting a final result; unsafe-hold history remains
        globally unresolved even after a definitive result.
        """
        if not isinstance(config, AcceptanceConfigIdentity):
            raise ValueError("Typed acceptance identity required")
        histories = self._validated_histories()
        return tuple(history[-1] for _, history in histories if history and history[-1].config == config)

    def _validated_histories(self):
        """Fail closed on malformed SQL-inserted payloads, not arbitrary latest rows."""
        result = []
        with closing(self._connect()) as conn:
            conn.execute("BEGIN")
            if conn.execute("PRAGMA foreign_key_check(acceptance_observations)").fetchall():
                raise ValueError("Acceptance observation ownership corrupt")
            for row in conn.execute("SELECT * FROM acceptance_operations ORDER BY operation_id"):
                operation = json.loads(row[-1])
                expected_keys = {
                    "operation_id",
                    "version",
                    "config_revision",
                    "provider",
                    "merchant_code",
                    "reader_id",
                    "kind",
                    "amount_cents",
                    "currency",
                    "synthetic",
                    "created_at",
                }
                if set(operation) != expected_keys:
                    raise ValueError("Malformed acceptance intent")
                config = AcceptanceConfigIdentity(
                    *(operation[k] for k in ("config_revision", "provider", "merchant_code", "reader_id"))
                )
                intent = AcceptanceOperation(
                    operation["operation_id"],
                    config,
                    AcceptanceKind(operation["kind"]),
                    datetime.fromisoformat(operation["created_at"]),
                    operation["synthetic"],
                    operation["amount_cents"],
                    operation["currency"],
                    operation["version"],
                )
                record = intent.to_record()
                if (
                    row[:-1]
                    != (
                        intent.operation_id,
                        1,
                        config.config_revision,
                        config.provider,
                        config.merchant_code,
                        config.reader_id,
                        intent.kind.value,
                        100,
                        "EUR",
                        int(intent.synthetic),
                        record["created_at"],
                    )
                    or _json(record) != row[-1]
                ):
                    raise ValueError("Acceptance intent columns/payload mismatch")
                history = []
                for observation in conn.execute(
                    "SELECT * FROM acceptance_observations WHERE operation_id=? ORDER BY sequence",
                    (intent.operation_id,),
                ):
                    evidence = self._decode(observation[-1])
                    r = evidence.to_record()
                    if observation[1:-1] != (
                        intent.operation_id,
                        1,
                        len(history) + 1,
                        evidence.outcome.value,
                        evidence.amount_cents,
                        evidence.currency,
                        evidence.provider_transaction_ref,
                        int(evidence.holds_preserved),
                        r["observed_at"],
                    ):
                        raise ValueError("Acceptance observation columns/payload mismatch")
                    if (
                        evidence.operation_id != intent.operation_id
                        or evidence.config != config
                        or evidence.kind != intent.kind
                        or evidence.synthetic != intent.synthetic
                        or evidence.currency != "EUR"
                    ):
                        raise ValueError("Acceptance observation identity mismatch")
                    if evidence.amount_cents != (100 if evidence.outcome is ObservedOutcome.SUCCESS else 0):
                        raise ValueError("Acceptance amount mismatch")
                    if evidence.observed_at < intent.created_at or any(
                        old.outcome in (ObservedOutcome.SUCCESS, ObservedOutcome.CANCELLATION)
                        or evidence.observed_at < old.observed_at
                        or (
                            old.provider_transaction_ref
                            and old.provider_transaction_ref != evidence.provider_transaction_ref
                        )
                        for old in history
                    ):
                        raise ValueError("Invalid acceptance reconciliation history")
                    history.append(evidence)
                result.append((intent, tuple(history)))
        receipts = {}
        for intent, history in result:
            for evidence in history:
                if evidence.provider_transaction_ref:
                    key = (
                        intent.synthetic,
                        intent.config.provider,
                        intent.config.merchant_code,
                        evidence.provider_transaction_ref,
                    )
                    if key in receipts and receipts[key] != intent.operation_id:
                        raise ValueError("Acceptance receipt reused")
                    receipts[key] = intent.operation_id
        return result

    def load_unresolved_operation_ids(self) -> tuple:
        """Global across all revisions/providers/readers, never active-config filtered."""
        return tuple(
            intent.operation_id
            for intent, history in self._validated_histories()
            if not intent.synthetic
            and (
                not history
                or history[-1].outcome in (ObservedOutcome.UNKNOWN, ObservedOutcome.TERMINATE_ACK)
                or (history[-1].outcome is ObservedOutcome.SUCCESS and intent.kind is AcceptanceKind.CANCELLATION)
                or any(not e.holds_preserved for e in history)
            )
        )
