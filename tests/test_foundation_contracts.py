import json
import re
import unittest
from pathlib import Path

import yaml

from scripts.check_traceability import validate_catalog

ROOT = Path(__file__).resolve().parents[1]


def workflow(filename):
    # BaseLoader preserves YAML 'on' instead of YAML-1.1 bool conversion.
    return yaml.load((ROOT / ".github/workflows" / filename).read_text(encoding="utf-8"), Loader=yaml.BaseLoader)


class FoundationContractTests(unittest.TestCase):
    def test_catalog_links_resolve(self):
        count, external = validate_catalog()
        self.assertEqual((count, external), (25, 0))
        catalog = json.loads((ROOT / "docs/requirements.json").read_text(encoding="utf-8"))
        self.assertEqual(
            sorted(req["id"] for req in catalog["requirements"]), [f"DP-{index:03}" for index in range(1, 26)]
        )

    def test_ci_cannot_publish_on_push_or_pull_request(self):
        container = workflow("container.yml")
        quality = workflow("ci.yml")
        self.assertEqual(container["permissions"], {"contents": "read"})
        self.assertEqual(quality["permissions"], {"contents": "read"})
        self.assertIn("push", container["on"])
        self.assertIn("pull_request", container["on"])
        self.assertNotIn("pull_request_target", container["on"])
        self.assertEqual(container["on"]["workflow_dispatch"]["inputs"]["publish"]["default"], "false")
        publish = container["jobs"]["publish"]
        self.assertIn("github.event_name == 'workflow_dispatch'", publish["if"])
        self.assertIn("inputs.publish == true", publish["if"])
        self.assertIn("github.ref == 'refs/heads/main'", publish["if"])
        self.assertEqual(publish["needs"], ["checks", "verify"])
        self.assertEqual(publish["environment"], "production-images")
        self.assertEqual(publish["permissions"]["packages"], "write")
        for name, job in container["jobs"].items():
            if name != "publish":
                self.assertEqual(job["permissions"], {"contents": "read"})
                text = json.dumps(job)
                self.assertNotIn("secrets.", text)
                self.assertNotIn("login-action", text)
                self.assertNotIn("docker push", text)
                self.assertNotIn('"push": "true"', text)
        self.assertEqual(container["jobs"]["checks"]["uses"], "./.github/workflows/ci.yml")
        verify_steps = json.dumps(container["jobs"]["verify"]["steps"])
        self.assertIn("scripts/container_smoke.py", verify_steps)
        self.assertIn("docker build", verify_steps)
        self.assertIn("config --quiet", verify_steps)
        for definition in (container, quality):
            for job in definition["jobs"].values():
                for step in job.get("steps", []):
                    if "uses" in step:
                        self.assertRegex(step["uses"], r"@[0-9a-f]{40}$")
                    self.assertNotIn("continue-on-error", step)

    def test_delivery_triggers_preserve_exact_head_verification(self):
        container = workflow("container.yml")
        self.assertEqual(container["on"]["push"], {"branches": ["main"]})
        self.assertIn("pull_request", container["on"])
        self.assertNotIn("paths", container["on"]["push"])
        self.assertNotIn("paths-ignore", container["on"]["push"])
        self.assertEqual(container["on"]["pull_request"], "")
        self.assertIn("workflow_dispatch", container["on"])
        self.assertEqual(workflow("ci.yml")["on"], {"workflow_call": ""})
        self.assertEqual(
            container["concurrency"],
            {
                "group": "verification-${{ github.workflow }}-${{ github.ref }}",
                "cancel-in-progress": "${{ github.event_name != 'workflow_dispatch' }}",
            },
        )
        self.assertEqual(container["jobs"]["verify"]["name"], "Non-publishing container verification")
        quality = workflow("ci.yml")["jobs"]["quality"]
        self.assertEqual(quality["strategy"]["matrix"]["python"], ["3.12", "3.13"])

    def test_compose_mounts_only_data_not_application_code(self):
        for filename in ("compose.yaml", "compose.synology.yaml"):
            document = yaml.safe_load((ROOT / filename).read_text(encoding="utf-8"))
            for service in document["services"].values():
                self.assertEqual(service["volumes"], ["./data:/app/data"])

    def test_syntax_and_manual_procedures_remain_visible(self):
        text = (ROOT / "docs/standard-checks.md").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r"^### MV-\d{2} —", text, re.MULTILINE)), 6)
        self.assertIn("scripts/standard_checks.py", text)
        self.assertIn("Mocks are not delivery evidence", text)

    def test_authoritative_documents_exist_without_duplicate_old_paths(self):
        for filename in (
            "AGENTS.md",
            "docs/REQUIREMENTS.md",
            "docs/ARCHITECTURE.md",
            "docs/DECISIONS.md",
            "docs/ROADMAP.md",
            "docs/STATUS.md",
            "docs/PROCESS.md",
            "docs/AUDIT.md",
            "docs/README.md",
            "docs/BACKLOG.md",
        ):
            self.assertTrue((ROOT / filename).is_file(), filename)
        # Exact directory-entry names (case-sensitive, portable across filesystems).
        root_names = {path.name for path in ROOT.iterdir()}
        docs_names = {path.name for path in (ROOT / "docs").iterdir()}
        for name in (
            "REQUIREMENTS.md",
            "ARCHITECTURE.md",
            "DECISIONS.md",
            "IMPLEMENTATION_PLAN.md",
            "PROCESS.md",
            "PROGRESS.md",
            "HANDOFF.md",
        ):
            self.assertNotIn(name, root_names, name)
        for name in (
            "requirements.md",
            "architecture.md",
            "work-packages.md",
            "HANDOFF.md",
            "PROGRESS.md",
            "todos.md",
            "future-todos.md",
        ):
            self.assertNotIn(name, docs_names, name)
