# Current state

Read with root `AGENTS.md`. This is the current checkpoint, not a chronological
delivery log or standing authorization. Refresh Git/GitHub state at session start.

## Verified integration baseline

- Repository: https://github.com/tostman1/drink-pos.
- Functional starting `origin/main`: `79889b91e6b933e6b2f639dfa230f3a097c907e1`.
  [PR #19](https://github.com/tostman1/drink-pos/pull/19) merged; exact post-merge
  [CI 49116344123](https://github.com/tostman1/drink-pos/actions/runs/49116344123)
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
| Product completion | SumUp and named events partial; production fake-provider guard implemented; private-contact v3 candidate under verification | Ledger, payment links and reminders absent; private-contact/browser and broader setup/payment GUI acceptance pending |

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

- Branch `feature/rl07b-functional-next`, isolated `.workspaces/functional-next`,
  based on verified PR #19 main above; no functional PR or merge yet.
- Track A: implement the owner-approved DP-042 private email-maintenance slice
  with served regression tests and minimal admin controls. Decisions are recorded
  in `DECISIONS.md`; broader privacy/consent/reminder and security ADRs remain open.
   The implemented separate `member_contacts` table requires an additive v3
   migration, not a v2 rewrite.
   Current synthetic verification tools must accurately identify v3 candidates;
  original RL-06 v2 artifact/NAS evidence remains unchanged and does not approve an
  upgrade. Existing shared-PIN authorization is not named-operator identity.
- Track B: DP-046 bounded accounting rules approved. Served named-event service
  preserves price snapshots but currently mutates aggregate quantities, uses float
  rounding and writes CSV/PDF/sends SMTP before closing the database record.
  Separate adjustment provenance, revision checks and durable finalization need
  review; no new VAT/net/gross treatment is authorized. Serialize after Track A:
  shared migrations, legacy handlers, admin UI/worker and catalog are not independent.
- Local Standard Checks passed on the final candidate: 392 tests / six POSIX-only
  skips, Ruff/format/syntax/catalog, strict dependency audit and served Chromium.
  Both import modes, populated financial history, rollback/redacted failures and
  served Chromium contact save/read/clear/logout are covered. Browser cache checks
   exercise the live v110 service worker and its populated shell cache. Independent
   review found a stale-read editor lifecycle race; generation invalidation and
   deterministic out-of-order/pagehide regressions now pass (clean red→green).
   Logout is verified against a populated contact. A new regression exposed stale v2 assertions in the
   actual-image migration rehearsal; corrected to verify/report current v3.
   Synology rehearsal now selects exact candidate v3 for same-schema restart and
   independent recovery, separately rejecting historical v2/v1 downgrade images
   without state changes; no historical upgrade approval is invented. Its local
   selection regression passed, but actual Compose evidence still needs CI.
   Local Docker is unavailable; required
  non-publishing container CI remains pending, not a local pass.
- Pending: independent exact-candidate delta review, focused PR exact-HEAD
  CI and post-merge verification. No merge or product acceptance claimed.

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
