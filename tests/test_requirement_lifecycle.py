"""Regression tests for the planned-requirement lifecycle in schema-v1 catalogs.

Planned entries (DP-026 onward, PO-V identities) are owner-approved product
targets. They stay pending until implementation evidence and specification
acceptance exist; the catalog can express "pending" and "implementation-verified"
only, never a final-acceptance state.
"""

import copy
import json
import unittest
from pathlib import Path

from scripts.check_traceability import validate_catalog, validate_planned_requirements

ROOT = Path(__file__).resolve().parents[1]


def load_catalog() -> dict:
    return json.loads((ROOT / "docs/requirements.json").read_text(encoding="utf-8"))


def planned_entry(**overrides) -> dict:
    entry = {
        "id": "DP-026",
        "scope": "owner-approved-product-target",
        "status": "planned-not-implemented",
        "statement": "An ordinary administrator reaches the planned product target through the guided GUI.",
        "sources": ["docs/product-operability.md"],
        "tests": [],
        "acceptance": ["docs/product-operability.md#po-v01--planned-acceptance-installation"],
        "verification_id": "PO-V01",
        "verification_status": "pending",
        "work_packages": ["RL-07"],
    }
    entry.update(overrides)
    return entry


def first_baseline_test() -> str:
    return load_catalog()["requirements"][0]["tests"][0]


class PlannedRequirementLifecycleTests(unittest.TestCase):
    def test_current_catalog_keeps_twenty_five_baseline_and_zero_external(self):
        catalog = load_catalog()
        self.assertEqual(
            [entry["id"] for entry in catalog["planned_requirements"]],
            [f"DP-{index:03}" for index in range(26, 47)],
        )
        self.assertEqual(
            [entry["verification_id"] for entry in catalog["planned_requirements"]],
            [f"PO-V{index:02d}" for index in range(1, 22)],
        )
        self.assertEqual(validate_catalog(catalog=catalog), (25, 0))

    def test_current_planned_partition_passes_lifecycle_validation(self):
        catalog = load_catalog()
        validate_planned_requirements(catalog["planned_requirements"], ROOT)

    def test_planned_entry_with_unresolved_source_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_planned_requirements([planned_entry(sources=["docs/missing-source.md"])], ROOT)

    def test_planned_entry_with_unresolved_acceptance_anchor_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_planned_requirements(
                [planned_entry(acceptance=["docs/product-operability.md#no-such-acceptance-anchor"])],
                ROOT,
            )

    def test_planned_entry_without_acceptance_anchor_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_planned_requirements([planned_entry(acceptance=[])], ROOT)

    def test_duplicate_planned_id_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_planned_requirements(
                [planned_entry(), planned_entry(verification_id="PO-V02")],
                ROOT,
            )

    def test_planned_id_colliding_with_baseline_partition_is_rejected(self):
        catalog = copy.deepcopy(load_catalog())
        catalog["planned_requirements"] = [planned_entry(id="DP-001")]
        with self.assertRaises(ValueError):
            validate_catalog(catalog=catalog)

    def test_duplicate_verification_identity_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_planned_requirements(
                [
                    planned_entry(),
                    planned_entry(
                        id="DP-027",
                        acceptance=["docs/product-operability.md#po-v02--planned-acceptance-setup"],
                    ),
                ],
                ROOT,
            )

    def test_unknown_lifecycle_status_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_planned_requirements([planned_entry(status="done")], ROOT)

    def test_implemented_status_requires_valid_tests(self):
        with self.assertRaises(ValueError):
            validate_planned_requirements([planned_entry(status="implemented")], ROOT)

    def test_partially_implemented_status_requires_valid_tests(self):
        with self.assertRaises(ValueError):
            validate_planned_requirements([planned_entry(status="partially-implemented")], ROOT)

    def test_implementation_verification_requires_tests(self):
        with self.assertRaises(ValueError):
            validate_planned_requirements([planned_entry(verification_status="implementation-verified")], ROOT)

    def test_final_acceptance_is_never_a_catalog_state(self):
        for status in ("accepted", "final-accepted", "accepted-final"):
            with self.subTest(status=status):
                with self.assertRaises(ValueError):
                    validate_planned_requirements([planned_entry(verification_status=status)], ROOT)

    def test_partially_implemented_with_valid_tests_remains_pending(self):
        entry = planned_entry(
            status="partially-implemented",
            tests=[first_baseline_test()],
            verification_status="pending",
        )
        validate_planned_requirements([entry], ROOT)

    def test_implemented_with_valid_tests_and_pending_verification_is_allowed(self):
        entry = planned_entry(status="implemented", tests=[first_baseline_test()])
        validate_planned_requirements([entry], ROOT)

    def test_missing_or_extra_fields_are_rejected(self):
        missing = planned_entry()
        del missing["work_packages"]
        with self.assertRaises(ValueError):
            validate_planned_requirements([missing], ROOT)
        with self.assertRaises(ValueError):
            validate_planned_requirements([planned_entry(manual=[])], ROOT)

    def test_invalid_work_package_reference_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_planned_requirements([planned_entry(work_packages=["R7"])], ROOT)

    def test_unknown_work_package_reference_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_planned_requirements([planned_entry(work_packages=["RL-99"])], ROOT)

    def test_acceptance_anchor_must_match_verification_identity(self):
        with self.assertRaises(ValueError):
            validate_planned_requirements([planned_entry(verification_id="PO-V02")], ROOT)

    def test_deferred_or_unimplemented_cannot_claim_implementation_verification(self):
        for status in ("deferred", "planned-not-implemented", "partially-implemented"):
            with self.subTest(status=status), self.assertRaises(ValueError):
                validate_planned_requirements(
                    [
                        planned_entry(
                            status=status, tests=[first_baseline_test()], verification_status="implementation-verified"
                        )
                    ],
                    ROOT,
                )

    def test_planned_test_references_must_resolve(self):
        with self.assertRaises(ValueError):
            validate_planned_requirements(
                [planned_entry(status="implemented", tests=["tests/missing.py::Missing.test_missing"])],
                ROOT,
            )


if __name__ == "__main__":
    unittest.main()
