# Current state

Read root `AGENTS.md` first; then this checkpoint and the relevant ROADMAP,
requirements/catalog, DECISIONS and technical contracts. This is not standing
authorization or a delivery history. Refresh Git/GitHub state at session start.

## Current autonomous completion checkpoint

- A new cross-feature regression proved that uncertain pre-creation evidence could
  lose its reminder hold after local reservation release. The policy now retains
  that hold until exact hosted allocation; all ten policy-store tests pass.
  Original financial and creation evidence remains unchanged. Independent review
  and final exact-candidate verification remain pending.

- Durable synthetic pre-creation v16 implementation is complete and under independent
  Qwen review. Its irreversible pre-I/O attempt prevents another creation after
  UNKNOWN, including replacement local claims; sanitized acknowledged results attach
  idempotently to the existing central debt intent. The author's 21 new and 113
  existing focused tests passed. No runtime/live caller or new financial writer exists.
  Coordinator integration now preserves all 63 tables through public synthetic
  all-table EF-08 recovery fixtures: four database recovery and 26 application recovery
  tests pass (one platform skip). Two stale v15 migration assertions failed and were
  repaired without changing frozen v15 identities; their three tests now pass.
  Complete unprofiled Standard Checks passed on the integrated working-tree
  iteration: 948 run / 942 passed / 0 failed / 6 platform skips, 463.769 seconds.
  Strict dependency audit, served Chromium smoke/regressions and migration/recovery
  passed. Later intervention/hold regressions require final exact-candidate rerun;
  this is not operational acceptance evidence.

- New local RL-15 intervention slice preserves the original UNKNOWN outcome and
  automatic hold. One explicitly confirmed, reason-bearing synthetic resend per
  original recipient revalidates current permission, debt, provider holds, rules
  and cooldown; exact replay does not resend. Five intervention, eighteen store
  and nine private endpoint tests pass, including concurrency and rollback.
  The minimal policy UI exposes deliberate intervention with fresh action PIN.
  This slice still needs independent review and the next complete gate; no SMTP
  authorization or automatic UNKNOWN clearance is introduced. Seven intervention
  tests now also cover new hosted holds and replay after permission revocation;
  five served-browser tests cover reason, confirmation and separate fresh PIN.
  The Sol-authored pre-creation workflow has returned; independent review is in progress.

- Refreshed main remains `e877c0ff6afd756221694f27ac6e443fb4dae03f`.
  PR #38 (`152918e`), #39 (`0467837`) and #40 (`df487e9`) are unchanged,
  OPEN / MERGEABLE / CLEAN, with successful exact-candidate mandatory CI runs
  `49499720590`, `49539968856` and `49570804761`. No review threads are open;
  no external PR approval is recorded. The dependency stack is not merged.
  Main has no protection/rulesets; this does not replace normal owner approval.
- PR #40 was delivered after full unprofiled Standard Checks at `df487e9`:
  **873 run / 867 passed / 0 failed / 6 platform skips**, 531.332 seconds.
  Strict dependency audit, served Chromium smoke/regressions and migration/recovery
  passed. Independent financial/schema reviews are recorded in its PR evidence.
- Current continuation preserves all reviewed remote candidates. Reminder readiness
  now exposes explicit protected-SMTP, independent key recovery, legal sending and
  separate live-acceptance blockers through the private configuration API and UI.
  Real sending remains disabled; no secret values are read or persisted.
  Meaningful API/browser REDs preceded GREEN: 8 endpoint and 4 served-browser tests
  passed. Shell cache advances to v118; actual device/PWA acceptance is pending.
- Qwen owns the bounded synthetic-only hosted creation/deactivation/URL interface
  task; coordinator owns reminder readiness and shared integration. No new PR,
  remote CI rerun, merge, live payment/email or publication is authorized by a
  successful local task. Next: review returned interface, complete durable runtime
  orchestration and explicit UNKNOWN intervention, then one coherent full gate.
- Central hosted reconciliation now has one bounded oldest-observed-first tick
  across debt/top-up intents, failure-isolated secret-free counters and the reused
  sequential lifecycle worker. Existing durable leases fence all provider lookups;
  terminal/active leases are skipped, UNKNOWN remains available for later read-only
  reconciliation, and no tick creates, allocates or funds payments. Six new focused
   tests cover restart, concurrency, UNKNOWN, bounds, failure and clean drain;
  37 reconciliation tests passed. Independent review/full gate are still pending.
