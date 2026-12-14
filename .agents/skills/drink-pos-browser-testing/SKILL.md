---
name: drink-pos-browser-testing
description: Verify Drink-POS browser behavior with the owned Chromium harness: browser_smoke.py, served-UI Playwright regressions, service-worker/off-origin rules, UI cache review, device-gap evidence.
---

# Drink-POS browser testing

Contracts take precedence over this skill: [AGENTS.md](../../../AGENTS.md),
[standard-checks.md](../../../docs/standard-checks.md) (Required stages 3/7 and
MV-01/02). Commands run from the repository root; check `$LASTEXITCODE` after
each dependent PowerShell step.

## Workflow

1. Prerequisite: Playwright Chromium installed in the project environment
   (`.venv/Scripts/python.exe -m playwright install chromium`; POSIX uses
   `--with-deps`). A missing browser installation fails the stage — never a
   skip and never a silent pass.

2. Focused automated browser gate (headless Chromium against a disposable
   loopback-only app):

   ```powershell
   python scripts\browser_smoke.py
   if ($LASTEXITCODE -ne 0) { Write-Error "Browser smoke failed"; exit 1 }
   ```

   It covers member booking, admin login, event add/remove, kassa/self-pay
   render and uncaught page errors. Off-origin browser traffic is blocked, and
   service workers are blocked deliberately so caching cannot mask current
   source or bypass off-origin routing.

3. Served-UI regression modules reuse the same harness pattern
   (`scripts/browser_smoke.py`): `tests/test_browser_privacy.py` (DP-042
   private contact editor: no private address in storage/console/logs/API, no
   stale editor at logout) and `tests/test_event_controls_browser.py`
   (DP-046 event end dialog: quantity adjustments, manual positions,
   discount, operation-ID idempotency), `tests/test_credit_controls_browser.py`
   (DP-043 private ledger controls, exact uncertain retry and stale-response
   invalidation) and `tests/test_reminder_controls_browser.py` (DP-044 synthetic-only
   individual/bulk previews, confirmation, uncertainty and private lifecycle).
   [Targeted profiles](../../../docs/standard-checks.md#targeted-profiles-iteration)
   owns the current module lists. Run them through the targeted profile:

   ```powershell
   python scripts\standard_checks.py --profile browser
   if ($LASTEXITCODE -ne 0) { Write-Error "Targeted browser checks failed"; exit 1 }
   ```

4. For any UI/static change, review the service-worker cache version and the
   shell URLs it references (the traceability stage enforces correspondence
   with served GET routes) and preserve German UI wording.

## Evidence and stops

- Report which stages/modules ran, the Chromium version, and the remaining
  manual gaps: automated Chromium does not close MV-01 (real device
  landscape/portrait/tally), MV-02 (installed PWA upgrade/worker activation),
  offline MV-05 or real provider/mail behavior.
- A blocked service worker in the focused test is not evidence that the
  installed worker works; installed-worker behavior stays MV-02.
- Missing browser/network is an evidence gap, not a pass; the full un-profiled
  gate (including browser smoke) is required before push/PR delivery, and
  exact-head CI before integration. Do not install extra tools under the current
  authorization; report unavailable prerequisites and use established tools.
