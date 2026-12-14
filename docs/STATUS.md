# Current state

Read root `AGENTS.md` first; then this checkpoint and the relevant ROADMAP,
requirements/catalog, DECISIONS and technical contracts. This is not standing
authorization or a delivery history. Refresh Git/GitHub state at session start.

## Verified integration baseline

- Verified startup `origin/main`: `8f022aa7fbd40040543edca7fc6fdd75af294981` (PR #35).
- Exact post-merge [CI 49229366937](https://github.com/tostman1/drink-pos/actions/runs/49229366937)
  passed Python 3.12/3.13 + Node 24 and non-publishing container verification.
  Publication intentionally skipped. PR #35 closed the preceding session;
  PR #34 retains its functional review and runner-install retry evidence.
- Integrated functional PRs #20–34: contacts; event rounding/fixed discounts,
  quantity provenance/manual positions/UI/revision binding/no-mail receipts;
  credit ledger; acceptance policy/store/transport; local payment claims;
  bounded reminder rules and synthetic previews. Detailed evidence is in each
  [PR receipt](https://github.com/tostman1/drink-pos/pulls?q=is%3Apr+is%3Amerged).
- Latest functional Standard Checks: **662 run / 656 passed / six POSIX skips**;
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
| RL-13, DP-043 | Zero-opening append-only credit, confirmed adjustments, source-linked compensation, conservation/idempotency and recovery | Minimal credit UI unfinished; explicit settlement/allocation/reporting/top-up integration |
| RL-14, DP-045 | Immutable exact debt claims, replay/reuse/nonoverlap, retained invalidation/expiry history; all intents NONPAYABLE / NOT_ISSUED | Payable provider links, all-debt-writer integration, durable central reconciliation, receipt allocation and self-top-up |
| RL-15, DP-044 | Bounded AND/OR rules; PIN-only manual no-link previews and confirmed synthetic recipient outcomes, drift/dedup/UNKNOWN evidence | Protected SMTP/live delivery, scheduling, approved operational resend policy and verified payment links; automation OFF |

The catalog retains baseline DP-001–025 and planned DP-026–046 with partial
lifecycle evidence. No package above is completed or accepted merely by its PRs.

## Current authorized checkpoint / preserved unfinished work

- New owner authorization permits Phase 0 engineering workflow optimization only:
  five local skills, optional targeted checks, coherent batching and compatible
  CI triggers. Deliver one independently reviewed PR and verify resulting main CI.
  Then pause: Phase 1 requires a new explicit owner **OK**; Phase 2 follows later.
- Preserved `feature/rl13-functional-credit-controls` at verified PR #34 main.
  Qwen stopped after read-only exploration: no UI/test files, RED/GREEN evidence,
  commits or background processes. Resume with a failing served Chromium credit
  regression, then minimal `admin.html` controls against the existing credit API.
  Check sync-tick editor lifecycle and exact uncertain-retry payload preservation.
- The credit branch remains unchanged at `68b32703300e24e5df3d7b43977f5e27c7bb4ba7`;
  Phase 0 uses `feature/engineering-workflow-optimization` from verified PR #35.
- Phase 0 delivery evidence belongs in its PR/final report, avoiding a
  self-referential SHA update loop. No functional completion or acceptance is
  claimed by this infrastructure increment.
- Phase 0 local full gate: **674 run / 668 passed / six POSIX skips**, strict
  dependency audit and served Chromium passed; all five targeted profiles passed.
  Five shared `.agents/skills` were discovered and loaded by OpenCode; Codex
  discovery-path compatibility is documented, not runtime-tested. Independent
  review corrections address targeted reporting and delivery/CI sequencing.
  Local Docker is unavailable; exact-candidate container CI remains mandatory.

## Decisions, dependencies and next actions

- Approved bounded financial/provider/reminder/event policies remain in
  `DECISIONS.md` and `product-operability.md`; do not silently replace them.
- Prioritized per-package next slices/dependencies and independent paths are in
  `ROADMAP.md#prioritized-functional-continuation`. After the Phase 0 owner gate,
  resume unfinished credit UI with a failing served regression and refreshed main.
- RL-08: unresolved secret protection/key recovery, scoped action authorization,
  endpoint trust and live acceptance funds/fees affect runtime activation.
- RL-13: explicit settlement allocation, fee/tax/report semantics remain open;
  no inferred credit, automatic historical netting, refund or cash-out.
- RL-14: verify provider receipt/link/cancellation limits and integrate every
  affected debt writer before payable issuance; late/unallocatable funds held.
- RL-15: consent/retention, protected SMTP and operational resend/timezone choices
  remain open; an email address or rule match is not sending permission.
- RL-12: new tax, post-close refund/credit-note treatment remain unapproved;
  successful no-mail DB receipts do not prove filesystem/mail crash atomicity.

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
