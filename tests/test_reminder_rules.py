"""Fail-first regressions for the RL-15 DP-044 bounded reminder-rule foundation."""

from __future__ import annotations

import dataclasses
import importlib.util
import json
import unittest
from pathlib import Path

from app.services import reminder_rules as rr

MODULE_PATH = Path(__file__).resolve().parents[1] / "app" / "services" / "reminder_rules.py"
ALL_EVIDENCE = {"outstanding_cents": 5000, "days_since_payment": 30, "overdue_days": 14}


def condition(field: str, op: str, value: object) -> dict:
    return {"field": field, "op": op, "value": value}


def group(op: str, *children: dict) -> dict:
    return {"op": op, "children": list(children)}


def record(root: dict, *, enabled: object = True, rule_id: object = "test-rule", schema_version: object = 1) -> dict:
    return {"schema_version": schema_version, "rule_id": rule_id, "enabled": enabled, "root": root}


def make_rule(root: dict, **kwargs: object) -> rr.ReminderRule:
    return rr.parse_rule_record(record(root, **kwargs))


class IndependentSafetyTests(unittest.TestCase):
    def test_deep_and_shared_inputs_rejected_before_serialization(self):
        root = condition("outstanding_cents", "gte", 1)
        for _ in range(1500):
            root = group("and", root)
        with self.assertRaises(ValueError):
            rr.parse_rule_record(record(root))
        root = condition("outstanding_cents", "gte", 1)
        for _ in range(13):
            root = group("or", root, root)
        with self.assertRaises(ValueError):
            rr.parse_rule_record(record(root))

    def test_constructed_objects_cannot_omit_required_evidence(self):
        rule = make_rule(group("or", condition("outstanding_cents", "gte", 1), condition("overdue_days", "gte", 1)))
        forged = dataclasses.replace(rule, referenced_fields=frozenset({"outstanding_cents"}))
        result = rr.evaluate_rule(forged, {"outstanding_cents": 2})
        self.assertFalse(result.eligible)
        self.assertEqual(result.code, rr.RESULT_MISSING_EVIDENCE)
        empty = rr.ReminderRule("empty", True, rr.RuleNode("and"), 1)
        with self.assertRaises(ValueError):
            rr.evaluate_rule(empty, {})

    def test_match_does_not_claim_consent_or_sending_permission(self):
        result = rr.evaluate_rule(make_rule(condition("outstanding_cents", "gte", 1)), ALL_EVIDENCE)
        self.assertTrue(result.eligible)
        self.assertIn("keine Aussage", result.message)
        self.assertIn("Einwilligung", result.message)
        self.assertIn("Versandfreigabe", result.message)


class LimitContractTests(unittest.TestCase):
    def test_bounded_limits_match_spec(self):
        self.assertEqual(
            (rr.MAX_DEPTH, rr.MAX_NODES, rr.MAX_INPUT_BYTES, rr.MAX_FIELD_VALUE, rr.RULE_SCHEMA_VERSION),
            (4, 32, 8192, 10**12, 1),
        )
        self.assertEqual(rr.ALLOWED_FIELDS, frozenset({"outstanding_cents", "days_since_payment", "overdue_days"}))
        self.assertEqual(rr.ALLOWED_OPERATORS, frozenset({"eq", "gt", "gte", "lt", "lte"}))

    def test_no_arbitrary_predicate_mechanisms(self):
        source = MODULE_PATH.read_text(encoding="utf-8")
        for forbidden in ("eval(", "exec(", "sqlite", "subprocess", "socket", "requests", "urllib", "smtplib"):
            self.assertNotIn(forbidden, source, forbidden)


