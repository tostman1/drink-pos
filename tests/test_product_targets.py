"""Supplemental planned-target consistency, not production acceptance evidence."""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PlannedProductTargetTests(unittest.TestCase):
    def setUp(self):
        self.catalog = json.loads((ROOT / "docs/requirements.json").read_text(encoding="utf-8"))

    def test_stable_separate_catalog_partitions(self):
        self.assertEqual(
            sorted(entry["id"] for entry in self.catalog["requirements"]),
            [f"DP-{number:03}" for number in range(1, 26)],
        )
        self.assertEqual(
            [entry["id"] for entry in self.catalog["planned_requirements"]],
            [f"DP-{number:03}" for number in range(26, 47)],
        )

    def test_planned_targets_do_not_claim_runtime_acceptance(self):
        entries = self.catalog["planned_requirements"]
        self.assertEqual(
            [entry["verification_id"] for entry in entries],
            [f"PO-V{number:02}" for number in range(1, 22)],
        )
        for entry in entries:
            with self.subTest(requirement=entry["id"]):
                self.assertEqual(entry["status"], "planned-not-implemented")
                self.assertEqual(entry["verification_status"], "pending")
                self.assertEqual(entry["tests"], [])
                self.assertTrue(entry["work_packages"])
                for source in entry["sources"]:
                    self.assertTrue((ROOT / source).is_file(), source)

    def test_acceptance_anchors_exist_in_authoritative_specification(self):
        for entry in self.catalog["planned_requirements"]:
            for reference in entry["acceptance"]:
                with self.subTest(requirement=entry["id"], reference=reference):
                    path, anchor = reference.split("#", 1)
                    self.assertEqual(path, "docs/product-operability.md")
                    text = (ROOT / path).read_text(encoding="utf-8")
                    headings = {
                        re.sub(r"[^\w\- ]", "", line.lstrip("# ").lower()).replace(" ", "-")
                        for line in text.splitlines()
                        if line.startswith("#")
                    }
                    self.assertIn(anchor, headings)


if __name__ == "__main__":
    unittest.main()
