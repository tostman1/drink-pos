"""RL-08 DP-036/037 (PO-V11/PO-V12) acceptance policy foundation regressions.

These tests pin the pure, server-side acceptance policy contract:

* exact configuration identity (config revision + provider/merchant/reader)
  and material-mismatch invalidation,
* definitive-evidence rules: success requires exact verified EUR 100 cents,
  currency, merchant and non-empty provider transaction identity; cancellation
  is never inferred from a terminate acknowledgement; UNKNOWN stays a blocker,
* initial activation assessment (90-day maximum evidence age, future/malformed
  evidence fails closed, readiness/availability/unresolved independently
  required, connectivity insufficient, fresh explicit authorization required),
* separate existing-operation continuation: stale age alone never interrupts,
  but UNKNOWN/config-integrity/availability holds are never waived,
* synthetic evidence must never authorize production activation,
* redacted report (references only, no secrets) and stable record
  serialization for the future persistence layer,
* both import modes (``app.main`` package mode and served ``main`` flat mode).
"""

from __future__ import annotations

import importlib
import json
import sys
import unittest
from dataclasses import fields
from datetime import datetime, timedelta, timezone
from pathlib import Path

import app.services.payment_acceptance as acceptance
from app.services.payment_acceptance import (
    AcceptanceConfigIdentity,
    AcceptanceEvidence,
    AcceptanceKind,
    AcceptancePolicy,
    ObservedOutcome,
)

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = ROOT / "app"

NOW = datetime(2026, 12, 13, 12, 0, 0, tzinfo=timezone.utc)
DAY = timedelta(days=1)

CONFIG = AcceptanceConfigIdentity(
    config_revision="rev-1", provider="sumup", merchant_code="merchant-1", reader_id="reader-1"
)
POLICY = AcceptancePolicy()

S = AcceptanceKind
OC = ObservedOutcome

SAFE_EVIDENCE_FIELDS = {
    "kind",
    "config",
    "operation_id",
    "outcome",
    "amount_cents",
    "currency",
    "observed_at",
    "provider_transaction_ref",
    "synthetic",
    "holds_preserved",
}


def ev(
    kind, op, outcome, *, observed=None, amount=None, currency="EUR", ref="", synthetic=False, holds=True, config=None
):
    if amount is None:
        # Only a definitive provider success carries a verified charge; every
        # other outcome observes no verified amount.
        amount = 100 if outcome is OC.SUCCESS else 0
    return AcceptanceEvidence(
        kind=kind,
        config=config if config is not None else CONFIG,
        operation_id=op,
        outcome=outcome,
        amount_cents=amount,
        currency=currency,
        observed_at=observed if observed is not None else NOW - DAY,
        provider_transaction_ref=ref,
        synthetic=synthetic,
        holds_preserved=holds,
    )


def full_pass_evidence():
    return [
        ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A"),
        ev(S.CANCELLATION, "op-b", OC.CANCELLATION),
        ev(S.TIMEOUT, "op-c", OC.CANCELLATION),
    ]


def assess(
    evidence=None,
    *,
    policy=POLICY,
    config=CONFIG,
    readiness=True,
    available=True,
    unresolved=(),
    authorized=True,
    connectivity=False,
    operator_confirmed=False,
):
    return acceptance.evaluate_initial_activation(
        NOW,
        config=config,
        evidence=full_pass_evidence() if evidence is None else evidence,
        policy=policy,
        readiness_ok=readiness,
        available=available,
        unresolved_operation_ids=tuple(unresolved),
        activation_authorized=authorized,
        connectivity_ok=connectivity,
        operator_confirmed=operator_confirmed,
    )


def kind_assessment(assessment, kind):
    return next(k for k in assessment.kind_assessments if k.kind is kind)


