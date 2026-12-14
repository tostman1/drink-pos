# Current state

Read with root `AGENTS.md`. This is the current checkpoint, not a chronological
delivery log or standing authorization. Refresh Git/GitHub state at session start.

## Verified integration baseline

- Repository: https://github.com/tostman1/drink-pos.
- Current verified `origin/main`: `2506fec7bc013ed6130b60449f14ec1df60ff825`.
  [PR #33](https://github.com/tostman1/drink-pos/pull/33) merged after independent
  approval of exact HEAD `26140567926b8c353beb9d433f3037fad4e13fd4` and required
  [PR CI 49211379879](https://github.com/tostman1/drink-pos/actions/runs/49211379879).
  Exact post-merge [CI 49211993340](https://github.com/tostman1/drink-pos/actions/runs/49211993340)
  passed all three mandatory jobs; publication intentionally skipped.
- Earlier integrated foundations: PR #20 private contacts, #21 event cent rounding,
  #22 acceptance policy, #23 bounded reminder rules, #24 safe provider transport,
  #25 fixed event discounts, #26 append-only credit ledger, #27 quantity provenance,
  #28 manual event positions, #29 durable acceptance evidence, #30 local payment claims,
  #31 durable synthetic reminder previews, #32 functional event controls.
  Exact review/PR/main-CI evidence
  remains in their PR receipts. They are not completion or operational acceptance.
- PR #18 preserves schema-v1 baseline traceability and validates planned requirement
  lifecycle/source/test/acceptance/package mappings. Production fake/test SumUp
  providers fail closed with regression evidence. DP-033 remains **partial**;
  PO-V08/full activation acceptance remains pending.
- PR #19 consolidated repository authorities and bounded startup context. Its
  exact delivery/review evidence remains in the PR receipt, not a self-SHA loop.

## Implementation versus acceptance

| Area | Verified implementation | Remaining acceptance / scope |
| --- | --- | --- |
| EF-01–03/03b | Baseline characterization, runtime seams, traceability, deterministic CI | Device/provider/operator evidence is separate |
| EF-08a–c | Quiescent recovery, independent loss recovery and authenticated isolation contracts | Windows permission defect and human/offsite/key/image drills remain open |
| RL-01–05 | Release identity, strict migrations, initialization, history and additive transaction integrity | No inferred historical accounting/backfill or authentic legacy adoption acceptance |
| RL-06 | Test-deployment artifact and automated evidence | Only bounded owner-reported NAS steps accepted; preserve original artifacts |
| Product completion | SumUp, named events, credit ledger and reminder rules partial; production fake-provider guard and private-contact v3 integrated | Credit settlement/top-up, payment links and reminder delivery absent; broader setup/payment/device/operator acceptance pending |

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

- Active branch `feature/rl12-idempotent-no-mail-finalization`, isolated
  `.workspaces/functional-next`, based on verified PR #33 main above. This STATUS
  refresh is part of the next increment; delivery evidence is durable in both PR receipts.
  Shared runtime/schema/UI work stays serialized.
- Current DP-046 slice: durable payload-bound replay of explicitly no-email,
  revision-bound event finalization. Fresh PIN, one-close ownership and immutable
  finalized artifacts remain mandatory. Sol owns source/tests/essential migration
  contracts; coordinator owns traceability/integration; a different reviewer is
   required. Email orchestration and crash recovery must not be claimed from a
   successful database receipt alone. No live sending or new accounting policy.
   Independent review passed 40 receipt/migration tests, two populated recovery
   tests and four authorization/ownership/receipt-integrity probes, with no P2+
   findings. Final Standard Checks: 662 run / 656 passed / six POSIX skips; strict
   audit and served Chromium passed. Exact-commit review and PR/main CI remain pending.
- Integrated DP-046 slice: derive an exact event/invoice revision token from existing
  immutable sources, effective adjustments, manual positions and monetary options.
  Bound UI finalization must reject stale or foreign previews inside the existing
  writer transaction before artifacts. Sol owns source/tests; coordinator owns
  traceability/integration; different-agent review remains mandatory. Legacy request
  compatibility stays intact. No durable email/close recovery or new tax policy.
  Eighteen revision regressions and the served Chromium journey pass. Independent
  review found and resolved replacement-event mutation targeting: every dialog
  write now retains its bound event ID. Final Standard Checks: 622 run / 616 passed /
  six POSIX skips; strict audit reports no known vulnerabilities and Chromium
  smoke/privacy passed. Exact-commit review and required PR/main CI passed for PR #33.
- Integrated DP-046 slice: minimal existing event-dialog controls for source-linked
  quantity adjustments, additive manual positions and percentage/fixed discounts.
  Qwen wrote the served Chromium RED regression and initial CSS/state, then reached
   its execution limit. Sol completed `index.html`, service-worker cache v111 and
   that regression; coordinator owns traceability/integration. A different independent
    reviewer approved the full candidate and correction: a lost response after setting
    quantity to zero must not let preview remove the only exact-payload retry control.
    The regression failed first and now passes. Four focused Chromium regressions,
    browser smoke and final Standard Checks passed: 604 run / 598 passed / six POSIX
    skips, strict audit without known vulnerabilities. The earlier isolated run's
    missing-age failures were tooling gaps, corrected with the existing tool path.
     Exact-commit review and required PR/main CI passed for PR #32. Use existing PIN endpoints and server
  previews; no redesign, schema change, offline writes or durable-close/mail repair.
   Device/PWA acceptance remains separate; PR #33 subsequently added revision binding.
- Integrated DP-044 slice: durable manual no-link previews and explicitly confirmed
  synthetic attempts, recipient-isolated outcomes and private drift/dedup evidence.
  Sol owns source/migration/tests; coordinator owns catalog/status/integration.
  No SMTP, live delivery, automatic activation, consent inference or payment links.
  Strict additive migration, populated recovery and different-agent review required.
  Independent review passed eleven store/route/migration tests and found missing
  populated reminder recovery evidence. The shared fixture now persists a private
  synthetic contact, preview and confirmed UNKNOWN attempt; both full-state recovery
  tests pass without weakened assertions. Final Standard Checks: 603 run / 597 passed /
  six POSIX skips, strict dependency audit and served Chromium passed. Exact committed
   review, required PR CI and resulting-main CI passed for PR #31; PO-V19 is pending.
- Integrated DP-045 slice: durable local-only payment-request intents and exact debt
  claims, server-calculated cents, replay/overlap protection and invalidation history.
  Sol owns source/migration/tests; coordinator owns catalog/status/integration.
  No provider creation, payable URL, settlement, scheduler execution, top-up or refund.
  Strict additive migration and populated recovery remain required; actual payable
  integration must serialize against all debt writers and preserve late reconciliation.
  Independent review passed ten store/migration tests, two populated recovery tests
  and atomic rollback/SQL/input probes; no P2+ findings remain in this local-only scope.
  Strict v8 preserves frozen v1–7 receipts. Final Standard Checks: 592 run / 586 passed /
  six POSIX skips, strict dependency audit and served Chromium passed. Exact committed
   review, required PR CI and resulting-main CI passed for PR #30; PO-V20 is pending.
- Integrated DP-035/036/037 slice: isolated durable acceptance operations and evidence,
  persist-before-checkout boundary, exact configuration/provider identities and global
  unresolved holds across restart. Sol owns source/migration/tests; coordinator owns
  catalog/status/integration. Strict additive migration and populated recovery required.
  No provider calls, live test authorization, activation, member financial posting or UI.
  Strict v7 preserves frozen v1–6 receipts and populated isolated recovery. Independent
  review found inconsistent receipt whitespace normalization; regression-first fixes
  enforce exact bounded receipt keys at service, SQL and read boundaries. Fifteen store/
  migration tests pass independently; rejection/receipt reuse and schema fingerprint
  were independently verified. Final Standard Checks: 582 run / 576 passed / six POSIX
  skips, strict dependency audit and served Chromium passed. Exact committed-SHA review,
  required PR CI and resulting-main CI passed for PR #29; PO-V10 remains pending.
- Integrated DP-046 slice: additive manual event positions, bounded description/unit,
  positive decimal quantity and nonnegative unit price, separate from drink consumption.
  Sol owns source/migration/tests; coordinator owns catalog/status/integration.
  Strict additive migration and populated recovery remain mandatory. No UI, new tax,
   refund/credit-note policy or durable-close/mail repair is included; serializing
   the existing close projection against new appends is a required integration safeguard. Independent review
   found an append/finalization race and weak SQL decimal/subtotal guards, including
   embedded NUL; regression-first corrections serialize close and enforce exact canonical
   SQL amounts. Fourteen manual/migration tests passed independently; NUL rejection and
   final schema fingerprint were independently verified. Stale version/table fixtures
   were updated without removing assertions; populated recovery includes a manual position.
   Standard Checks: 567 run / 561 passed / six POSIX skips, strict audit and served
   Chromium passed. PR #28 initial HEAD passed independent review but CI
   49183868949 failed in the existing contact-browser route wait (Python 3.13).
   Corrected the wait to dispatch Playwright events without weakening assertions;
   three browser tests and full Standard Checks passed again. Independent delta
    review passed; corrected exact-HEAD PR CI and resulting-main CI passed for PR #28.
- Integrated DP-046 slice: source-linked integer drink quantity adjustments, preserved
  original bookings, nonnegative effective quantities and reason/operator/time audit.
  Sol owns implementation/migration/tests; coordinator owns catalog/status/integration.
  Shared schema/runtime changes are serialized. Manual positions, new tax/refund policy
   and durable finalization repair are outside this increment. Strict additive v5
   preserves frozen v1–4 receipts and populated recovery. Independent review found
   oversized legacy additions and invalid SQL originals; regression-first fixes now
   enforce bounded integer sources and reject historical oversized deltas before audit.
   Thirteen quantity/migration tests and seven backend/runtime tests pass independently.
   Standard Checks: 553 run / 547 passed / six POSIX skips; strict audit and served
    Chromium passed. Exact-SHA independent review and required PR/main CI passed
    for PR #27.
- Integrated DP-043 slice: durable append-only personal credit, empty/zero opening
  balances, PIN-authorized reason-bearing adjustments and compensating corrections.
  Sol owns implementation/migration/tests; coordinator owns catalog/status/integration.
  Strict additive v4 preserves frozen earlier receipts and full-state recovery.
  Independent review reproduced explicit negative SQL IDs corrupting balance order
  and same-day audit filtering; regression-first fixes now reject actual nonpositive
  IDs and use the existing local audit timestamp convention. Fourteen focused ledger/
  migration tests pass independently. Standard Checks: 540 run / 534 passed / six
   POSIX skips, strict audit and served Chromium passed. Exact committed-SHA review
   and required PR/main CI passed for PR #26. No
  historical inference, automatic debt netting, provider top-up, refund or cash-out.
- Integrated DP-046 slice adds an optional fixed EUR final discount to existing named
  event previews/invoices, mutually exclusive with a nonzero percentage discount.
  Qwen owns event service/request/handler regressions; coordinator owns traceability
  and integration. No schema, UI, tax, adjustment provenance or durable-close repair
   is included. Thirteen fixed-discount and ten existing rounding tests pass.
   Negative subcent input and unrounded nonzero percentage conflicts were reproduced
   then corrected; preview/end rejection preserves ACTIVE state and artifacts.
   Independent delta review passed, including extreme tiny percentages. Standard Checks:
   526 run / 520 passed / six POSIX skips; strict audit and served Chromium passed.
   Exact-commit independent review and required PR/main CI passed for PR #25.
- Integrated DP-042: PIN-only individual contact reads, normalized optional email,
  duplicate addresses, clearing without financial deletion, secret-free shared-admin
  audit and browser/privacy regressions. Shared PIN is not named operator identity.
  Strict additive v3 `member_contacts` preserves frozen v2 receipts. Current
  exact-candidate recovery does not approve historical deployment upgrades.
- Track A RL-08 runtime settings/activation depend on unresolved portions of
  PO-ADR-06–08 security/provider/acceptance choices. Approved bounded acceptance
  policies proceed independently; no provider policy is inferred.
- Integrated DP-046: decimal commercial cent rounding for existing event lines,
  discounts, preview and CSV/PDF totals; snapshots and German legacy behavior remain.
  Source-linked adjustments and manual positions are now integrated; finalization-wide
  revisions/durable finalization remain future work. Non-atomic SMTP close is not repaired.
- Owner extended autonomous implementation/conditional delivery across A/B. Approved
  bounded credit/link/reminder/event and 90-day initial acceptance policies are in
  DECISIONS. Continue unaffected work when a slice is blocked; no live operations.
- Integrated RL-08 DP-036/037: typed exact-identity acceptance evidence, fixed EUR 1.00,
  90-day initial gate, age-only continuation exception and global unresolved holds;
  58 focused regressions. Durable DP-035 is integrated; live routes/activation remain absent.
- Integrated RL-15 DP-044: versioned bounded AND/OR financial rules, whole-tree
  validation and readable German explanations; 37 regressions. A match is not consent
  or sending permission. Synthetic preview/history is integrated; no SMTP or scheduler;
  automatic sending remains OFF.
- Integrated RL-08 DP-033: all-five-code redirect refusal, dedicated opener, bounded
  responses and fixed UNKNOWN protocol/body-read/cleanup failures without retry;
  16 regressions. Configurable-endpoint policy and settlement semantics are unchanged.
  Latest Standard Checks: 513 run / 507 passed / six POSIX skips; Ruff/format/syntax,
  catalog, strict audit and served Chromium passed. Independent exact-HEAD review and
  required PR/main CI passed. Local Docker unavailable; required container CI passed.

## Open blockers and evidence gaps

- PO-ADR-01–14 and OQ-01–07 retain unresolved portions. The bounded owner approvals
  in `DECISIONS.md` now govern opening credit, request validity/reconciliation and
  initial acceptance age. Remaining accounting/privacy/provider/recovery choices
  are not silently selected; queue only the affected implementation slices.
- Decision queue by affected operation: RL-08 secret protection/recovery, scoped
  authorization, endpoint trust and real acceptance funds/fees; RL-13 settlement
  allocation/fees/tax/reporting (not zero-opening administrative ledger foundations);
  RL-14 verified provider link/receipt/cancellation limits; RL-15 consent/retention
  and protected SMTP; RL-12 any new tax or post-close refund/credit-note treatment.
  Continue approved independent foundations without claiming these choices resolved.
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
