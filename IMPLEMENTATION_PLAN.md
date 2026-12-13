# Engineering foundation work packages

## Product Experience & Functional Completion — next phase

Owner priorities reconciled 2026-12-13: defer comprehensive GUI/UX redesign and
prioritize functional completeness using minimal existing-UI access. Later work may
complete agreed functionality, improve member/cashier/admin workflows, GUI-first
setup/configuration/administration, preserve validated financial/security/migration/
recovery guarantees, deliver meaningful visible improvements and prepare an improved
isolated Synology test release for later practical acceptance. Governance is
sufficiently established; change it only for a concrete defect/blocker. RL-07a remains
the future separately commissioned local design phase, not a functional prerequisite.

**Immediate authorized scope:** functional RL-07b, RL-08 and RL-12–15, isolated
delegation, commits/pushes/PR preparation and non-publishing CI. PR #17 is merged;
PR #16 is closed as superseded. No transfer/reopening or rejected-prototype work.
RL-07a and comprehensive RL-07b GUI/UX are deferred to a dedicated Codex session.
Functional RL-07b requires no mockup/design approval; reuse existing components.
Dedicated RL-09/10 GUIs are deferred; preserve existing operational mechanisms and
all financial/migration/restart/backup/restored-state safety. No merge, deployment,
publication, real payment/mail or final RL-11 acceptance is authorized.
Resolve affected architectural decisions just in time, not all fourteen in advance.

### Deferred RL-07 GUI/UX deliverables — future dedicated session only

- A substantial **interactive HTML GUI mockup** before broad production GUI work,
  reviewed by the Product Owner. Include coherent navigation and realistic synthetic
  member booking/debt, cashier settlement/holds, admin master/settings/report/event
  workflows, first-run setup, cash-only/incomplete/unverified/intervention states,
  and previews of dependent payment/recovery/maintenance journeys. Preview is not
  implementation of RL-08–10. No real provider/mail/backend writes/secrets; no SPA
  transplant. German wording/EUR/touch layouts, representative long lists and
  actionable errors (including SYN-001), not a static screenshot or empty wireframe.
- Review records explicit approved navigation/workflows/responsive layouts and
  missing-functional priorities mapped to **existing DP IDs**. Broad production
  GUI changes wait for design approval; unagreed behavior/roles/business rules stay
  open. Test mockup with supported browser tooling; real device acceptance remains
  separate. Resolve UX scope within RL-07, not speculative approval of every TODO.
- Then, when explicitly authorized and technically ready, deliver a coherent visible
  first-run/configuration experience together with necessary typed settings, secure
  ownership/secret/recovery foundations, precedence/migration and lifecycle catalog
  gates. Keep foundations tied to usable journeys rather than an unnecessary chain
  of documentation-only/infrastructure-only packages. Preserve existing workflows
  during incremental integration; broad all-page replacement is not implied.
- Acceptance: PO-approved interactive design; requirement/state/error traceability;
  PO-V01–06 evidence scoped to actual implemented foundations; failing served-boundary
  regression before each behavior change, full Standard Checks, exact-head container
  CI, worker-version review and explicit outstanding device/provider/DSM checks.
  No test may mark planned PO-V gates complete solely from mockup or CI success.

**Affected-work decisions only:** PO-ADR-01–06, 09–11, 13 and key/retention preparedness of 14
apply when their setup/settings/security functionality is implemented, not as a blanket
gate for contacts or independent safety fixes; OQ-05/07 apply to distribution identity/protection. Retain open alternatives
and owner/security/accounting review in DECISIONS; no inferred choice of crypto,
first-visitor ownership, host execution or new roles. SYN-001 should inform the
approved diagnostic design; WinError 5 needs a separately bounded reliability fix
before Windows recovery readiness. No live acceptance or NAS update here.

