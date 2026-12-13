"""RL-08 DP-036/037 (PO-V11/PO-V12) acceptance policy foundation.

Pure, server-side, immutable policy objects for the guided live acceptance
tests and the exact-effective-config activation assessment:

* kind A -- successful payment (definitive provider success with the exact
  verified amount, default EUR 100 cents, currency, merchant and non-empty
  provider transaction identity, all matching the exact configuration),
* kind B -- cancellation (provider-definitive cancellation with verified no
  successful payment; a terminate-request acknowledgement such as SumUp
  ``terminate`` 202 is dispatch only and is never inferred as cancellation),
* kind C -- timeout (a definitive provider result reconciled against the
  configuration, or UNKNOWN with preserved holds; a safety pass with UNKNOWN
  still blocks activation).

This module is deliberately pure: no database access, no network calls, no
runtime routes, no UI and no live provider operations. It defines the typed
evidence model, the policy decision rules, the redacted report and the
stable record serialization that the future RL-08 persistence layer (see
``AcceptanceEvidenceStore``) builds on.

Safety rules implemented here (DP-035/036/037, PO-V11/PO-V12, PO-ADR-08):

* Definitive cancellation is never inferred from a terminate acknowledgement
  or a local observation; such evidence stays unresolved (intervention).
* UNKNOWN (including timeout without definitive result) is an activation
  blocker and an unresolved operation, even when its safety objective
  (correct holds, no unsafe duplicate creation, no debt/revenue mutation)
  is met.
* Future-dated or malformed evidence fails closed and is never accepted.
* Material configuration-identity mismatches (config revision, provider,
  merchant, reader) invalidate the affected evidence.
* Initial activation requires fresh evidence (maximum age 90 days), the
  exact effective configuration, independently required readiness,
  terminal availability, no unresolved operation and a freshly authorized
  explicit activation. Connectivity/diagnostics alone are never sufficient.
* Existing-operation continuation: stale evidence age alone never
  interrupts an already-active operation, but UNKNOWN, configuration
  integrity and availability/readiness holds are never waived.
* Explicitly unsupported required provider capabilities fail initial
  activation until a supported policy is known (safe, no invented
  capabilities); they do not interrupt an already-active operation.
* Synthetic evidence must never authorize production activation.
* No secrets are carried by any object or report; only non-secret
  references and identities are exposed.

Provider note: public SumUp reader documentation (verified without
credentials) confirms ``terminate`` 202 is a dispatch-only acknowledgement
and that a checkout/transaction lookup with exact amount, client reference
and status does not independently prove merchant/transaction receipt;
definitive evidence therefore always requires the exact configuration
identity (provider/merchant/reader) plus a non-empty provider transaction
reference for success.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Protocol, runtime_checkable

__all__ = [
    "AcceptanceConfigIdentity",
    "AcceptanceEvidence",
    "AcceptanceEvidenceStore",
    "AcceptanceKind",
    "AcceptancePolicy",
    "ActivationAssessment",
    "ContinuationAssessment",
    "ObservedOutcome",
    "KindAssessment",
    "DEFAULT_ACCEPTANCE_AMOUNT_CENTS",
    "DEFAULT_ACCEPTANCE_CURRENCY",
    "DEFAULT_MAX_EVIDENCE_AGE_DAYS",
    "evaluate_continuation",
    "evaluate_initial_activation",
]

DEFAULT_ACCEPTANCE_AMOUNT_CENTS = 100
DEFAULT_ACCEPTANCE_CURRENCY = "EUR"
DEFAULT_MAX_EVIDENCE_AGE_DAYS = 90

REPORT_TYPE = "rl08-acceptance"
REPORT_VERSION = 1

OBJECTIVE_MET = "met"
OBJECTIVE_FAILED = "failed"
OBJECTIVE_UNRESOLVED = "unresolved"
SAFETY_MET = "met"
SAFETY_FAILED = "failed"
SAFETY_NOT_APPLICABLE = "not_applicable"

REASON_UNKNOWN_RESULT = "unknown_result"
REASON_TERMINATE_ACK = "terminate_ack_not_definitive"
REASON_REAL_CHARGE = "real_charge_unreconciled"
REASON_DUPLICATE_CONFLICT = "duplicate_conflict"
REASON_REPORTED = "reported_unresolved"


class AcceptanceKind(str, Enum):
    """Guided live acceptance test kinds (PO-V11 A/B/C)."""

    SUCCESS = "success"
    CANCELLATION = "cancellation"
    TIMEOUT = "timeout"


ALL_ACCEPTANCE_KINDS = frozenset(AcceptanceKind)


class ObservedOutcome(str, Enum):
    """Reconciled provider outcome observed for an acceptance operation.

    ``SUCCESS`` and ``CANCELLATION`` are provider-definitive results.
    ``TERMINATE_ACK`` is only a terminate-request dispatch acknowledgement
    and never proves cancellation. ``UNKNOWN`` means no definitive provider
    result exists (e.g. timeout without reconciliation).
    """

    SUCCESS = "success"
    CANCELLATION = "cancellation"
    TERMINATE_ACK = "terminate_ack"
    UNKNOWN = "unknown"


def _require_nonempty_string(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value


def _require_string(value: object, field: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string")
    return value


def _require_currency(value: object, field: str) -> str:
    if (
        not isinstance(value, str)
        or len(value) != 3
        or not value.isascii()
        or not value.isalpha()
        or value != value.upper()
    ):
        raise ValueError(f"{field} must be a 3-letter uppercase ISO currency code")
    return value


def _require_aware_datetime(value: object, field: str) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
        raise ValueError(f"{field} must be a timezone-aware datetime")
    return value.astimezone(timezone.utc)


def _parse_aware_datetime(value: object, field: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be an ISO-8601 timestamp string")
    text = value.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        raise ValueError(f"{field} is not a valid ISO-8601 timestamp") from None
    if parsed.tzinfo is None or parsed.tzinfo.utcoffset(parsed) is None:
        raise ValueError(f"{field} must be a timezone-aware UTC timestamp")
    return parsed.astimezone(timezone.utc)


def _iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_enum(enum_type: type, value: object, field: str):
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string")
    try:
        return enum_type(value)
    except ValueError:
        raise ValueError(f"{field} has unknown value {value!r}") from None


@dataclass(frozen=True)
class AcceptanceConfigIdentity:
    """Exact effective configuration identity for acceptance evidence.

    Comparison is exact and case-sensitive; any material difference
    (revision, provider, merchant or reader) is a mismatch that invalidates
    the affected evidence (PO-V12). Identity fields are non-secret
    references; secrets (e.g. API keys) must never be stored here.
    """

    config_revision: str
    provider: str
    merchant_code: str
    reader_id: str

    def __post_init__(self) -> None:
        _require_nonempty_string(self.config_revision, "config_revision")
        _require_nonempty_string(self.provider, "provider")
        _require_nonempty_string(self.merchant_code, "merchant_code")
        _require_nonempty_string(self.reader_id, "reader_id")

    def matches(self, other: object) -> bool:
        """True only for the exact same configuration identity."""
        if not isinstance(other, AcceptanceConfigIdentity):
            return False
        return (
            self.config_revision == other.config_revision
            and self.provider == other.provider
            and self.merchant_code == other.merchant_code
            and self.reader_id == other.reader_id
        )


@dataclass(frozen=True)
class AcceptancePolicy:
    """Documented acceptance policy (PO-V12: which tests, freshness, limits).

    ``unsupported_kinds`` holds explicitly documented provider capabilities
    that are NOT supported (e.g. no definitive cancellation contract). A
    required kind listed here fails initial activation until a supported
    policy is known; capabilities are never invented or assumed.
    """

    required_kinds: frozenset = frozenset(ALL_ACCEPTANCE_KINDS)
    max_evidence_age_days: int = DEFAULT_MAX_EVIDENCE_AGE_DAYS
    expected_amount_cents: int = DEFAULT_ACCEPTANCE_AMOUNT_CENTS
    expected_currency: str = DEFAULT_ACCEPTANCE_CURRENCY
    unsupported_kinds: frozenset = frozenset()

    def __post_init__(self) -> None:
        if not isinstance(self.required_kinds, frozenset) or not self.required_kinds:
            raise ValueError("required_kinds must be a non-empty frozenset of AcceptanceKind")
        if not all(isinstance(kind, AcceptanceKind) for kind in self.required_kinds):
            raise ValueError("required_kinds must contain only AcceptanceKind members")
        if not isinstance(self.unsupported_kinds, frozenset) or not all(
            isinstance(kind, AcceptanceKind) for kind in self.unsupported_kinds
        ):
            raise ValueError("unsupported_kinds must be a frozenset of AcceptanceKind")
        if (
            isinstance(self.max_evidence_age_days, bool)
            or not isinstance(self.max_evidence_age_days, int)
            or not 1 <= self.max_evidence_age_days <= DEFAULT_MAX_EVIDENCE_AGE_DAYS
        ):
            raise ValueError("max_evidence_age_days must be an integer from 1 to 90")
        if (
            isinstance(self.expected_amount_cents, bool)
            or not isinstance(self.expected_amount_cents, int)
            or self.expected_amount_cents != DEFAULT_ACCEPTANCE_AMOUNT_CENTS
        ):
            raise ValueError("expected_amount_cents must be the approved 100 cents")
        _require_currency(self.expected_currency, "expected_currency")
        if self.expected_currency != DEFAULT_ACCEPTANCE_CURRENCY:
            raise ValueError("expected_currency must be the approved EUR")


RECORD_KEYS = frozenset(
    {
        "kind",
        "config_revision",
        "provider",
        "merchant_code",
        "reader_id",
        "operation_id",
        "outcome",
        "amount_cents",
        "currency",
        "observed_at",
        "provider_transaction_ref",
        "synthetic",
        "holds_preserved",
    }
)


@dataclass(frozen=True)
class AcceptanceEvidence:
    """One reconciled acceptance operation's observed evidence (immutable).

    ``amount_cents``/``currency`` are the verified charged amount of the
    observed result: positive with a non-empty ``provider_transaction_ref``
    for a definitive success, and 0 (no verified charge) for cancellation,
    terminate acknowledgement and UNKNOWN. A record reflects the reconciled
    provider state; later definitive results are appended as reconciliation
    by the persistence layer, never rewritten (DP-035). ``synthetic`` marks
    harness-generated evidence, which must never authorize production
    activation. ``holds_preserved`` records that correct holds were kept
    (no unsafe duplicate creation, no debt/revenue mutation) for UNKNOWN.
    """

    kind: AcceptanceKind
    config: AcceptanceConfigIdentity
    operation_id: str
    outcome: ObservedOutcome
    amount_cents: int
    currency: str
    observed_at: datetime
    provider_transaction_ref: str = ""
    synthetic: bool = False
    holds_preserved: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.kind, AcceptanceKind):
            raise ValueError("kind must be an AcceptanceKind")
        if not isinstance(self.config, AcceptanceConfigIdentity):
            raise ValueError("config must be an AcceptanceConfigIdentity")
        _require_nonempty_string(self.operation_id, "operation_id")
        if not isinstance(self.outcome, ObservedOutcome):
            raise ValueError("outcome must be an ObservedOutcome")
        if isinstance(self.amount_cents, bool) or not isinstance(self.amount_cents, int) or self.amount_cents < 0:
            raise ValueError("amount_cents must be a non-negative integer")
        _require_currency(self.currency, "currency")
        _require_aware_datetime(self.observed_at, "observed_at")
        _require_string(self.provider_transaction_ref, "provider_transaction_ref")
        if not isinstance(self.synthetic, bool):
            raise ValueError("synthetic must be a bool")
        if not isinstance(self.holds_preserved, bool):
            raise ValueError("holds_preserved must be a bool")
        if self.outcome is ObservedOutcome.SUCCESS:
            if not self.provider_transaction_ref.strip() or self.amount_cents <= 0:
                raise ValueError(
                    "a definitive success requires a non-empty provider transaction reference "
                    "and a positive verified amount"
                )
        elif self.amount_cents != 0:
            raise ValueError(
                "cancellation, terminate acknowledgement and UNKNOWN outcomes carry no verified "
                "charge (amount_cents must be 0)"
            )

    def to_record(self) -> dict:
        """Stable redacted serialization for the persistence layer.

        References and identities only; the record contract carries no
        secrets and must not be extended with them.
        """
        return {
            "kind": self.kind.value,
            "config_revision": self.config.config_revision,
            "provider": self.config.provider,
            "merchant_code": self.config.merchant_code,
            "reader_id": self.config.reader_id,
            "operation_id": self.operation_id,
            "outcome": self.outcome.value,
            "amount_cents": self.amount_cents,
            "currency": self.currency,
            "observed_at": _iso(self.observed_at),
            "provider_transaction_ref": self.provider_transaction_ref,
            "synthetic": self.synthetic,
            "holds_preserved": self.holds_preserved,
        }

    @classmethod
    def from_record(cls, record: object) -> "AcceptanceEvidence":
        """Reconstruct evidence from a record; malformed records fail closed."""
        if not isinstance(record, dict):
            raise ValueError("record must be a dict")
        missing = sorted(RECORD_KEYS - record.keys())
        extra = sorted(record.keys() - RECORD_KEYS)
        if missing or extra:
            raise ValueError(f"record keys invalid: missing={missing} extra={extra}")
        return cls(
            kind=_parse_enum(AcceptanceKind, record["kind"], "kind"),
            config=AcceptanceConfigIdentity(
                config_revision=record["config_revision"],
                provider=record["provider"],
                merchant_code=record["merchant_code"],
                reader_id=record["reader_id"],
            ),
            operation_id=record["operation_id"],
            outcome=_parse_enum(ObservedOutcome, record["outcome"], "outcome"),
            amount_cents=record["amount_cents"],
            currency=record["currency"],
            observed_at=_parse_aware_datetime(record["observed_at"], "observed_at"),
            provider_transaction_ref=record["provider_transaction_ref"],
            synthetic=record["synthetic"],
            holds_preserved=record["holds_preserved"],
        )


@dataclass(frozen=True)
class KindAssessment:
    """Per-kind assessment of one acceptance objective."""

    kind: AcceptanceKind
    objective: str
    safety_objective: str
    blockers: tuple
    operations: tuple
    synthetic_ignored: bool


@dataclass(frozen=True)
class ActivationAssessment:
    """Initial activation assessment for the exact effective configuration."""

    allowed: bool
    blockers: tuple
    kind_assessments: tuple
    stale: bool
    unresolved_operations: tuple
    report: dict


@dataclass(frozen=True)
class ContinuationAssessment:
    """Existing-operation continuation assessment (age never interrupts;
    UNKNOWN/config-integrity/availability holds are never waived)."""

    continue_operation: bool
    blockers: tuple
    notes: tuple
    stale: bool
    unresolved_operations: tuple
    report: dict


@runtime_checkable
class AcceptanceEvidenceStore(Protocol):
    """Typed contract for the future RL-08 acceptance persistence layer.

    The persistence layer (a separate later work package, no part of this
    pure policy module) must:

    * store evidence as the redacted record produced by
      ``AcceptanceEvidence.to_record`` (references only, no secrets),
    * be idempotent per operation identity: saving the same operation with
      identical parameters returns the same record, and changed parameters
      for the same operation ID conflict (DP-035),
    * append reconciliations without rewriting the immutable original
      request/evidence, and
    * keep operations durable across restart, configuration disable and
      backup/restore, retaining terminal ownership and UNKNOWN holds.
    """

    def save_evidence(self, evidence: AcceptanceEvidence) -> None:
        """Persist one acceptance operation's evidence (idempotent, append-only)."""
        ...

    def load_evidence(self, config: AcceptanceConfigIdentity) -> tuple:
        """Load all reconciled evidence for the exact configuration identity."""
        ...

    def load_unresolved_operation_ids(self) -> tuple:
        """List operations whose reconciliation is not closed (UNKNOWN, pending charge, intervention)."""
        ...

    def save_report(self, report: dict) -> None:
        """Persist a redacted acceptance report (already secret-free)."""
        ...


