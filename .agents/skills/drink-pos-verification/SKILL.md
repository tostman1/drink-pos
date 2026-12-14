---
name: drink-pos-verification
description: Run and interpret Drink-POS Standard Checks, targeted --profile iteration gates, and deterministic CI waiting; use when verifying changes locally or collecting CI evidence.
---

# Drink-POS verification

Authoritative contracts take precedence over this skill: [AGENTS.md](../../../AGENTS.md),
[PROCESS.md](../../../docs/PROCESS.md),
[standard-checks.md](../../../docs/standard-checks.md). Commands run from the
repository root; PowerShell examples check `$LASTEXITCODE` explicitly (never
`&&`, never an unchecked `;`).

Check shell capabilities first (`$PSVersionTable.PSVersion` in PowerShell).
Windows PowerShell 5.1 has no `&&`; a semicolon does not guard dependent steps.
Prefer these cross-platform Python scripts for multi-step checks, use relative
paths from the established root, and never alter global shell configuration or
install extra tools merely to adapt command syntax.

## Workflow

1. Full mandatory gate before any remote delivery — no `--profile` argument:

   ```powershell
   python scripts\standard_checks.py
   if ($LASTEXITCODE -ne 0) { Write-Error "Standard Checks failed"; exit 1 }
   ```

2. During iteration, use a targeted profile: same static stages (ruff, Python
   syntax, JavaScript syntax, traceability), only the profile's test modules and
   `git diff --check`, with an explicit targeted-not-full banner. Targeted
   profiles omit the network dependency audit and the full regression/browser
   suites:

   ```powershell
   python scripts\standard_checks.py --profile credit
   if ($LASTEXITCODE -ne 0) { Write-Error "Targeted credit checks failed"; exit 1 }
   ```

   Profiles: `quick`, `credit`, `reminders`, `browser`, `migration`, `full`.
   Module lists and stage differences:
   [Targeted profiles (iteration)](../../../docs/standard-checks.md#targeted-profiles-iteration).

3. Missing tools fail, they never skip: absent Node (pass `--node <path>` when
   Node is not on PATH), missing Playwright Chromium for `browser`, or
   unavailable advisory access for the full dependency audit all return
   nonzero. Skips and warnings are evidence gaps, not passes.

4. CI evidence uses only the deterministic waiter: one
   `python scripts\wait_for_ci.py` invocation per CI phase, bound to the exact
   HEAD SHA, result JSON outside Git, no model-driven polling. Usage, defaults
   and the exit/status contract:
   [Deterministic CI waiting — EF-03](../../../docs/standard-checks.md#deterministic-ci-waiting--ef-03).
   Where supported use a 600-second execution timeout with a compatible shorter
   helper budget (for example `--max-wait 540`); a terminated waiter is an
   evidence gap, never a CI failure or a reason to rerun successful workflows.

## Evidence and stops

- Report exact commands, environment, per-stage results, skips/warnings, and
  the manual gaps that remain (MV/EF register in standard-checks.md).
- Stop at the first failed stage and diagnose it before rerunning anything; a
  targeted pass is iteration evidence only, never full-gate or CI evidence.
- Green local checks authorize no merge, publication, deployment, or real
  provider/mail/payment operation.
