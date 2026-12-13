"""Current-image evidence must describe the actual versioned migration."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from app.db.migrations import VERSION


class MigrationRehearsalTests(unittest.TestCase):
    def test_synthetic_receipt_matches_current_schema(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "rehearsal"
            result = subprocess.run(
                [
                    sys.executable,
                    "scripts/migration_rehearsal.py",
                    "--target",
                    str(target),
                    "--commit",
                    "a" * 40,
                    "--synthetic-only",
                ],
                cwd=Path(__file__).resolve().parents[1],
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            receipt = json.loads((target / "RESULT.json").read_text(encoding="utf-8"))
            self.assertEqual(receipt["schema_version"], VERSION)
            self.assertTrue(receipt["v1_to_current_verified"])
            self.assertEqual(receipt["network_attempts"], 0)
