"""RL-15 DP-044 (PO-V19) bounded reminder-rule foundation.

Pure, stdlib-only, versioned rule engine for the advanced automatic-reminder
mode. It defines, validates, explains and evaluates bounded AND/OR rule trees
over typed, allowlisted numeric financial evidence fields.

Deliberately out of scope (planned separately under RL-15): persistence,
migrations, runtime routes, UI, mail/network delivery, scheduling, cooldown
and deduplication policy, and any send enablement. Automatic reminders stay
OFF by default; this module only works on in-memory rule objects.

Safety rules implemented here (PO-V19 / DP-044):

* Bounded trees: depth <= MAX_DEPTH (4), at most MAX_NODES (32) nodes,
  serialized record <= MAX_INPUT_BYTES (8192) bytes, nonnegative bounded
  integer thresholds (0 .. MAX_FIELD_VALUE).
* Strict versioned JSON-like dict records: unknown keys, fields and operators
  are rejected. No arbitrary evaluation, SQL, regular expressions, code or
  member-contact predicates.
* Allowlisted numeric fields only: outstanding_cents, days_since_payment,
  overdue_days. Integer comparisons eq/gt/gte/lt/lte; booleans are never
  accepted as integers.
* The whole tree is validated at parse time, independent of any later
  short-circuit evaluation order.
* Missing or invalid financial evidence for any referenced field (even in a
  short-circuited branch) fails closed: no eligibility result and no consent
  inference. Unknown fields and unknown financial state are never guessed.
"""

from __future__ import annotations

import json
import operator
from dataclasses import dataclass

__all__ = [
    "ALLOWED_FIELDS",
    "ALLOWED_OPERATORS",
    "FIELD_LABELS",
    "GROUP_OPERATORS",
    "MAX_DEPTH",
    "MAX_FIELD_VALUE",
    "MAX_INPUT_BYTES",
    "MAX_NODES",
    "MAX_RULE_ID_LENGTH",
    "RULE_SCHEMA_VERSION",
    "ReminderRule",
    "RuleEvaluation",
    "RuleNode",
    "RESULT_ELIGIBLE",
    "RESULT_INVALID_EVIDENCE",
    "RESULT_MISSING_EVIDENCE",
    "RESULT_NOT_ELIGIBLE",
    "RESULT_RULE_DISABLED",
    "disabled_default_record",
    "evaluate_rule",
    "format_eur_cents",
    "parse_rule_record",
]

RULE_SCHEMA_VERSION = 1
MAX_DEPTH = 4
MAX_NODES = 32
MAX_INPUT_BYTES = 8192
MAX_FIELD_VALUE = 10**12
MAX_RULE_ID_LENGTH = 128

GROUP_OPERATORS = frozenset({"and", "or"})
ALLOWED_OPERATORS = frozenset({"eq", "gt", "gte", "lt", "lte"})
ALLOWED_FIELDS = frozenset({"outstanding_cents", "days_since_payment", "overdue_days"})

FIELD_LABELS = {
    "outstanding_cents": "offener Betrag",
    "days_since_payment": "Tage seit der letzten Zahlung",
    "overdue_days": "Tage überfällig",
}

RESULT_ELIGIBLE = "eligible"
RESULT_NOT_ELIGIBLE = "not_eligible"
RESULT_RULE_DISABLED = "rule_disabled"
RESULT_MISSING_EVIDENCE = "missing_evidence"
RESULT_INVALID_EVIDENCE = "invalid_evidence"

_OPERANDS = {
    "eq": operator.eq,
    "gt": operator.gt,
    "gte": operator.ge,
    "lt": operator.lt,
    "lte": operator.le,
}

_OP_LABELS = {
    "eq": "genau",
    "gt": "mehr als",
    "gte": "mindestens",
    "lt": "weniger als",
    "lte": "höchstens",
}


@dataclass(frozen=True)
class RuleNode:
    """Immutable tree node: a group (kind ``and``/``or``) or a numeric condition."""

    kind: str
    children: tuple[RuleNode, ...] = ()
    field: str = ""
    op: str = ""
    value: int = 0

    @property
    def is_group(self) -> bool:
        return self.kind in GROUP_OPERATORS


@dataclass(frozen=True)
class ReminderRule:
    """Immutable versioned reminder rule; automatic reminders stay off by default."""

    rule_id: str
    enabled: bool
    root: RuleNode
    schema_version: int
    referenced_fields: frozenset[str] = frozenset()

    @property
    def description(self) -> str:
        """Readable German natural-language description of the rule condition."""
        return f"Erinnerung, wenn {_node_text(self.root)}."

    def to_record(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "rule_id": self.rule_id,
            "enabled": self.enabled,
            "root": _node_record(self.root),
        }


@dataclass(frozen=True)
class RuleEvaluation:
    """Fail-closed evaluation result; ``eligible`` is True only on a full match."""

    eligible: bool
    code: str
    message: str


