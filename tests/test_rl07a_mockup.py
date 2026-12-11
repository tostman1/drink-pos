"""Isolated design regressions; these do not satisfy production PO acceptance."""

import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERIFY = ROOT / "prototypes" / "rl07a" / "verify"


class MockupTests(unittest.TestCase):
    def run_check(self, *command):
        result = subprocess.run(
            command,
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=90,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_isolated_assets_and_logic(self):
        node = shutil.which("node")
        self.assertIsNotNone(node, "Node is mandatory for the RL-07a design gate")
        self.run_check(sys.executable, str(VERIFY / "scan.py"))
        self.run_check(node, str(VERIFY / "verify.mjs"))

    def test_interactive_document(self):
        self.run_check(sys.executable, str(VERIFY / "browser_smoke.py"))


if __name__ == "__main__":
    unittest.main()
