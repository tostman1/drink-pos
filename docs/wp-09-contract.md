# WP-09 · Preserve reproducible release inputs and identity

**Priority P2.** [Audit F09](web-upgrade-audit-2026-12-10.md) · DP-015, DP-018, DP-019, DP-023, DP-025.

Current base image and runtime dependencies float. Synology deployment can pull
mutable `stable`. RL-06 gives exact identities for its individual test artifacts.

- **Scope.** Decide supported architecture and Python target, then pin reviewed
  runtime dependency resolution and the base image and record both in the
  artifact receipt. Reuse existing build identity, CI artifact verification and
  release tooling. Define how an operator selects a tested immutable artifact.
- **Acceptance.** A verified build identifies source, platform, base, resolved
  dependencies and resulting digest/config ID. A second build can compare its
  inputs and explain any byte differences. An isolated deployment can reference
  the approved digest without altering production update automation.
- **Verification.** Build twice in local or non-publishing verification and
  compare dependency/identity receipts. Preserve Python/Node tests, dependency
  audit, Compose validation and restart/recovery smoke. Exercise older and new
  receipt inputs for compatibility. Avoid publishing test images.
- **Dependency.** Coordinate exact installed/candidate receipt comparison with
  WP-01/11. Choose the supported lock strategy and review update cadence before
  editing dependency or production deployment policy.

[Dockerfile](../Dockerfile) · [Release identity](../app/release_identity.py) · [RL-06](rl-06-contract.md)
