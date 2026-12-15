---
name: drink-pos-migration
description: Perform Drink-POS schema migration and recovery work under EF-08/RL-01/RL-02: strict additive migrations, rehearsal scripts, snapshot/restore boundaries, failing regression first.
---

# Drink-POS migration and recovery

Contracts take precedence over this skill: [AGENTS.md](../../../AGENTS.md),
[migration-safety.md](../../../docs/migration-safety.md),
[rl-02-contract.md](../../../docs/rl-02-contract.md),
[ef-08b-contract.md](../../../docs/ef-08b-contract.md),
[ef-08c-contract.md](../../../docs/ef-08c-contract.md),
[release-safety.md](../../../docs/release-safety.md). Commands run from the
repository root; check `$LASTEXITCODE` after each dependent PowerShell step.

## Workflow

1. Migration/recovery changes require the migration, release and EF-08
   contracts. Read the affected `DP-*`/`RL-*`/`EF-*` entries and their exact
   test references in
   [requirements.json](../../../docs/requirements.json) before editing. The
   schema is strict additive; frozen historical receipts (v1–9) and the
   unchanged RL-06 artifacts are never rewritten or substituted.

2. Failing regression first, in the owning modules:
   `tests/test_migration_contract.py`, `tests/test_upgrade_migrations.py`,
   `tests/test_versioned_runtime.py`, `tests/test_database_recovery.py`,
   `tests/test_recovery_snapshots.py`, `tests/test_independent_recovery.py`,
   `tests/test_release_safety.py`.

   ```powershell
   python -m unittest discover -s tests -p test_migration_contract.py -v
   if ($LASTEXITCODE -ne 0) { Write-Error "Regression still failing or errored"; exit 1 }
   ```

3. Iterate with the targeted migration profile (current migration/versioned
   runtime modules listed in standard-checks.md), then the full gate before remote delivery:

   ```powershell
   python scripts\standard_checks.py --profile migration
   if ($LASTEXITCODE -ne 0) { Write-Error "Targeted migration checks failed"; exit 1 }
   python scripts\standard_checks.py
   if ($LASTEXITCODE -ne 0) { Write-Error "Full gate failed"; exit 1 }
   ```

4. Keep the rehearsed behavior synthetic and isolated:
   `python scripts\migration_rehearsal.py --target <new-owned-root>
   --commit <sha> --synthetic-only` runs network-disabled in CI on the actual
   image; `tests/test_migration_rehearsal.py` binds its receipt to the current
   schema version. Backup/restore/update drain every writer, use isolated new
   state, preserve old/failed/post-backup activity and reconcile before
   activation. Never run production Compose/update/restore as a test, and
   never touch a production DB.

5. Preserve failure semantics: atomic metadata/schema/data rollback on
   pre-commit failure, pre-write rejection of fresh/exact-current/ledger/
   future/unknown states, concurrent-writer rejection, abrupt-kill recovery.
   EF-08a Windows WinError 5 stays reported, not suppressed or blindly
   retried.

## Evidence and stops

- Report exact rehearsal commands, targets, receipts and which contracts ran;
  missing `age`/Docker or POSIX-only evidence is a gap, not a pass.
- Synthetic recovery evidence never replaces MV-06 operational acceptance
  (offsite, immutable retention, timed operator reconciliation) or historical
  deployment-upgrade approval.
- Stop at the first failed stage; the full un-profiled gate is required before
  push/PR delivery, and exact-head CI before integration.
