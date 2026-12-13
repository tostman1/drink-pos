# Current state

Read with root `AGENTS.md`. This is the current checkpoint, not a chronological
delivery log or standing authorization. Refresh Git/GitHub state at session start.

## Verified integration baseline

- Repository: https://github.com/tostman1/drink-pos.
- Current verified `origin/main`: `2f508e76375cb915a1a11f80132f65fbfc1a1516`.
  [PR #23](https://github.com/tostman1/drink-pos/pull/23) merged after independent
  approval of exact HEAD `c4c8d5a92148b34f6d536c675404cb05f07aee9d` and required
  [PR CI 49161672294](https://github.com/tostman1/drink-pos/actions/runs/49161672294).
  Exact post-merge [CI 49162100531](https://github.com/tostman1/drink-pos/actions/runs/49162100531)
  passed all three mandatory jobs; publication intentionally skipped.
  Previous verified main: `16c16811b035169b3b93616bdda477db3ae0263b`.
  [PR #22](https://github.com/tostman1/drink-pos/pull/22) merged after independent
  approval of exact HEAD `f80a6e38b37fe6e32fe7ddefefb694ea3a9d80b5` and required
  [PR CI 49155878229](https://github.com/tostman1/drink-pos/actions/runs/49155878229).
  Exact post-merge [CI 49156291826](https://github.com/tostman1/drink-pos/actions/runs/49156291826)
  passed all three mandatory jobs; publication intentionally skipped.
  Previous verified main: `9075d66a4642c4affab841b59a28c898c0190341`.
  [PR #21](https://github.com/tostman1/drink-pos/pull/21) merged after independent
  approval of exact HEAD `3963f51bc9cf16918707acae82f038b948310a68` and required
  [PR CI 49139766096](https://github.com/tostman1/drink-pos/actions/runs/49139766096).
  Exact post-merge [CI 49140225740](https://github.com/tostman1/drink-pos/actions/runs/49140225740)
  passed both Python/Node jobs and non-publishing container verification.
  Explicit publication intentionally skipped; no live operations.
  Previous verified main: `8daf026d563520143718ebdc194c1421869e3a9f`.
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

- Active branch `feature/rl08-safe-provider-transport`, isolated
  `.workspaces/functional-next`, based on verified PR #23 main above. This STATUS
  refresh is part of the next increment; delivery evidence is durable in both PR receipts.
  Shared runtime/schema/UI work stays serialized.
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
- Track A RL-08 runtime settings/activation depend on unresolved portions of
  PO-ADR-06–08 security/provider/acceptance choices. Approved bounded acceptance
  policies proceed independently; no provider policy is inferred.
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
- PR #21 independent exact-HEAD approval, required PR CI and exact resulting main
  CI all passed; rounding foundation is merged. No local Docker available.
  No product acceptance or production/live operation is claimed.
- Owner extended autonomous implementation/conditional delivery across A/B. Approved
  bounded credit/link/reminder/event and 90-day initial acceptance policies are in
  DECISIONS. Continue unaffected work when a slice is blocked; no live operations.
- RL-08 integrated policy slice: typed acceptance identity/evidence and fail-closed initial
  activation policy, synthetic EUR 1.00 regressions, age versus active-operation
  distinction. Qwen owns the new service/tests; coordinator owns catalog/docs.
   No persistence/routes/provider activation claimed in this first policy slice.
   Policy regressions: 58 passed; independent review's five safety findings were
   reproduced then corrected (global holds, fixed bounds, integrity and receipt reuse).
   Standard Checks: 460 run / 454 passed / six POSIX skips; strict audit and served
    Chromium passed. Independent exact-commit review and required PR/container/main
    CI passed for PR #22. DP-036/037 are partial;
   durable DP-035 operations and real provider/operator acceptance remain pending.
  Unresolved portions of authorization/endpoint/secret/recovery/provider policy stay
  queued; recommendations are not approvals.
   RL-12 source-linked quantities/manual positions/revision-bound durable close remain
   separately unimplemented; rounding alone does not complete extended event billing.
- Integrated RL-15 DP-044 slice: pure versioned bounded AND/OR reminder rules,
  typed allowlisted financial predicates and German readable explanations. Qwen owns
  the new service/tests; coordinator owns integration/catalog/docs. No SMTP, consent
  inference, persistence, scheduling, runtime activation or sending is introduced.
  Automatic sending remains disabled; manual delivery and full DP-044 remain future work.
  Rule regressions: 37 passed. Independent review's three safety findings were
  reproduced and corrected: bounded pre-encoding traversal, constructed-object
  validation and explicit no-consent/no-send-authority match wording.
  Standard Checks: 497 run / 491 passed / six POSIX skips; Ruff/format/syntax/catalog,
  strict audit and served Chromium passed. Working-tree delta independently approved;
  exact-commit review and required PR/container/main CI passed for PR #23.
- Next RL-08 DP-033 slice: transport-only redirect refusal, bounded provider
  responses and secret-free provider/network failures. Qwen owns SumUp service/tests;
  coordinator owns integration/catalog/docs. No configurable-endpoint policy,
  payment settlement/cancellation semantics, live access, settings or UI changes.
  Sixteen transport regressions now pass after RED failures, including the inherited
  redirect-handler alias defect: all five redirect codes are explicitly refused.
  Dedicated opener leaves global defaults unchanged. Independent review found protocol,
  body-read and HTTP-error cleanup leaks; RED regressions reproduce each and corrected
  paths return fixed UNKNOWN errors without retries. Standard Checks: 513 run / 507
  passed / six POSIX skips; strict audit and served Chromium passed. Independent
  correction review passed; exact-commit review and PR/main CI remain pending;
  no completion of activation or endpoint protection is claimed.

## Open blockers and evidence gaps

- PO-ADR-01–14 and OQ-01–07 retain unresolved portions. The bounded owner approvals
  in `DECISIONS.md` now govern opening credit, request validity/reconciliation and
  initial acceptance age. Remaining accounting/privacy/provider/recovery choices
  are not silently selected; queue only the affected implementation slices.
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