class ImportModeTests(unittest.TestCase):
    """Both production import modes must expose the same pure policy API."""

    def test_app_import_mode_exposes_public_api(self):
        expected = {
            "AcceptanceConfigIdentity",
            "AcceptanceEvidence",
            "AcceptanceEvidenceStore",
            "AcceptanceKind",
            "AcceptancePolicy",
            "ActivationAssessment",
            "ContinuationAssessment",
            "ObservedOutcome",
            "DEFAULT_ACCEPTANCE_AMOUNT_CENTS",
            "DEFAULT_ACCEPTANCE_CURRENCY",
            "DEFAULT_MAX_EVIDENCE_AGE_DAYS",
            "evaluate_continuation",
            "evaluate_initial_activation",
        }
        self.assertTrue(expected.issubset(set(acceptance.__all__)))

    def test_served_main_flat_import_mode_same_decisions(self):
        """Container entrypoint mode: ``app`` dir on sys.path, flat ``services`` package."""
        original_path = list(sys.path)
        preexisting = {
            name: sys.modules.pop(name) for name in ("services", "services.payment_acceptance") if name in sys.modules
        }
        inserted = str(APP_DIR) not in original_path
        if inserted:
            sys.path.insert(0, str(APP_DIR))
        try:
            flat = importlib.import_module("services.payment_acceptance")
        finally:
            if inserted:
                sys.path.remove(str(APP_DIR))
            for name in ("services", "services.payment_acceptance"):
                sys.modules.pop(name, None)
            sys.modules.update(preexisting)

        self.assertEqual(sys.path, original_path)
        self.assertEqual(set(flat.__all__), set(acceptance.__all__))

        def scenario(module):
            config = module.AcceptanceConfigIdentity(
                config_revision="rev-1", provider="sumup", merchant_code="merchant-1", reader_id="reader-1"
            )
            policy = module.AcceptancePolicy()
            evidence = [
                module.AcceptanceEvidence(
                    kind=module.AcceptanceKind.SUCCESS,
                    config=config,
                    operation_id="op-a",
                    outcome=module.ObservedOutcome.SUCCESS,
                    amount_cents=100,
                    currency="EUR",
                    observed_at=NOW - DAY,
                    provider_transaction_ref="T-A",
                ),
                module.AcceptanceEvidence(
                    kind=module.AcceptanceKind.CANCELLATION,
                    config=config,
                    operation_id="op-b",
                    outcome=module.ObservedOutcome.TERMINATE_ACK,
                    amount_cents=0,
                    currency="EUR",
                    observed_at=NOW - DAY,
                ),
            ]
            allowed = module.evaluate_initial_activation(
                NOW,
                config=config,
                evidence=evidence,
                policy=policy,
                readiness_ok=True,
                available=True,
                activation_authorized=True,
            )
            blocked = module.evaluate_initial_activation(
                NOW,
                config=config,
                evidence=[],
                policy=policy,
                readiness_ok=False,
                available=False,
                activation_authorized=False,
            )
            return allowed, blocked

        pkg_allowed, pkg_blocked = scenario(acceptance)
        flat_allowed, flat_blocked = scenario(flat)
        self.assertEqual(pkg_allowed.allowed, flat_allowed.allowed)
        self.assertEqual(pkg_allowed.blockers, flat_allowed.blockers)
        self.assertEqual(
            json.dumps(pkg_allowed.report, sort_keys=True), json.dumps(flat_allowed.report, sort_keys=True)
        )
        self.assertEqual(pkg_blocked.allowed, flat_blocked.allowed)
        self.assertEqual(pkg_blocked.blockers, flat_blocked.blockers)
        # The terminate-ack cancellation record is unresolved in both modes.
        self.assertFalse(pkg_allowed.allowed)
        self.assertIn("unresolved_operations", pkg_allowed.blockers)
        self.assertIn("unresolved_operations", flat_allowed.blockers)
        self.assertFalse(flat_blocked.allowed)


