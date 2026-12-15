"""Fail-first regressions for the RL-15 DP-044 reminder-retention assessment.

Covers the pure, read-only 12-calendar-month retention policy: unsettled or
unknown debt, missing or future settlement evidence, conservative holds,
explicit legal validation, exact-time and leap-year UTC boundaries, strict
argument validation, immutability and the absence of any deletion side channel.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import inspect
import unittest
from pathlib import Path

from app.services import reminder_retention as rr

UTC = dt.timezone.utc
SETTLED_AT = dt.datetime(2025, 3, 1, 12, 0, 0, tzinfo=UTC)
DEADLINE = dt.datetime(2026, 3, 1, 12, 0, 0, tzinfo=UTC)
AFTER = dt.datetime(2026, 3, 2, 0, 0, 0, tzinfo=UTC)
BOOLEAN_PARAMS = (
    "debt_fully_settled",
    "financial_hold",
    "provider_hold",
    "reconciliation_hold",
    "legal_hold",
    "legal_validated",
)
HOLD_PARAMS = ("financial_hold", "provider_hold", "reconciliation_hold", "legal_hold")


def assess(**overrides: object) -> rr.RetentionAssessment:
    kwargs: dict[str, object] = {
        "now": AFTER,
        "fully_settled_at": SETTLED_AT,
        "debt_fully_settled": True,
        "financial_hold": False,
        "provider_hold": False,
        "reconciliation_hold": False,
        "legal_hold": False,
        "legal_validated": True,
    }
    kwargs.update(overrides)
    return rr.assess_retention(**kwargs)


class ContractTests(unittest.TestCase):
    def test_status_codes_are_bounded_stable_strings(self):
        self.assertEqual(
            {
                rr.STATUS_UNSETTLED,
                rr.STATUS_MISSING_SETTLEMENT_TIMESTAMP,
                rr.STATUS_FUTURE_SETTLEMENT_TIMESTAMP,
                rr.STATUS_HELD,
                rr.STATUS_UNKNOWN_HOLD,
                rr.STATUS_LEGAL_VALIDATION_REQUIRED,
                rr.STATUS_WAITING,
                rr.STATUS_REVIEW_ELIGIBLE,
            },
            {
                "UNSETTLED",
                "MISSING_SETTLEMENT_TIMESTAMP",
                "FUTURE_SETTLEMENT_TIMESTAMP",
                "HELD",
                "UNKNOWN_HOLD",
                "LEGAL_VALIDATION_REQUIRED",
                "WAITING",
                "REVIEW_ELIGIBLE",
            },
        )
        self.assertEqual(rr.RETENTION_MONTHS, 12)

    def test_api_accepts_only_the_bounded_keyword_arguments(self):
        sig = inspect.signature(rr.assess_retention)
        self.assertEqual(
            set(sig.parameters),
            {
                "now",
                "fully_settled_at",
                "debt_fully_settled",
                "financial_hold",
                "provider_hold",
                "reconciliation_hold",
                "legal_hold",
                "legal_validated",
            },
        )
        # No balance/last-reminder/payment-callback inference inputs exist.
        self.assertTrue(all(p.kind is inspect.Parameter.KEYWORD_ONLY for p in sig.parameters.values()))

    def test_assessment_is_a_read_only_surface(self):
        self.assertEqual(
            [field.name for field in dataclasses.fields(rr.RetentionAssessment)],
            ["status", "review_after", "eligible_for_review"],
        )
        self.assertFalse(any(("delete" in name) or ("drop" in name) or ("purge" in name) for name in dir(rr)))


class BaselineTests(unittest.TestCase):
    def test_review_eligible_after_twelve_months(self):
        result = assess()
        self.assertEqual(result.status, rr.STATUS_REVIEW_ELIGIBLE)
        self.assertTrue(result.eligible_for_review)
        self.assertEqual(result.review_after, DEADLINE)

    def test_waiting_before_deadline(self):
        result = assess(now=DEADLINE - dt.timedelta(days=1))
        self.assertEqual(result.status, rr.STATUS_WAITING)
        self.assertFalse(result.eligible_for_review)
        self.assertEqual(result.review_after, DEADLINE)

    def test_exact_time_boundary_is_inclusive(self):
        result = assess(now=DEADLINE)
        self.assertEqual(result.status, rr.STATUS_REVIEW_ELIGIBLE)
        self.assertTrue(result.eligible_for_review)

    def test_one_second_before_deadline_is_not_eligible(self):
        result = assess(now=DEADLINE - dt.timedelta(seconds=1))
        self.assertEqual(result.status, rr.STATUS_WAITING)
        self.assertFalse(result.eligible_for_review)


class LeapYearTests(unittest.TestCase):
    def test_leap_day_settlement_clamps_to_february_28(self):
        settled = dt.datetime(2024, 2, 29, 12, 0, 0, tzinfo=UTC)
        result = assess(fully_settled_at=settled, now=dt.datetime(2025, 2, 28, 12, 0, 0, tzinfo=UTC))
        self.assertEqual(result.status, rr.STATUS_REVIEW_ELIGIBLE)
        self.assertEqual(result.review_after, dt.datetime(2025, 2, 28, 12, 0, 0, tzinfo=UTC))

    def test_leap_day_clamp_boundary_is_exact_time(self):
        settled = dt.datetime(2024, 2, 29, 12, 0, 0, tzinfo=UTC)
        result = assess(fully_settled_at=settled, now=dt.datetime(2025, 2, 28, 11, 59, 59, tzinfo=UTC))
        self.assertEqual(result.status, rr.STATUS_WAITING)
        self.assertFalse(result.eligible_for_review)

    def test_leap_day_settlement_waits_a_full_year(self):
        settled = dt.datetime(2024, 2, 29, 12, 0, 0, tzinfo=UTC)
        result = assess(fully_settled_at=settled, now=dt.datetime(2026, 2, 28, 12, 0, 0, tzinfo=UTC))
        self.assertEqual(result.status, rr.STATUS_REVIEW_ELIGIBLE)


class TimezoneTests(unittest.TestCase):
    def test_settlement_offset_is_normalized_to_utc(self):
        plus_two = dt.timezone(dt.timedelta(hours=2))
        settled = dt.datetime(2025, 3, 1, 14, 0, 0, tzinfo=plus_two)  # 12:00 UTC
        result = assess(fully_settled_at=settled, now=dt.datetime(2026, 3, 1, 11, 0, 0, tzinfo=UTC))
        self.assertEqual(result.status, rr.STATUS_WAITING)
        self.assertEqual(result.review_after, DEADLINE)

    def test_now_offset_is_normalized_to_utc(self):
        plus_two = dt.timezone(dt.timedelta(hours=2))
        settled = dt.datetime(2025, 3, 1, 14, 0, 0, tzinfo=plus_two)  # 12:00 UTC
        result = assess(fully_settled_at=settled, now=dt.datetime(2026, 3, 1, 14, 0, 0, tzinfo=plus_two))
        self.assertEqual(result.status, rr.STATUS_REVIEW_ELIGIBLE)

    def test_review_after_is_always_utc(self):
        result = assess()
        self.assertEqual(result.review_after.tzinfo, UTC)
        self.assertEqual(result.review_after.utcoffset(), dt.timedelta(0))


class HoldTests(unittest.TestCase):
    def test_any_explicit_hold_retains(self):
        for param in HOLD_PARAMS:
            result = assess(**{param: True})
            self.assertEqual(result.status, rr.STATUS_HELD, param)
            self.assertFalse(result.eligible_for_review)
            self.assertEqual(result.review_after, DEADLINE)

    def test_any_unknown_hold_retains_conservatively(self):
        for param in HOLD_PARAMS:
            result = assess(**{param: None})
            self.assertEqual(result.status, rr.STATUS_UNKNOWN_HOLD, param)
            self.assertFalse(result.eligible_for_review)
            self.assertEqual(result.review_after, DEADLINE)

    def test_hold_wins_over_legal_validation(self):
        result = assess(legal_hold=True, legal_validated=True)
        self.assertEqual(result.status, rr.STATUS_HELD)
        self.assertFalse(result.eligible_for_review)

    def test_unknown_hold_wins_over_legal_validation(self):
        result = assess(provider_hold=None, legal_validated=True)
        self.assertEqual(result.status, rr.STATUS_UNKNOWN_HOLD)
        self.assertFalse(result.eligible_for_review)


class LegalValidationTests(unittest.TestCase):
    def test_false_legal_validation_blocks_review(self):
        result = assess(legal_validated=False)
        self.assertEqual(result.status, rr.STATUS_LEGAL_VALIDATION_REQUIRED)
        self.assertFalse(result.eligible_for_review)
        self.assertEqual(result.review_after, DEADLINE)

    def test_unknown_legal_validation_blocks_review(self):
        result = assess(legal_validated=None)
        self.assertEqual(result.status, rr.STATUS_LEGAL_VALIDATION_REQUIRED)
        self.assertFalse(result.eligible_for_review)

    def test_eligibility_requires_everything_clear_and_validated(self):
        result = assess()
        self.assertEqual(result.status, rr.STATUS_REVIEW_ELIGIBLE)
        self.assertTrue(result.eligible_for_review)


class SettlementStateTests(unittest.TestCase):
    def test_unsettled_debt_has_no_deadline_inference(self):
        result = assess(debt_fully_settled=False)
        self.assertEqual(result.status, rr.STATUS_UNSETTLED)
        self.assertIsNone(result.review_after)
        self.assertFalse(result.eligible_for_review)

    def test_unknown_debt_state_is_fail_closed(self):
        result = assess(debt_fully_settled=None)
        self.assertEqual(result.status, rr.STATUS_UNSETTLED)
        self.assertIsNone(result.review_after)
        self.assertFalse(result.eligible_for_review)

    def test_missing_settlement_timestamp_is_fail_closed(self):
        result = assess(fully_settled_at=None)
        self.assertEqual(result.status, rr.STATUS_MISSING_SETTLEMENT_TIMESTAMP)
        self.assertIsNone(result.review_after)
        self.assertFalse(result.eligible_for_review)

    def test_future_settlement_timestamp_is_fail_closed(self):
        result = assess(fully_settled_at=AFTER + dt.timedelta(hours=1))
        self.assertEqual(result.status, rr.STATUS_FUTURE_SETTLEMENT_TIMESTAMP)
        self.assertIsNone(result.review_after)
        self.assertFalse(result.eligible_for_review)

    def test_settled_now_deadline_is_twelve_months_later(self):
        result = assess(fully_settled_at=AFTER)
        self.assertEqual(result.status, rr.STATUS_WAITING)
        self.assertEqual(result.review_after, dt.datetime(2027, 3, 2, 0, 0, 0, tzinfo=UTC))


class ArgumentValidationTests(unittest.TestCase):
    def test_unrepresentable_retention_deadline_has_generic_value_error(self):
        upper = dt.datetime(9999, 3, 1, tzinfo=UTC)
        with self.assertRaisesRegex(ValueError, "Unsupported retention datetime range"):
            assess(now=upper, fully_settled_at=upper)

    def test_utc_normalization_overflow_has_generic_value_error(self):
        bounds = (
            dt.datetime.min.replace(tzinfo=dt.timezone(dt.timedelta(hours=1))),
            dt.datetime.max.replace(tzinfo=dt.timezone(dt.timedelta(hours=-1))),
        )
        for parameter in ("now", "fully_settled_at"):
            for value in bounds:
                with self.subTest(parameter=parameter, value=value):
                    with self.assertRaisesRegex(ValueError, "Unsupported retention datetime range"):
                        assess(**{parameter: value})

    def test_naive_or_wrong_typed_datetimes_raise_value_error(self):
        for bad_now in (dt.datetime(2026, 3, 2, 0, 0, 0), "2026-03-02", 1_772_000_000, True):
            with self.assertRaises(ValueError, msg=repr(bad_now)):
                assess(now=bad_now)
        for bad_settled in (dt.datetime(2025, 3, 1, 12, 0, 0), "2025-03-01T12:00:00", 1, []):
            with self.assertRaises(ValueError, msg=repr(bad_settled)):
                assess(fully_settled_at=bad_settled)

    def test_non_boolean_values_raise_for_every_boolean_argument(self):
        for param in BOOLEAN_PARAMS:
            for bad in (1, 0, "true", "no", 1.0, ["yes"]):
                with self.assertRaises(ValueError, msg=f"{param}={bad!r}"):
                    assess(**{param: bad})

    def test_validation_happens_before_any_result(self):
        with self.assertRaises(ValueError):
            assess(debt_fully_settled=False, now="not-a-datetime")
        with self.assertRaises(ValueError):
            assess(debt_fully_settled=False, fully_settled_at="garbage")
        with self.assertRaises(ValueError):
            assess(financial_hold=1)

    def test_errors_are_generic_and_do_not_echo_values(self):
        for value, exc_args in (
            ("bad", dict(now="bad")),
            (1, dict(debt_fully_settled=1)),
            ([], dict(fully_settled_at=[])),
        ):
            with self.assertRaises(ValueError) as caught:
                assess(**exc_args)
            message = str(caught.exception)
            self.assertTrue(message)
            self.assertNotIn(repr(value), message)


class ImmutabilityTests(unittest.TestCase):
    def test_result_is_frozen(self):
        self.assertTrue(rr.RetentionAssessment.__dataclass_params__.frozen)
        result = assess()
        with self.assertRaises(dataclasses.FrozenInstanceError):
            result.status = rr.STATUS_WAITING  # type: ignore[misc]
        with self.assertRaises(dataclasses.FrozenInstanceError):
            result.review_after = None  # type: ignore[misc]
        with self.assertRaises(dataclasses.FrozenInstanceError):
            result.eligible_for_review = False  # type: ignore[misc]

    def test_replace_does_not_mutate_the_original(self):
        original = assess()
        replaced = dataclasses.replace(original, status=rr.STATUS_WAITING, eligible_for_review=False)
        self.assertEqual(original.status, rr.STATUS_REVIEW_ELIGIBLE)
        self.assertTrue(original.eligible_for_review)
        self.assertEqual(replaced.status, rr.STATUS_WAITING)

    def test_assessment_is_deterministic(self):
        self.assertEqual(assess(), assess())


class PurityTests(unittest.TestCase):
    SOURCE = Path(rr.__file__).resolve().read_text(encoding="utf-8")

    def test_only_allowlisted_stdlib_imports(self):
        imported: set[str] = set()
        for line in self.SOURCE.splitlines():
            # Top-level imports start at column 0; docstring prose never does.
            if line.startswith("import "):
                for part in line[len("import ") :].split(","):
                    imported.add(part.strip().split(".")[0].split(" as ")[0])
            elif line.startswith("from "):
                imported.add(line[len("from ") :].split()[0].split(".")[0])
        self.assertEqual(imported, {"__future__", "calendar", "dataclasses", "datetime"})

    def test_no_external_side_channels_in_module_source(self):
        source = self.SOURCE.lower()
        for needle in ("socket", "urllib", "sqlite", "subprocess", "threading", "shutil", "pathlib", "smtp", "http"):
            self.assertNotIn(needle, source)


if __name__ == "__main__":
    unittest.main()
