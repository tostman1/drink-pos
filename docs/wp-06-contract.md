# WP-06 · Reconcile the roadmap and scope the agents

**Priority P1.** [Audit F05 and F07](web-upgrade-audit-2026-12-10.md) · DP-018–020.

**Status.** The documentation reconciliation is integrated through PR #15,
including PR #12. See the [integration receipt](PROGRESS.md#pr-integration-and-web-upgrade-documentation--2026-12-10).
The reported OpenCode global wildcard is a historical host finding. Its current
effective permissions remain open.

- **Remaining scope.** If the audited OpenCode host is used again, verify its
  current agent definitions and project overrides under separate authorization.
  Specify named Drink POS worktree, command, result and repository-read access.
  Use the [canonical catalog](requirements.json), the
  [operability specification](product-operability.md) and the
  [roadmap](../IMPLEMENTATION_PLAN.md#current-roadmap-authority--2026-11-24) for
  requirement status.
- **Acceptance.** A named read/test assignment is permitted under the effective
  project policy. An out-of-scope request is denied before any read or write.
  Application operating-agent tokens and coding-agent permissions have separate
  owners and scopes.
- **Verification.** Use the configuration and permission preview for the exact
  OpenCode version. Record the effective permissions and owner decision. For
  documentation, reuse applicable exact-head CI and run the repository's
  traceability checker.
- **Boundary.** Review and any future approved configuration edit stay scoped
  to Drink POS. Preserve the current Windows checkout and local draft.

[PR #15](https://github.com/tostman1/drink-pos/pull/15) · [Process](PROCESS.md)
