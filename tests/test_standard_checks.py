import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.check_syntax import HTMLSources, check_js, check_python
from scripts.check_traceability import validate_test
from scripts.container_smoke import container_base
from scripts.standard_checks import test_environment


class StandardCheckTests(unittest.TestCase):
    def test_container_port_is_rediscovered_after_restart(self):
        with patch("scripts.container_smoke.docker", side_effect=["127.0.0.1:32768", "127.0.0.1:32769"]):
            self.assertEqual(container_base("owned-check"), "http://127.0.0.1:32768")
            self.assertEqual(container_base("owned-check"), "http://127.0.0.1:32769")

    def test_inline_scripts_modules_handlers_and_data_blocks(self):
        parser = HTMLSources()
        parser.feed("""<button onclick="return 1 &amp;&amp; 2">Book</button>
<script>const x = 1;</script><script type="module">export const x = 1;</script>
<script type="application/json">{"x":1}</script><script src="external.js"></script>""")
        self.assertEqual([kind for _, kind, _ in parser.scripts], ["", "module", "application/json"])
        self.assertIn("return 1 && 2", parser.handlers[0][1])
        with patch("scripts.check_syntax.subprocess.run") as run:
            run.return_value = subprocess.CompletedProcess([], 0)
            check_js("node", "export const x = 1;", True, "module")
            self.assertIn("--input-type=module", run.call_args.args[0])
            run.return_value = subprocess.CompletedProcess([], 1, stderr="bad syntax")
            with self.assertRaisesRegex(ValueError, "bad syntax"):
                check_js("node", "const = ;", False, "broken")
            run.side_effect = FileNotFoundError("missing node")
            with self.assertRaises(FileNotFoundError):
                check_js("missing", "", False, "missing")

    def test_invalid_python_fails_without_importing_it(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "source.py"
            path.write_text("raise RuntimeError('must not execute')", encoding="utf-8")
            check_python([path])
            self.assertFalse((root / "__pycache__").exists())
            path.write_text("def broken(:", encoding="utf-8")
            with self.assertRaises(SyntaxError):
                check_python([path])

    def test_environment_removes_production_and_service_configuration(self):
        with patch.dict(
            os.environ,
            {
                "DRINK_POS_DB": "production.db",
                "SMTP_PASSWORD": "secret",
                "SUMUP_API_KEY": "secret",
                "PAYMENT_PROVIDER": "sumup",
            },
        ):
            environment = test_environment(Path("disposable"))
        self.assertNotIn("SUMUP_API_KEY", environment)
        self.assertNotIn("SMTP_PASSWORD", environment)
        self.assertNotIn("PAYMENT_PROVIDER", environment)
        self.assertEqual(environment["DRINK_POS_ENV"], "development")
        self.assertNotEqual(environment["DRINK_POS_DB"], "production.db")

    def test_environment_removes_inherited_server_worker_configuration(self):
        with patch.dict(os.environ, {"UVICORN_WORKERS": "4", "WEB_CONCURRENCY": "4"}):
            environment = test_environment(Path("disposable"))
        self.assertNotIn("UVICORN_WORKERS", environment)
        self.assertNotIn("WEB_CONCURRENCY", environment)

    def test_traceability_rejects_nonexistent_test_method(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "test.py").write_text("class Sample:\n    def test_real(self): pass\n", encoding="utf-8")
            validate_test(root, "test.py::Sample.test_real")
            with self.assertRaisesRegex(ValueError, "Missing test method"):
                validate_test(root, "test.py::Sample.test_invented")


class StandardCheckProfileTests(unittest.TestCase):
    def test_targeted_success_never_reports_full_standard_checks_pass(self):
        from scripts import standard_checks

        for profile in standard_checks.PROFILES:
            output = io.StringIO()
            with patch.object(standard_checks, "run_stages"), contextlib.redirect_stdout(output):
                standard_checks.main(["--profile", profile])
            self.assertEqual("Standard Checks passed." in output.getvalue(), profile == "full")
            if profile != "full":
                self.assertIn("iteration evidence only", output.getvalue())

    def test_full_profile_commands_match_default_gate_exactly(self):
        from scripts.standard_checks import build_stages

        self.assertEqual(build_stages(None, "node", None), build_stages("full", "node", None))
        self.assertEqual(
            [command for _, command in build_stages(None, "node", None)],
            [
                [sys.executable, "-m", "ruff", "check", "."],
                [sys.executable, "-m", "ruff", "format", "--check", "."],
                [sys.executable, "-m", "compileall", "-q", "app", "tests"],
                [sys.executable, "scripts/check_syntax.py", "--node", "node"],
                [sys.executable, "scripts/check_traceability.py"],
                [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
                [sys.executable, "-m", "pip_audit", "--strict", "--progress-spinner", "off"],
                [sys.executable, "scripts/browser_smoke.py"],
                ["git", "diff", "--check"],
            ],
        )

    def test_profile_module_selection_is_exact(self):
        from scripts.standard_checks import PROFILE_MODULES

        self.assertEqual(set(PROFILE_MODULES), {"quick", "credit", "reminders", "browser", "migration"})
        self.assertEqual(
            PROFILE_MODULES["credit"],
            [
                "test_credit_controls_browser.py",
                "test_credit_funding.py",
                "test_credit_journeys_browser.py",
                "test_credit_ledger.py",
                "test_credit_migration.py",
                "test_credit_settlement.py",
                "test_credit_settlement_migration.py",
            ],
        )
        self.assertEqual(
            PROFILE_MODULES["reminders"],
            [
                "test_reminder_controls_browser.py",
                "test_reminder_migration.py",
                "test_reminder_rules.py",
                "test_reminder_store.py",
            ],
        )
        self.assertEqual(
            PROFILE_MODULES["browser"],
            [
                "test_browser_privacy.py",
                "test_credit_controls_browser.py",
                "test_credit_journeys_browser.py",
                "test_event_controls_browser.py",
                "test_reminder_controls_browser.py",
            ],
        )
        self.assertEqual(len(PROFILE_MODULES["migration"]), 13)
        self.assertIn("test_credit_migration.py", PROFILE_MODULES["migration"])
        self.assertIn("test_versioned_runtime.py", PROFILE_MODULES["migration"])
        tests = Path(__file__).resolve().parent
        for modules in PROFILE_MODULES.values():
            self.assertEqual(modules, sorted(modules))
            for module in modules:
                self.assertTrue((tests / module).is_file(), module)

    def test_targeted_profiles_select_only_listed_modules(self):
        from scripts.standard_checks import PROFILE_MODULES, build_stages

        for profile, modules in PROFILE_MODULES.items():
            commands = [command for _, command in build_stages(profile, "node", None)]
            selected = [command for command in commands if "-p" in command]
            self.assertEqual(
                selected,
                [
                    [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", module, "-v"]
                    for module in modules
                ],
            )
            self.assertNotIn([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], commands)
            self.assertNotIn([sys.executable, "-m", "pip_audit", "--strict", "--progress-spinner", "off"], commands)

    def test_targeted_profiles_keep_static_and_diff_stages(self):
        from scripts.standard_checks import PROFILE_MODULES, build_stages

        full = [command for _, command in build_stages("full", "node", None)]
        for profile in PROFILE_MODULES:
            commands = [command for _, command in build_stages(profile, "node", None)]
            self.assertEqual(commands[:5], full[:5])
            self.assertEqual(commands[-1], ["git", "diff", "--check"])

    def test_browser_profile_runs_smoke_after_selected_modules(self):
        from scripts.standard_checks import PROFILE_MODULES, build_stages

        stages = build_stages("browser", "node", None)
        names = [name for name, _ in stages]
        regression_names = [name for name in names if name.startswith("regression-")]
        self.assertEqual(len(regression_names), 5)
        self.assertGreater(names.index("browser-smoke"), max(names.index(name) for name in regression_names))
        self.assertIn([sys.executable, "scripts/browser_smoke.py"], [command for _, command in stages])
        for profile in PROFILE_MODULES:
            if profile != "browser":
                self.assertNotIn("browser-smoke", [name for name, _ in build_stages(profile, "node", None)])

    def test_invalid_profile_rejected(self):
        from scripts.standard_checks import parse_args

        self.assertIsNone(parse_args([]).profile)
        for profile in ("quick", "credit", "reminders", "browser", "migration", "full"):
            self.assertEqual(parse_args(["--profile", profile]).profile, profile)
        buffer = io.StringIO()
        with contextlib.redirect_stderr(buffer), self.assertRaises(SystemExit) as raised:
            parse_args(["--profile", "bogus"])
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("invalid choice", buffer.getvalue())

    def test_stage_failure_stops_profile_and_propagates(self):
        from scripts import standard_checks

        with patch(
            "scripts.standard_checks.run",
            side_effect=[subprocess.CalledProcessError(3, ["first"]), RuntimeError("unreachable")],
        ) as run:
            with self.assertRaises(subprocess.CalledProcessError) as raised:
                standard_checks.run_stages([("first", ["first"]), ("second", ["second"])], {})
        self.assertEqual(raised.exception.returncode, 3)
        self.assertEqual(run.call_count, 1)
        self.assertEqual(run.call_args.args[0], ["first"])

    def test_missing_tool_fails(self):
        from scripts.standard_checks import run

        with self.assertRaises(FileNotFoundError):
            run(["drink-pos-missing-tool-xyz"], {"PATH": ""})

    def test_every_stage_receives_isolated_environment(self):
        from scripts import standard_checks

        environment = standard_checks.test_environment(Path("disposable"))
        self.assertEqual(environment["DRINK_POS_DB"], str(Path("disposable") / "checks.db"))
        self.assertNotIn("SUMUP_API_KEY", environment)
        captured = []
        with patch.object(standard_checks, "run", side_effect=lambda command, env: captured.append((command, env))):
            stages = standard_checks.build_stages("credit", "node", None)
            standard_checks.run_stages(stages, environment)
        self.assertEqual(len(captured), len(stages))
        for _command, env in captured:
            self.assertEqual(env, environment)

    def test_handoff_root_flows_into_traceability_for_all_profiles(self):
        from scripts.standard_checks import PROFILE_MODULES, build_stages

        with tempfile.TemporaryDirectory() as temporary:
            handoff = Path(temporary) / "handoff"
            expected = [sys.executable, "scripts/check_traceability.py", "--handoff-root", str(handoff.resolve())]
            for profile in [None, *PROFILE_MODULES]:
                traceability = [
                    command for name, command in build_stages(profile, "node", handoff) if name == "traceability"
                ]
                self.assertEqual(traceability, [expected])
