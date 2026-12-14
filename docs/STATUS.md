# Current state

Read root `AGENTS.md` first; then this checkpoint and the relevant ROADMAP,
requirements/catalog, DECISIONS and technical contracts. This is not standing
authorization or a delivery history. Refresh Git/GitHub state at session start.

## Verified integration baseline

- Verified `origin/main`: `68b32703300e24e5df3d7b43977f5e27c7bb4ba7` (PR #34).
- Exact post-merge [CI 49218345494](https://github.com/tostman1/drink-pos/actions/runs/49218345494)
  passed Python 3.12/3.13 + Node 24 and non-publishing container verification.
  Publication intentionally skipped. PR #34 records exact review/PR CI and the
  justified failed-job-only runner-install retry; no check was bypassed.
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

## Controlled closure / preserved unfinished work

- Owner superseded autonomous continuation with controlled session closure.
  Do not start another increment under that instruction.
- Preserved `feature/rl13-functional-credit-controls` at verified PR #34 main.
  Qwen stopped after read-only exploration: no UI/test files, RED/GREEN evidence,
  commits or background processes. Resume with a failing served Chromium credit
  regression, then minimal `admin.html` controls against the existing credit API.
  Check sync-tick editor lifecycle and exact uncertain-retry payload preservation.
- Closure documentation is delivered separately from that unchanged feature branch.
- No open PRs at closure inventory. No session-owned uvicorn/check/wait process
  was found. Closure documentation uses its own reviewed PR; its delivery receipt
  is the final evidence, avoiding a self-referential SHA update loop.

## Decisions, dependencies and next actions

- Approved bounded financial/provider/reminder/event policies remain in
  `DECISIONS.md` and `product-operability.md`; do not silently replace them.
- Prioritized per-package next slices/dependencies and independent paths are in
  `ROADMAP.md#prioritized-functional-continuation`. Resume unfinished credit UI
  first only after inspecting its checkpoint and refreshing verified main.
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