RL-08 completes secure SumUp configuration/diagnostics/full gating; RL-12 extends
existing event invoices; RL-13 defines and implements the approved credit ledger;
RL-14 adds reconciled links/self-top-up; RL-15 adds reminders. Dedicated RL-09/10 GUIs
are deferred; existing recovery/maintenance must remain compatible with these writers.
RL-11 is final operational acceptance
after all required features, never an earlier substitute for their acceptance.

## EF-03 governance increment — deterministic CI orchestration (2026-11-24)

Owner-requested repository workflow improvement; DP-018/019, no product changes.
Binding for all existing/future EF/RL/documentation packages: follow
[`docs/PROCESS.md`](docs/PROCESS.md#delivery-and-ci-waiting)
and [`docs/standard-checks.md`](docs/standard-checks.md#deterministic-ci-waiting--ef-03).
EF-03b (this increment) consolidates the duplicated EF-03 policy text into one
AGENTS rule, one PROCESS workflow and one Standard Checks reference, and aligns the
historical discovery documents with the unchanged exact-HEAD/waiting helper; it
authorizes no product, deployment or merge change.
One read-only waiting helper invocation per run/PR+exact HEAD, bounded internal
delays/backoff/final result; no model-driven waiting, duplicate monitors or repeated
context reconstruction. All local/security/container/review/final-head/post-merge/
manual/approval/deployment boundaries remain intact. Focused mocked regressions
precede helper implementation; no real workflow triggered for scenario testing.
Owner subsequently authorizes controlled commit/push/PR/candidate CI/integration and
post-merge verification subject to all review/approval gates (2026-11-24). No image
publication/deployment/Synology operations or RL-07 authority. See current HANDOFF.
## Current roadmap authority — 2026-12-13

Verified main baseline `ee87a97f60f1ffd7aa273661b9e017e064b9bce4`; EF-01–03/03b,
EF-08a–c and RL-01–06 are integrated. RL-06 NAS/manual acceptance is partial. The original
package scopes/approval-time exclusions below remain historical; their OPEN/no-merge/
no-v2 wording is superseded **only** by recorded integration/RL-05 evidence, not
deleted or renumbered. Collision inspection found no existing RL-12–15 or DP-041–046;
these IDs are assigned here without renumbering established identities.
EF modernization suggestions remain separate, not silently replaced product policy.

The owner approved DP-026–046 and functional implementation as scoped above.
**Real integration tests, deployment, publication and merge need separate authorization.**
Read [focused specification](docs/product-operability.md) and open
PO-ADR-01–14 in DECISIONS; recommended options are not approved designs.

| Planned package | Depends on / decision gates | Target acceptance and exclusions |
| --- | --- | --- |
| RL-07a — Future Local Product Experience Design | Verified main; existing financial contracts; separate future commission after December 13 rejection | DP-041 and synthetic previews DP-026–046; German/EUR, long lists, responsive member/cashier/admin perspectives, journeys and adverse states. No current design implementation/preservation, server or launcher. Future browser evidence and Product Owner review do not close production PO-V gates. |
| RL-07b — Functional Foundations & Master Data; comprehensive GUI deferred | Existing served application; only affected foundation decisions; no RL-07a/mockup prerequisite | DP-026–031/042 functional subset; minimal usable admin access, private contacts, validation, auth and required settings. DP-041 comprehensive UX remains deferred. Extend lifecycle validation before promotion; no prototype transplant. |
| RL-07 — Simple Deployment, Configuration Foundation & First-Run Wizard | RL-01–06/EF-08 retained; PO-ADR-01–06, 09–11, 13 and preparedness part of 14 | DP-026–031 foundations; PO-V01–06. Strong no-default admin/bootstrap, one-Compose/no-CLI GUI setup, typed settings/secret/key/ENV transition, DB-independent recovery design and trusted image/TLS prerequisite. Extend traceability schema/checker/tests for planned+implemented lifecycle **before promotion**. No implicit production rollout/SumUp activation. |
| RL-08 — SumUp GUI, Diagnostics, Guided Payment Acceptance & Feature Gating | RL-07 settings/secrets/auth/bootstrap accepted; PO-ADR-06–08, provider capability/limits and acceptance policy verified | DP-028/030/031 integration + DP-032–037; PO-V03/05–12. All nine settings, pairing, no-charge diagnostics, isolated success/cancel/timeout tests, exact config/identity/UNKNOWN holds, explicit activation, complete UI/API gating and no production fake provider. Mocks/synthetic tests first; real tests need separate owner approval/credentials. |
| RL-09 — Integrated Backup, Restore & Recovery GUI (deferred) | Future scope only; existing EF-08 mechanisms remain mandatory for current functional writers | DP-030/038; PO-V05/13 pending. Preserve the future GUI target and independent recovery/key/format requirements; no dedicated GUI or new infrastructure in this session. Existing backup/restored-state integrity is not deferred. Resolve EF-08a Windows reliability separately before claiming that platform's readiness. |
| RL-10 — Updates & Maintenance Center (deferred) | Future scope only; retain existing release/migration/maintenance mechanisms and payment holds | DP-039; PO-V14 pending. Future restricted GUI/execution boundary remains required, not implemented or accepted. No dedicated GUI, unrestricted Docker socket/privileged host control, blind pruning/unattended updates or incompatible image-only rollback in this session. |
| RL-12 — Extended Named Event Billing | Existing cashier UI; existing event contracts; affected correction/discount/tax/rounding/accounting decisions | DP-046; PO-V21. Preserve booked originals, source-linked quantity adjustments, additive manual positions, revision-bound server preview and existing CSV/PDF/reporting. No debt/tally conflation or original invoice rewrite. |
| RL-13 — Personal Credit & Financial Ledger | RL-07b member data; independent financial/security review; owner/accounting opening migration, allocation/refund/fee/report policy | DP-043; PO-V18. Auditable once-only ledger and serialized settlement with immutable history, conservation and migration/recovery evidence. No automatic historical debt netting or paid-history credit inference. |
| RL-14 — Payment Links, Reconciliation & Self-Top-Up | RL-08 verified settings/identities; RL-13 approved ledger; official capability and ingress review; debt concurrency/late-receipt policy | DP-045; PO-V20. Immutable exact booking/revision requests, safe reuse/nonoverlapping claims, distinct local/provider expiry and settlement, central persistent leased reconciliation, unique receipts/allocations and held late/excess funds. Proposed 14-day validity (1–90) and 60-minute cadence (5–1440) await approval. No unsafe retry, automatic credit/refund or assumed atomic cancellation; execute PO-V20 race/restore scenarios. |
| RL-15 — Reminders & Advanced Rules | RL-07b private contacts; RL-14 safe requests; approved SMTP protection/delivery/privacy/rule semantics | DP-044; PO-V19. Manual individual/bulk sends with automation off, private exact preview/link/expiry/history/status and explicit bulk confirmation; per-recipient failure isolation and active-request/recent-send warnings. Automatic links only with verified enabled SumUp, otherwise fail closed or explicitly configured no-link mode. Bounded scheduling/rules, cooldown/deduplication and ambiguous-delivery intervention. No eval, SQL or blind SMTP replay. |
| RL-11 — Future Final Operational Acceptance | Functional RL-07b/08/12/13/14/15 individually verified; affected safety decisions/operator gaps; explicit device/integration authority | DP-040 functional journeys and retained MV-01–06; DSM/HTTPS/devices/PWA/finance/provider/SMTP/recovery evidence. Deferred RL-07a/comprehensive UX and RL-09/10 GUIs are excluded prerequisites, not accepted deliverables. Existing operational and financial safety remains mandatory; CI is not final acceptance. |

**Integration sequence:** shared lifecycle/migration contracts → functional 07b/08;
independent existing-code safety fixes need not wait for unrelated foundation choices.
12 may proceed independently once its financial contract/ownership is settled;
13 requires approved accounting policy; 14 follows 08+13, then 15. Dedicated 09/10
GUIs are deferred, but extend existing EF-08 coverage to every new writer and retained
provider identity. Future 11 follows required functional features, not deferred GUIs.

**Initial execution:** branch `feature/functional-foundations` in project-local
`.workspaces/functional`, based on exact main above. Coordinator owns durable docs,
schema/migration ordering and shared financial/UI integration; Qwen owns lifecycle
checker/tests first. Track A owns contacts/settings/payment/ledger/link/reminder code;
Track B event-specific logic only after accounting gates. Shared migrations, served
legacy handlers, admin UI, worker, configuration and CI have one writer at a time.
Use isolated branches/worktrees/test artifacts before actual parallel track writes;
do not force concurrency. Sol coordinates and performs targeted financial review.

### Package ready/done gates

Before each implementation: verify current main, secure approval/scope, select DP IDs,
resolve blocking technical choices with owner/security/accounting review, write failing
served-boundary regressions and define migration/recovery/rollback evidence. Preserve
existing interfaces unless explicitly reviewed, never substitute prototypes wholesale.
RL-07 does not bypass strict unknown/future/WAL gates or adopt arbitrary historical DBs.

Each package must deliver small commits, updated traceability/docs, full unchanged
Standard Checks and exact-head non-publishing branch/PR container gates. GUI work
also reviews worker cache version and device/PWA checks. Implemented, review-ready,
owner-merged and operationally accepted are distinct states. For live tests record
separate owner authority; a C timeout safety pass with UNKNOWN still blocks activation.
At each handoff retain partial/failed evidence and outstanding choices, then stop.

The current replacement changes only documentation: the old 25-entry
catalog remains intact and the 21 planned entries are supplementally audited (details
in product-operability). RL-07b owns lifecycle machine-gate evolution; current CI is
not weakened. No prototype files/tests, served UI or service-worker bytes change;
future RL-07a design review and production acceptance remain separate gates.

## RL-06 — isolated Synology test deployment (2026-11-24)

DP-025 plus preserved DP-001/008/009/015/016/021–024. Ready gate
`docs/rl-06-contract.md`; exact-tested AMD64 archive, local/internal-network single
test service, explicit synthetic-only empty v2 initialization, read-only preflight,
quiesced EF-08b backup/new-root recovery, actual Compose rehearsal and German
`docs/synology-test-deployment.md`. Existing production defaults/updaters unchanged.
One OPEN/UNMERGED PR; real NAS/device/HTTPS/PWA/offsite/key acceptance pending.

## RL-05 — approved transaction integrity + round addendum (2026-11-24)

Ready gate `docs/rl-05-contract.md`, exact round lifecycle/blocks in
`docs/round-cancellation-contract.md`. Append source-linked corrections, net-original-
period reports, keyed negative admin/payment receipts, serialized request decisions,
explicit correction-only success and existing vanilla UI adaptation. Real additive
v2 migration plus durable round unit/deduction/reversal provenance and fail-closed
paid/closed/unknown/legacy states. Synthetic full financial/container/source-loss
recovery and both Python exact-head CI; no merge/publication/production/history repair.

## RL-04 — approved scoped financial integrity (2026-11-24)

DP-002/004/005/013/014/024; ready gate `docs/rl-04-contract.md`. Remove routine
master-edit/startup historical cost/profit inference and round resets; preserve
existing default zero master; paid reports honor stored zero/nonzero profit.
Characterize FH-04 exact lifecycle/audit/replay/failure, no new correction accounting.
Synthetic served full-state/both-mode/recovery/mocked-payment scenario and actual
image CI. Reviewable feature PR only; no merge/production/publication/schema/v2/
additional adoption/history repair. FH-04/05 and broader OQ-06 remain open.

## RL-01 — approved release-readiness and upgrade-safety foundation (2026-11-23)

DP-023/014/015/019; ready gate in `docs/rl-01-contract.md`. Baseline/update risk
inventory, deterministic offline identities, explicit read-only isolated-bundle
preflight with non-success unknown, exact operator compatibility/state/config/key
evidence, synthetic existing-startup/full-state/API/recovery tests and optional
digest-pinned deployment guidance. No migration/runtime/UI/payment/deployment-default
rewrite, image publication, deployment or merge. Final evidence in progress/handoff.

## RL-02 — approved bounded versioned migration contract and opt-in gate

DP-024/014/015/023, authorized 2026-11-23. Ready gate `docs/rl-02-contract.md`,
implemented contract `docs/migration-safety.md`. Default legacy unchanged; strict
fresh transactional initialization or exact-current metadata-only adoption → v1,
read-only repeat verification, no existing financial/history normalization. Exact
fingerprints only, future/unknown/partial/WAL state reject before writes; ledger and
SQLite changes commit together. No authentic historical/v1→v2 support, mandatory
rollout, accounting policy, automatic production upgrade or merge/publication.
OQ-06 unresolved; next package requires owner-approved preservation/adoption policy.

## RL-03 — authorized decision/evidence package, not policy implementation

Owner request 2026-11-23; ready gate `docs/rl-03-contract.md`. DP-002/003/004/005/
011/013/014/023/024. Exact financial write matrix, A/B/C proposed decision, source-only
schema/provenance inventory, synthetic characterization tests and fail-closed safe
adoption proposal. No app changes, new fingerprint support, accounting policy,
v1→v2 migration or production upgrade. Owner continuation explicitly authorizes
reviewed commits/push/open PR/final-head CI, **not merge**. Deliver owner decision
inputs; next implementation/operations need separate approval. Proposed next scope
`RL-04 — Historical Snapshot Write Preservation` in `docs/financial-history-policy.md`
addresses FH-01/02/06 only after A approval; FH-03/04/adoption breadth remain separate.

## EF-01 — Reconstruct before restructuring

- Scope: verify main/handoff, inspect all diff/docs/tests/workflows, record actual
  domain and runtime seams, add agent/process/traceability/handoff documentation.
- Requirements: DP-001 through DP-020.
- Acceptance: exact commit/branch evidence; PR #1 intact; requirements distinguish
  old main from now-integrated handoff features and cite real code/tests; manual gaps remain visible.
- Risk/exclusion: stale historical claims; no architectural transplant or rewrite.
- Status: implemented; evidence in `docs/HANDOFF.md` and `docs/PROGRESS.md`.

## EF-02 — Repeatable checks and characterization

- Scope: pinned dev tools, repository-wide conservative Ruff, Python and all
  JavaScript syntax (including inline scripts/handlers and unused ES modules),
  Ruff format/compileall, JSON/manifests, traceability validation, security audit,
  browser smoke, existing unittest suite plus runtime HTTP regressions.
  Single cross-platform Standard Checks command.
- Requirements: DP-002, DP-003, DP-004, DP-006, DP-008, DP-009, DP-015, DP-018.
- Acceptance: check failures are nonzero, missing tools are not silent skips;
  disposable state/no external services; real ASGI app startup/routes checked;
  tests guard snapshots, archived debt, cashup/debt separation, rollback.
- Risk/exclusion: import/global state and misleading extracted service functions;
  no behavioral substitution or unmeasured coverage claim. Formatter debt is
  corrected mechanically in isolated commits with AST parity before final gate.
- Status: implemented and verified locally/CI; evidence in docs/PROGRESS.md.

## EF-03 — Non-publishing CI and review delivery

- Scope: read-only PR/branch quality checks on Python 3.12/3.13 and Node 24;
  Compose validation, local-only container build/start/restart smoke test with
  synthetic data. Preserve owner-triggered publication behind an explicit gate.
- Requirements: DP-014, DP-015, DP-018, DP-019, DP-020.
- Acceptance: no login/push/secrets/write permission in verification jobs; image
  metadata/health/static routes/db persistence checked; publish gated on successful
  checks and explicit main dispatch; separate committed/pushed open PR.
- Risk/exclusion: original workflow published every branch push; replacement
  verification is non-publishing. No production Compose start or deployment.
- Status: implemented, main integrated, branch and PR container CI passed;
  final evidence recorded. Owner authorized conditional PR #2 merge; publication
  and deployment remain separately controlled and forbidden in this session.

## EF-04 — First bounded rehabilitation (follow-up)

- Select one seam only after review, with failing characterization tests and an
  approved acceptance statement. Candidates: config duplication, compatibility
  import state, lifecycle deprecation, or one pure calculation.
- Require before/after runtime parity, no API/schema/business-rule drift, and
  integration validation with PR #1 in a disposable worktree.
- Do not mount prototype routers or replace order/payment/round services wholesale.
- UI extraction requires real-device/PWA regression evidence; payment/provider
  retry changes require an explicit idempotency/reconciliation design.
- Status: not started. Structural follow-up needs owner approval; these candidates
  are not commitments or approved product requirements.

## Dependency-aware modernization roadmap

| Priority / independently deliverable package | Depends on | Acceptance and boundary |
| --- | --- | --- |
| EF-04a Compatibility/config characterization | EF-01..03 reviewed | Test both import modes, environment reload and schema state; propose one seam, no financial change |
| EF-04b One pure calculation extraction | EF-04a + selected DP contract | Differential tests match served results; remove one duplication only; no new provider architecture |
| EF-05 Authorization/round decision | EF-01 audit + owner decision OQ-01 | Decide whether immediate agent charge is intended; explicit approved rule before implementation |
| EF-06 Lifecycle/dependency maintenance | EF-03 + HTTP/container baseline | Move startup only after lifecycle parity; update deprecation/tool pins separately |
| EF-07 Frontend seam characterization | EF-03 browser + target-device checks | One shared helper at a time with DOM/PWA parity; no SPA transplant |
| EF-08 Recovery/invoice side-effect hardening | MV-06 + OQ-02/OQ-03 | Synthetic all-table/artifact recovery and explicit uncertain-mail design; no production restore |

All roadmap items are **proposals**, not approved implementation in this PR.
The owner selected database backup/restore/data integrity as the next session's
intended focus (bounded recovery portion of EF-08). Do not implement it during
foundation finalization; define synthetic-data acceptance and preserve operational
compatibility first. Invoice-mail redesign is outside that next-session scope.

## EF-08a — approved bounded database recovery (2026-11-23)

Owner approved implementation/branch/commit/push/PR, not merge or deployment.
Requirements DP-014/DP-013; acceptance and baseline evidence in `docs/recovery.md`.
Persistent Backup API snapshots, verification/checksums/atomic bundles, opt-in
retention and no-clobber new-target restore; synthetic all-table/artifact rehearsal.
Invoice/SMTP side-effect redesign remains deferred (OQ-02). Production pinned
image, schedules and data are untouched. Final evidence in progress/handoff.

## EF-08b — approved portable application recovery (2026-11-23)

DP-014/010/011/013/018/019; ready gate in `docs/ef-08b-contract.md`.
Separate versioned whole-state bundle, all-writer maintenance precondition,
observed change detection, atomic no-replace publication and isolated verified
restore with bounded event-path relocation. One-shot JSON/status CLI, filesystem
transport boundary and optional generic Compose example. No invoice/mail/provider
redesign or runtime-handler changes, no retention/deployment/image publication.
Rehearsal covers complete synthetic state/failure injection and actual image tools.
MV-06 offsite/ACL/RPO/RTO/operator acceptance remains separately bounded follow-up.

## EF-08c — approved independent disaster recovery (2026-11-23)

DP-022/021/014 and financial preservation requirements; ready gate in
`docs/ef-08c-contract.md`. Optional external-age replica adapter, independent
decryption verification, safe tar/atomic publication, explicit lifecycle journal/
monitoring and complete synthetic source-loss/reconstruction/timing CI rehearsal.
EF-08a/b formats/interfaces and business handlers remain unchanged. No real storage,
credentials, deployment/publication/merge; MV-06 real geography/immutability/ACL/
escrow/image acquisition/operator timed reconciliation remains separate acceptance.
