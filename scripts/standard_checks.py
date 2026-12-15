"""Run the cross-platform, non-production Drink-POS quality gate."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Targeted iteration profiles: which owned test modules each one runs. The
# un-profiled gate (and --profile full) always runs the exact full mandatory
# gate: complete test suite, dependency audit and browser smoke included.
PROFILE_MODULES: dict[str, list[str]] = {
    "quick": [
        "test_backend.py",
        "test_build_info.py",
        "test_ci_wait.py",
        "test_documentation_contracts.py",
        "test_foundation_contracts.py",
        "test_messages.py",
        "test_modular_imports.py",
        "test_payments.py",
        "test_requirement_lifecycle.py",
        "test_runtime_contracts.py",
        "test_standard_checks.py",
        "test_sumup_transport.py",
    ],
    "credit": [
        "test_credit_controls_browser.py",
        "test_credit_funding.py",
        "test_credit_journeys_browser.py",
        "test_credit_ledger.py",
        "test_credit_migration.py",
        "test_credit_settlement.py",
        "test_credit_settlement_migration.py",
    ],
    "reminders": [
        "test_reminder_controls_browser.py",
        "test_reminder_migration.py",
        "test_reminder_rules.py",
        "test_reminder_store.py",
    ],
    "browser": [
        "test_browser_privacy.py",
        "test_credit_controls_browser.py",
        "test_credit_journeys_browser.py",
        "test_event_controls_browser.py",
        "test_reminder_controls_browser.py",
    ],
    "migration": [
        "test_acceptance_migration.py",
        "test_contact_migration.py",
        "test_credit_migration.py",
        "test_credit_settlement_migration.py",
        "test_event_end_migration.py",
        "test_event_manual_migration.py",
        "test_event_quantity_migration.py",
        "test_migration_contract.py",
        "test_migration_rehearsal.py",
        "test_payment_request_migration.py",
        "test_reminder_migration.py",
        "test_upgrade_migrations.py",
        "test_versioned_runtime.py",
    ],
}
PROFILES: tuple[str, ...] = (*PROFILE_MODULES, "full")


def test_environment(directory: Path) -> dict[str, str]:
    environment = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(
            ("DRINK_POS_", "SUMUP_", "SMTP_", "APP_BUILD_", "PAYMENT_PROVIDER", "UVICORN_", "WEB_CONCURRENCY")
        )
    }
    environment.update(
        {
            "DRINK_POS_ENV": "development",
            "DRINK_POS_DB": str(directory / "checks.db"),
            "DRINK_POS_MESSAGES": str(directory / "messages.json"),
            "DRINK_POS_BACKUP_DIR": str(directory / "backups"),
            "DRINK_POS_PIN": "1234",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONUTF8": "1",
        }
    )
    return environment


def run(command: list[str], environment: dict[str, str]) -> None:
    print(f"Running: {' '.join(command)}", flush=True)
    subprocess.run(command, cwd=ROOT, env=environment, check=True)


def static_stages(node: str, handoff_root: Path | None) -> list[tuple[str, list[str]]]:
    traceability = [sys.executable, "scripts/check_traceability.py"]
    if handoff_root is not None:
        traceability.extend(["--handoff-root", str(handoff_root.resolve())])
    return [
        ("ruff", [sys.executable, "-m", "ruff", "check", "."]),
        ("ruff-format", [sys.executable, "-m", "ruff", "format", "--check", "."]),
        ("python-syntax", [sys.executable, "-m", "compileall", "-q", "app", "tests"]),
        ("javascript-syntax", [sys.executable, "scripts/check_syntax.py", "--node", node]),
        ("traceability", traceability),
    ]


def full_stages(node: str, handoff_root: Path | None) -> list[tuple[str, list[str]]]:
    return static_stages(node, handoff_root) + [
        ("regressions", [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"]),
        ("dependency-audit", [sys.executable, "-m", "pip_audit", "--strict", "--progress-spinner", "off"]),
        ("browser-smoke", [sys.executable, "scripts/browser_smoke.py"]),
        ("diff-hygiene", ["git", "diff", "--check"]),
    ]


def targeted_stages(profile: str, node: str, handoff_root: Path | None) -> list[tuple[str, list[str]]]:
    stages = static_stages(node, handoff_root)
    for module in PROFILE_MODULES[profile]:
        stages.append(
            (
                f"regression-{module[:-3]}",
                [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", module, "-v"],
            )
        )
    if profile == "browser":
        stages.append(("browser-smoke", [sys.executable, "scripts/browser_smoke.py"]))
    stages.append(("diff-hygiene", ["git", "diff", "--check"]))
    return stages


def build_stages(profile: str | None, node: str, handoff_root: Path | None) -> list[tuple[str, list[str]]]:
    if profile is None or profile == "full":
        return full_stages(node, handoff_root)
    return targeted_stages(profile, node, handoff_root)


def run_stages(stages: list[tuple[str, list[str]]], environment: dict[str, str]) -> None:
    for _name, command in stages:
        run(command, environment)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node", default="node")
    parser.add_argument("--handoff-root", type=Path)
    parser.add_argument("--profile", choices=PROFILES)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    with tempfile.TemporaryDirectory(prefix="drink-pos-checks-") as temporary:
        environment = test_environment(Path(temporary))
        stages = build_stages(args.profile, args.node, args.handoff_root)
        if args.profile is not None and args.profile != "full":
            print(
                f"Targeted profile '{args.profile}' (NOT the full mandatory gate). "
                f"Selected test modules: {', '.join(PROFILE_MODULES[args.profile])}.",
                flush=True,
            )
        run_stages(stages, environment)
        if args.profile is not None and args.profile != "full":
            print(
                f"Targeted checks passed for profile '{args.profile}'. This is iteration evidence only; "
                "run scripts/standard_checks.py without --profile for the full mandatory gate.",
                flush=True,
            )
    if args.profile is None or args.profile == "full":
        print("Standard Checks passed. Container/manual evidence remain separate gates.", flush=True)


if __name__ == "__main__":
    main()
