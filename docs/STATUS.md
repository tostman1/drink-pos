# Current state

Read root `AGENTS.md` first, then this checkpoint and affected ROADMAP,
REQUIREMENTS/catalog, DECISIONS and technical contracts. This is evidence, not
standing execution or merge authorization.

## Final GitHub delivery — 2026-12-15

The owner authorized final review, verification and remote preservation of existing
work, plus integration only through normal approval gates. No new feature, Codex
brief, prompt, specification, mockup or GUI redesign is commissioned. The existing
development history is preserved without rewriting reviewed candidates.

### Authoritative checkout and preservation

- Repository: `tostman1/drink-pos`.
- Worktree: `C:\Users\fritz\AppData\Local\Temp\opencode\drink-pos-workflow-20261214`.
- Delivery branch: `delivery/final-verified-continuation`; original local branch
  `feature/rl14-synthetic-reconciliation` remains preserved at `dbcbf3a`.
- Preserved pre-delivery application/test checkpoint: `f134ed9b6ee485097f7bbfbe55c55c99b8cc3eae`.
  The delivery branch additionally contains the independently reviewed correction
  delta and main reconciliation; obtain the exact delivery SHA from Git/its PR.
- Fourteen preserved commits beyond PR #40 are included without squash/rebase in
  the continuation delivery branch. PR #40's remote branch stays at `df487e9`.
  The owner merged the dependency stack; the continuation now targets main.
  Later continuation work is not integrated or production-ready.
- Freshly fetched `origin/main`: `351c212ef68f7f709349eaaa9a1ad7615cc9f1c5`.
  The owner merged #40 into #39's branch, #39 into #38's branch, then #38 into main.
  The resulting main tree is identical to the reviewed PR #40 `df487e9` tree.
  Exact resulting-main CI **49636502174**, attempt 1, passed both Python/Node checks
  and non-publishing container verification at this SHA; publication was intentionally
  skipped. The deterministic waiter result verified the exact main SHA.
- For another PC, clone `https://github.com/tostman1/drink-pos.git` and fetch/switch
  `delivery/final-verified-continuation` after verifying its continuation PR checks.
  Read `AGENTS.md` then this checkpoint; required sources, fixtures, scripts and
  contracts are tracked. No OpenCode worktree or external test log is required to
  understand or reproduce repository checks; install the documented non-secret
  Python/Node/Chromium/age prerequisites in `standard-checks.md`.

### Owner-integrated PR dependency stack