def format_eur_cents(cents: int) -> str:
    """Format nonnegative integer cents as German EUR text, e.g. ``50,00 €``."""
    if type(cents) is not int or cents < 0:
        raise ValueError("cents must be a nonnegative integer")
    return f"{cents // 100},{cents % 100:02d} €"


def _condition_text(node: RuleNode) -> str:
    if node.field == "outstanding_cents":
        value_text = format_eur_cents(node.value)
    else:
        value_text = str(node.value)
    return f"{FIELD_LABELS[node.field]} {_OP_LABELS[node.op]} {value_text}"


def _node_text(node: RuleNode) -> str:
    if node.is_group:
        joiner = " und " if node.kind == "and" else " oder "
        return "(" + joiner.join(_node_text(child) for child in node.children) + ")"
    return _condition_text(node)


def _node_record(node: RuleNode) -> dict:
    if node.is_group:
        return {"op": node.kind, "children": [_node_record(child) for child in node.children]}
    return {"field": node.field, "op": node.op, "value": node.value}


def _collect_fields(node: RuleNode) -> frozenset[str]:
    if node.is_group:
        fields: set[str] = set()
        for child in node.children:
            fields |= _collect_fields(child)
        return frozenset(fields)
    return frozenset({node.field})


def _check_input_size(record: object) -> None:
    # Bound traversal before JSON encoding: shared containers must count on every
    # occurrence, otherwise a small DAG can expand exponentially in JSON.
    remaining = 256

    def inspect(value: object, depth: int, ancestors: tuple[int, ...]) -> None:
        nonlocal remaining
        remaining -= 1
        if remaining < 0 or depth > 12:
            raise ValueError("rule record exceeds structural input limits")
        if type(value) is str:
            if len(value) > MAX_INPUT_BYTES:
                raise ValueError("rule record exceeds input size limit")
        elif type(value) in (dict, list):
            if id(value) in ancestors:
                raise ValueError("rule record contains a cycle")
            if len(value) > 256:
                raise ValueError("rule record exceeds structural input limits")
            ancestors = ancestors + (id(value),)
            if type(value) is dict:
                for key, item in value.items():
                    inspect(key, depth + 1, ancestors)
                    inspect(item, depth + 1, ancestors)
            else:
                for item in value:
                    inspect(item, depth + 1, ancestors)
        elif value is not None and type(value) not in (bool, int, float):
            raise ValueError("rule record must be JSON-serializable")

    inspect(record, 0, ())
    try:
        size = 0
        encoder = json.JSONEncoder(sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        for chunk in encoder.iterencode(record):
            size += len(chunk.encode("utf-8"))
            if size > MAX_INPUT_BYTES:
                raise ValueError(f"rule record exceeds the {MAX_INPUT_BYTES} byte input limit")
    except ValueError as exc:
        if "byte input limit" in str(exc):
            raise
        raise ValueError("rule record must be JSON-serializable") from exc
    except (TypeError, RecursionError) as exc:
        raise ValueError("rule record must be JSON-serializable") from exc


def _parse_node(value: object, depth: int, path: tuple[int, ...]) -> tuple[RuleNode, int]:
    """Recursively parse one node; returns (node, subtree node count)."""
    if depth > MAX_DEPTH:
        raise ValueError(f"rule tree may be at most {MAX_DEPTH} levels deep")
    if type(value) is not dict:
        raise ValueError("rule node must be a JSON-like dict")
    if id(value) in path:
        raise ValueError("rule tree contains a cycle")
    path = path + (id(value),)
    if set(value) == {"op", "children"}:
        op = value["op"]
        if type(op) is not str or op not in GROUP_OPERATORS:
            raise ValueError("group op must be 'and' or 'or'")
        children = value["children"]
        if type(children) is not list or not children:
            raise ValueError("group children must be a non-empty list")
        parsed_children = [_parse_node(child, depth + 1, path) for child in children]
        node = RuleNode(kind=op, children=tuple(child for child, _ in parsed_children))
        return node, sum(count for _, count in parsed_children) + 1
    if set(value) == {"field", "op", "value"}:
        field = value["field"]
        if type(field) is not str or field not in ALLOWED_FIELDS:
            raise ValueError("condition field must be one of the allowlisted fields")
        op = value["op"]
        if type(op) is not str or op not in ALLOWED_OPERATORS:
            raise ValueError("condition op must be one of eq, gt, gte, lt, lte")
        threshold = value["value"]
        if type(threshold) is not int:
            raise ValueError("condition value must be an integer (booleans are not accepted)")
        if threshold < 0 or threshold > MAX_FIELD_VALUE:
            raise ValueError("condition value must be a nonnegative bounded integer")
        return RuleNode(kind="condition", field=field, op=op, value=threshold), 1
    raise ValueError("rule node must be a group {op, children} or a condition {field, op, value}")


def parse_rule_record(record: object) -> ReminderRule:
    """Parse a strict versioned JSON-like dict record into an immutable rule."""
    _check_input_size(record)
    if type(record) is not dict:
        raise ValueError("rule record must be a JSON-like dict")
    if set(record) != {"schema_version", "rule_id", "enabled", "root"}:
        raise ValueError("rule record must contain exactly schema_version, rule_id, enabled and root")
    version = record["schema_version"]
    if type(version) is not int or version != RULE_SCHEMA_VERSION:
        raise ValueError(f"unsupported rule schema_version {version!r}")
    rule_id = record["rule_id"]
    if type(rule_id) is not str or not rule_id.strip() or len(rule_id) > MAX_RULE_ID_LENGTH:
        raise ValueError(f"rule_id must be a non-empty string of at most {MAX_RULE_ID_LENGTH} characters")
    enabled = record["enabled"]
    if type(enabled) is not bool:
        raise ValueError("enabled must be a boolean")
    root, node_count = _parse_node(record["root"], depth=1, path=())
    if node_count > MAX_NODES:
        raise ValueError(f"rule tree may contain at most {MAX_NODES} nodes")
    return ReminderRule(
        rule_id=rule_id,
        enabled=enabled,
        root=root,
        schema_version=version,
        referenced_fields=_collect_fields(root),
    )


class _EvidenceProblem(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _validated_evidence(referenced: frozenset[str], evidence: object) -> dict[str, int]:
    if type(evidence) is not dict:
        raise _EvidenceProblem(
            RESULT_INVALID_EVIDENCE,
            "Der Finanznachweis ist ungültig; Ergebnis wird verweigert (fail closed).",
        )
    values: dict[str, int] = {}
    for field in sorted(referenced):
        if field not in evidence:
            raise _EvidenceProblem(
                RESULT_MISSING_EVIDENCE,
                f"Finanznachweis für Feld '{field}' ({FIELD_LABELS[field]}) fehlt; "
                "Ergebnis wird verweigert (fail closed).",
            )
        value = evidence[field]
        if type(value) is not int or value < 0 or value > MAX_FIELD_VALUE:
            raise _EvidenceProblem(
                RESULT_INVALID_EVIDENCE,
                f"Finanznachweis für Feld '{field}' ({FIELD_LABELS[field]}) ist ungültig; "
                "Ergebnis wird verweigert (fail closed).",
            )
        values[field] = value
    return values


def _node_matches(node: RuleNode, values: dict[str, int]) -> bool:
    if node.is_group:
        if node.kind == "and":
            return all(_node_matches(child, values) for child in node.children)
        return any(_node_matches(child, values) for child in node.children)
    return _OPERANDS[node.op](values[node.field], node.value)


def evaluate_rule(rule: ReminderRule, evidence: object) -> RuleEvaluation:
    """Fail-closed evaluation of a parsed rule against numeric financial evidence."""
    if not isinstance(rule, ReminderRule):
        raise TypeError("rule must be a ReminderRule")
    # Public frozen dataclasses can still be constructed/replaced by callers.
    # Never trust their cached referenced_fields or an unvalidated root.
    count = 0

    def validate_node(node: RuleNode, depth: int) -> None:
        nonlocal count
        count += 1
        if count > MAX_NODES or depth > MAX_DEPTH or type(node) is not RuleNode:
            raise ValueError("invalid or oversized rule tree")
        if type(node.kind) is not str:
            raise ValueError("invalid rule node kind")
        if type(node.children) is not tuple:
            raise ValueError("rule children must be an immutable tuple")
        if node.is_group:
            if not node.children or node.field != "" or node.op != "" or node.value != 0:
                raise ValueError("invalid group node")
            for child in node.children:
                validate_node(child, depth + 1)
        elif node.kind != "condition" or node.children:
            raise ValueError("invalid condition node")

    validate_node(rule.root, 1)
    rule = parse_rule_record(rule.to_record())
    if not rule.enabled:
        return RuleEvaluation(False, RESULT_RULE_DISABLED, "Regel ist deaktiviert; keine Erinnerung.")
    try:
        values = _validated_evidence(rule.referenced_fields, evidence)
    except _EvidenceProblem as problem:
        return RuleEvaluation(False, problem.code, problem.message)
    if _node_matches(rule.root, values):
        return RuleEvaluation(
            True,
            RESULT_ELIGIBLE,
            "Regelbedingungen erfüllt; keine Aussage über Einwilligung oder Versandfreigabe.",
        )
    return RuleEvaluation(False, RESULT_NOT_ELIGIBLE, "Regel nicht erfüllt; keine Erinnerung.")


def disabled_default_record() -> dict:
    """Return the default rule record; automatic reminders stay OFF by default."""
    return {
        "schema_version": RULE_SCHEMA_VERSION,
        "rule_id": "rl15-default",
        "enabled": False,
        "root": {"field": "outstanding_cents", "op": "gte", "value": 0},
    }