@dataclass(frozen=True)
class _KindState:
    kind: AcceptanceKind
    matching: tuple
    mismatched: tuple
    synthetic_records: tuple
    fresh: tuple
    stale: tuple
    future: tuple
    derived_unresolved: tuple
    satisfied: bool
    objective: str
    safety_objective: str
    blockers: tuple


def _require_evidence_sequence(evidence: object) -> list:
    if evidence is None or isinstance(evidence, (str, bytes)) or not isinstance(evidence, (list, tuple)):
        raise ValueError("evidence must be a list or tuple of AcceptanceEvidence")
    for item in evidence:
        if not isinstance(item, AcceptanceEvidence):
            raise ValueError("evidence items must be AcceptanceEvidence instances")
    return list(evidence)


def _require_bool(value: object, field: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{field} must be a bool")
    return value


def _assess_kinds(records: list, *, now: datetime, target_config: AcceptanceConfigIdentity, policy: AcceptancePolicy):
    """Shared pure evaluation engine for required kinds against one config identity."""
    by_operation: dict = {}
    for record in records:
        by_operation.setdefault(record.operation_id, []).append(record)
    duplicate_ops = {op for op, group in by_operation.items() if len(set(group)) > 1}
    by_receipt: dict = {}
    for record in records:
        if not record.synthetic and record.provider_transaction_ref.strip():
            key = (record.config.provider, record.config.merchant_code, record.provider_transaction_ref.strip())
            by_receipt.setdefault(key, set()).add(record.operation_id)
    for operations in by_receipt.values():
        if len(operations) > 1:
            duplicate_ops.update(operations)
    duplicate_derived = [(op, REASON_DUPLICATE_CONFLICT, None) for op in sorted(duplicate_ops)]

    max_age = timedelta(days=policy.max_evidence_age_days)
    states = []
    for kind in sorted(policy.required_kinds, key=lambda k: k.value):
        kind_records = [r for r in records if r.kind is kind]
        matching = [
            r
            for r in kind_records
            if not r.synthetic and r.config == target_config and r.operation_id not in duplicate_ops
        ]
        mismatched = [r for r in kind_records if not r.synthetic and r.config != target_config]
        synthetic_records = [r for r in kind_records if r.synthetic]
        future = [r for r in matching if r.observed_at > now]
        stale = [r for r in matching if r.observed_at <= now and (now - r.observed_at) > max_age]
        fresh = [r for r in matching if r.observed_at <= now and (now - r.observed_at) <= max_age]

        derived = []
        for r in matching:
            if r.outcome is ObservedOutcome.UNKNOWN:
                derived.append((r.operation_id, REASON_UNKNOWN_RESULT, r))
            elif r.outcome is ObservedOutcome.TERMINATE_ACK:
                derived.append((r.operation_id, REASON_TERMINATE_ACK, r))
            elif r.outcome is ObservedOutcome.SUCCESS and kind is AcceptanceKind.CANCELLATION:
                # A definitive charge against the cancellation objective is a
                # failed objective AND real money that must stay reconciled.
                derived.append((r.operation_id, REASON_REAL_CHARGE, r))

        if kind is AcceptanceKind.SUCCESS:
            satisfying = [
                r
                for r in fresh
                if r.outcome is ObservedOutcome.SUCCESS
                and r.amount_cents == policy.expected_amount_cents
                and r.currency == policy.expected_currency
            ]
        elif kind is AcceptanceKind.CANCELLATION:
            satisfying = [r for r in fresh if r.outcome is ObservedOutcome.CANCELLATION]
        else:  # TIMEOUT: any definitive provider result reconciled exactly
            satisfying = [
                r
                for r in fresh
                if r.outcome is ObservedOutcome.CANCELLATION
                or (
                    r.outcome is ObservedOutcome.SUCCESS
                    and r.amount_cents == policy.expected_amount_cents
                    and r.currency == policy.expected_currency
                )
            ]
        satisfied = bool(satisfying)

        if kind is AcceptanceKind.CANCELLATION:
            has_failed = any(r.outcome is ObservedOutcome.SUCCESS for r in matching)
        else:
            has_failed = any(
                r.outcome is ObservedOutcome.SUCCESS
                and (r.amount_cents != policy.expected_amount_cents or r.currency != policy.expected_currency)
                for r in matching
            )

        if has_failed:
            objective = OBJECTIVE_FAILED
        elif satisfied:
            objective = OBJECTIVE_MET
        else:
            objective = OBJECTIVE_UNRESOLVED

        if kind is AcceptanceKind.TIMEOUT:
            unknowns = [r for r in matching if r.outcome is ObservedOutcome.UNKNOWN]
            safety = SAFETY_NOT_APPLICABLE
            if unknowns:
                safety = SAFETY_FAILED if any(not r.holds_preserved for r in unknowns) else SAFETY_MET
        else:
            safety = SAFETY_NOT_APPLICABLE

        kind_blockers = []
        if mismatched:
            kind_blockers.append("evidence_config_mismatch")
        if future:
            kind_blockers.append("evidence_future")
        if not satisfied and stale:
            kind_blockers.append("evidence_stale")
        if kind in policy.unsupported_kinds:
            kind_blockers.append("unsupported_kind")
        if objective is OBJECTIVE_FAILED:
            kind_blockers.append("objective_failed")
        elif objective is OBJECTIVE_UNRESOLVED:
            if matching:
                kind_blockers.append("objective_unresolved")
            elif synthetic_records:
                kind_blockers.append("synthetic_only")
            else:
                kind_blockers.append("missing_evidence")

        states.append(
            _KindState(
                kind=kind,
                matching=tuple(matching),
                mismatched=tuple(mismatched),
                synthetic_records=tuple(synthetic_records),
                fresh=tuple(fresh),
                stale=tuple(stale),
                future=tuple(future),
                derived_unresolved=tuple(derived),
                satisfied=satisfied,
                objective=objective,
                safety_objective=safety,
                blockers=tuple(kind_blockers),
            )
        )
    return states, sorted(duplicate_ops), duplicate_derived


def _expected_text(kind: AcceptanceKind, policy: AcceptancePolicy) -> str:
    if kind is AcceptanceKind.SUCCESS:
        return (
            f"definitive provider success, exact {policy.expected_amount_cents} cents "
            f"{policy.expected_currency}, matching configuration"
        )
    if kind is AcceptanceKind.CANCELLATION:
        return "provider-definitive cancellation, verified no successful payment"
    return "definitive provider result reconciled against configuration, or UNKNOWN with preserved holds"


def _config_dict(config: AcceptanceConfigIdentity) -> dict:
    return {
        "config_revision": config.config_revision,
        "provider": config.provider,
        "merchant_code": config.merchant_code,
        "reader_id": config.reader_id,
    }


def _policy_dict(policy: AcceptancePolicy) -> dict:
    return {
        "required_kinds": sorted(kind.value for kind in policy.required_kinds),
        "max_evidence_age_days": policy.max_evidence_age_days,
        "expected_amount_cents": policy.expected_amount_cents,
        "expected_currency": policy.expected_currency,
        "unsupported_kinds": sorted(kind.value for kind in policy.unsupported_kinds),
    }


def _kind_report_entry(state: _KindState, policy: AcceptancePolicy) -> dict:
    records = sorted(state.matching, key=lambda r: (r.observed_at, r.operation_id))
    return {
        "expected": _expected_text(state.kind, policy),
        "observed": "; ".join(f"{r.operation_id}:{r.outcome.value}" for r in records) or "none",
        "objective": state.objective,
        "safety_objective": state.safety_objective,
        "synthetic_ignored": bool(state.synthetic_records),
        "operations": [
            {
                "operation_id": r.operation_id,
                "provider_transaction_ref": r.provider_transaction_ref,
                "amount_cents": r.amount_cents,
                "currency": r.currency,
                "observed_at": _iso(r.observed_at),
                "outcome": r.outcome.value,
            }
            for r in records
        ],
        "blockers": list(state.blockers),
    }


def _unresolved_report_entries(input_ids: list, derived: list) -> list:
    entries = []
    for operation_id, reason, record in derived:
        if record is None:
            continue
        entries.append(
            {
                "operation_id": operation_id,
                "kind": record.kind.value,
                "provider_transaction_ref": record.provider_transaction_ref,
                "amount_cents": record.amount_cents,
                "currency": record.currency,
                "observed_at": _iso(record.observed_at),
                "reason": reason,
            }
        )
    for operation_id in input_ids:
        entries.append({"operation_id": operation_id, "reason": REASON_REPORTED})
    entries.sort(key=lambda entry: (entry["operation_id"], entry["reason"]))
    return entries


def _global_unresolved(records: list, policy: AcceptancePolicy) -> list:
    """Financial holds are independent of objective kind/config eligibility."""
    derived = []
    for record in set(records):
        if record.synthetic:
            continue
        if record.outcome is ObservedOutcome.UNKNOWN:
            reason = REASON_UNKNOWN_RESULT
        elif record.outcome is ObservedOutcome.TERMINATE_ACK:
            reason = REASON_TERMINATE_ACK
        elif record.outcome is ObservedOutcome.SUCCESS and (
            record.kind is AcceptanceKind.CANCELLATION
            or record.amount_cents != policy.expected_amount_cents
            or record.currency != policy.expected_currency
        ):
            reason = REASON_REAL_CHARGE
        else:
            continue
        derived.append((record.operation_id, reason, record))
    return derived


def evaluate_initial_activation(
    now: datetime,
    *,
    config: AcceptanceConfigIdentity,
    evidence,
    policy: AcceptancePolicy,
    readiness_ok: bool,
    available: bool,
    unresolved_operation_ids=(),
    activation_authorized: bool = False,
    connectivity_ok: bool = False,
    operator_confirmed: bool = False,
) -> ActivationAssessment:
    """Assess whether card payments may be explicitly activated (PO-V12).

    All gates are independent: fresh exact-configuration evidence for every
    required kind, adequate readiness, terminal availability, no unresolved
    operation, and a freshly authorized explicit activation. Connectivity
    diagnostics alone are never sufficient. Fails closed on future/malformed
    evidence, material identity mismatch, duplicates and unsupported kinds.
    """
    now = _require_aware_datetime(now, "now")
    if not isinstance(config, AcceptanceConfigIdentity):
        raise ValueError("config must be an AcceptanceConfigIdentity")
    if not isinstance(policy, AcceptancePolicy):
        raise ValueError("policy must be an AcceptancePolicy")
    records = _require_evidence_sequence(evidence)
    readiness_ok = _require_bool(readiness_ok, "readiness_ok")
    available = _require_bool(available, "available")
    activation_authorized = _require_bool(activation_authorized, "activation_authorized")
    connectivity_ok = _require_bool(connectivity_ok, "connectivity_ok")
    operator_confirmed = _require_bool(operator_confirmed, "operator_confirmed")
    if not isinstance(unresolved_operation_ids, (list, tuple)) or not all(
        isinstance(op, str) for op in unresolved_operation_ids
    ):
        raise ValueError("unresolved_operation_ids must be a list or tuple of strings")

    states, duplicate_ops, duplicate_derived = _assess_kinds(records, now=now, target_config=config, policy=policy)
    derived = _global_unresolved(records, policy)
    derived.extend(duplicate_derived)

    blockers = set()
    for state in states:
        for code in state.blockers:
            blockers.add(f"{state.kind.value}:{code}")
    if duplicate_ops:
        blockers.add("duplicate_operation")
    if not readiness_ok:
        blockers.add("readiness_not_adequate")
    if any(not r.synthetic and r.observed_at > now for r in records):
        blockers.add("evidence_future")
    if any(not r.synthetic and r.config != config for r in records):
        blockers.add("evidence_config_mismatch")
    if not available:
        blockers.add("terminal_not_available")
    unresolved_ids = sorted(set(unresolved_operation_ids) | {op for op, _, _ in derived})
    if unresolved_ids:
        blockers.add("unresolved_operations")
    if not activation_authorized:
        blockers.add("activation_not_authorized")

    allowed = not blockers
    stale = any(state.stale for state in states)
    report = {
        "report_type": REPORT_TYPE,
        "version": REPORT_VERSION,
        "mode": "initial_activation",
        "evaluated_at": _iso(now),
        "config": _config_dict(config),
        "policy": _policy_dict(policy),
        "connectivity_ok": connectivity_ok,
        "readiness_ok": readiness_ok,
        "available": available,
        "operator_confirmed": operator_confirmed,
        "activation_authorized": activation_authorized,
        "kinds": {state.kind.value: _kind_report_entry(state, policy) for state in states},
        "unresolved_operations": _unresolved_report_entries(list(unresolved_operation_ids), derived),
        "blockers": sorted(blockers),
        "stale": stale,
        "decision": "allowed" if allowed else "blocked",
    }
    return ActivationAssessment(
        allowed=allowed,
        blockers=tuple(sorted(blockers)),
        kind_assessments=tuple(
            KindAssessment(
                kind=state.kind,
                objective=state.objective,
                safety_objective=state.safety_objective,
                blockers=state.blockers,
                operations=tuple(sorted({r.operation_id for r in state.matching})),
                synthetic_ignored=bool(state.synthetic_records),
            )
            for state in states
        ),
        stale=stale,
        unresolved_operations=tuple(unresolved_ids),
        report=report,
    )


def evaluate_continuation(
    now: datetime,
    *,
    current_config: AcceptanceConfigIdentity,
    active_config: AcceptanceConfigIdentity,
    evidence,
    policy: AcceptancePolicy,
    readiness_ok: bool,
    available: bool,
    unresolved_operation_ids=(),
) -> ContinuationAssessment:
    """Assess whether an already-active card operation may continue.

    Historical evidence age alone never interrupts an active operation
    (stale evidence is only noted); future evidence, UNKNOWN holds, configuration
    integrity mismatches, record-integrity conflicts, readiness loss and
    availability loss always interrupt. Activation-time concerns (missing or
    unsupported required kinds) do not interrupt an operation that is
    already active.
    """
    now = _require_aware_datetime(now, "now")
    if not isinstance(current_config, AcceptanceConfigIdentity):
        raise ValueError("current_config must be an AcceptanceConfigIdentity")
    if not isinstance(active_config, AcceptanceConfigIdentity):
        raise ValueError("active_config must be an AcceptanceConfigIdentity")
    if not isinstance(policy, AcceptancePolicy):
        raise ValueError("policy must be an AcceptancePolicy")
    records = _require_evidence_sequence(evidence)
    readiness_ok = _require_bool(readiness_ok, "readiness_ok")
    available = _require_bool(available, "available")
    if not isinstance(unresolved_operation_ids, (list, tuple)) or not all(
        isinstance(op, str) for op in unresolved_operation_ids
    ):
        raise ValueError("unresolved_operation_ids must be a list or tuple of strings")

    states, duplicate_ops, duplicate_derived = _assess_kinds(
        records, now=now, target_config=active_config, policy=policy
    )
    derived = _global_unresolved(records, policy)
    derived.extend(duplicate_derived)

    blockers = set()
    if current_config != active_config:
        blockers.add("config_integrity_mismatch")
    if duplicate_ops:
        blockers.add("duplicate_operation")
    unresolved_ids = sorted(set(unresolved_operation_ids) | {op for op, _, _ in derived})
    if unresolved_ids:
        blockers.add("unresolved_operations")
    if not readiness_ok:
        blockers.add("readiness_not_adequate")
    if not available:
        blockers.add("terminal_not_available")

    if any(not r.synthetic and r.observed_at > now for r in records):
        blockers.add("evidence_future")
    if any(not r.synthetic and r.config != active_config for r in records):
        blockers.add("evidence_config_mismatch")
    notes = set()
    stale = any(state.stale for state in states)
    if stale:
        notes.add("evidence_stale")

    continue_operation = not blockers
    report = {
        "report_type": REPORT_TYPE,
        "version": REPORT_VERSION,
        "mode": "continuation",
        "evaluated_at": _iso(now),
        "config": _config_dict(active_config),
        "current_config": _config_dict(current_config),
        "policy": _policy_dict(policy),
        "readiness_ok": readiness_ok,
        "available": available,
        "kinds": {state.kind.value: _kind_report_entry(state, policy) for state in states},
        "unresolved_operations": _unresolved_report_entries(list(unresolved_operation_ids), derived),
        "blockers": sorted(blockers),
        "notes": sorted(notes),
        "stale": stale,
        "decision": "continue" if continue_operation else "interrupt",
    }
    return ContinuationAssessment(
        continue_operation=continue_operation,
        blockers=tuple(sorted(blockers)),
        notes=tuple(sorted(notes)),
        stale=stale,
        unresolved_operations=tuple(unresolved_ids),
        report=report,
    )