- Reminder proposals and confirmation now also hold unresolved hosted debt/top-up
  intents, including evidence retained after a local reservation release. Two RED
  regressions exposed a missing hosted hold; nine policy-store tests now pass,
  including atomic drift rejection and normal eligibility after exact top-up
  funding. No credit balance is substituted for outstanding beverage debt.
- Two additional central-worker regressions pass: an interrupted committed lease
  is skipped until exact expiry and then recovered under the next fence epoch;
  a verified top-up remains held without automatic ledger funding. Eight worker
  tests now pass. The checkout adapter review found that official responses use
  top-level `hosted_checkout_url`; Qwen's bounded correction is complete. All 28
  creation/deactivation tests pass independently, including unsafe official URLs,
  malformed/overlong URLs, exact amounts and one-call UNKNOWN/409 handling. No live
  default or runtime caller exists. A scoped independent Sol review of this adapter,
  central worker and reminder readiness/holds is running; full gate remains pending.
- Full unprofiled Standard Checks at committed `8dd9417` passed: **913 run,
  907 passed, zero failed, six platform skips**, strict dependency audit found no
  known vulnerabilities, served Chromium/smoke had no page errors, and migration/
  recovery checks passed. This does not cover the subsequent review corrections.
  Independent Sol review ran 53 backend plus four served-browser tests and found
  two P2 issues: encoded-secret URL reflection and persistent oldest-intent
  starvation (plus empty-port URL hardening). Qwen owns the consolidated URL fix.
  The coordinator's restart-safe fairness regression is now GREEN: candidates use
  durable lease epochs and failed pre-lease observations append only fenced UNKNOWN
  scheduling evidence, never financial writes or claim release. Forty focused
  reconciliation tests pass; renewed independent review/full gate are required.
- Qwen's consolidated URL correction is complete: raw and bounded decoded
  path/query/value secret reflection rejects, including nested percent encoding;
  explicit empty-port delimiters reject. Thirty-three creation/deactivation tests
  pass independently. Renewed Sol review ran 61 focused tests and identified two
  remaining P2 cases: failure evidence written during clock regression, and
  repeatedly encoded credential query names. The clock regression has a meaningful
  RED (durable bytes changed) followed by GREEN: failure recording now reuses full
  identity/history/fence validation under the reserved transaction before writes.
  Forty-one reconciliation tests pass. Qwen's query-name correction now checks the
  existing credential denylist at every bounded decoded key level. Its new direct
  and response-level REDs are GREEN: 65 adapter/transport/evidence tests passed.
  Coordinator reviewed the returned diff; Sol is independently verifying both
  corrections before final delivery evidence is collected.
  A full gate was launched at committed `66a2609`; later worktree repairs mean its
  result is iteration evidence only, not exact-HEAD delivery verification.
  That overlapping run passed **919 run / 913 passed / 0 failed / 6 platform
  skips**, 397.513 seconds: strict dependency audit found no known vulnerabilities,
  served Chromium/smoke had no page errors, and migration/recovery checks passed.
  No reviewed remote candidate has changed; final independent verification remains
  required before any delivery of the continuation.
- Correction verification is now complete at clean committed `6325ef6`: independent
  Sol review passed 63 focused tests plus original clock/encoded-key/fence probes,
  with no blockers in scope. Full unprofiled Standard Checks passed at that exact
  commit: **921 run / 915 passed / 0 failed / 6 platform skips**, 403.736 seconds.
  Strict audit found no known vulnerabilities; Chromium/smoke had no page errors,
  and migration/recovery/static/catalog checks passed. No remote candidate changed.
  Next authorized slice: durable pre-creation identity and uncertain synthetic
  issuance recovery, retaining existing debt claims and the central reconciliation
  architecture. Live execution, SMTP and operational acceptance remain disabled.

## Reviewed top-up integration evidence

- Sol returned the bounded v15 synthetic CREDIT_TOPUP implementation: immutable
  member/provider targets, the shared central leased reconciliation algorithm, and
  atomic existing credit funding with durable marker/audit/replay. It creates no
  debt request, beverage revenue or live-provider effect; `provider_verified=False`.
