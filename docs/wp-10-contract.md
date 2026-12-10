# WP-10 · Validate reuse for a second installation

**Priority P2.** [Audit F10](web-upgrade-audit-2026-12-10.md) · DP-001, DP-002, DP-005, DP-010–013.

Drink POS already supports editable people, catalog, prices and invoice settings.
Seeding, the special round item, EUR/locale, fee and role defaults impose specific
assumptions. Identify which ones matter to a real second club or event.

- **Scope.** Specify one second installation with a distinct catalog, invoice
  identity, messaging and operator setup. Exercise the current configuration
  path and map only concrete gaps to deliberate defaults or validation changes.
  Verify how imports, export and recovery can transfer an installation safely.
- **Acceptance.** The selected profile can book, cash up, issue its intended
  reports and restore isolated fixtures without requiring source changes for
  adjustable data. Existing installation snapshots remain readable. Currency
  and identity assumptions are visible to operators and incompatible values fail
  as documented. A physical stock ledger requires its own approved behavior.
- **Verification.** Run two disposable profiles with independent data roots and
  test the same product flows, named event CSV, archive and backup. Confirm that
  seed changes apply only to the intended new installation. Run exact target
  browser/recovery checks for any changed paths.
- **Boundary.** Product owner chooses the supported second scenario first.
  A shared multi-tenant deployment, stock ledger, plugins and new auth roles
  each need separate decisions and requirements.

[Current domain contracts](../REQUIREMENTS.md) · [Operability roadmap](../IMPLEMENTATION_PLAN.md#current-roadmap-authority--2026-11-24)