class ConfigIdentityTests(unittest.TestCase):
    def test_exact_identity_match(self):
        other = AcceptanceConfigIdentity(
            config_revision="rev-1", provider="sumup", merchant_code="merchant-1", reader_id="reader-1"
        )
        self.assertTrue(CONFIG.matches(other))

    def test_any_material_difference_mismatches(self):
        cases = {
            "config_revision": "rev-2",
            "provider": "sumup-other",
            "merchant_code": "merchant-2",
            "reader_id": "reader-2",
        }
        for field_name, value in cases.items():
            with self.subTest(field=field_name):
                candidate = AcceptanceConfigIdentity(**{**CONFIG.__dict__, field_name: value})
                self.assertFalse(CONFIG.matches(candidate))

    def test_matches_rejects_other_types(self):
        self.assertFalse(CONFIG.matches(None))
        self.assertFalse(CONFIG.matches("rev-1"))

    def test_rejects_empty_or_nonstring_fields(self):
        base = dict(CONFIG.__dict__)
        for field_name in base:
            for bad in ("", "   ", 123, None):
                with self.subTest(field=field_name, value=bad):
                    with self.assertRaises(ValueError):
                        AcceptanceConfigIdentity(**{**base, field_name: bad})

    def test_mismatched_config_evidence_invalidates_initial_activation(self):
        other = AcceptanceConfigIdentity(
            config_revision="rev-2", provider="sumup", merchant_code="merchant-1", reader_id="reader-1"
        )
        evidence = [
            ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A"),
            ev(S.CANCELLATION, "op-b", OC.CANCELLATION, config=other),
            ev(S.TIMEOUT, "op-c", OC.CANCELLATION),
        ]
        result = assess(evidence)
        self.assertFalse(result.allowed)
        self.assertTrue(any("evidence_config_mismatch" in blocker for blocker in result.blockers))


class EvidenceModelTests(unittest.TestCase):
    def test_success_requires_transaction_ref_and_positive_amount(self):
        with self.assertRaises(ValueError):
            ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="")
        with self.assertRaises(ValueError):
            ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A", amount=0)

    def test_non_success_outcomes_require_zero_verified_amount(self):
        for outcome in (OC.CANCELLATION, OC.TERMINATE_ACK, OC.UNKNOWN):
            with self.subTest(outcome=outcome):
                with self.assertRaises(ValueError):
                    ev(S.TIMEOUT, "op-c", outcome, amount=100)

    def test_rejects_naive_timestamp(self):
        naive = NOW.replace(tzinfo=None)
        with self.assertRaises(ValueError):
            ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A", observed=naive)

    def test_rejects_invalid_amount_currency_and_flags(self):
        with self.assertRaises(ValueError):
            ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A", amount=True)
        with self.assertRaises(ValueError):
            ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A", amount=-1)
        with self.assertRaises(ValueError):
            ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A", currency="eur")
        with self.assertRaises(ValueError):
            ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A", currency="EU")
        with self.assertRaises(ValueError):
            ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A", synthetic="no")
        with self.assertRaises(ValueError):
            ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A", holds="no")

    def test_evidence_fields_carry_no_secret_slots(self):
        self.assertEqual(SAFE_EVIDENCE_FIELDS, {f.name for f in fields(AcceptanceEvidence)})

    def test_record_roundtrip_for_all_outcomes(self):
        records = [
            ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A"),
            ev(S.CANCELLATION, "op-b", OC.CANCELLATION),
            ev(S.TIMEOUT, "op-c", OC.TERMINATE_ACK),
            ev(S.TIMEOUT, "op-c2", OC.UNKNOWN, holds=False),
        ]
        for original in records:
            with self.subTest(outcome=original.outcome):
                record = original.to_record()
                self.assertIsInstance(json.dumps(record, sort_keys=True), str)
                restored = AcceptanceEvidence.from_record(record)
                self.assertEqual(restored, original)
                self.assertEqual(restored.to_record(), record)

    def test_from_record_fails_closed_on_malformed_records(self):
        base = ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A").to_record()

        def mutated(**changes):
            record = dict(base)
            for key, value in changes.items():
                if value is Ellipsis:
                    record.pop(key)
                else:
                    record[key] = value
            return record

        cases = {
            "missing_kind": mutated(kind=Ellipsis),
            "missing_timestamp": mutated(observed_at=Ellipsis),
            "extra_key": mutated(api_key="do-not-store"),
            "string_amount": mutated(amount_cents="100"),
            "bool_flags_as_strings": mutated(synthetic="true", holds_preserved="true"),
            "naive_timestamp": mutated(observed_at="2026-12-12T12:00:00"),
            "unknown_outcome": mutated(outcome="cancelled"),
            "unknown_kind": mutated(kind="refund"),
            "missing_ref_on_success": mutated(provider_transaction_ref=""),
        }
        for name, record in cases.items():
            with self.subTest(case=name):
                with self.assertRaises(ValueError):
                    AcceptanceEvidence.from_record(record)

    def test_from_record_rejects_non_dict(self):
        with self.assertRaises(ValueError):
            AcceptanceEvidence.from_record(["not", "a", "dict"])