- Coordinator repaired current-version regressions while preserving frozen v14
  identity and seeded all five top-up companions through public synthetic APIs in
  isolated all-table recovery fixtures. Recovery: 4 tests passed. Migration discovery:
  59 run, 58 passed, one platform skip. Sol reports 13 top-up and 3 migration tests
  passed. Independent Qwen review at `b19a722` passed without blockers, including
  atomic funding, cross-purpose collisions, fenced UNKNOWN handling, immutable
  replay and frozen v1–14 identities. Existing debt allocation/reconciliation,
  credit ledger, and coordinator recovery/financial suites passed independently.
  Future robustness notes: purpose routing uses literal frozen SQL substitution;
  pre-v15 API misuse rejects with a missing-table error. Neither enables funding.
- New full unprofiled Standard Checks passed: **873 run / 867 passed / 0 failed /
  6 platform skips**, 628.326 seconds. Strict dependency audit found no known
  vulnerabilities; served Chromium regressions and smoke passed without page errors.
  Migration/recovery checks passed. This covers the v15 application/test delta,
  not yet an exact committed remote-delivery candidate. No top-up push, PR or remote
  CI has occurred. PRs #38/#39 and their
  reviewed candidates remain unchanged.

## Reviewed local allocation checkpoint

- Branch `feature/rl14-synthetic-reconciliation`; v14 exact synthetic debt allocation
  is locally implemented, runtime-unwired and independently reviewed by Qwen.
  Sol owns the financial/schema slice; coordinator independently checked the
  transaction boundary, exact source totals, replay and reservation release, and
  repaired current-version and all-table recovery regressions without weakening them.
- Independent review of the seven Sol-authored allocation/schema files at `8dbf052`
  passed with no blockers: 14 allocation, 3 allocation migration, 19 reconciliation
  and 7 supplementary frozen-migration tests passed. Frozen v13 identity was also
  independently reconstructed from the v14 rowset. Informational limitations:
  unmigrated databases reject via rollback rather than a normalized error; operation
  receipt timestamps retain the existing wall-clock convention; direct administrative
  SQL is not an authorized application writer. Broader writer races remain a gap.
- New full unprofiled Standard Checks: **857 run / 851 passed / 0 failed / 6
  platform skips**, 313.086 seconds. Dependency audit found no known vulnerabilities;
  served Chromium regressions and smoke passed without page errors. Migration and
  recovery checks passed, including exact synthetic allocations in isolated restores.
  This covers the current application/test delta, not yet an exact committed delivery
  candidate; subsequent authority/status edits do not change application behavior.
- Frozen v1–13 identities remain unchanged. Source-linked synthetic PAID_SUMUP
  allocation and claim release are atomic; uncertain/late/ambiguous evidence is held.
  Self-top-up and live provider/runtime wiring remain unimplemented.
- PR #38 (`152918e`, CI `49499720590`) and stacked PR #39 (`0467837`, CI
  `49539968856`) remain unchanged and awaiting normal approval. No allocation push,
  new remote CI, merge, publication or live operation has occurred.

## Verified integration baseline