| PR | Exact reviewed remote candidate | Base | Exact successful CI |
| --- | --- | --- | --- |
| [#38](https://github.com/tostman1/drink-pos/pull/38) | `152918e95786901cb29d962cef2601673632c87a` | main | `49499720590` |
| [#39](https://github.com/tostman1/drink-pos/pull/39) | `04678375b8c0a05069152e49121e20d6ff0c91ad` | PR #38 branch | `49539968856` |
| [#40](https://github.com/tostman1/drink-pos/pull/40) | `df487e94df196fe1b27b5b8f2932407d197e459a` | PR #39 branch | `49570804761` |

Final delivery refresh after the owner's action: all three PRs are MERGED. Merge
commits are #40 `ebf9896`, #39 `11636bb` and #38 `351c212`; their branch heads include
the nested merge commits. The table retains the independently reviewed candidate
SHAs and exact successful candidate CI, not the later merge heads. No bypass or
direct main push was performed by this delivery session. The continuation requires
its own exact-HEAD checks and normal approval.

### Functional classification

| Scope | Integrated main | Reviewed remote/local work | Remaining boundary |
| --- | --- | --- | --- |
| RL-13 / DP-043 | Owner-merged PR #38: append-only ledger, optional per-member cashup-only credit use, exact oldest-source partial settlement, residual debt, source/audit/replay conservation, distinct funding/payout records, popup privacy and separate reporting | No additional credit-ledger implementation in the continuation | Not operationally accepted. Card records are not verified payments; payouts execute no transfer. Ambiguous original sources block the whole cashup. Partially credit-settled full-quantity claims remain fail-closed; consequential fee/tax/report policy stays open. |
| RL-15 / DP-044 | Bounded rules, private manual individual/bulk synthetic previews/history and minimal simulation controls | Owner-merged PR #38/#39: typed permission/configuration, rule/cooldown conjunction, private proposals, selected atomic batch approval, default-OFF direct/scheduling, restart-safe synthetic worker, durable recipient outcomes and UNKNOWN holds; 36-test non-destructive retention assessment | Real SMTP disabled: protected secrets, independent key recovery, legal sending validation and separate live acceptance missing. No retention deletion or operational acceptance. Later local readiness/hosted holds and deliberate synthetic resend described below. |
| RL-14 / DP-045 | Local exact NONPAYABLE / NOT_ISSUED claims/reuse/invalidation; existing SumUp Solo integration is separate | Owner-merged PR #40: synthetic v13 fenced reconciliation, v14 exact-source atomic allocation, v15 once-only credit top-up; later local adapter, bounded worker/fairness and v16 durable pre-creation | Hosted services remain synthetic-only and runtime-unwired; no live payable link, authentic provider acceptance or production activation. UNKNOWN/late/unallocatable evidence stays held. No automatic refund/cash-out. |

Current local schema is **v16**, with all frozen v1–15 identities preserved.
Owner-integrated main is v15. Exact fingerprints, rollback/EF-08 contracts and
synthetic limitations are in `migration-safety.md`; provider interfaces are in
`self-payment-sumup.md`. Current recovery fixtures preserve all 63 tables through
public synthetic APIs. Never use these fixtures against production state.

### Later local checkpoints, not part of PR #40

- `53dff42`, `fc24baa`, `8d2e11a`: private secret-free SMTP readiness blockers,
  unresolved hosted reminder holds, bounded central debt/top-up ticks and reused
  sequential worker; no automatic creation, allocation or funding.
- `8dd9417`, `86ddd3a`, `66a2609`, `cd0d284`, `6325ef6`: synthetic-only checkout
  creation/deactivation adapter and HTTPS URL allowlist; raw/bounded repeatedly
  decoded credential reflection and query-name rejection, explicit empty-port
  rejection, durable fairness, authoritative history/fence validation before
  failure evidence. UNKNOWN never releases holds or authorizes a creation retry.
- Independent Sol review closed all identified P2 corrections: **63 focused tests**
  plus original clock-regression, malformed-history, active-fence and encoded-key
  probes passed. Exact `6325ef6` full gate: **921 run / 915 passed / 0 failed /
  6 platform skips**, 403.736 seconds; audit/browser/migration checks passed.
- `c1312b7`, `73eaf07`: deliberate reason-bearing, fresh-PIN-confirmed synthetic
  UNKNOWN resend, exact replay, current permission/debt/provider/rule/cooldown
  revalidation and creation holds retained after local reservation release.
  Original UNKNOWN and automatic hold remain immutable. One intervention per
  original recipient; no automatic resend or real SMTP authorization. Focused
  evidence before correction: 7 intervention, 10 policy-store, 9 endpoint and
  5 served-browser tests; 141 reminder discovery tests passed. Independent Sol
  review found internal audit-exemption, reason-persistence and HTTP-200 UNKNOWN
  UI defects plus falsy policy metadata. Qwen corrected reason/metadata/UI guards.
  The final exemption requires an immutable audit row sealed before confirmation
  in the same transaction, not registry membership alone. A pre-existing-policy
  forgery regression failed before this fix. Further regressions close advancing-clock,
  incomplete-seal and unrelated confirmation-operation gaps: the complete sealed view,
  one attempt timestamp and exact deterministic confirmation identity are required.
  Independent Sol review approved the scoped corrections with no remaining blockers:
  **40 focused tests** (14 intervention, 11 policy, 9 endpoint, 6 served-browser)
  and original forgery/wall-clock/cleanup probes passed. Reviewed source/test blobs
   match `e87f4fa`. The exact committed full gate passed at `aaf8e55`; this scoped review
  is not merge authorization or operational acceptance.
  Cache v119 matches browser assertions; actual installed-PWA acceptance remains open.
- `f134ed9`: v16 irreversible pre-I/O synthetic creation attempt, permanent UNKNOWN
  hold including replacement claims, sanitized result persistence and idempotent
  attachment to the existing central intent. Author: 21 new and 113 existing focused
  tests passed. Coordinator: database recovery 4 and application recovery 26 tests
  passed (one platform skip). Independent Qwen review completed with **no blockers**:
  21 tests and 22 adversarial probes passed; all seven reviewed blobs were verified
  identical to `f134ed9`. Frozen v1–15 contracts, additive v16, pre-I/O durability,
  permanent UNKNOWN, sanitized persistence and restart attachment were checked.
  This review is scoped to v16, not the separately reviewed reminder correction
  slice above, and does not establish live authenticity or operational acceptance.

### Final verification checkpoint

- Final corrected application/test candidate `aaf8e559261bdbaed39969eb2cd1a3aae160e3c3`:
  **961 run / 955 passed / 0 failed / 6 platform skips**, 496.273 seconds.
  Complete unprofiled Standard Checks exited successfully; strict dependency audit
  found no known vulnerabilities, served Chromium regressions/smoke had no page
  errors, and migration/recovery, Ruff/format/syntax/catalog/diff checks passed.
  Subsequent delivery documentation does not change application or test blobs.
  The earlier execution-timeout result is not counted as a completed gate.
  Remote continuation CI and normal approval must be checked independently.
- Final-delivery iteration before the newly identified reminder corrections:
  **952 run / 946 passed / 0 failed / 6 platform skips**, 403.480 seconds;
  dependency audit, served Chromium/smoke, migration/recovery and static checks passed.
  This is not evidence for the active correction delta; a new exact-candidate full
  gate is required after its independent review. Main reconciliation changed ancestry
  only, with no application-tree changes.
- Earlier integrated iteration: **948 run / 942 passed / 0 failed / 6 platform
  skips**, 463.769 seconds, audit/Chromium/migration/recovery passed. This is not
  final-candidate evidence because later tests/holds were added.
- Exact committed application/test candidate `f134ed9` unprofiled Standard Checks
  completed successfully: **952 run / 946 passed / 0 failed / 6 platform skips**,
  491.836 seconds. Strict dependency audit found no known vulnerabilities; served
  Chromium regressions and smoke had no page errors; migration/recovery,
  Ruff/format/syntax/catalog and diff checks passed. Subsequent closure edits are
   documentation only at closure; the new final-delivery corrections require their
   own full gate and exact remote CI. External result:
  `C:\Users\fritz\AppData\Local\Temp\opencode\v16-creation-committed-standard-checks.txt`.
- Final exact code review does not establish SMTP/provider/device/DSM/operator
  acceptance. Local Docker unavailable, Windows/POSIX and framework warnings remain
  evidence gaps. The coherent continuation will receive its own exact-HEAD remote
  CI; historical runs are not evidence for the new correction delta.

## Decisions and future work — no current implementation authorization

Approved credit/reminder/event behavior stays in `DECISIONS.md` and
`product-operability.md`. Remaining consequential questions: accounting/tax/fees,
protected server-only secrets and independent key recovery, legal permission and
retention validation, authentic hosted payment acceptance, every relevant writer's
live concurrency/late-receipt behavior and explicit UNKNOWN creation recovery.
MV-01–05 device/tally/PWA/SMTP/provider/offline acceptance and MV-06 offsite immutable
recovery/operator reconciliation remain separate. EF-08a Windows `WinError 5`,
SYN-001 and authentic historical adoption evidence remain unresolved.

The seven future UI/UX tasks are preserved only in `BACKLOG.md`, linked from
RL-07a / DP-041 in `ROADMAP.md` and approved business behavior in `DECISIONS.md`:
article-level event discounts, authorized cancellation without extra reason,
automatic event preview, one cashup round-debt display, compact credit submenu,
settings/navigation grouping and credit actions in `/kassa`. No Codex brief or
new mockup was created; the rejected prototype stays rejected. Tools and a new
commission are the owner's next prerequisite, not this checkpoint's authorization.

## Preserved environment

- The owner-requested separate CMD server had used `http://127.0.0.1:58040`,
  disposable synthetic PIN `2468` and isolated state outside Git, without reload.
  Closure reachability check found it unavailable and the original CMD PID absent;
  the reason is not established. No restart or stop was attempted. Its disposable
  state/launch receipt remains outside Git; do not claim later code was hot-loaded.
- All other worktrees were inspected read-only and preserved. Unrelated original,
  audit, Codex/governance and historical handoff worktrees contain existing changes;
  none were reset/deleted. The original checkout is not the authoritative closure
  entry point. `git worktree list` provides the exact preserved paths.
- Preserve unchanged RL-06 artifact `3f9e9d36f572072600390dbdfff3dc611a1e24e6`
  (schema 2); archive survival remains unverified. Never substitute a newer artifact.
- Logs, CI waiter receipts and disposable state remain outside Git under
  `C:\Users\fritz\AppData\Local\Temp\opencode`. No secrets/databases/runtime files
  are committed. No deployment, publication, production state, real payment/email,
  global configuration changes, destructive cleanup or branch deletion occurred.
