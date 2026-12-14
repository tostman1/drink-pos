# Current state

Read root `AGENTS.md` first; then this checkpoint and the relevant ROADMAP,
requirements/catalog, DECISIONS and technical contracts. This is not standing
authorization or a delivery history. Refresh Git/GitHub state at session start.

## Verified integration baseline

- Verified startup `origin/main`: `38a2176897090449829fa910b78a6f9d9d7478d5` (PR #36).
- Exact post-merge [CI 49242365139](https://github.com/tostman1/drink-pos/actions/runs/49242365139)
  passed Python 3.12/3.13 + Node 24 and non-publishing container verification.
  Publication intentionally skipped. PR #36 integrated the accepted workflow increment;
  PR #34 retains its functional review and runner-install retry evidence.
- Integrated functional PRs #20–34: contacts; event rounding/fixed discounts,
  quantity provenance/manual positions/UI/revision binding/no-mail receipts;
  credit ledger; acceptance policy/store/transport; local payment claims;
  bounded reminder rules and synthetic previews. Detailed evidence is in each
  [PR receipt](https://github.com/tostman1/drink-pos/pulls?q=is%3Apr+is%3Amerged).
- Latest complete Standard Checks: **674 run / 668 passed / six POSIX skips**;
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
| RL-13, DP-043 | Zero-opening append-only credit, confirmed adjustments, source-linked compensation, conservation/idempotency and recovery | Minimal credit UI locally implemented, not integrated; explicit settlement/allocation/reporting/top-up integration |
| RL-14, DP-045 | Immutable exact debt claims, replay/reuse/nonoverlap, retained invalidation/expiry history; all intents NONPAYABLE / NOT_ISSUED | Payable provider links, all-debt-writer integration, durable central reconciliation, receipt allocation and self-top-up |
| RL-15, DP-044 | Bounded AND/OR rules; PIN-only manual no-link previews and confirmed synthetic recipient outcomes, drift/dedup/UNKNOWN evidence | Protected SMTP/live delivery, scheduling, approved operational resend policy and verified payment links; automation OFF |

The catalog retains baseline DP-001–025 and planned DP-026–046 with partial
lifecycle evidence. No package above is completed or accepted merely by its PRs.

## Current authorized checkpoint / preserved unfinished work

- The owner accepted Phase 0 and explicitly approved Phase 1: prioritize functional
  RL-13 and RL-15 with necessary shared prerequisites, then the comprehensive
  Markdown audit (Qwen read-only analysis, Sol verified corrections, coordinator
  preservation verification). Consequential policies remain owner decisions.
- Preserved `feature/rl13-functional-credit-controls` at verified PR #34 main.
  It contains no implementation delta. The active branch now has local minimal
  `admin.html` controls against the existing credit API, with failing-then-passing
  served Chromium regressions for sync-tick editor lifecycle and exact uncertain
  retry payload preservation; final review/delivery gates remain pending.
- The credit branch remains unchanged at `68b32703300e24e5df3d7b43977f5e27c7bb4ba7`;
  Active `feature/functional-credit-reminders` starts from verified PR #36 main.
- Phase 0 delivery evidence belongs in [PR #36](https://github.com/tostman1/drink-pos/pull/36), avoiding a
  self-referential SHA update loop. No functional completion or acceptance is
  claimed by this infrastructure increment.
- Phase 0 local full gate: **674 run / 668 passed / six POSIX skips**, strict
  dependency audit and served Chromium passed; all five targeted profiles passed.
  Five shared `.agents/skills` were discovered and loaded by OpenCode; Codex
  discovery-path compatibility is documented, not runtime-tested. Independent
  review corrections address targeted reporting and delivery/CI sequencing.
  Local Docker is unavailable; exact-candidate and resulting-main container CI passed.
- Current implementation: private credit controls against the existing authorized
  API are locally implemented with nine served Chromium regressions. Missing-UI
  RED and committed-response/proxy-failure RED were followed by GREEN credit and
  browser profiles. Exact pending payload/key survives sync rerender; unresolved
  and in-flight operations block new writes, and logout/pagehide invalidate late
  responses. Shell cache v114 is reviewed, not device-accepted. Individual/bulk
  reminder simulation controls are locally implemented against the existing
  synthetic-only endpoint. Historical pre-correction evidence: six served Chromium
  reminder regressions, reminders profile 54/54 and browser profile 19/19 plus smoke
  passed. Exact request bytes survive uncertainty and rejected replay; new operations
  stay blocked until
  exact-key resolution. Integration review added a seventh reminder regression:
  existing `INVALID_CONTACT` previews render a warning rather than an uncertain
  operation; focused RED then GREEN passed, followed by the final reminders profile
  **55/55 including seven served browser tests**. No final browser-profile 20-test
  run is claimed. Historical pre-correction un-profiled gate: **689 run / 683 passed /
  six POSIX skips**, strict audit and browser smoke included. It preceded the seventh
  test. Final no-argument full gate: **690 run / 684 passed / six POSIX skips**;
  Ruff/format/syntax/catalog, strict dependency audit and served Chromium passed.
  Fresh independent review passed with no actionable findings and independently
  executed all nine credit and seven reminder browser tests. Exact-commit review,
  candidate CI and resulting-main CI remain delivery gates. Nothing here is integrated yet. No settlement,
  provider calls, live sending or new accounting/privacy policy is included.

## Decisions, dependencies and next actions

- Approved bounded financial/provider/reminder/event policies remain in
  `DECISIONS.md` and `product-operability.md`; do not silently replace them.
- Prioritized per-package next slices/dependencies and independent paths are in
  `ROADMAP.md#prioritized-functional-continuation`. Complete verification/review of
  the local credit UI and manual no-link reminder simulation journeys; keep blocked
  live delivery and settlement explicitly distinct from usable synthetic controls.
- RL-08: unresolved secret protection/key recovery, scoped action authorization,
  endpoint trust and live acceptance funds/fees affect runtime activation.
- RL-13: explicit settlement allocation, fee/tax/report semantics remain open;
  no inferred credit, automatic historical netting, refund or cash-out.
  Before implementing settlement, the owner must decide whether partial debt
  and individual-line settlement are allowed, allocation when no lines are
  selected, and revenue/liability/fee/tax reporting. Member-facing credit also
  needs an approved private access contract; public member lookup is insufficient.
- RL-14: verify provider receipt/link/cancellation limits and integrate every
  affected debt writer before payable issuance; late/unallocatable funds held.
- RL-15: consent/retention, protected SMTP and operational resend/timezone choices
  remain open; an email address or rule match is not sending permission.
  Live-ready sending needs approved recipient eligibility/consent, retention and
  ambiguous-delivery intervention/resend rules. Protected settings additionally
  depend on PO-ADR-02–06 (secret/key recovery, persistence/precedence and fresh
  action-bound authorization); automation defaults are not approved by a
  synthetic cooldown or a proposed schedule.
- RL-12: new tax, post-close refund/credit-note treatment remain unapproved;
  successful no-mail DB receipts do not prove filesystem/mail crash atomicity.

## Documentation audit receipt / remaining verification

- Qwen's read-only inventory covered all 43 tracked Markdown files (three root,
  34 docs, five skills, one PR template), 219 links and the requirements catalog. Verified
  corrections use existing authorities only: historical/current authorization,
  partial functionality, track ownership/local checkpoints, dated test/cache
  evidence, both-partition lifecycle validation, one broken AUDIT anchor and four
  real browser-test references. No unique history or frozen RL-06 artifact removed.
- Correction verification passed with the existing hygiene venv: traceability and
  explicit 25-baseline/21-planned validation; all 125 local targets/anchors among
  144 inline links in the 43 Markdown files; `git diff --check`. The 19 external
  inline URLs were inventoried, not network-revalidated. Git emitted LF→CRLF
  normalization warnings; no whitespace errors. These checks are not the full gate.
- Retained intentionally: historical migration/financial contracts and RL-06
  evidence, unverified expired archive survival, provider/migration execution
  bounds, and README's distinct operational SumUp details. Changelog cashup-round
  wording is verified in served `index.html`, not an absent feature.
- Consequential settlement/allocation/report/tax/privacy/SMTP/secret/key-recovery
  and PO-ADR-02–06 choices remain OPEN; factual/mechanical corrections do not
  require new owner policy decisions. Coordinator independent semantic/preservation
  review passed, including 125 local Markdown targets/anchors across all 43 files.
  Final full local gate passed; exact-commit review and remote delivery gates remain pending.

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