class ParseAcceptanceTests(unittest.TestCase):
    def test_single_condition_root(self):
        rule = make_rule(condition("outstanding_cents", "gte", 5000))
        self.assertTrue(rule.enabled and rule.schema_version == 1)
        self.assertEqual(rule.referenced_fields, frozenset({"outstanding_cents"}))

    def test_nested_groups_and_referenced_fields(self):
        tree = group(
            "and",
            group("or", condition("outstanding_cents", "gte", 5000), condition("overdue_days", "gt", 7)),
            condition("days_since_payment", "gte", 30),
        )
        rule = make_rule(tree)
        self.assertEqual(rule.referenced_fields, frozenset({"outstanding_cents", "overdue_days", "days_since_payment"}))
        self.assertEqual(rule.to_record()["root"], tree)

    def test_max_threshold_and_rule_id_accepted(self):
        self.assertTrue(make_rule(condition("outstanding_cents", "eq", rr.MAX_FIELD_VALUE)).enabled)
        self.assertEqual(make_rule(condition("overdue_days", "lt", 1), rule_id="r" * 128).rule_id, "r" * 128)

    def test_roundtrip(self):
        tree = group(
            "and",
            condition("outstanding_cents", "gte", 5000),
            group("or", condition("overdue_days", "lt", 7), condition("days_since_payment", "eq", 30)),
        )
        rule = make_rule(tree, enabled=False, rule_id="roundtrip")
        self.assertEqual(rr.parse_rule_record(rule.to_record()), rule)

    def test_nodes_and_rule_are_immutable(self):
        rule = make_rule(condition("outstanding_cents", "gte", 1))
        with self.assertRaises(dataclasses.FrozenInstanceError):
            rule.rule_id = "other"
        with self.assertRaises(dataclasses.FrozenInstanceError):
            rule.root.value = 2


