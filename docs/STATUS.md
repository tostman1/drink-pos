# Current state

Read with root `AGENTS.md`. This is the current checkpoint, not a chronological
delivery log or standing authorization. Refresh Git/GitHub state at session start.

## Verified integration baseline

- Repository: https://github.com/tostman1/drink-pos.
- Current verified `origin/main`: `8daf026d563520143718ebdc194c1421869e3a9f`.
  [PR #20](https://github.com/tostman1/drink-pos/pull/20) merged after independent
  approval of exact HEAD `c97d30e761fc49b752ae439cf417dba374094cdd` and required
  [PR CI 49134212861](https://github.com/tostman1/drink-pos/actions/runs/49134212861).
  Exact post-merge [CI 49134718519](https://github.com/tostman1/drink-pos/actions/runs/49134718519)
  passed both Python 3.12/3.13 + Node 24 jobs and non-publishing container verification.
  Explicit publication was intentionally skipped; no deployment/live tests performed.
- PR #18 preserves schema-v1 baseline traceability and validates planned requirement
  lifecycle/source/test/acceptance/package mappings. Production fake/test SumUp
  providers fail closed with regression evidence. DP-033 remains **partial**;
  PO-V08/full activation acceptance remains pending.
- PR #19 consolidated repository authorities and bounded startup context. Its
  exact delivery/review evidence remains in the PR receipt, not a self-SHA loop.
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
| Product completion | SumUp and named events partial; production fake-provider guard and private-contact v3 slice integrated | Ledger, payment links and reminders absent; private-contact/browser and broader setup/payment GUI acceptance pending |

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
- Owner authorized bounded functional implementation, commits/pushes/PRs and
  conditional merges after independent review and exact-HEAD required CI; verify
  resulting main after each merge. At most two isolated tracks: **A RL-07b → RL-08 →
  RL-13 → RL-14 → RL-15**; **B RL-12 extended event billing**.
  Resolve affected PO-ADRs just in time; no blanket fourteen-ADR prerequisite.
  One writer per shared migration/schema/admin/runtime/worker/catalog/CI file;
  coordinator owns financial integration. No production/live payment/mail or image
  publication is authorized.

## Active functional increment

- Branch `feature/rl12-event-adjustments`, isolated `.workspaces/functional-next`,
  based on verified PR #20 main above. Shared runtime/schema/UI work stays serialized.
- Track A DP-042 private-contact maintenance is merged: PIN-only individual reads,
  normalized optional email, duplicates allowed, clearing without financial deletion,
  secret-free shared-admin audit, no public/export/persistent browser exposure.
  Separate `member_contacts` table and strict additive v3 preserve frozen v2 receipts.
  Original RL-06 v2 artifact remains unchanged; current exact-candidate recovery
  does not approve historical deployment upgrades. Shared PIN is not named identity.
- PR #20 local Standard Checks: 392 run / 386 passed / six POSIX skips;
  Ruff/format/syntax/catalog, strict audit and served Chromium passed. Live v110
  shell cache, populated history, both imports, rollback and delayed-read/pagehide/
  populated-logout privacy regressions passed. Independent reviewer reran 14 focused
  tests and approved exact HEAD. Required Linux/container CI and resulting main CI
  passed; local Docker was unavailable. PO-V17 remains pending.
- Track A RL-08 is gated by affected PO-ADR-06–08 security/provider/acceptance choices;
  no provider policy is inferred from authorization to implement.
- Track B bounded DP-046 slice: decimal commercial cent rounding for existing
  named-event lines, discounts, server preview and invoice totals. No schema/UI,
  manual positions, quantity adjustment or finalization changes in this increment.
  Separate adjustment provenance, revisions and durable finalization remain future
  work; existing non-atomic CSV/PDF/SMTP close behavior is not claimed repaired.
- Ten rounding regressions passed after the observed half-cent/nonfinite failures;
  line/summary/CSV/PDF cents agree, snapshots remain unchanged and German legacy
  discount behavior is preserved. Standard Checks: 402 run / 396 passed / six POSIX
  skips; Ruff/format/syntax/catalog, strict audit and served Chromium passed.
  Independent working-tree review found no P2-or-higher blocker (26 focused tests).
- Pending: independent exact-HEAD confirmation, focused PR CI and conditional
  merge/post-merge verification for the rounding slice. No local Docker available.
  No product acceptance or production/live operation is claimed.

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
