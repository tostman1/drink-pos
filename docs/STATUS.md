# Current state

Read with root `AGENTS.md`. This is the current checkpoint, not a chronological
delivery log or standing authorization. Refresh Git/GitHub state at session start.

## Verified integration baseline

- Repository: https://github.com/tostman1/drink-pos.
- Hygiene starting `origin/main`: `a580a07c636d116c03afad3ea8e9b809f7d64216`.
  [PR #18](https://github.com/tostman1/drink-pos/pull/18) merged; exact post-merge
  [CI 49108157243](https://github.com/tostman1/drink-pos/actions/runs/49108157243)
  passed both Python 3.12/3.13 + Node 24 jobs and non-publishing container verification.
  Explicit publication was intentionally skipped; no deployment/live tests performed.
- PR #18 preserves schema-v1 baseline traceability and validates planned requirement
  lifecycle/source/test/acceptance/package mappings. Production fake/test SumUp
  providers fail closed with regression evidence. DP-033 remains **partial**;
  PO-V08/full activation acceptance remains pending.
- Hygiene branch: `docs/repository-hygiene`, isolated `.workspaces/hygiene`.
  Consolidation is verified locally and independently reviewed; exact delivery HEAD,
  PR, required CI and resulting main evidence belong in its PR receipt. Verify that
  receipt/current main before continuing; this avoids self-SHA/receipt-only loops.
  Local Standard Checks: Python 3.12.13/Node 24.11.1/age 1.3.2; 374 tests,
  368 passed/six POSIX-only skips; Ruff/syntax/traceability/strict audit/served
  Chromium passed. No local Docker check; required container CI remains a gate.

## Implementation versus acceptance

| Area | Verified implementation | Remaining acceptance / scope |
| --- | --- | --- |
| EF-01–03/03b | Baseline characterization, runtime seams, traceability, deterministic CI | Device/provider/operator evidence is separate |
| EF-08a–c | Quiescent recovery, independent loss recovery and authenticated isolation contracts | Windows permission defect and human/offsite/key/image drills remain open |
| RL-01–05 | Release identity, strict migrations, initialization, history and additive transaction integrity | No inferred historical accounting/backfill or authentic legacy adoption acceptance |
| RL-06 | Test-deployment artifact and automated evidence | Only bounded owner-reported NAS steps accepted; preserve original artifacts |
| Product completion | SumUp and named events partial; production fake-provider guard implemented | Private contacts, ledger, payment links and reminders absent; broader setup/payment GUI targets not accepted |

`requirements.json` retains DP-001–025 baseline and DP-026–046 planned partition.
PO-V01–21 are pending; partial implementation is not acceptance. Detailed contracts
remain authoritative; roadmap distinguishes completed, planned and deferred packages.

## Owner direction and next functional session

- Existing RL-07a mockup rejected/discarded; do not resurrect, launch or extend it.
  Comprehensive RL-07a/RL-07b GUI/UX awaits a dedicated Codex session.
- Functional RL-07b foundations may proceed without comprehensive design approval.
  Dedicated RL-09/RL-10 backup/recovery/update/maintenance GUIs are deferred,
  **not** technical recovery, restart, authorization or financial safeguards.
- RL-11 remains future end-to-end operational acceptance, not a CI-only completion.
- After this hygiene increment, verify dependencies and obtain bounded current
  authorization. At most two isolated functional tracks: **A RL-07b → RL-08 →
  RL-13 → RL-14 → RL-15**; **B RL-12 extended event billing**.
  Resolve affected PO-ADRs just in time; no blanket fourteen-ADR prerequisite.
  One writer per shared migration/schema/admin/runtime/worker/catalog/CI file;
  coordinator owns financial integration. Do not implement either track here.

## Open blockers and evidence gaps

- PO-ADR-01–14 and OQ-01–07 remain OPEN. Accounting, privacy, provider and recovery
  choices are not silently selected; see `DECISIONS.md` and financial contracts.
- **EF-08a:** Windows `WinError 5` remains unresolved despite successful reruns.
- **SYN-001:** initialization diagnostics insufficient; unresolved.
- **FH-05 / OQ-06:** authentic historical adoption evidence and attribution unresolved.
- Manual register in `standard-checks.md`: MV-01 device/tally, MV-02 installed PWA,
  MV-03 SMTP, MV-04 real SumUp, MV-05 ordinary offline booking remain pending;
  MV-06 partial, with independent offsite/immutable copy, keys/images/ACLs, timed
  operator recovery and post-backup reconciliation still needing human evidence.
- Existing FastAPI deprecation warnings and Windows POSIX-only skips are gaps,
  not silently cleared by this documentation increment.

## NAS and artifact identity (do not substitute current HEAD)

Owner-reported, not newly inspected: DS224+/AMD64 tested commit
`3f9e9d36f572072600390dbdfff3dc611a1e24e6`, schema 2,
`0002-transaction-integrity`, deployment `drink-pos-test-ds224`, Compose project
`drink-pos-test`. Synthetic initialization, installation verification, startup,
health, DSM reverse proxy and application access succeeded only. No new production
or NAS access. Preserve unchanged RL-06 artifact identity/receipt in the deployment
contract and historical PR evidence; do not retag/replace it with newer main images.
Private archive expiry `2026-12-08T13:25:50Z` has passed; survival/durable retention
is unverified. Local temporary storage is not durable offsite retention.

## Preserved local state

Original checkout on `docs/product-operability-requirements` has an unrelated
uncommitted `AGENTS.md` CI-rule draft and untracked `.workspaces/`; untouched.
The separate functional worktree and historical branches remain intact.
`drink-pos-audit-20261209` has modified requirements/plan/audit/handoff/progress,
untracked `docs/audit-2026-12-09*.md` and `tests/audit_repros/`; preserve pending
owner classification. Historical codex/governance/handoff-verification worktrees
report tracked deletions; do not reset or remove uncertain state.
Exact bounded inventory and footprint measurements belong in the hygiene PR receipt.

## Resume / interruption

Refresh branch/HEAD/status and exact external evidence once. Record any new blocker,
pending required checks and next authorized action here, replacing stale state.
Use `PROCESS.md` and `standard-checks.md` for deterministic delivery. No monitor,
credentials, production state or prior session authorization is transferred.