- Verified startup `origin/main`: `e877c0ff6afd756221694f27ac6e443fb4dae03f`
  (PR #37, minimal private credit UI and synthetic reminder simulation).
- Exact post-merge [CI 49297456229](https://github.com/tostman1/drink-pos/actions/runs/49297456229)
  passed the non-publishing gate; publication intentionally skipped. Candidate
  [CI 49294003814](https://github.com/tostman1/drink-pos/actions/runs/49294003814)
  (attempt 2) and a fresh independent review (no actionable findings;
  independently executed all nine credit and seven reminder browser tests)
  passed before merge.
- Integrated functional PRs #20–37: contacts; event rounding/fixed discounts,
  quantity provenance/manual positions/UI/revision binding/no-mail receipts;
  credit ledger and minimal private credit UI; acceptance policy/store/transport;
  local payment claims; bounded reminder rules, synthetic previews and minimal
  simulation controls. PR #35/36 delivered session-closure documentation and
  workflow optimization. Detailed evidence is in each
  [PR receipt](https://github.com/tostman1/drink-pos/pulls?q=is%3Apr+is%3Amerged).
- Latest complete Standard Checks: **690 run / 684 passed / six POSIX skips**;
  Ruff/format/syntax/catalog, strict dependency audit and served Chromium passed.
  Automated verification is not operational acceptance; PO-V01–21 remain pending.
- Current schema is strict additive v10; frozen v1–9 receipts remain preserved.
  Current exact-candidate recovery is not historical deployment-upgrade approval.

## Implementation by work package

| Package / IDs | Integrated | Still incomplete |
| --- | --- | --- |
| RL-07b, DP-026–031/042 | PIN-only private validated contacts and minimal existing admin access | Typed settings, bootstrap/auth/security foundations; comprehensive UX deferred |
| RL-08, DP-032–037 | Production fake-provider guard, bounded redacted/no-redirect transport, exact EUR 1 acceptance policy and durable isolated evidence/global holds | Protected settings, action-bound auth, diagnostics, provider orchestration and explicit activation |
| RL-12, DP-046 | Immutable originals, signed quantity provenance, decimal manual positions, %/fixed discount, CSV/PDF totals, minimal UI, revision-bound preview, keyed successful no-mail replay | Filesystem crash recovery, durable uncertain mail, reporting/layout completion and post-close correction foundations |
| RL-13, DP-043 | Zero-opening append-only credit, confirmed adjustments, source-linked compensation, conservation/idempotency/recovery and minimal private credit UI (PR #37) | Owner-approved cashup-only credit consumption and explicit partial settlement, top-up integration, reporting and fee/tax semantics |
| RL-14, DP-045 | Immutable exact debt claims, replay/reuse/nonoverlap, retained invalidation/expiry history; all intents NONPAYABLE / NOT_ISSUED | Payable provider links, all-debt-writer integration, durable central reconciliation, receipt allocation and self-top-up |
| RL-15, DP-044 | Bounded AND/OR rules; PIN-only manual no-link previews, confirmed synthetic outcomes, drift/dedup/UNKNOWN evidence and minimal individual/bulk simulation UI (PR #37) | Protected SMTP/live delivery, scheduling, verified payment links; owner-approved dispatch/permission/cooldown/retention policy pending implementation; automation OFF |

The catalog retains baseline DP-001–025 and planned DP-026–046 with partial
lifecycle evidence. No package above is completed or accepted merely by its PRs.

## Current authorized checkpoint / preserved unfinished work

- **Development resumed with explicit owner authorization on 2026-12-15.**
  RL-13/RL-15 local integration is independently reviewed with full local test
  evidence; it is not remotely integrated or operationally accepted.
- Recovery location: branch `feature/cashup-credit-reminder-policy`, worktree
  `C:\Users\fritz\AppData\Local\Temp\opencode\drink-pos-workflow-20261214`.
  The local preservation commit is titled
  `wip: preserve credit continuation and unfinished reminder v12 checkpoint`,
  directly based on `e877c0ff6afd756221694f27ac6e443fb4dae03f` (PR #37).
  Preservation SHA: `4758bdf`. Startup fetch confirmed unchanged `origin/main`
  at the exact baseline above. The reviewed candidate is now pushed as PR #38;
  it has not been merged.
- **RL-13 implemented and independently reviewed, not integrated or operationally
   accepted:** cashup-only optional member credit, exact-cent partial
  oldest-source settlement, residual debt, immutable replay/audit, round-source
  attribution, populated v10→v11 recovery, cash/card funding and manual payout
  records, popup server-side visibility and German controls. Card records do not
  verify provider settlement; payouts execute no transfer. Shell v116 is not
  device/PWA accepted. Full-quantity provider claims against partially settled
  lines remain unsupported/fail-closed.
  Ambiguous original-source attribution for an auto-use member rejects and rolls
  back the entire cashup until administrator reconciliation; it is not skipped.
- Evidence **before the unfinished reminder changes**: backend financial/payment/
  migration/recovery 261 run / 256 passed / five platform skips; subsequent 22
  settlement/migration and nine reminder-store tests passed. Funding: ten tests
  passed; credit profile 63 passed; browser profile 28 passed plus smoke; financial/
  reporting/runner contracts 99 passed. Earlier meaningful REDs covered settlement,
  funding and served UI. These results do not verify the final mixed checkpoint.
- **Resumed RL-15 foundation:** private fresh-PIN configuration and permission
  endpoints, typed immutable policy/permission revisions, permission-aware bulk
  proposals, pre-confirmation drift rejection and durable concurrent/restart-safe
  UTC scheduling slots. Permission evidence stays server-only. Synthetic outcomes
  remain recipient-specific; UNKNOWN stays held without resend. Scheduling and
  direct activation default OFF. The subsequent local increment adds selected
  atomic synthetic batch approval, durable batch replay, direct-mode synthetic
  scheduling, and a minimal private rule/permission/proposal UI. A sequential
  asyncio wakeup worker is under integration review; no SMTP adapter exists.
  The non-destructive retention assessment checkpoint is `5fb29bc` (36 tests);
  it requires authoritative settlement/hold evidence, not inferred balances.
  No deletion or runtime retention execution is implemented.
- Current local iteration evidence: credit and migration Standard Checks profiles
  passed; 64 reminder tests passed (including served Chromium), then 15 combined
  store/policy tests passed after malformed-evidence and manual/policy identity
  RED/GREEN regressions. Recovery fixtures now populate all companion tables:
  database recovery 4 passed, application recovery 26 run / 25 passed / one skip;
  independent recovery 22 run / 21 passed / one skip with the correct pinned age
   PATH; release safety 14 passed. Earlier full/static failures were repaired.
   The full unprofiled Standard Checks now passed: 745 run / 739 passed / six
   platform skips, dependency audit with no known vulnerabilities, Chromium smoke,
   static/catalog checks and diff checks. Test runtime: 425.846 seconds. Skips,
   deprecation warnings and manual/container/device acceptance remain evidence gaps.
- Local tested integration checkpoint: `d2449e7` (based on preservation `4758bdf`),
   preceding remote delivery. Subsequent RL-14 read-only helpers reuse the existing SumUp
   transport for exact checkout/transaction-ID lookup; three new RED/GREEN tests
   and all 16 existing transport tests passed. No checkout creation, routing,
   activation, receipt allocation or self-top-up is implemented by these helpers.
  A subsequent pure exact-receipt verifier now rejects mismatched checkout/reference,
  merchant, EUR amount, status and transaction identity without rounding. Three new
  verifier regressions and three lookup tests passed; all 16 existing transport tests
  passed. It returns immutable evidence only, not payment allocation or credit.
  The later full unprofiled Standard Checks passed: 751 run / 745 passed / six
  platform skips in 299.281 seconds, strict dependency audit with no known
  vulnerabilities and served Chromium smoke passed. This result covers the new
   verifier delta; its independent review is complete with no blocking findings.
   Qwen independently reran all six hosted tests at committed `6f25b56` and passed
   35 additional disposable edge-case/purity assertions. Approval covers only the
   pure verifier, not authenticity, allocation or activation. Manual/container/device
  evidence is still separate, not a pass inferred from this gate.
- Cost-aware allocation: coordinator Sol owns shared financial/runtime integration;
  Qwen completed the bounded v12 migration regression task (one session with
  focused follow-ups; four tests passed in 2.7 seconds, no source edits). The
  coordinator reviewed that test delta; a separate read-only Qwen task reviewed
  financial/runtime implementation it did not author, finding no confirmed
  financial/privacy regression. Its bounded continuation independently passed all
  42 settlement/funding/policy/dispatch tests and verified shell v116 plus matching
  assertions. The missing v12 migration-authority documentation and whole-cashup
  fail-closed acknowledgement are now added. Device/PWA acceptance remains open.
   A separate bounded Qwen review approved the pure receipt verifier at `6f25b56`.
  Existing models/configuration
  unchanged. No measured cost/latency
  comparison or paid-usage reduction is available.
- **Migration risk:** v11 credit fingerprint
  `33cffad7930f3d8d553425f0073f8a5a7c471ca6941d27c32a8c7763471bc721`
  was tested before the partial reminder work. Current v12 fingerprint declaration
  `fe0915e088568c0d13d025543908939df1e8aa001e19f1a4e5691e44d75ea045`
    now passes the focused migration profile and full integration gate. Independent
    financial/runtime review covered migration chaining and immutability; the
    coordinator separately reviewed Qwen's migration-test delta. Exact-candidate
    container rehearsal and CI remain required before integration.
  Preserve frozen v1–11 history; do not run against production state.
- Original preservation inventory (41 files; current delta additionally includes
  policy-store and migration regressions and recovery-fixture repairs):
  - RL-13 source/UI: `app/admin.html`, `app/index.html`, `app/service-worker.js`,
    `app/models/requests.py`, `app/services/credit_ledger.py`,
    `app/services/credit_settlement.py`, `app/db/credit_settlement_schema.py`,
    `app/services/corrections.py`, `app/services/payment_request_store.py`.
  - RL-13 tests: new `tests/test_credit_funding.py`,
    `tests/test_credit_journeys_browser.py`, `tests/test_credit_settlement.py`,
    `tests/test_credit_settlement_migration.py`; updated `test_credit_ledger.py`,
    `test_database_recovery.py`, `test_event_end_migration.py`,
    `test_financial_integrity.py`, `test_synology_test.py`, `test_versioned_runtime.py`.
  - Unfinished RL-15: `app/db/reminder_policy_schema.py`,
    `tests/test_reminder_dispatch.py`; `app/services/reminder_store.py` contains
    both tested RL-13 residual snapshots and unfinished RL-15 policy changes.
  - Shared/mixed runtime and migration: `app/legacy_main.py`, `app/db/migrations.py`,
    `app/db/schema.py`, `app/release_identity.py`. Do not split/revert these by filename.
  - Verification/cache: `scripts/standard_checks.py`, `tests/test_standard_checks.py`,
    `.agents/skills/drink-pos-migration/SKILL.md`; four cache-assertion updates in
    `tests/test_browser_privacy.py`, `test_credit_controls_browser.py`,
    `test_event_controls_browser.py`, `test_reminder_controls_browser.py`.
  - Approved-policy/checkpoint docs: `docs/DECISIONS.md`, `REQUIREMENTS.md`,
    `ROADMAP.md`, `STATUS.md`, `product-operability.md`, `requirements.json`,
    `migration-safety.md`, `standard-checks.md`.
- All eight previously untracked source/test files were intentional session work
  and included in the preservation commit. One complete snapshot is used because
  RL-13 and unfinished RL-15 share files; it is explicitly WIP, not a GREEN commit.
   The resumed local integration now has the 745 / 739 / six-skip full gate above.
   Financial/reminder and pure verifier independent reviews are complete.
    PR #38 now has exact-candidate CI; no merge or live operations. Local Docker is
    unavailable; actual device/PWA acceptance remains separate from container CI.
- **Remote delivery checkpoint:** [PR #38](https://github.com/tostman1/drink-pos/pull/38),
  candidate `152918e95786901cb29d962cef2601673632c87a`, remains open pending normal
  approval. Full unprofiled Standard Checks at that exact committed candidate:
  **751 run / 745 passed / six platform skips**, 256.219 seconds; strict dependency
  audit, served Chromium smoke and static/catalog/diff checks passed.
  [CI 49499720590](https://github.com/tostman1/drink-pos/actions/runs/49499720590),
  attempt 1, passed both Python/Node jobs and non-publishing container verification.
  Only explicit owner-triggered publication was intentionally skipped. The single
  exact-SHA deterministic waiter succeeded; green CI is not merge approval.
- **Next local RL-15 slice (not part of PR #38):** Qwen authored a pure,
  non-destructive 12-calendar-month retention assessment with UTC/leap-day
  boundaries, authoritative full-settlement inputs, explicit/unknown financial,
  provider, reconciliation and legal holds, and explicit legal validation.
  Coordinator independently read the source/tests and ran all 34 original tests
  successfully. Qwen's bounded same-session follow-up was blocked by gateway DNS
  `ENOTFOUND`, not a model step limit or product defect; no restart was attempted.
  Sol added two failing boundary regressions (four UTC overflow errors and one
  unrepresentable-year assertion) and normalized unsupported ranges to generic
  `ValueError` without shortening the retention deadline. All 36 tests now pass.
  Review eligibility never authorizes deletion; no schema, writer or live operation.
- New continuation verification: full unprofiled Standard Checks passed on the
  current dispatch/UI and lifecycle working-tree snapshot: 808 run / 802 passed / zero failures /
  six platform skips, strict dependency audit with no known vulnerabilities,
  served Chromium regressions and smoke passed; no migration/recovery failures.
  This supersedes the earlier 794-test snapshot. Qwen's scheduler has 11 focused
  passing tests and all 127 reminder tests pass. Coordinator reviewed its returned
  source and lifecycle/drain assertions. Independent review passed all 19 scoped
  tests and verified batch atomicity, replay, permission/debt/config drift and
  UNKNOWN holds, but found the displayed editor includes response-only fields and
  therefore cannot save. Qwen corrected the exact editable-field allowlist and
  added an as-displayed save regression; coordinator independently reviewed the
  diff and reran all four policy browser tests successfully. Backend validation
  remains strict. Cache v117 is retained because no v117 candidate was delivered;
  it already supersedes PR #38's v116. Actual installed-device acceptance is open.
  Batch rollback coverage now fails the second sorted proposal after the first
  succeeds, proving prior work is rolled back; all five batch tests pass.
   Corrected committed candidate `04678375b8c0a05069152e49121e20d6ff0c91ad`
   passed the full unprofiled gate: 809 run / 803 passed / zero failures / six
   platform skips; audit, Chromium smoke and migration/recovery checks passed.
   [PR #39](https://github.com/tostman1/drink-pos/pull/39) is stacked on unchanged
   PR #38. Exact-candidate CI run `49539968856`, attempt 1, passed both Python/Node
   jobs and non-publishing container verification; publication intentionally skipped.
   PR #39 is mergeable/CLEAN but has no recorded approval. Neither PR was merged.
- PR #38 refreshed unchanged: exact candidate CI remains valid, mergeable/CLEAN,
  no unresolved review threads, no repository protection rules, but no recorded
  approval. Normal approval remains the precise merge blocker; no merge performed.
- RL-14 continues on separate local branch `feature/rl14-synthetic-reconciliation`.
   Qwen's evidence fixtures are checkpointed at `15ee664`; Sol's bounded v13
   reconciliation foundation is implemented locally and under independent Qwen review.
   It binds exact local requests, commits fenced leases before synthetic lookups,
   retains UNKNOWN and verified-held receipts, and never allocates or marks debt paid.
   Preserve
  PR #38's reviewed candidate while approval is pending; do not bypass review gates.
   Exact-HEAD candidate/main CI remains mandatory for any subsequent remote delivery.
   Qwen's lookup-only fixture and nine real-verifier evidence tests completed and
   passed coordinator review/rerun (0.005 s). No allocation or durable DB state is
   claimed by the fixture helper itself. Sol's focused evidence: 37 hosted tests,
   eight local-request tests and 16 transport tests passed. Coordinator reconciled
   frozen v12 regressions with v13 (four tests passed) and populated hosted-held
   evidence in all-table recovery fixtures (database recovery four passed;
   application recovery 26 run, one platform skip). These focused results do not
   replace the full unprofiled gate. The reconciled working tree subsequently
   passed 840 tests / 834 passed / zero failures / six platform skips in 295.997 s;
   strict dependency audit found no known vulnerabilities, served Chromium smoke
   passed without page errors, and migration/recovery/static checks passed.
   Local checkpoint `87a13af` preserves this tested foundation. Independent Qwen
   review verified the identical seven-file implementation at that commit with
   19 store and three migration tests passed, Ruff clean and no blocking findings.
   It verified frozen v1–12 identity, additive v13, outside-transaction lookups,
   stale-owner fencing, collision/late/UNKNOWN holds and no financial writes.
   Coordinator-owned recovery/version/docs integration was separately checked.
   This is not exact committed-candidate remote delivery evidence. Exact source allocation and synthetic
   self-top-up remain unimplemented; review and a tested local checkpoint come first.
- Preserved without change: `feature/rl13-functional-credit-controls`
  (unchanged at `68b32703300e24e5df3d7b43977f5e27c7bb4ba7`, no implementation
  delta) and `feature/functional-credit-reminders`. Worktree preservation is in
  the acceptance-gaps section below.

## Decisions, dependencies and next actions

- Approved bounded financial/provider/reminder/event policies remain in
  `DECISIONS.md` (normative) and `product-operability.md`, including the
  2026-12-14 credit and reminder addenda; do not silently replace them.
- Prioritized per-package next slices/dependencies are in
  `ROADMAP.md#prioritized-functional-continuation`. Next slices implement the
  2026-12-14 approved policies failing-regression-first; keep blocked live
  delivery and provider calls explicitly distinct from authorized local credit
  settlement and usable synthetic controls.
- RL-13: owner-approved 2026-12-14 (DECISIONS): cashup-only optional credit
  consumption (min of available credit/eligible consumption; remainder ordinary
  debt; nonnegative; disabled preserves existing cashup) as the sole exception
  to the no-automatic-netting prohibition; explicit existing-debt partial
  settlement (oldest eligible first, deterministic tie-breaks, exact booking
  IDs, immutable price/consumption/source, settlement evidence, stale/overlap/
  paid/unresolved-provider rejection, distinct manual/auto authorization);
  distinct cashier deposits, reason-bearing corrections and manual payout
  records; member popup balance via existing amount visibility with server
  privacy, no new login.
  Remaining narrow gates: fee/tax/report semantics and settlement/top-up
  integration; no automatic refund/cash-out.
- RL-14: verify provider receipt/link/cancellation limits and integrate every
  affected debt writer before payable issuance; late/unallocatable funds held.
  Genuine links only for verified/enabled/valid exact claims with frozen
  amount/ID/expiry; explicit no-link otherwise; no fabricated link or
  ambiguous allocation (DECISIONS 2026-12-14).
- RL-15: owner-approved 2026-12-14 (DECISIONS): both dispatch modes required
  (approval-based default with private queue and explicit selected/bulk
  confirmation; direct mode explicit admin activation, OFF default), scheduling
  OFF default and manual/independent, server-audited mode changes, rule match
  is not permission with immediate pre-dispatch revalidation and drift
  reconfirmation, bounded restart dedup, UNKNOWN no auto-resend, intentional
  resend as new audited attempt, retention 12 months after associated debt
  fully settled (no financial/provider/reconciliation deletion; unresolved/
  hold retained; legal validation before destructive retention; policy not
  execution). Remaining gates: protected SMTP secret/recovery operational
  readiness; legal operational permission/retention validation; verified SumUp
  receipt links/top-up.
- Open queue only (owner 2026-12-14): accounting/tax/fee/reporting unknowns;
  protected SMTP secret/recovery operational readiness; verified SumUp receipt
  links/top-up; legal operational permission/retention validation. Dispatch
  choice is NOT open.
- RL-12: new tax, post-close refund/credit-note treatment remain unapproved;
  successful no-mail DB receipts do not prove filesystem/mail crash atomicity.

## Documentation audit receipt / remaining verification

- The comprehensive read-only audit of all 43 tracked Markdown files (three
  root, 34 docs, five skills, one PR template), 219 links and the requirements
  catalog completed with PR #37; no repeat is required. Verified corrections
  use existing authorities only: historical/current authorization, partial
  functionality, track ownership/local checkpoints, dated test/cache evidence,
  both-partition lifecycle validation, one broken AUDIT anchor and four real
  browser-test references. No unique history or frozen RL-06 artifact removed.
- Correction verification passed with the existing hygiene venv: traceability
  and explicit 25-baseline/21-planned validation; all 125 local
  targets/anchors among 144 inline links in the 43 Markdown files;
  `git diff --check`. The 19 external inline URLs were inventoried, not
  network-revalidated. Git emitted LF→CRLF normalization warnings; no
  whitespace errors. These checks are not the full gate.
- Retained intentionally: historical migration/financial contracts and RL-06
  evidence, unverified expired archive survival, provider/migration execution
  bounds, and README's distinct operational SumUp details. Changelog cashup-
  round wording is verified in served `index.html`, not an absent feature.
- Settlement/partial-settlement and reminder dispatch/permission/cooldown/
  retention are now owner-approved (2026-12-14, DECISIONS); remaining OPEN
  choices are the narrow open queue above plus PO-ADR-02–06 secret/key-
  recovery/persistence. Factual/mechanical corrections do not require new
  owner policy decisions. Coordinator independent semantic/preservation review
  passed, including 125 local Markdown targets/anchors across all 43 files.

## Acceptance gaps and preserved state

- EF-08a Windows `WinError 5`, SYN-001 diagnostics and authentic FH-05/OQ-06
  historical adoption remain unresolved. Framework warnings/POSIX skips are gaps.
- MV-01 devices/tally, MV-02 installed PWA, MV-03 SMTP, MV-04 real SumUp,
  MV-05 ordinary offline booking pending; MV-06 partial (offsite immutable copies,
  keys/images/ACLs, timed operator recovery and post-backup reconciliation).
- Preserve RL-06 DS224+/AMD64 artifact `3f9e9d36f572072600390dbdfff3dc611a1e24e6`,
  schema 2 / `0002-transaction-integrity`, `drink-pos-test-ds224` / `drink-pos-test`.
  Only bounded owner-reported synthetic NAS steps accepted; expired archive
  survival unverified. Never substitute current v10 artifacts.
- Original checkout `docs/product-operability-requirements` retains unrelated
  `AGENTS.md` draft and `.workspaces/`. Audit/codex/governance/handoff and earlier
  feature worktrees remain preserved, including uncertain edits/deletions; do not
  reset, remove or rewrite them. Local `main` in the governance worktree is stale;
  use freshly verified `origin/main`, not that unrelated checkout.
- Comprehensive UX awaits Codex; rejected mockup stays discarded. Dedicated
  backup/recovery/update/maintenance GUIs remain deferred; technical safeguards
  mandatory. No deployment, publication, live credentials/payment/email or
  production DB access authorized.