class ParseRejectionTests(unittest.TestCase):
    def reject(self, root: object, **kwargs: object) -> None:
        with self.assertRaises(ValueError):
            rr.parse_rule_record(record(root, **kwargs))

    def expect_error(self, payload: object, label: object) -> None:
        with self.subTest(label=label), self.assertRaises(ValueError):
            rr.parse_rule_record(payload)

    def test_non_dict_records(self):
        for bad in ([], "rule", None, 5, b"x"):
            self.expect_error(bad, bad)

    def test_non_json_serializable_record(self):
        bad = record(condition("outstanding_cents", "gte", 1))
        bad["extra"] = {1, 2}
        self.expect_error(bad, "non-json-serializable")

    def test_top_level_key_set(self):
        base = record(condition("overdue_days", "gte", 0))
        for key in ("schema_version", "rule_id", "enabled", "root"):
            missing = dict(base)
            del missing[key]
            self.expect_error(missing, f"missing {key}")
        extra = dict(base)
        extra["sql"] = "SELECT 1"
        self.expect_error(extra, "extra key")

    def test_schema_version(self):
        for version in (2, 0, "1", True, None):
            self.expect_error(record(condition("overdue_days", "gte", 0), schema_version=version), version)

    def test_rule_id(self):
        for rule_id in ("", "   ", "x" * 129, 5, True, None):
            self.expect_error(record(condition("overdue_days", "gte", 0), rule_id=rule_id), rule_id)

    def test_enabled(self):
        for enabled in (1, 0, "yes", "false", None):
            self.expect_error(record(condition("overdue_days", "gte", 0), enabled=enabled), enabled)

    def test_nodes_must_be_dicts(self):
        for bad in (["and"], "and", 3, None):
            with self.subTest(bad=bad):
                self.reject(bad)

    def test_unknown_node_keys(self):
        bad = condition("overdue_days", "gte", 0)
        bad["regex"] = ".*"
        self.reject(bad)
        self.reject({"op": "and", "children": [condition("overdue_days", "gte", 0)], "sql": "1"})
        self.reject({"op": "and", "child": condition("overdue_days", "gte", 0)})

    def test_group_validation(self):
        self.reject({"op": "AND", "children": [condition("overdue_days", "gte", 0)]})
        self.reject({"op": "xor", "children": [condition("overdue_days", "gte", 0)]})
        self.reject({"op": "and", "children": []})
        self.reject({"op": "and", "children": condition("overdue_days", "gte", 0)})

    def test_condition_validation(self):
        self.reject(condition("member_email", "gte", 0))
        self.reject(condition("outstanding_cents", "contains", 0))
        self.reject(condition("outstanding_cents", "GTE", 0))
        self.reject(condition("outstanding_cents", "gte", "50"))
        self.reject(condition("outstanding_cents", "gte", 50.0))
        self.reject(condition("outstanding_cents", "gte", True))
        self.reject(condition("outstanding_cents", "gte", None))
        self.reject(condition("outstanding_cents", "gte", -1))
        self.reject(condition("outstanding_cents", "gte", rr.MAX_FIELD_VALUE + 1))
        self.reject(condition("outstanding_cents", "gte", float("nan")))

    def test_depth_limit(self):
        node = condition("outstanding_cents", "gte", 0)
        for _ in range(3):
            node = group("and", node)
        rr.parse_rule_record(record(node))
        with self.assertRaises(ValueError):
            rr.parse_rule_record(record(group("and", node)))

    def test_node_limit(self):
        full = group("or", *(condition("overdue_days", "gte", 0) for _ in range(31)))
        rr.parse_rule_record(record(full))
        over = group("or", *(condition("overdue_days", "gte", 0) for _ in range(32)))
        with self.assertRaises(ValueError):
            rr.parse_rule_record(record(over))

    def test_cycle_rejected(self):
        node = group("and")
        node["children"].append(node)
        with self.assertRaises(ValueError):
            rr.parse_rule_record(record(node))

    def test_input_size_limit(self):
        base = record(condition("outstanding_cents", "gte", 0))
        base["payload"] = ""
        size = len(json.dumps(base, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8"))
        base["payload"] = "x" * (rr.MAX_INPUT_BYTES - size)
        with self.assertRaises(ValueError) as at_limit:
            rr.parse_rule_record(base)
        self.assertIn("exactly", str(at_limit.exception))
        base["payload"] += "x"
        with self.assertRaises(ValueError) as over_limit:
            rr.parse_rule_record(base)
        self.assertIn("byte", str(over_limit.exception))


class EvaluationTests(unittest.TestCase):
    def evaluate(self, root: dict, evidence: dict, **kwargs: object) -> rr.RuleEvaluation:
        return rr.evaluate_rule(make_rule(root, **kwargs), evidence)

    def test_and_or_correctness(self):
        outstanding = condition("outstanding_cents", "gte", 5000)
        days = condition("days_since_payment", "gte", 30)
        self.assertTrue(self.evaluate(group("and", outstanding, days), ALL_EVIDENCE).eligible)
        self.assertTrue(
            self.evaluate(group("or", condition("outstanding_cents", "gt", 10**6), outstanding), ALL_EVIDENCE).eligible
        )
        self.assertFalse(
            self.evaluate(group("and", outstanding, condition("outstanding_cents", "gt", 10**6)), ALL_EVIDENCE).eligible
        )
        self.assertFalse(
            self.evaluate(
                group("or", condition("outstanding_cents", "gt", 10**6), condition("overdue_days", "lt", 7)),
                ALL_EVIDENCE,
            ).eligible
        )

    def test_all_operators(self):
        expected = {"eq": True, "gt": False, "gte": True, "lt": False, "lte": True}
        for op, is_eligible in expected.items():
            result = self.evaluate(condition("days_since_payment", op, 30), ALL_EVIDENCE)
            self.assertEqual(result.eligible, is_eligible, op)

    def test_nested_group(self):
        tree = group(
            "and",
            group("or", condition("outstanding_cents", "gt", 10**6), condition("overdue_days", "gte", 7)),
            condition("days_since_payment", "gte", 30),
        )
        self.assertTrue(self.evaluate(tree, ALL_EVIDENCE).eligible)
        tree = group(
            "and",
            group("or", condition("outstanding_cents", "gt", 10**6), condition("overdue_days", "gte", 7)),
            condition("days_since_payment", "gte", 31),
        )
        self.assertFalse(self.evaluate(tree, ALL_EVIDENCE).eligible)

    def test_missing_evidence_fails_closed(self):
        cases = (
            (
                group("and", condition("outstanding_cents", "gte", 1), condition("overdue_days", "gte", 1)),
                {"outstanding_cents": 100},
            ),
            (
                group("or", condition("outstanding_cents", "gte", 1), condition("days_since_payment", "gte", 1)),
                {"days_since_payment": 100},
            ),
        )
        for tree, evidence in cases:
            result = rr.evaluate_rule(make_rule(tree), evidence)
            self.assertFalse(result.eligible)
            self.assertEqual(result.code, rr.RESULT_MISSING_EVIDENCE)

    def test_invalid_evidence_fails_closed(self):
        tree = condition("outstanding_cents", "gte", 0)
        for bad in (None, "50", 50.0, float("nan"), float("inf"), True, False, -1, rr.MAX_FIELD_VALUE + 1):
            with self.subTest(bad=bad):
                result = rr.evaluate_rule(make_rule(tree), {"outstanding_cents": bad})
                self.assertFalse(result.eligible)
                self.assertEqual(result.code, rr.RESULT_INVALID_EVIDENCE)
        for bad in (None, [], "evidence", 7):
            with self.subTest(evidence=bad):
                result = rr.evaluate_rule(make_rule(tree), bad)
                self.assertFalse(result.eligible)
                self.assertEqual(result.code, rr.RESULT_INVALID_EVIDENCE)

    def test_unknown_extra_evidence_ignored_no_consent_inference(self):
        rule = make_rule(condition("outstanding_cents", "gte", 100))
        baseline = rr.evaluate_rule(rule, {"outstanding_cents": 200})
        extended = rr.evaluate_rule(rule, {"outstanding_cents": 200, "consent": True, "email": "x@example.invalid"})
        self.assertTrue(baseline.eligible)
        self.assertEqual(baseline.code, extended.code)
        self.assertEqual(baseline.eligible, extended.eligible)

    def test_disabled_rule_never_eligible(self):
        rule = make_rule(condition("outstanding_cents", "gte", 1), enabled=False)
        result = rr.evaluate_rule(rule, ALL_EVIDENCE)
        self.assertFalse(result.eligible)
        self.assertEqual(result.code, rr.RESULT_RULE_DISABLED)

    def test_default_record_is_disabled(self):
        rule = rr.parse_rule_record(rr.disabled_default_record())
        self.assertFalse(rule.enabled)
        self.assertEqual(rule.schema_version, rr.RULE_SCHEMA_VERSION)
        result = rr.evaluate_rule(rule, ALL_EVIDENCE)
        self.assertEqual(result.code, rr.RESULT_RULE_DISABLED)
        self.assertEqual(rr.parse_rule_record(rr.disabled_default_record()), rule)

    def test_deterministic_results(self):
        tree = group(
            "and",
            condition("outstanding_cents", "gte", 5000),
            group("or", condition("overdue_days", "gte", 7), condition("days_since_payment", "eq", 30)),
        )
        first = rr.parse_rule_record(record(tree, rule_id="det"))
        second = rr.parse_rule_record(record(tree, rule_id="det"))
        self.assertEqual(first, second)
        self.assertEqual(rr.evaluate_rule(first, ALL_EVIDENCE), rr.evaluate_rule(second, ALL_EVIDENCE))


class DescriptionTests(unittest.TestCase):
    def test_german_condition_texts(self):
        cases = [
            (condition("outstanding_cents", "gte", 5000), "Erinnerung, wenn offener Betrag mindestens 50,00 €."),
            (condition("outstanding_cents", "eq", 123456), "Erinnerung, wenn offener Betrag genau 1234,56 €."),
            (condition("days_since_payment", "gt", 30), "Erinnerung, wenn Tage seit der letzten Zahlung mehr als 30."),
            (condition("overdue_days", "lte", 7), "Erinnerung, wenn Tage überfällig höchstens 7."),
        ]
        for root, expected in cases:
            self.assertEqual(make_rule(root).description, expected)

    def test_german_group_text(self):
        tree = group(
            "and",
            group("or", condition("outstanding_cents", "gte", 5000), condition("overdue_days", "eq", 0)),
            condition("days_since_payment", "lt", 90),
        )
        self.assertEqual(
            make_rule(tree).description,
            "Erinnerung, wenn ((offener Betrag mindestens 50,00 € oder Tage überfällig genau 0) "
            "und Tage seit der letzten Zahlung weniger als 90).",
        )

    def test_format_eur_cents(self):
        self.assertEqual(rr.format_eur_cents(5000), "50,00 €")
        self.assertEqual(rr.format_eur_cents(0), "0,00 €")
        self.assertEqual(rr.format_eur_cents(123456), "1234,56 €")
        for bad in (True, -1, 1.5, "50"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    rr.format_eur_cents(bad)


class ImportModeTests(unittest.TestCase):
    # Package import mode is exercised by the module-level import of
    # ``app.services.reminder_rules`` at the top of this file.

    def test_flat_file_import(self):
        import sys

        spec = importlib.util.spec_from_file_location("reminder_rules_flat", MODULE_PATH)
        self.assertIsNotNone(spec)
        module = importlib.util.module_from_spec(spec)
        sys.modules["reminder_rules_flat"] = module
        try:
            spec.loader.exec_module(module)
        finally:
            sys.modules.pop("reminder_rules_flat", None)
        rule = module.parse_rule_record(module.disabled_default_record())
        self.assertFalse(rule.enabled)
        result = module.evaluate_rule(rule, {"outstanding_cents": 1})
        self.assertFalse(result.eligible)
        self.assertEqual(result.code, module.RESULT_RULE_DISABLED)
        flat_rule = module.parse_rule_record(
            {
                "schema_version": 1,
                "rule_id": "flat",
                "enabled": True,
                "root": condition("outstanding_cents", "gte", 100),
            }
        )
        self.assertTrue(module.evaluate_rule(flat_rule, {"outstanding_cents": 100}).eligible)


if __name__ == "__main__":
    unittest.main()
