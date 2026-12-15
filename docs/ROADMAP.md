# Work packages and dependencies

Current implementation/evidence: [STATUS](STATUS.md). Requirements/acceptance:
[REQUIREMENTS](REQUIREMENTS.md), [catalog](requirements.json),
[product specification](product-operability.md). Decisions: [DECISIONS](DECISIONS.md).
Plans are not standing authorization. Completed evidence resides in Git/PR receipts.

## Next functional direction

Keep the served vanilla PWA and minimal usable existing-UI access. The old mockup
is rejected/discarded, not a foundation to preserve. Comprehensive RL-07a/RL-07b
GUI/UX awaits a dedicated Codex commission. Functional RL-07b does not wait for it.
Deferred **RL-07a / DP-041** includes the numbered
[future Codex UI/UX tasks](BACKLOG.md#future-codex-uiux-tasks--owner-feedback-2026-12-15)
for named-event, cash-up, credit, settings and `/kassa` workflows, linked to
RL-12 / DP-046 and RL-13 / DP-043. Capture is not immediate UI implementation.
Dedicated RL-09/10 GUIs are deferred; existing financial, authorization, migration,
restart and recovery safety is mandatory for every new writer. RL-11 is future
real operational acceptance, not a substitute for individual feature acceptance.

After verifying dependencies, at most two logical tracks under current authorization:

- **A:** RL-13 personal credit, with necessary RL-07b/RL-08/RL-14 prerequisites.
- **B:** RL-15 reminders, with necessary shared prerequisites; serialize shared files.

RL-12 is lower priority and does not distract from these targets unless a shared
financial/runtime dependency requires it.

Affected PO-ADRs are resolved just in time, not all fourteen before any work.
Coordinator serializes shared schema/migrations/settlement/admin/legacy runtime/
service worker/config/catalog/CI integration; one writer per shared file. Separate
branches, worktrees and disposable state precede concurrency. Do not force it.
Existing-code safety fixes need not await unrelated foundation choices.

## Prioritized functional continuation

Current session authorization and the current checkpoint are in STATUS; this
roadmap does not authorize functional continuation. Refresh main, preserved branches
and outstanding gates without reconstructing conversations or repeating integrated
PRs #20–37. The owner approved 2026-12-14 credit and reminder policies (DECISIONS,
normative) that now direct the next RL-13/RL-15 slices; RL-12 remains lower
priority. The catalog and product
specification retain detailed requirements; all product acceptance is pending.