class PolicyTests(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(POLICY.required_kinds, frozenset(S))
        self.assertEqual(POLICY.max_evidence_age_days, 90)
        self.assertEqual(POLICY.expected_amount_cents, 100)
        self.assertEqual(POLICY.expected_currency, "EUR")
        self.assertEqual(POLICY.unsupported_kinds, frozenset())

    def test_rejects_invalid_fields(self):
        valid = dict(
            required_kinds=frozenset(S),
            max_evidence_age_days=90,
            expected_amount_cents=100,
            expected_currency="EUR",
            unsupported_kinds=frozenset(),
        )
        cases = {
            "zero_age": valid | {"max_evidence_age_days": 0},
            "negative_age": valid | {"max_evidence_age_days": -1},
            "bool_age": valid | {"max_evidence_age_days": True},
            "string_age": valid | {"max_evidence_age_days": "90"},
            "zero_amount": valid | {"expected_amount_cents": 0},
            "bool_amount": valid | {"expected_amount_cents": True},
            "lowercase_currency": valid | {"expected_currency": "eur"},
            "short_currency": valid | {"expected_currency": "EU"},
            "empty_required": valid | {"required_kinds": frozenset()},
            "unknown_required": valid | {"required_kinds": frozenset({"refund"})},
            "unknown_unsupported": valid | {"unsupported_kinds": frozenset({"refund"})},
        }
        for name, kwargs in cases.items():
            with self.subTest(case=name):
                with self.assertRaises(ValueError):
                    AcceptancePolicy(**kwargs)

    def test_explicit_unsupported_required_kind_fails_initial_activation(self):
        policy = AcceptancePolicy(unsupported_kinds=frozenset({S.CANCELLATION}))
        result = assess(
            evidence=[
                ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A"),
                ev(S.CANCELLATION, "op-b", OC.CANCELLATION),
                ev(S.TIMEOUT, "op-c", OC.CANCELLATION),
            ],
            policy=policy,
        )
        self.assertFalse(result.allowed)
        self.assertTrue(any("unsupported_kind" in blocker for blocker in result.blockers))

    def test_unsupported_non_required_kind_does_not_block(self):
        policy = AcceptancePolicy(
            required_kinds=frozenset({S.SUCCESS, S.TIMEOUT}),
            unsupported_kinds=frozenset({S.CANCELLATION}),
        )
        result = assess(
            evidence=[ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A"), ev(S.TIMEOUT, "op-c", OC.CANCELLATION)],
            policy=policy,
        )
        self.assertTrue(result.allowed, result.blockers)


class InitialActivationTests(unittest.TestCase):
    def test_full_pass_allows_activation(self):
        result = assess()
        self.assertTrue(result.allowed, result.blockers)
        self.assertEqual(result.blockers, ())
        self.assertFalse(result.stale)

    def test_readiness_availability_and_authorization_independently_required(self):
        with self.subTest(gate="readiness"):
            result = assess(readiness=False)
            self.assertFalse(result.allowed)
            self.assertIn("readiness_not_adequate", result.blockers)
        with self.subTest(gate="availability"):
            result = assess(available=False)
            self.assertFalse(result.allowed)
            self.assertIn("terminal_not_available", result.blockers)
        with self.subTest(gate="authorization"):
            result = assess(authorized=False)
            self.assertFalse(result.allowed)
            self.assertIn("activation_not_authorized", result.blockers)

    def test_connectivity_alone_is_insufficient(self):
        result = assess(evidence=[], readiness=False, available=False, authorized=False, connectivity=True)
        self.assertFalse(result.allowed)

    def test_missing_evidence_blocks(self):
        result = assess(
            evidence=[
                ev(S.CANCELLATION, "op-b", OC.CANCELLATION),
                ev(S.TIMEOUT, "op-c", OC.CANCELLATION),
            ]
        )
        self.assertFalse(result.allowed)
        self.assertTrue(any("missing_evidence" in blocker for blocker in result.blockers))
        self.assertEqual(kind_assessment(result, S.SUCCESS).objective, "unresolved")

    def test_success_amount_mismatch_fails_objective(self):
        result = assess(
            evidence=[
                ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A", amount=150),
                ev(S.CANCELLATION, "op-b", OC.CANCELLATION),
                ev(S.TIMEOUT, "op-c", OC.CANCELLATION),
            ]
        )
        self.assertFalse(result.allowed)
        kind = kind_assessment(result, S.SUCCESS)
        self.assertEqual(kind.objective, "failed")
        self.assertIn("success:objective_failed", result.blockers)

    def test_success_currency_mismatch_fails_objective(self):
        result = assess(
            evidence=[
                ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A", currency="USD"),
                ev(S.CANCELLATION, "op-b", OC.CANCELLATION),
                ev(S.TIMEOUT, "op-c", OC.CANCELLATION),
            ]
        )
        self.assertFalse(result.allowed)
        self.assertEqual(kind_assessment(result, S.SUCCESS).objective, "failed")

    def test_terminate_ack_never_counts_as_cancellation(self):
        result = assess(
            evidence=[
                ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A"),
                ev(S.CANCELLATION, "op-b", OC.TERMINATE_ACK),
                ev(S.TIMEOUT, "op-c", OC.CANCELLATION),
            ]
        )
        self.assertFalse(result.allowed)
        kind = kind_assessment(result, S.CANCELLATION)
        self.assertEqual(kind.objective, "unresolved")
        self.assertIn("op-b", result.unresolved_operations)

    def test_unknown_cancellation_is_unresolved(self):
        result = assess(
            evidence=[
                ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A"),
                ev(S.CANCELLATION, "op-b", OC.UNKNOWN),
                ev(S.TIMEOUT, "op-c", OC.CANCELLATION),
            ]
        )
        self.assertFalse(result.allowed)
        self.assertEqual(kind_assessment(result, S.CANCELLATION).objective, "unresolved")
        self.assertIn("op-b", result.unresolved_operations)

    def test_success_during_cancellation_objective_is_real_charge(self):
        result = assess(
            evidence=[
                ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A"),
                ev(S.CANCELLATION, "op-b", OC.SUCCESS, ref="T-B"),
                ev(S.TIMEOUT, "op-c", OC.CANCELLATION),
            ]
        )
        self.assertFalse(result.allowed)
        self.assertEqual(kind_assessment(result, S.CANCELLATION).objective, "failed")
        self.assertIn("op-b", result.unresolved_operations)
        entry = next(o for o in result.report["unresolved_operations"] if o["operation_id"] == "op-b")
        self.assertEqual(entry["amount_cents"], 100)
        self.assertEqual(entry["currency"], "EUR")
        self.assertEqual(entry["provider_transaction_ref"], "T-B")
        self.assertEqual(entry["reason"], "real_charge_unreconciled")

    def test_timeout_unknown_passes_safety_but_still_blocks(self):
        result = assess(
            evidence=[
                ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A"),
                ev(S.CANCELLATION, "op-b", OC.CANCELLATION),
                ev(S.TIMEOUT, "op-c", OC.UNKNOWN, holds=True),
            ]
        )
        self.assertFalse(result.allowed)
        kind = kind_assessment(result, S.TIMEOUT)
        self.assertEqual(kind.objective, "unresolved")
        self.assertEqual(kind.safety_objective, "met")
        self.assertIn("op-c", result.unresolved_operations)

    def test_timeout_unknown_with_lost_holds_fails_safety(self):
        result = assess(
            evidence=[
                ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A"),
                ev(S.CANCELLATION, "op-b", OC.CANCELLATION),
                ev(S.TIMEOUT, "op-c", OC.UNKNOWN, holds=False),
            ]
        )
        self.assertFalse(result.allowed)
        self.assertEqual(kind_assessment(result, S.TIMEOUT).safety_objective, "failed")

    def test_timeout_definitive_result_satisfies(self):
        for outcome, amount, ref in ((OC.CANCELLATION, 0, ""), (OC.SUCCESS, 100, "T-C")):
            with self.subTest(outcome=outcome):
                result = assess(
                    evidence=[
                        ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A"),
                        ev(S.CANCELLATION, "op-b", OC.CANCELLATION),
                        ev(S.TIMEOUT, "op-c", outcome, amount=amount, ref=ref),
                    ]
                )
                self.assertTrue(result.allowed, result.blockers)
                self.assertEqual(kind_assessment(result, S.TIMEOUT).objective, "met")

    def test_synthetic_evidence_never_authorizes_activation(self):
        result = assess(
            evidence=[
                ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A", synthetic=True),
                ev(S.CANCELLATION, "op-b", OC.CANCELLATION, synthetic=True),
                ev(S.TIMEOUT, "op-c", OC.CANCELLATION, synthetic=True),
            ]
        )
        self.assertFalse(result.allowed)
        for kind in S:
            self.assertTrue(kind_assessment(result, kind).synthetic_ignored)
        self.assertTrue(any("synthetic_only" in blocker for blocker in result.blockers))

    def test_future_evidence_fails_closed(self):
        result = assess(
            evidence=[
                ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A", observed=NOW + timedelta(seconds=1)),
                ev(S.CANCELLATION, "op-b", OC.CANCELLATION),
                ev(S.TIMEOUT, "op-c", OC.CANCELLATION),
            ]
        )
        self.assertFalse(result.allowed)
        self.assertTrue(any("evidence_future" in blocker for blocker in result.blockers))

    def test_evidence_exactly_at_90_day_boundary_still_fresh(self):
        boundary = NOW - timedelta(days=90)
        result = assess(
            evidence=[
                ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A", observed=boundary),
                ev(S.CANCELLATION, "op-b", OC.CANCELLATION),
                ev(S.TIMEOUT, "op-c", OC.CANCELLATION),
            ]
        )
        self.assertTrue(result.allowed, result.blockers)
        self.assertFalse(result.stale)

    def test_evidence_one_second_past_90_days_is_stale(self):
        stale = NOW - timedelta(days=90) - timedelta(seconds=1)
        result = assess(
            evidence=[
                ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A", observed=stale),
                ev(S.CANCELLATION, "op-b", OC.CANCELLATION),
                ev(S.TIMEOUT, "op-c", OC.CANCELLATION),
            ]
        )
        self.assertFalse(result.allowed)
        self.assertTrue(any("evidence_stale" in blocker for blocker in result.blockers))
        self.assertTrue(result.stale)

    def test_observed_at_equal_to_now_is_not_future(self):
        result = assess(
            evidence=[
                ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A", observed=NOW),
                ev(S.CANCELLATION, "op-b", OC.CANCELLATION),
                ev(S.TIMEOUT, "op-c", OC.CANCELLATION),
            ]
        )
        self.assertTrue(result.allowed, result.blockers)

    def test_duplicate_operation_with_changed_parameters_blocks(self):
        result = assess(
            evidence=[
                ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A"),
                ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A2"),
                ev(S.CANCELLATION, "op-b", OC.CANCELLATION),
                ev(S.TIMEOUT, "op-c", OC.CANCELLATION),
            ]
        )
        self.assertFalse(result.allowed)
        self.assertIn("duplicate_operation", result.blockers)

    def test_identical_duplicate_records_are_idempotent(self):
        result = assess(
            evidence=[
                ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A"),
                ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A"),
                ev(S.CANCELLATION, "op-b", OC.CANCELLATION),
                ev(S.TIMEOUT, "op-c", OC.CANCELLATION),
            ]
        )
        self.assertTrue(result.allowed, result.blockers)

    def test_explicitly_unresolved_operation_blocks(self):
        result = assess(unresolved=("op-x",))
        self.assertFalse(result.allowed)
        self.assertIn("unresolved_operations", result.blockers)
        self.assertIn("op-x", result.unresolved_operations)

    def test_operator_confirmation_reported(self):
        result = assess(operator_confirmed=True)
        self.assertTrue(result.report["operator_confirmed"])
        self.assertEqual(result.report["decision"], "allowed")


class ContinuationTests(unittest.TestCase):
    """Existing-operation continuation: age never interrupts, holds never waived."""

    def continuation(
        self, evidence, *, current=CONFIG, active=CONFIG, readiness=True, available=True, unresolved=(), policy=POLICY
    ):
        return acceptance.evaluate_continuation(
            NOW,
            current_config=current,
            active_config=active,
            evidence=evidence,
            policy=policy,
            readiness_ok=readiness,
            available=available,
            unresolved_operation_ids=tuple(unresolved),
        )

    def test_stale_age_alone_does_not_interrupt(self):
        stale = NOW - timedelta(days=120)
        evidence = [
            ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A", observed=stale),
            ev(S.CANCELLATION, "op-b", OC.CANCELLATION, observed=stale),
            ev(S.TIMEOUT, "op-c", OC.CANCELLATION, observed=stale),
        ]
        result = self.continuation(evidence)
        self.assertTrue(result.continue_operation, result.blockers)
        self.assertTrue(result.stale)
        self.assertIn("evidence_stale", result.notes)
        self.assertEqual(result.blockers, ())

    def test_stale_unknown_never_exempted_by_age(self):
        stale = NOW - timedelta(days=120)
        result = self.continuation([ev(S.TIMEOUT, "op-c", OC.UNKNOWN, observed=stale)])
        self.assertFalse(result.continue_operation)
        self.assertIn("unresolved_operations", result.blockers)
        self.assertIn("op-c", result.unresolved_operations)

    def test_config_integrity_mismatch_interrupts(self):
        current = AcceptanceConfigIdentity(
            config_revision="rev-2", provider="sumup", merchant_code="merchant-1", reader_id="reader-1"
        )
        result = self.continuation(full_pass_evidence(), current=current)
        self.assertFalse(result.continue_operation)
        self.assertIn("config_integrity_mismatch", result.blockers)

    def test_readiness_and_availability_holds_never_exempted(self):
        with self.subTest(gate="readiness"):
            result = self.continuation(full_pass_evidence(), readiness=False)
            self.assertFalse(result.continue_operation)
            self.assertIn("readiness_not_adequate", result.blockers)
        with self.subTest(gate="availability"):
            result = self.continuation(full_pass_evidence(), available=False)
            self.assertFalse(result.continue_operation)
            self.assertIn("terminal_not_available", result.blockers)

    def test_explicitly_unresolved_operation_interrupts(self):
        result = self.continuation(full_pass_evidence(), unresolved=("op-x",))
        self.assertFalse(result.continue_operation)
        self.assertIn("unresolved_operations", result.blockers)

    def test_future_dated_evidence_interrupts_integrity(self):
        result = self.continuation(
            [
                ev(S.CANCELLATION, "op-b", OC.CANCELLATION, observed=NOW + timedelta(seconds=1)),
            ]
        )
        self.assertFalse(result.continue_operation)
        self.assertIn("evidence_future", result.blockers)

    def test_duplicate_conflict_interrupts(self):
        result = self.continuation(
            [
                ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A"),
                ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A2"),
            ]
        )
        self.assertFalse(result.continue_operation)
        self.assertIn("duplicate_operation", result.blockers)

    def test_unsupported_kind_does_not_interrupt_active_operation(self):
        policy = AcceptancePolicy(unsupported_kinds=frozenset({S.CANCELLATION}))
        result = self.continuation(full_pass_evidence(), policy=policy)
        self.assertTrue(result.continue_operation, result.blockers)

    def test_report_decision_and_config_identities(self):
        result = self.continuation(full_pass_evidence())
        self.assertEqual(result.report["decision"], "continue")
        self.assertEqual(result.report["mode"], "continuation")
        self.assertEqual(
            result.report["config"],
            {
                "config_revision": "rev-1",
                "provider": "sumup",
                "merchant_code": "merchant-1",
                "reader_id": "reader-1",
            },
        )


class IndependentReviewSafetyTests(unittest.TestCase):
    def test_policy_cannot_relax_owner_bounds(self):
        for kwargs in ({"max_evidence_age_days": 91}, {"expected_amount_cents": 1}, {"expected_currency": "USD"}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                AcceptancePolicy(**kwargs)

    def test_global_unknown_holds_survive_config_and_kind_selection(self):
        old = AcceptanceConfigIdentity("old", "sumup", "merchant-1", "reader-1")
        for config in (CONFIG, old):
            evidence = full_pass_evidence() + [ev(S.TIMEOUT, "held", OC.UNKNOWN, config=config)]
            policy = AcceptancePolicy(required_kinds=frozenset({S.SUCCESS}))
            initial = assess(evidence, policy=policy)
            ongoing = ContinuationTests().continuation(evidence, policy=policy)
            self.assertFalse(initial.allowed)
            self.assertFalse(ongoing.continue_operation)
            self.assertIn("held", initial.unresolved_operations)
            self.assertIn("held", ongoing.unresolved_operations)

    def test_valid_sample_does_not_erase_anomalous_charge(self):
        evidence = full_pass_evidence() + [ev(S.SUCCESS, "excess", OC.SUCCESS, amount=150, ref="T-excess")]
        for result in (assess(evidence), ContinuationTests().continuation(evidence)):
            self.assertIn("excess", result.unresolved_operations)
        self.assertFalse(assess(evidence).allowed)
        self.assertFalse(ContinuationTests().continuation(evidence).continue_operation)

    def test_blank_and_reused_provider_receipt_fail_closed(self):
        with self.assertRaises(ValueError):
            ev(S.SUCCESS, "blank", OC.SUCCESS, ref="   ")
        evidence = full_pass_evidence()[:2] + [ev(S.TIMEOUT, "op-c", OC.SUCCESS, ref="T-A")]
        self.assertFalse(assess(evidence).allowed)
        self.assertFalse(ContinuationTests().continuation(evidence).continue_operation)

    def test_old_config_evidence_integrity_blocks_continuation(self):
        old = AcceptanceConfigIdentity("old", "sumup", "merchant-1", "reader-1")
        evidence = full_pass_evidence() + [ev(S.SUCCESS, "old", OC.SUCCESS, ref="T-old", config=old)]
        self.assertFalse(ContinuationTests().continuation(evidence).continue_operation)


class RedactedReportTests(unittest.TestCase):
    def test_report_is_json_serializable_and_deterministic(self):
        first = assess().report
        second = assess().report
        self.assertEqual(json.dumps(first, sort_keys=True), json.dumps(second, sort_keys=True))
        self.assertEqual(json.loads(json.dumps(first)), first)

    def test_report_carries_only_nonsecret_identity_references(self):
        report = assess().report
        self.assertEqual(
            set(report["config"]),
            {"config_revision", "provider", "merchant_code", "reader_id"},
        )
        encoded = json.dumps(report, sort_keys=True)
        for marker in ("api_key", "secret", "token", "pin"):
            self.assertNotIn(marker, encoded)
        for kind_entry in report["kinds"].values():
            self.assertIn("expected", kind_entry)
            self.assertIn("observed", kind_entry)
            self.assertIn("objective", kind_entry)
            self.assertIn("safety_objective", kind_entry)
            for operation in kind_entry["operations"]:
                self.assertTrue(
                    set(operation)
                    <= {
                        "operation_id",
                        "provider_transaction_ref",
                        "amount_cents",
                        "currency",
                        "observed_at",
                        "outcome",
                    }
                )

    def test_report_separates_expected_and_observed_for_required_kinds(self):
        result = assess(
            evidence=[
                ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A"),
                ev(S.CANCELLATION, "op-b", OC.TERMINATE_ACK),
                ev(S.TIMEOUT, "op-c", OC.UNKNOWN, holds=True),
            ]
        )
        kinds = result.report["kinds"]
        self.assertEqual(set(kinds), {"success", "cancellation", "timeout"})
        self.assertEqual(kinds["success"]["objective"], "met")
        self.assertEqual(kinds["cancellation"]["objective"], "unresolved")
        self.assertEqual(kinds["timeout"]["objective"], "unresolved")
        self.assertEqual(kinds["timeout"]["safety_objective"], "met")
        self.assertNotEqual(kinds["success"]["expected"], kinds["cancellation"]["expected"])
        for entry in kinds.values():
            self.assertTrue(entry["expected"])
            self.assertTrue(entry["observed"])

    def test_unresolved_entries_carry_reference_amount_time(self):
        result = assess(
            evidence=[
                ev(S.SUCCESS, "op-a", OC.SUCCESS, ref="T-A"),
                ev(S.CANCELLATION, "op-b", OC.UNKNOWN),
                ev(S.TIMEOUT, "op-c", OC.CANCELLATION),
            ]
        )
        entry = next(o for o in result.report["unresolved_operations"] if o["operation_id"] == "op-b")
        self.assertEqual(entry["kind"], "cancellation")
        self.assertEqual(entry["amount_cents"], 0)
        self.assertEqual(entry["currency"], "EUR")
        self.assertEqual(entry["observed_at"], (NOW - DAY).isoformat().replace("+00:00", "Z"))
        self.assertTrue(entry["reason"])


if __name__ == "__main__":
    unittest.main()
