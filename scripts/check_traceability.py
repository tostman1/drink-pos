"""Resolve requirement evidence, distinguishing integrated and pending tests."""

from __future__ import annotations

import argparse
import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCOPES = {"observed-main", "pending-pr1", "handoff-integrated", "engineering"}
PLANNED_SCOPES = {"owner-approved-product-target"}
PLANNED_STATUSES = {"planned-not-implemented", "partially-implemented", "implemented", "deferred"}
# "accepted"/final states are deliberately absent: the catalog never records acceptance.
VERIFICATION_STATUSES = {"pending", "implementation-verified"}
PLANNED_FIELDS = {
    "id",
    "scope",
    "status",
    "statement",
    "sources",
    "tests",
    "acceptance",
    "verification_id",
    "verification_status",
    "work_packages",
}


def local_path(root: Path, value: str) -> Path:
    path = (root / value).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError(f"Missing or non-local source path: {value}")
    return path


def validate_test(root: Path, reference: str) -> None:
    filename, separator, name = reference.partition("::")
    class_name, dot, method_name = name.partition(".")
    if not separator or not dot or not method_name.startswith("test_"):
        raise ValueError(f"Expected file::TestClass.test_method: {reference}")
    tree = ast.parse(local_path(root, filename).read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            if any(isinstance(method, ast.FunctionDef) and method.name == method_name for method in node.body):
                return
    raise ValueError(f"Missing test method: {reference}")


def markdown_anchors(text: str) -> list[str]:
    """GitHub-style heading anchors in document order (duplicates suffixed -1, -2, ...)."""
    anchors: list[str] = []
    seen: dict[str, int] = {}
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        match = re.match(r"^#{1,6} (.+)$", line)
        if in_fence or not match:
            continue
        base = re.sub(r"[^a-z0-9 _\-]", "", match.group(1).strip().lower()).replace(" ", "-")
        used = seen.get(base, 0)
        seen[base] = used + 1
        anchors.append(base if used == 0 else f"{base}-{used}")
    return anchors


def validate_acceptance_anchor(root: Path, reference: str) -> None:
    path, separator, fragment = reference.partition("#")
    if not separator or not fragment:
        raise ValueError(f"Expected source#heading acceptance anchor: {reference}")
    target = local_path(root, path)
    if fragment not in markdown_anchors(target.read_text(encoding="utf-8")):
        raise ValueError(f"Missing acceptance anchor: {reference}")


def validate_planned_requirements(
    planned: list[dict],
    root: Path = ROOT,
    existing_ids: frozenset[str] | set[str] = frozenset(),
) -> None:
    """Validate owner-approved planned targets without accepting anything on their behalf.

    planned/deferred entries may carry no tests; partially-implemented and
    implemented entries need real test references; implementation-verified
    verification always needs tests. Final acceptance is never a catalog state.
    """
    ids: set[str] = set()
    verifications: set[str] = set()
    plan = local_path(root, "IMPLEMENTATION_PLAN.md").read_text(encoding="utf-8")
    packages = set(re.findall(r"\bRL-\d{2}[ab]?\b", plan))
    for requirement in planned:
        identity = requirement.get("id", "?")
        if set(requirement) != PLANNED_FIELDS:
            raise ValueError(f"Invalid planned requirement fields: {identity}")
        identity = requirement["id"]
        if not re.fullmatch(r"DP-\d{3}", identity) or identity in ids or identity in existing_ids:
            raise ValueError(f"Invalid/duplicate requirement ID: {identity}")
        ids.add(identity)
        if requirement["scope"] not in PLANNED_SCOPES:
            raise ValueError(f"Invalid planned scope: {identity}")
        status = requirement["status"]
        if status not in PLANNED_STATUSES:
            raise ValueError(f"Unknown planned lifecycle status: {identity}")
        if len(requirement["statement"].strip()) < 20:
            raise ValueError(f"Missing observable statement: {identity}")
        if not requirement["sources"]:
            raise ValueError(f"Missing sources: {identity}")
        for source in requirement["sources"]:
            local_path(root, source)
        tests = requirement["tests"]
        for reference in tests:
            validate_test(root, reference)
        if status in ("partially-implemented", "implemented") and not tests:
            raise ValueError(f"Planned status claims code but has no tests: {identity}")
        if not requirement["acceptance"]:
            raise ValueError(f"Missing acceptance anchor: {identity}")
        for anchor in requirement["acceptance"]:
            validate_acceptance_anchor(root, anchor)
        verification = requirement["verification_id"]
        if not re.fullmatch(r"PO-V\d{2}", verification) or verification in verifications:
            raise ValueError(f"Invalid/duplicate verification identity: {verification}")
        verifications.add(verification)
        for anchor in requirement["acceptance"]:
            if not anchor.partition("#")[2].startswith(verification.lower() + "--"):
                raise ValueError(f"Acceptance anchor mismatches verification identity: {identity}")
        verification_status = requirement["verification_status"]
        if verification_status not in VERIFICATION_STATUSES:
            raise ValueError(f"Acceptance is not a catalog state: {identity}")
        if verification_status == "implementation-verified" and not tests:
            raise ValueError(f"Implementation verification requires tests: {identity}")
        if verification_status == "implementation-verified" and status != "implemented":
            raise ValueError(f"Implementation verification requires implemented status: {identity}")
        if not requirement["work_packages"]:
            raise ValueError(f"Missing work packages: {identity}")
        for package in requirement["work_packages"]:
            if not re.fullmatch(r"RL-\d{2}[ab]?", package) or package not in packages:
                raise ValueError(f"Invalid work package reference: {identity}")


def validate_catalog(
    root: Path = ROOT,
    handoff_root: Path | None = None,
    catalog: dict | None = None,
) -> tuple[int, int]:
    if catalog is None:
        catalog = json.loads((root / "docs/requirements.json").read_text(encoding="utf-8"))
    if catalog.get("schema_version") != 1:
        raise ValueError("Unsupported requirements schema")
    for key in ("baseline", "handoff"):
        if not re.fullmatch(r"[0-9a-f]{40}", catalog.get(key, "")):
            raise ValueError(f"Invalid {key} commit")
    manual_text = (root / "docs/standard-checks.md").read_text(encoding="utf-8")
    manual_ids = set(re.findall(r"^### (MV-\d{2}) —", manual_text, re.MULTILINE))
    ids: set[str] = set()
    external_count = 0
    for requirement in catalog["requirements"]:
        identity = requirement["id"]
        if not re.fullmatch(r"DP-\d{3}", identity) or identity in ids:
            raise ValueError(f"Invalid/duplicate requirement ID: {identity}")
        ids.add(identity)
        if requirement["scope"] not in SCOPES or len(requirement["statement"].strip()) < 20:
            raise ValueError(f"Missing scope/observable statement: {identity}")
        if not requirement["sources"]:
            raise ValueError(f"Missing sources: {identity}")
        for source in requirement["sources"]:
            local_path(root, source)
        for reference in requirement["tests"]:
            validate_test(root, reference)
        external = requirement.get("handoff_tests", [])
        if external and requirement["scope"] != "pending-pr1":
            raise ValueError(f"External tests must be explicitly pending-pr1: {identity}")
        for reference in external:
            if not re.fullmatch(r"tests/[\w/]+\.py::\w+\.test_\w+", reference):
                raise ValueError(f"Invalid external test reference: {reference}")
            if handoff_root:
                validate_test(handoff_root, reference)
            external_count += 1
        if set(requirement["manual"]) - manual_ids:
            raise ValueError(f"Unknown manual check: {identity}")
        if not (requirement["tests"] or requirement["manual"] or external):
            raise ValueError(f"No verification method: {identity}")
    validate_planned_requirements(catalog.get("planned_requirements", []), root, ids)
    return len(ids), external_count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--handoff-root", type=Path)
    args = parser.parse_args()
    count, external = validate_catalog(handoff_root=args.handoff_root)
    state = (
        "resolved" if args.handoff_root else "external only when explicitly pending; integrated tests resolve locally"
    )
    print(f"Traceability passed: {count} requirements; {external} external test references ({state})", flush=True)


if __name__ == "__main__":
    main()
