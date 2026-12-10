# WP-11 · Accept the exact Synology upgrade and recovery

**Release acceptance.** [Audit F00/F08/F09](web-upgrade-audit-2026-12-10.md)
· DP-008, DP-014, DP-021–025.

The local source comparison passes for the last recorded production build
under legacy startup and for RL-06 under both legacy and strict v2. These
checks used disposable data. Current installation, configuration and recovery
acceptance remain open.

- **Prerequisites.** WP-01 identifies the running source/image/schema. Obtain
  the approved exact candidate image, verified independent backup and applicable
  operator decisions on F01–04. Record whether card and mail flows are in use.
- **Scope.** Apply existing read-only isolated preflight. Rehearse from the
  identified baseline in an independently restored copy. Reconcile open and
  settled debt, signed corrections, round provenance, reports and event files.
  Exercise the intended rollback or restore into a fresh root. Keep newer state
  available for post-backup reconciliation.
- **Acceptance.** Record pre/post exact revision, schema, logical totals and
  file evidence, known compatibility changes and the rollback boundary. The
  operator verifies DSM/HTTPS, desktop/phone/tablet, installed PWA/offline/cache,
  relevant payment and mail state, backup integrity, ACL/key availability and
  recovery in the designated test installation. Mark each applicable MV-01–06
  with a timestamped result or a specific gap.
- **Verification.** Reuse the repository’s upgrade/preflight/recovery scripts
  and exact head container evidence. Collect artifact and operator receipts once.
  Defer activation to the authorized operator after evidence review. Any live
  provider or mail validation uses a separately approved isolated scenario.

The synthetic source rehearsals and their scope are recorded in the [audit](web-upgrade-audit-2026-12-10.md#historical-verification).

[Synology guide](synology-test-deployment.md) · [Application recovery](application-recovery.md)
· [Independent recovery](disaster-recovery.md)