| Package / IDs (priority defined above) | Already integrated / missing | Next smallest safe slice and dependencies / decisions |
| --- | --- | --- |
| 1 — RL-13, DP-043 | Zero-opening immutable ledger, authorized adjustments/compensation and minimal private credit UI integrated (PR #37); cashup-only credit consumption, partial settlement, top-up and reporting absent | Implement the owner-approved 2026-12-14 policy failing-regression-first: optional per-member cashup-only consumption (min of available credit/eligible consumption, remainder ordinary debt, nonnegative) and explicit oldest-eligible-first partial settlement with exact booking IDs, immutable price/consumption/source and settlement evidence; reject stale/overlap/paid/unresolved-provider claims; distinct manual/auto authorization. Independent of blocked provider/SMTP work. Fee/tax/report semantics remain a narrow gate; never general automatic netting/refund/cash-out. |
| 2 — RL-07b, DP-026–031/042 | Private contacts/minimal admin access; typed settings/bootstrap/secret and scoped-auth foundations incomplete | Resolve the affected protection/key-recovery and action-authorization contract, then one versioned settings or action-bound grant slice. Shared prerequisites for RL-08/SMTP; no comprehensive UX prerequisite or insecure plaintext shortcut. |
| 3 — RL-12, DP-046 | Quantity/manual/discount UI, revision-bound preview and no-mail successful replay; crash-safe artifact publication, uncertain mail and post-close foundations incomplete | First expose existing keyed no-mail replay safely in the UI, retaining the exact payload after lost responses and refusing email mode. Independent of provider/SMTP decisions; requires existing receipt/revision contracts. Then isolated artifact failure recovery; mail and new tax/refund/credit-note behavior wait for affected decisions. |
| 4 — RL-08, DP-032–037 | Acceptance policy/store, global holds and safe transport; secure configuration/diagnostics/runtime activation absent | After RL-07b security decisions, one non-charge configuration/diagnostics slice with fail-closed readiness and material-change invalidation. Provider capabilities, scoped PIN/endpoint trust and acceptance funds/fees remain gates. Durable synthetic evidence can be tested independently; live tests require separate authorization. |
| 5 — RL-14, DP-045 | Local NONPAYABLE/NOT_ISSUED exact claims/reuse/overlap/invalidation; payable links, worker, allocation/self-top-up absent | Persistent central synthetic reconciliation scheduling with bounded leases/backoff and restart tests can proceed independently. Actual issuance needs RL-08 verified configuration, official limits/receipt/cancellation review and serialization with all debt writers. Self-top-up additionally needs RL-13 approved allocation; local expiry/cancel acknowledgement never proves failure. |
| 6 — RL-15, DP-044 | Bounded rules, manual no-link synthetic previews/history and minimal individual/bulk simulation UI integrated (PR #37); protected SMTP, scheduling, live sending and verified links absent | Implement the owner-approved 2026-12-14 dispatch policy: approval-based default with private queue and explicit selected/bulk confirmation, direct mode OFF until explicit admin activation, scheduling OFF default and manual/independent, server-audited mode changes, immediate pre-dispatch revalidation with drift reconfirmation, restart dedup/observability, UNKNOWN no-auto-resend and audited intentional resend, 12-month post-settlement retention boundary. Real delivery requires protected SMTP operational readiness and legal operational permission/retention validation; links require verified enabled RL-14 integration. Never infer consent or blindly retry UNKNOWN. |

Serialize migrations, shared runtime/admin/service-worker/settings and financial
interfaces. Independent paths above do not remove mandatory review, Standard Checks,
exact-HEAD CI, post-merge CI or device/recovery acceptance. Dedicated recovery/update
GUIs and comprehensive Codex UX remain deferred; rejected mockup remains discarded.

## Product Experience & Functional Completion

| Package | Dependencies / decisions | Acceptance and exclusions |
| --- | --- | --- |
| RL-07a — Future Local Product Experience Design (deferred) | Separate commission; verified main and financial contracts | DP-041 and synthetic DP-026–046 previews. Substantial interactive German/EUR touch mockup with realistic long lists, navigation, member/cashier/admin, setup, cash-only/unverified/intervention/error and dependent payment/recovery journeys. SYN-001 diagnostics included. Owner reviews navigation/workflows/responsive layouts and missing-function priorities mapped to existing IDs. No backend/provider/mail writes, secrets, SPA transplant, rejected-prototype revival or acceptance from screenshots/CI. |
| RL-07b — Functional Foundations & Master Data | Served application; only affected settings/auth/privacy decisions; no mockup prerequisite | DP-026–031/042 functional subset: minimal usable admin access, private validated contacts, auth and necessary settings/security. Preserve lifecycle validator before promotion. DP-041 comprehensive UX deferred; no wholesale prototype substitution. |
| RL-07 — Simple Deployment, Configuration Foundation & First-Run Wizard | RL-01–06/EF-08; affected PO-ADR-01–06/09–11/13 and key/retention preparedness of 14; OQ-05/07 for distribution | DP-026–031, PO-V01–06. One-Compose/no-CLI setup, strong no-default bootstrap, typed settings/precedence/ENV migration, protected secrets/key recovery, DB-independent recovery and trusted image/TLS. No implicit production rollout or SumUp activation. |
| RL-08 — SumUp GUI, Diagnostics, Guided Payment Acceptance & Feature Gating | Relevant RL-07 settings/secrets/auth/bootstrap accepted; PO-ADR-06–08; provider limits/capabilities and acceptance policy | DP-028/030/031 + DP-032–037, PO-V03/05–12. All nine settings, discovery/pairing, no-charge diagnostics, separate durable success/cancel/timeout tests, immutable config/provider/request identity, UNKNOWN holds, explicit activation and complete UI/API gating; production fake provider forbidden. Synthetic/mocked first; real tests require separate approval/credentials. |
| RL-09 — Integrated Backup, Restore & Recovery GUI (deferred) | Existing EF-08 remains mandatory; affected independent recovery/key/format decisions | DP-030/038, PO-V05/13. Complete encrypted GUI/new-root/DB-unavailable recovery target retained. No dedicated GUI/new infrastructure here. Resolve EF-08a Windows reliability separately before platform readiness; preserve existing backup/restored-state integrity. |
| RL-10 — Updates & Maintenance Center (deferred) | Release/migration/maintenance contracts and payment holds | DP-039, PO-V14. Restricted GUI/execution boundary target retained. No unrestricted socket/privileged host control, blind pruning/unattended updates or incompatible image-only rollback. |
| RL-12 — Extended Named Event Billing | Existing cashier/event contracts; bounded quantity/manual/discount/rounding rules approved in `DECISIONS.md`; durable finalization and migration review; post-close financial policy remains open | DP-046, PO-V21. Immutable booked originals, source-linked quantity adjustments, additive manual positions, revision-bound server preview, existing CSV/PDF/reporting. No debt/tally conflation or original invoice rewrite. |
| RL-13 — Personal Credit & Financial Ledger | RL-07b member data; independent financial/security review; approved zero-opening ledger and 2026-12-14 cashup-only consumption/partial-settlement policy in DECISIONS; affected fee/tax/report and verified migration choices | DP-043, PO-V18. Append-only auditable once-only ledger, serialized settlement, conservation and migration/recovery evidence. No general historical debt netting or paid-history credit inference; no automatic refund/cash-out. |
| RL-14 — Payment Links, Reconciliation & Self-Top-Up | RL-08 verified identities/settings; RL-13 approved ledger; official provider/ingress review; debt races/late-receipt policy | DP-045, PO-V20. Immutable exact booking/revision claims, safe reuse/nonoverlap, distinct local/provider expiry and settlement, central persistent leased reconciliation, unique receipts/allocations, held late/excess funds. Approved 14-day validity (1–90) and 60-minute cadence (5–1440), subject to provider limits. No blind retry, automatic credit/refund or atomic-cancellation assumption; race/restart/restore acceptance required. |
| RL-15 — Reminders & Advanced Rules | RL-07b private contacts; RL-14 safe requests; owner-approved 2026-12-14 dispatch/permission/cooldown/retention policy in DECISIONS; protected SMTP operational readiness and legal validation remain gates | DP-044, PO-V19. Manual individual/bulk with automation off, private exact preview/link/expiry/history/status, explicit bulk confirmation, recipient failure isolation and active-request/recent-send warnings. Automatic links only with VERIFIED ENABLED SumUp; otherwise fail closed or explicit no-link mode. Bounded schedules/rules, cooldown/deduplication and ambiguous-delivery intervention. No eval/SQL/blind SMTP replay. |
| RL-11 — Future Final Operational Acceptance | Individually verified functional RL-07b/08/12–15; affected decisions/operator gaps and explicit live/device authority | DP-040 and MV-01–06: DSM/HTTPS/devices/installed-PWA/offline/financial/provider/SMTP/independent recovery. Deferred RL-07a/comprehensive UX and RL-09/10 GUIs are excluded prerequisites, not accepted deliverables. Existing safety remains mandatory; CI is not final acceptance. |

Future broad GUI work requires separately approved interactive design, traceable
state/error workflows, PO-V01–06 scoped foundation evidence, served-boundary failing
regressions, Standard Checks/exact-HEAD container CI, cache review and explicit
device/provider/DSM gaps. Preserve existing workflows incrementally; no all-page
replacement implied. No PO-V gate closes from mockup or CI alone.

## Integrated foundation and safety packages

The following scopes are implemented/integrated, not pending permission to repeat
them. Manual/operational acceptance remains scoped as recorded in STATUS/contracts.
Original approval-time exclusions do not undo later explicitly integrated work.

| Package | Requirements | Scope, acceptance and remaining boundary |
| --- | --- | --- |
| EF-01 — Reconstruct before restructuring | DP-001–020 | Actual runtime/domain requirements and seams, agent/process/catalog baseline, exact Git evidence and preservation of existing handoff changes; no architecture transplant. |
| EF-02 — Repeatable checks and characterization | DP-002/003/004/006/008/009/015/018 | Pinned tools, conservative Ruff/format/compile, all JS including inline/unused modules, JSON/catalog/audit/browser/unittest/ASGI regressions. Failures nonzero, no silent missing-tool skips, disposable mocked state; snapshots/debt/tally/rollback guarded. Mechanical formatting requires AST parity. |
| EF-03 — Non-publishing CI and review delivery | DP-014/015/018/019/020 | Read-only Python 3.12/3.13 + Node 24, Compose/container build/start/restart with synthetic persistence/health/static/identity checks. No login/push/secrets/write permissions in verification; explicit approved main dispatch and successful gates needed for publication. |
| EF-03b — Deterministic CI orchestration consolidation | DP-018/019 | One exact-SHA bounded read-only helper operation per phase; mocked regressions, unchanged review/container/manual/approval gates. [PROCESS](PROCESS.md), [Standard Checks](standard-checks.md#deterministic-ci-waiting--ef-03) own durable execution guidance. |
| EF-08a — Bounded Database Recovery | DP-014/013 | [recovery](recovery.md): SQLite Backup API snapshots/checksums/atomic bundles, opt-in retention, no-clobber new-target restore, all-table/artifact rehearsal. SMTP/invoice redesign remains deferred OQ-02; Windows permission defect open. |
| EF-08b — Portable Application Recovery | DP-014/010/011/013/018/019 | [contract](ef-08b-contract.md): whole-state versioned bundle, all-writer maintenance, change detection, atomic no-replace publication, isolated verified restore/bounded event relocation, one-shot JSON/status and filesystem transport. No mail/provider redesign or deployment/retention change; MV-06 remains partial. |
| EF-08c — Independent Disaster Recovery | DP-022/021/014 + financial preservation | [contract](ef-08c-contract.md): optional external age replica, independent decrypt/safe tar/atomic publish, lifecycle journal/monitoring, source-loss/reconstruction/timing rehearsal. EF-08a/b formats/handlers unchanged; real geography/immutability/ACL/escrow/image/operator reconciliation pending. |
| RL-01 — Release Readiness & Upgrade Safety | DP-023/014/015/019 | [contract](rl-01-contract.md): deterministic offline identity, read-only isolated preflight failing unknown, exact state/config/key compatibility, synthetic startup/full-state/API/recovery, digest-pinned guidance. No automatic production update. |
| RL-02 — Versioned Migration Contract & Opt-In Gate | DP-024/014/015/023 | [contract](rl-02-contract.md), [migration safety](migration-safety.md): legacy default preserved, transactional fresh initialization/exact-current metadata adoption v1, read-only verification, no historical normalization. Unknown/future/partial/WAL reject before writes; ledger and SQLite commit together. Authentic adoption OQ-06 remains open; later RL-05 additive v2 is separate. |
| RL-03 — Financial Decision/Evidence | DP-002/003/004/005/011/013/014/023/024 | [contract](rl-03-contract.md): exact write matrix, A/B/C proposals, source schema/provenance, characterization and fail-closed adoption proposal; no inferred accounting/adoption policy. RL-04 scoped implementation followed, not general history repair. |
| RL-04 — Scoped Financial Integrity / Historical Snapshot Write Preservation | DP-002/004/005/013/014/024 | [contract](rl-04-contract.md): stop routine master/startup historical cost/profit inference and round resets; retain default zero master/stored paid profit. FH-04 lifecycle/audit/replay/failure characterized; full-state/recovery/mocked-payment/container evidence. Broader FH-04/05/OQ-06 unresolved. |
| RL-05 — Transaction Integrity + Round Addendum | Existing financial DP contracts | [contract](rl-05-contract.md), [round cancellation](round-cancellation-contract.md): source-linked corrections/net-original-period reports, keyed negative admin/payment receipts, serialized decisions/correction-only success and vanilla UI; additive v2 with durable round units/deduction/reversal provenance and fail-closed paid/closed/unknown/legacy states. No production/history repair inferred. |
| RL-06 — Isolated Synology Test Deployment | DP-025 + DP-001/008/009/015/016/021–024 | [contract](rl-06-contract.md), [German operator guide](synology-test-deployment.md): exact tested AMD64 artifact, one isolated test service, synthetic-only empty v2 init, read-only preflight, quiesced EF-08b backup/new-root recovery, actual Compose rehearsal. Production defaults/updaters unchanged; preserve artifacts and scoped NAS/manual gaps. |

## Optional modernization proposals (not approved product commitments)

| Package | Depends on | Acceptance / boundary |
| --- | --- | --- |
| EF-04 — First bounded rehabilitation | EF-01–03 and selected owner scope | One seam with failing characterization and before/after served parity, no API/schema/business drift. Candidates config/import/lifecycle/pure calculation; no wholesale router/service replacement. UI needs device/PWA evidence; provider retries need explicit reconciliation design. Not started. |
| EF-04a — Compatibility/config characterization | EF-01–03 reviewed | Both imports, ENV reload/schema state; one seam proposal, no financial change. |
| EF-04b — One pure calculation extraction | EF-04a + selected DP contract | Differential served parity, remove one duplication; no new provider architecture. |
| EF-05 — Authorization/round decision | Audit + owner OQ-01 | Decide intended immediate agent charge before any rule implementation. |
| EF-06 — Lifecycle/dependency maintenance | EF-03 + HTTP/container baseline | Startup changes only after lifecycle parity; separate dependency/deprecation updates. |
| EF-07 — Frontend seam characterization | EF-03 browser + devices | One helper with DOM/PWA parity; no SPA transplant. |
| EF-08 — Recovery/invoice side-effect hardening | MV-06 + OQ-02/03 | Bounded recovery delivered as EF-08a–c; uncertain invoice/mail redesign remains deferred. Synthetic all-state/artifact evidence does not authorize production restore. |

## Ready / done gates

Verify latest main and current authorization; select existing DP/package IDs,
resolve blocking choices with owner/security/accounting review, define migration/
recovery/rollback evidence and write failing served-boundary regressions before
behavior change. Never adopt arbitrary historical DBs or bypass strict unknown/
future/WAL gates. Each package needs coherent commits, updated catalog/docs,
unchanged Standard Checks, exact-HEAD non-publishing container CI and required
independent review. GUI changes add cache/device/PWA checks. Implemented,
review-ready, merged and operationally accepted are distinct. Real tests need
separate approval; UNKNOWN from timeout still blocks activation. Retain failed/
partial evidence and open decisions, then stop at the authorized boundary.
