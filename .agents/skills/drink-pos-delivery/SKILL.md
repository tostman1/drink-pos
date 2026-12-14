---
name: drink-pos-delivery
description: Deliver a Drink-POS increment: full gate, authorized commits, one PR per functional increment, deterministic CI wait, exact-head review and normal merge gates, post-merge main CI.
---

# Drink-POS delivery

Authoritative contracts take precedence over this skill:
[AGENTS.md](../../../AGENTS.md), [PROCESS.md](../../../docs/PROCESS.md#delivery-and-ci-waiting),
[standard-checks.md](../../../docs/standard-checks.md). Commands run from the
repository root; dependent PowerShell steps check `$LASTEXITCODE` explicitly.

## Workflow

1. Delivery readiness — verified changes only, full evidence:

   ```powershell
   python scripts\standard_checks.py
   if ($LASTEXITCODE -ne 0) { Write-Error "Full gate failed"; exit 1 }
   git diff --check
   if ($LASTEXITCODE -ne 0) { Write-Error "Diff hygiene failed"; exit 1 }
   ```

   Targeted `--profile` runs during iteration are not delivery evidence.
   Review the full diff, tracked/untracked status and `docs/STATUS.md`
   checkpoint before anything else.

2. With owner authorization only: commit coherent increments
   (`git commit -F`), accumulate related verified changes into one meaningful
   functional delivery increment, and open one PR for that increment — never a
   PR per tiny step. No secrets, runtime state, DBs or generated artifacts.

3. Push the verified candidate and open its PR, capture the full HEAD SHA once, then invoke
   the deterministic waiter exactly once for this CI phase:

   ```powershell
   $sha = git rev-parse HEAD
   if ($LASTEXITCODE -ne 0) { Write-Error "HEAD lookup failed"; exit 1 }
   python scripts\wait_for_ci.py --repo tostman1/drink-pos --pr <number> --sha $sha --max-wait 540 --result-file <outside-Git-result.json>
   if ($LASTEXITCODE -ne 0) { Write-Error "CI wait did not succeed"; exit 1 }
   ```

   One waiter operation per phase; 600-second execution timeout with a
   compatible shorter helper budget (for example `--max-wait 540`) where
   supported. The exit/status contract is in
   [Deterministic CI waiting — EF-03](../../../docs/standard-checks.md#deterministic-ci-waiting--ef-03).

4. Success must match the exact HEAD, workflow, event, attempt and all
   mandatory jobs/checks. Missing, skipped, stale, neutral or unrelated checks
   are never passes; only the intentionally skipped publication job is exempt.
   On failure, pull targeted failed-job evidence for the recorded attempt once,
   fix the actual problem, and reverify only for a meaningful state change;
   preserve failed evidence, never retry to hide it.

5. Merge only at the authorized boundary: refresh HEAD/base, reviews,
   unresolved threads, protection rules and mergeability exactly once; use the
   normal merge with the exact-head guard and no bypass. One PR approval is not
   standing approval.

6. After an approved merge, verify the exact resulting main CI with one waiter
   invocation, then stop at the authorized boundary. Publication and
   deployment need separate explicit approval; never dispatch publication as a
   verification shortcut.

## Evidence and stops

- Keep the [PROCESS.md checkpoint](../../../docs/PROCESS.md#durable-checkpoint-and-recovery)
  current: package, branch/SHA, PR/run, completed and pending verification,
  blocker, next action, monitor, integration state.
- A waiter timeout or pending result is an evidence gap, not CI failure:
  checkpoint and stop, no polling, no duplicated waits, no rerun of successful
  workflows.
- Green CI never closes manual MV-01–06 or device/provider/mail acceptance.
