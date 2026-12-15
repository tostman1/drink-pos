# Decisions and open questions

## Product direction and unresolved choices

Current integration evidence and session boundaries are in `STATUS.md`;
work packages and dependencies are in `ROADMAP.md`. The old mockup is rejected;
new comprehensive design will be separately commissioned. Functional RL-07b need
not await that design. Dedicated RL-09/10 GUIs are deferred, not their safety
guarantees. DP-041–046/PO-V16–21 capture explicit owner targets, not acceptance.
PO-ADRs retain unresolved portions; bounded approvals below govern their affected
functional slices. No standalone
commercial release/version/license/support/tenancy/public hosting decision is
approved: portable self-hosted distribution is binding, commercialization remains
a consideration subject to OQ-05/07/PO-ADR-11 and separate owner decisions.

| Choice / owner | Recommendation and trade-off; status |
| --- | --- |
| Navigation / Product Owner | Task-focused booking, cashier and administration perspectives; no new auth model. Fewer nested settings, complex rules only Advanced. Mockup review decides labels/density; not approved production design. |
| Private contacts / owner + security | Bounded DP-042 policy approved 2026-12-13 below. Wider retention, consent and reminder use remain open; no contact export approved. |
| Credit / accounting + independent financial review | Approved zero-opening append-only ledger, explicit allocations and the 2026-12-14 cashup-only credit consumption/partial-settlement addendum below. No general automatic debt netting, refund or cash-out. Independently verified opening migration and fee/tax/report semantics remain separately gated. |
| Event invoices / accounting + owner | Bounded DP-046 rules approved 2026-12-13 below; validate against financial contracts. Post-close cancellation/refund/credit-note policy remains unapproved. The rejected prototype approves no financial semantics. |
| Links / provider + security + owner | Recommend durable server landing request with immutable exact claims/revisions and short hosted sessions after safety checks. Serialize/reuse sessions; response-loss lookup by persisted unique reference then GET, never blind recreation. Duplicate reference 409 is not generic idempotency; hosted 30 minutes is not 14 days. Verified callback GET plus bounded fallback; unprocessed deactivation is not atomic cancellation. Token/secure ingress/private DSM, eligibility, actual retention/rates and late/excess allocation remain open; no live requests authorized. |
| Reminders / owner + security | Manual individual/bulk reminders work with automation off; exact recipient/debt/request/link/expiry/history and delivery/payment preview, warnings, explicit bulk confirmation and private failure-isolated delivery. Attach only with configured VERIFIED ENABLED SumUp, otherwise fail closed or explicitly configured no-link mode. Bounded schedules/rules/follow-up, frozen intent/deduplication/cooldown; ambiguous SMTP is intervention, not blind retry. 2026-12-14: dispatch modes (both required), permission conjunction, cooldown and post-settlement retention approved below; protected SMTP readiness, legal operational validation and verified SumUp links remain the open queue. |
| Request validity / owner + provider | Approved default 14 local days and 1–90-day bounds; per-request immutable expiry unaffected by later settings/reminders. Hosted session lifetime differs; public server landing request/short session remains a recommendation. Provider capabilities and safe reuse eligibility require verification. |
| Reconciliation / security + accounting | Approved default 60-minute central durable scheduler and advanced 5–1440-minute bounds, subject to verified provider limits. Durable lease, idempotent exact allocations and bounded backoff; detailed retry/late-follow-up budget and operator escalation remain gated. No extra distributed infrastructure by default. |
| Local/remote races / accounting + owner | Exact active claims warn cashier; safe deactivation/reconciliation workflow, no atomic cancellation assumption or blanket club shutdown. UNKNOWN remains financially held; local paid bookings cannot be settled twice. Late/duplicate/excess money held/unapplied, not automatic credit/refund. Accounting correction, chargeback and restoration allocation policy remains open. |
| Recovery/update / architecture + owner | Reuse EF-08 with independent browser control, all-writer drain, new-root restore and restricted host GUI handoff. Extend evidence for new writers. PO-ADR-01–14 are not silently selected by synthetic buttons. |

Existing implementation evidence resolves the scope: extend served named events,
retain vanilla PWA and ordinary-booking-only offline writes, separate debt/tally/
credit/events, and never infer payment from initiation. Remaining choices do not
block isolated design review; affected production packages need explicit approval.

Completed package state belongs in STATUS, not decision authority. Historical
decision rationale does not instruct agents to reproduce defects or repeat work.

## Bounded functional decisions — owner approved 2026-12-13

### Controlled closure — historical, superseded owner instruction 2026-12-14

At that checkpoint, the owner superseded autonomous continuation with controlled session closure:
no new functional increments or implementation delegations; preserve unfinished
work, compact STATUS and deliver continuation-critical documentation through normal
review/CI gates. Existing conditional delivery authority applies only to already
initiated in-scope work and the focused closure documentation. The bounded product
policies below remain approved; closure does not complete or accept their packages.
A fresh session must refresh repository state and obtain current execution direction.
This execution restriction was subsequently superseded: the owner accepted Phase 0
and approved Phase 1 RL-13/RL-15 with necessary prerequisites, then the comprehensive
Markdown audit. See [current authorized checkpoint](STATUS.md#current-authorized-checkpoint--preserved-unfinished-work).
This records current authorization, not a new accounting/security policy or standing
authority for later sessions.

### Extended autonomous functional scope

- Continue coherent RL-07b/08/13/14/15 and RL-12 increments through independent
  exact-HEAD review, required CI, conditional merge and resulting main CI. A blocked
  slice does not block unaffected authorized work. No production/provider-credential
  access, live charge, real email, publication or dedicated recovery/update GUI.
- RL-08: acceptance tests use EUR 1.00 synthetically only. Evidence binds exact
  configuration, merchant, reader and provider identity; material changes invalidate
  affected evidence. Initial activation evidence is at most 90 days old. Age alone
  does not interrupt existing active operations; availability, UNKNOWN holds and
  configuration integrity independently apply. Connectivity never proves readiness.
- RL-13: append-only ledger, zero opening credit without independently verified
  authorized migration; no historical inference or automatic debt netting. Nonnegative
  credit, explicit authorized settlement, reason/audit for adjustments, compensating
  corrections, transactional conservation/concurrency/idempotency; no automatic refund
  or cash-out. Consumption/debt/payment/credit/refund/adjustment remain distinct.
- RL-14: local request validity defaults 14 days (1–90); central durable reconciliation
  defaults 60 minutes (5–1440, subject to verified provider limits). Preserve exact
  claims/identities; prevent overlap/duplicate settlement and safely reuse equivalent
  requests. Local expiry/invalidation/cancellation never proves provider failure.
  Preserve late reconciliation; unallocatable funds require durable intervention,
  not automatic credit/refund. Self-top-up only once after exact verified success and
  approved allocation. Verify official capabilities; unsupported ones remain explicit.
- RL-15: automation off by default; manual individual/bulk available with explicit
  bulk preview/confirmation, private failure-isolated recipients, durable history,
  deduplication/cooldowns. Links only when verified/enabled; explicit no-link mode.
  Advanced bounded AND/OR rules and resource-limited matching, no code/SQL/eval or
  unbounded regex; readable descriptions. Synthetic delivery only, no consent inference;
  unresolved legal/consent/retention remains open.
- RL-12: continue the approved rules below beyond rounding, including immutable
  originals/artifacts, revision-bound server preview, transactional idempotent close
  and separate auditable post-close correction foundations without refund/credit-note
  policy. Ambiguous tax blocks only affected accounting, not independent work.

### DP-042 private member contact maintenance

- Optional email on existing member master data, accessible only through
  PIN-authorized administration. No public API, export, search, log or persistent
  browser-storage exposure.
- Trim surrounding whitespace; preserve local-part case; lowercase the domain.
  Maximum 254 characters; reject malformed addresses with a readable German error.
  Duplicate addresses are allowed because members may share an address.
- Administrators may clear the contact without deleting financial history.
  Audit member ID/action/operator/time only, never the contact value.
- This increment approves maintenance only, not reminders, consent inference,
  wider retention rules or an alternative administrator identity/security model.

### DP-046 extended named-event billing

- Preserve original booked drinks and historical price snapshots. Before
  finalization, plus/minus controls adjust non-negative integer drink quantities;
  adjustments are separate, source-referenced and audited.
- Manual invoice positions are additive, never automatic replacements for drinks:
  description, positive decimal quantity, unit and non-negative unit price.
- Support either percentage or fixed EUR discount after the eligible subtotal;
  never a negative invoice total. Authoritative server calculations use decimal
  arithmetic and commercial cent rounding: round lines before summing and round
  the final discount to cents.
- Preserve existing tax treatment; no invented VAT rates, net/gross conversion or
  tax accounting. Escalate if the served implementation is ambiguous.
- Reporting distinguishes originals, quantity adjustments, manual positions,
  discounts and final totals without double-counting revenue or consumption.
- Finalized invoices/artifacts remain immutable. Post-close corrections require
  a separate auditable process; no cancellation, refund or credit-note policy is
  approved here. Server revision checks and transactional integrity prevent stale
  concurrent modifications and duplicate finalization.
- Use minimal existing-UI controls, not comprehensive redesign. Validate against
  financial/recovery contracts; shared migrations/runtime/UI serialize with Track A.

## Future UI business behavior — owner approved 2026-12-15

Documentation capture only; implementation belongs to deferred **RL-07a / DP-041**.
The actionable views and acceptance criteria live once in
[BACKLOG.md](BACKLOG.md#future-codex-uiux-tasks--owner-feedback-2026-12-15).

- **RL-12 / DP-046:** percentage discounts at named-event closing are configured
  per distinct article/product, not per individual booked line. Grouping must
  preserve immutable original identities and server-calculated totals. Exact
  grouping/allocation, rounding and reporting require technical review; no new
  accounting policy or historical rewrite is inferred.
- **RL-12 / DP-046:** an already authenticated and authorized named-event
  cancellation does not require an additional free-text reason. Mandatory
  administrator audit/provenance remains; this does not waive separate financial
  correction evidence or authorize cancellation of held/settled activity.
- **DP-041 / DP-046:** adding a manual invoice position automatically updates
  the authoritative server preview, retaining revision/stale-response/failure
  safeguards. Cash-up presents outstanding round debt under the paying member's
  open items rather than a redundant separate table; no records or debt are removed.
- **RL-13 / DP-043:** the future `/kassa` credit workflow reuses existing secure
  balance, cash/card funding, explicit settlement and relevant reason-bearing
  manual payout contracts. No second ledger, payment architecture, new role
  entitlement, verified-card claim or executed-transfer claim is approved.

Compact credit presentation and reorganized settings/navigation are approved
future UX goals, not approved new authorization/security policy. No application
change, mockup, rejected-prototype revival or separate delivery is requested now.

## Bounded functional decisions — owner approved 2026-12-14

Where they differ, these owner decisions supersede the 2026-12-13 scope
bullets and the open choices in the tables above and in `STATUS.md`/
`ROADMAP.md` (notably the general no-automatic-netting prohibition, which now
carries the cashup-only exception below). All other approvals remain binding.
They approve policy, not implementation, integration, live provider/mail
execution or acceptance. This section is the normative authority; the other
documents reference it concisely.

### RL-13 — credit at cashup and existing-debt settlement

- Optional per-member credit auto-use applies **at cashup only**; ordinary
  booking and tally behavior stay unchanged until then. When enabled, cashup
  consumes `min(available credit, eligible consumption)`; the unpaid remainder
  stays ordinary debt and credit never goes negative. A disabled member keeps
  the existing cashup unless a separately authorized manual settlement applies.
- This cashup-only exception supersedes the general no-automatic-netting
  prohibition; it is not a general automatic historical-debt netting, refund or
  cash-out approval. Round deductions, provenance and named-event behavior are
  preserved unchanged.
- Explicit existing-debt partial settlement is approved: oldest eligible
  booking first with deterministic tie-breaks, exact booking IDs, immutable
  price/consumption/source, and settlement evidence. Stale, overlapping,
  already-paid and unresolved-provider claims are rejected. Manual and
  automatic settlement carry distinct authorization.
- Cashiers may record cash/card credit deposits, reason-bearing corrections and
  manual payout records as distinct operations. A manual payout record does not
  execute or prove a bank/provider transfer. No automatic refund or provider
  payout; recording card funding must not claim unverified external settlement
  or double-count beverage revenue.
- The member popup balance reuses existing amount visibility with server-side
  privacy; no new member-login architecture and no credit disclosure when the
  corresponding amount visibility is disabled.
- Beverage consumption/sales, cash/card credit funding, credit consumption,
  outstanding debt, remaining credit balance/liability, corrections and payouts
  remain distinct concepts. Unresolved tax/report semantics stay a
  narrow gate that does not block unaffected work.

### RL-15 — reminder permission, dispatch, cooldown and retention

- Sending permission is the conjunction of a valid email, documented purpose,
  legal permission, current debt and cooldown readiness; the supporting record
  is bounded, private and auditable. A rule match is not permission: contact,
  debt, permission, cooldown, payment claims and readiness are revalidated
  immediately before dispatch, and material drift refreshes the preview and
  requires confirmation again.
- **Dispatch choice resolved — both modes are required:** approval-based mode
  is the default; rule matches create a private queue and explicit authorized
  selected/bulk confirmation precedes sending. Direct mode requires explicit
  administrator activation and is OFF by default. Scheduling is OFF by
  default, manual and independent of both modes. Mode changes require
  server-side administrator authentication and audit.
- Rules stay in the existing typed, allowlisted, bounded AND/OR builder with
  simple and advanced modes, German wording and fail-closed evaluation. No
  mandatory 10 EUR / 30 day defaults. Cooldown is manually configurable,
  bounded, validated and audited; no 14-day default approval.
- Bounded restart deduplication and observability. UNKNOWN delivery never
  auto-resends. An intentional resend requires authorization, a warning and
  confirmation and creates a new audited attempt.
- Retention is approved at 12 months **after the associated debt is fully
  settled**: no financial, provider or reconciliation record deletion;
  unresolved or held records are retained; legal validation precedes
  destructive retention. This approves the policy, not its execution.
- A genuine payment link attaches only for a verified, enabled, valid exact
  claim with frozen amount/ID/expiry; otherwise the reminder is explicitly
  no-link. No fabricated link or ambiguous allocation.

### Open queue and exclusions (2026-12-14)

Only these choices remain open: accounting/tax/fee/reporting unknowns;
protected SMTP secret/recovery operational readiness; verified SumUp receipt
links/top-up; legal operational permission/retention validation. The reminder
dispatch choice is NOT open. These decisions authorize no real mail, provider,
production, deployment, publication, installation or global-configuration
work.

## Product operability — explicit owner approval (2026-11-24)

These binding decisions approve target outcomes, not implementation, integration,
deployment or live provider/mail authority for a future session. Specification:
[product operability](product-operability.md), DP-026–040; extensions DP-041–046
retain the same safety boundaries.

| ID | Owner-approved binding decision | Consequence |
| --- | --- | --- |
| D-18 | Ordinary association admin installs/configures/maintains/recovers without SSH/CLI/manual SQLite/YAML/.env/developer assistance | Compose → Start → Browser → Setup → Operate; DSM GUI principal, portable Docker self-hosting; runbooks supplementary |
| D-19 | One simple Compose/minimal infrastructure variables/one app service unless safety-critical isolation requires more; persistent data independent from image | No default socket/privilege/shared PIN/production activation on start; host image/port/volume/TLS boundary remains real |
| D-20 | Strong guided bootstrap, GUI operational settings, protected server secrets and independent recovery | Typed/versioned settings, explicit precedence/migration, masked values/rotation/key escrow; optional integrations do not block cash-only core |
| D-21 | Sensitive SumUp changes require fresh server-side PIN/confirmation/warnings/audit and active/unresolved-operation holds | Session/browser-reused PIN insufficient; retain old provider identities/reconciliation, no unsafe merchant/reader/key overwrite |
| D-22 | Unready SumUp hides normal card/Self-Pay/fee controls and rejects creation server-side | Completeness/connectivity/acceptance/activation distinct; no provider calls/fake payments; cash subject to financial holds; production fake providers forbidden |
| D-23 | Live acceptance uses durable isolated tests A success/B terminal cancel/C timeout with exact evidence and report | EUR 1.00 default within verified limits; no member debt/beverage revenue/automatic refund; UNKNOWN held, separate explicit real-test approval |
| D-24 | Backup/recovery GUI reuses EF-08 contracts; update GUI has restricted host execution boundary | All-writer hold, verified new-root restore/compatibility/reconciliation, preserve failed/post-backup state; no unrestricted socket/image-only incompatible rollback |
| D-25 | RL-07→RL-11 target sequence and real operator/device acceptance | Planned future packages, individually authorized; RL-06 safety CLI artifacts and prior evidence remain unchanged |

## Product architecture choices — OPEN, recommendations NOT approved

The options below must be resolved by the stated package before its relevant
implementation. D-18–25 approve outcomes, not these solutions. Record owner/security
review, threat model, chosen alternative, acceptance and migration/recovery impacts
in a future ADR. No agent may implement a recommendation simply to close an item.

### PO-ADR-01 — bootstrap administrator identity and credential recovery

- Options: installation-specific one-time claim/recovery material surfaced through
  a trusted Container Manager GUI channel; hardware/local-presence enrollment;
  external identity service. First-web-visitor/default PIN is not acceptable.
- Trade-offs: GUI claim delivery must work before service ownership, prevent remote
  takeover/concurrent claims and survive DB failure; external identity adds dependency
  and may block cash-only use without that service; hardware assumptions reduce portability.
- Recommendation: named local administrator, approved strong credential verifier,
  one-time installation-bound claim and separately protected recovery codes/material,
  delivered via a proven GUI-only trusted channel. Exact PIN policy/session/recovery
  enrollment and failed-DB verification remain open; never plaintext PIN fallback.
- Resolve: **RL-07**, owner/security review; recoverability implemented/rehearsed RL-09/11.

### PO-ADR-02 — durable encryption and key hierarchy

- Options: OS/NAS keystore; envelope encryption with per-installation master key
  protected separately from encrypted settings; external secret manager.
- Trade-offs: NAS keystore support/containers/portability uncertain; local master key
  alone cannot protect against host compromise; external manager adds availability/
  provisioning burden. Storing key beside ciphertext in an ordinary DB is inadequate.
- Recommendation: established authenticated encryption/envelope design with scoped
  server-only access, versioned key IDs and independent protected recovery wrapping;
  evaluate host-backed protection where available. Distinguish provider-secret keys,
  backup public recipient and recovery private keys. No new bespoke crypto.
- Resolve: **RL-07** security prerequisite, RL-08 provider/RL-09 backup integration.

### PO-ADR-03 — secrets restored to new NAS hardware

- Options: recovery-key-wrapped portable secret export; manual credential re-entry/
  provider rotation; hardware-bound key export through trusted keystore.
- Trade-offs: portable escrow aids disaster recovery but theft risk; re-entry can
  strand old provider reconciliation; hardware binding may make NAS loss unrecoverable.
- Recommendation: independent encrypted backups plus separately protected recovery
  material and explicit new-installation rebinding; retain old identities/key versions,
  start integrations off until reconciliation/reverification. Re-entry is a documented
  fallback, not a substitute for lost financial/provider identity recovery.
- Resolve: design **RL-07**, acceptance **RL-09**, actual loss journey **RL-11**.

### PO-ADR-04 — safe settings migration

- Options: settings embedded in versioned app DB; separate versioned settings/secret
  store; hybrid bootstrap metadata outside DB with operational values inside.
- Trade-offs: single DB simplifies atomic audit but cannot serve broken-DB recovery;
  multiple stores need crash-safe consistency, lock/backup boundaries and versions.
- Recommendation: minimal DB-independent bootstrap/recovery metadata, typed operational
  settings bound to app migration ledger and explicit encrypted secret references;
  select exact layout only after atomicity/recovery review. No financial history rewrite
  or silent defaulting of failed settings migrations.
- Resolve: **RL-07**, compatible backup format evolution **RL-09**.

### PO-ADR-05 — ENV versus GUI precedence during transition

- Options: ENV always wins; explicit one-time import then GUI authority; explicit
  locked infrastructure overrides with conflicts shown.
- Trade-offs: ENV wins frustrates routine GUI use; silent import/empty fallback can
  change merchant/key on restart; overrides need ownership/version tracking.
- Recommendation: previewed explicitly authorized one-time import for operational
  values, GUI source/revision thereafter; documented narrowly locked infrastructure
  overrides. Define blank/clear/missing behavior, import secrecy, crash rollback and
  restart drift rejection; preserve original configuration for unresolved operations.
- Resolve: **RL-07**, SumUp transition **RL-08**; not approved automatic import.

### PO-ADR-06 — payment integration access control and endpoint trust

- Options: extend existing local admin PIN with fresh scoped grants; named roles/
  stronger sessions; external identity provider. Endpoint policy: official fixed host
  only, reviewed allowlist, or separately approved nonproduction sandbox override.
- Trade-offs: small auth change preserves compatibility but browser-held PIN is not
  fresh proof; new roles add migration/recovery cost; external identity dependency.
  Arbitrary endpoint flexibility risks credential exfiltration/SSRF/redirect/DNS attacks.
- Recommendation: server-verified action/revision-bound fresh PIN grant and explicit
  least-privilege admin actions; no inherited member/agent financial administration.
  Official HTTPS default, narrowly reviewed advanced allowlist/no private targets or
  cross-origin credential forwarding. Resolve exact auth/CSRF/replay/expiry policy.
- Resolve: foundation **RL-07**, payment/endpoint **RL-08**; OQ-01 agent authority separate.

### PO-ADR-07 — active/UNKNOWN operations during configuration change

- Options: block all material changes until reconciliation; freeze per-operation
  config and allow new revision with retained access; emergency disable/revoke with
  intervention-only reconciliation path.
- Trade-offs: strict block can impede emergency rotation; concurrent revisions need
  durable identity/credential lifetime and terminal ownership; revoked keys may prevent
  API verification. Local timeout/cancel/expiry cannot clear a provider hold.
- Recommendation: block unsafe material changes, allow stopping new creation without
  erasing old operations; immutable operation config identity and explicit authorized
  emergency-revocation/reconciliation path. Serialize with checkout commits, keep
  old references and minimum restricted access as policy allows; no silent overwrite.
- Resolve: **RL-08** before dynamic settings/acceptance; backup recovery **RL-09**.

### PO-ADR-08 — acceptance transaction classification and policy

- Options: isolated test records plus separate reconciled funds/fees account;
  classified entries in a shared ledger with strict revenue exclusion; provider-only
  receipts (insufficient durable local audit).
- Trade-offs: isolation prevents debt/revenue pollution but still needs money/fee
  accounting/export/recovery; shared ledger risks accidental beverage totals. Provider
  final cancellation semantics/evidence and test freshness may be account/API-specific.
- Recommendation: isolated durable acceptance model with immutable request/config and
  append-only provider reconciliation, separate accounting of funds/fees. No automatic
  refund. Verify provider limits/identity/cancellation contracts and define mandatory
  tests, evidence validity/expiry, material-change reacceptance and activation policy;
  UNKNOWN can pass timeout safety but remains an activation blocker.
- Resolve: **RL-08**, owner/accounting/security review before schema/runtime changes.

### PO-ADR-09 — internal maintenance/recovery execution boundary

- Options: one service with mutually exclusive normal/maintenance supervisor modes;
  short-lived isolated recovery process under narrow control; separate recovery service
  only if required to prove isolation.
- Trade-offs: one service simplifies deployment but must reliably stop every writer
  and persist progress independently of DB; separate process/service adds permissions/
  authentication/mount coordination. SQLite lock alone cannot quiesce file/mail work.
- Recommendation: prefer one service with proven process/writer isolation and durable
  independent control journal; require explicit safety justification if inadequate.
  Reuse EF-08 verify/new-root restore, no web shell/arbitrary path/active DB overwrite.
- Resolve: boundary design **RL-07**, orchestration **RL-09**; update reuse **RL-10**.

### PO-ADR-10 — browser recovery when DB/application cannot start

- Options: DB-independent recovery surface in trusted image; GUI-started exact
  recovery-capable image/project on fresh volume; host-vendor recovery integration.
- Trade-offs: same image can share failure cause; separate image/project requires
  provenance and GUI-only credential/key/state selection; vendor plugin reduces
  portability. Main-DB PIN/session cannot be the sole recovery authority.
- Recommendation: minimal DB-independent protected surface plus independently
  retained exact recovery-capable image and Container Manager GUI restart/new-project
  path; authenticated uploads/key import, fixed roots and controlled state selection.
  Prove ordinary-admin steps before selecting implementation, not assumed SSH fallback.
- Resolve: bootstrap design **RL-07**, complete journey **RL-09**, hardware **RL-11**.

### PO-ADR-11 — publication/versioning/image provenance

- Options: promote exact tested image to authenticated digest with release receipt;
  reproducible separately verified rebuild; continued archive-only distribution.
- Trade-offs: promotion needs registry access/review/channel/support/retention policy;
  rebuild is not byte identity without proof; archive workflow burdens ordinary setup.
- Recommendation: owner-approved version/channel/support policy and exact tested-artifact
  promotion with digest/source/platform/schema/CI/provenance receipt, independently
  retained images. Runtime ENV labels alone are not authenticated image identity.
  Publication permission/reviewers remain separate; no release/registry action here.
- Resolve: install identity/distribution prerequisites **RL-07** (with OQ-05/07),
  authenticated update metadata **RL-10**, real acquisition **RL-11**.

### PO-ADR-12 — limited-privilege update orchestration

- Options: app produces guided approved plan, operator executes via Container Manager
  GUI; restricted external one-installation executor; narrowly scoped vendor API/plugin.
- Trade-offs: GUI handoff is safe/simple but not fully one-click; executor adds host
  trust/authentication/replay/progress recovery; vendor API availability uncertain.
  Unrestricted Docker socket/privileged application is excluded.
- Recommendation: GUI-led readiness/approval with Container Manager handoff initially;
  evaluate bounded authenticated executor only with independently reviewed authority
  (fixed installation/actions/exact digest/one-time grant/no commands or arbitrary mounts).
  No general host administration; readiness must not grant install permission.
- Resolve: **RL-10**, validated GUI-only maintenance acceptance **RL-11**.

### PO-ADR-13 — HTTPS/TLS for PWA and safe administration

- Options: DSM reverse proxy/trusted certificate; private CA with GUI trust enrollment;
  restricted VPN plus trusted HTTPS; bundled TLS termination with reviewed lifecycle.
- Trade-offs: trusted domain/certificate renewal needs infrastructure; private CA
  device trust can confuse operators; VPN alone does not make HTTP PWA secure;
  bundled TLS adds keys/ports/renewal complexity.
- Recommendation: private LAN/VPN + trusted HTTPS through host GUI, no public exposure
  requirement; clear browser readiness checks/device trust/renewal guidance. HTTP
  remote LAN is not installed-PWA/admin-secret acceptance. Define secure first-claim
  transport and minimal safe bootstrap exposure before credentials are entered.
- Resolve: design **RL-07**, verification **RL-11**; not authorization for NAS/TLS changes.

### PO-ADR-14 — independent/offsite backup and immutable retention

- Options: GUI-guided encrypted download to independent storage; narrow authenticated
  remote replica adapter; NAS/storage-vendor snapshots/object lock under separate authority.
- Trade-offs: manual download risks missed copies; adapters add credentials/quotas/
  transport; same-NAS snapshots do not cover NAS loss. Private permissions are not WORM.
- Recommendation: reuse EF-08b/c, explicit independent copy/full verification/key-image
  escrow and timed recovery; bounded GUI retention only for verified owned copies
  with independently restorable survivors. Protect immutable/offsite metadata under
  separate authority and owner-selected retention/RPO/RTO; no audit-history purge.
- Resolve: preferences/key preparedness **RL-07**, recovery/retention **RL-09**,
  actual geography/immutability/operator evidence **RL-11**; OQ-03 remains separate.

## Product Owner functional override — 2026-12-13

Verified baseline is merged PR #17/main `ee87a97f60f1ffd7aa273661b9e017e064b9bce4`;
PR #16 is closed as superseded. Functional RL-07b and RL-08/12–15 are authorized,
including commits/pushes/PR preparation, not merge/live operations/deployment.
RL-07a/comprehensive RL-07b UX and dedicated RL-09/10 GUIs are deferred. Minimal
existing-UI access needs no design prerequisite. Future RL-11 excludes these deferred
GUI prerequisites without weakening mandatory financial/restart/migration/recovery
safety or claiming final acceptance. Resolve only affected PO-ADRs just in time.
No new accounting, tax, refund, credit-allocation or retention policy is inferred.
Parallel tracks require isolated state and sole ownership of each shared mutable file;
the coordinator serializes migration order, settlement interfaces and integration.

## Confirmed decisions

RL-06 (owner-authorized isolated test delivery, not production): DP-025 ready gate
`rl-06-contract.md`. Distribute the tested exact-checkout local AMD64 image
through non-publishing Actions archive; no registry/stable/timer change. New test
Compose uses internal network, explicitly isolated state, non-root test-owner UID/
GID, strong test PIN and one-time synthetic v2 initialization; no automatic seeding
or update. Reuse EF-08b/c full recovery and exact-image isolated compatibility gates.
Same-schema compatibility needs evidence/approval, not age/name inference; failed
state and post-backup financial activity must be preserved. Actual NAS/HTTPS/devices/
offsite/operator acceptance stays pending. At the original RL-06 delivery checkpoint,
PR #11 had to remain OPEN/UNMERGED; it was subsequently merged. That historical
restriction does not reopen the PR or authorize NAS/production operations; preserve
the original artifact and scoped acceptance boundary in STATUS and the RL-06 contract.

| ID | Decision / evidence | Consequence |
| --- | --- | --- |
| D-01 | Retain FastAPI/direct sqlite3/WAL/vanilla PWA and authoritative served legacy handlers (owner foundation scope; ARCHITECTURE.md EF-ADR-001) | No architectural transplant; parity tests precede one-seam migrations |
| D-02 | Preserve immediate round approval/charge as observed API contract (`legacy_main.create_round_request`; existing and HTTP tests) | Correct operating-agent docs; do not silently add approvals/change debt rules |
| D-03 | Independent branch was created from verified `fb08128`; owner subsequently merged PR #1 as `052c2bb` and authorized integration | Merge verified main into foundation before delivery, preserve history/work |
| D-04 | PR/main checks never publish; explicit approved main dispatch separates verified image publication | Keep stable/latest naming and deployment compatibility; no dispatch/deploy in this assignment |
| D-05 | Mandatory Ruff/syntax/unittest/browser/security/container gates, mechanical format debt isolated | No ignores to hide meaningful errors; local/CI/manual evidence labeled separately |
| D-06 | Owner approves PR #2 merge only after final pushed-HEAD checks, then main-CI/tree verification | Mark ready, use normal reviewed integration without bypass; no release/publication/deployment |
| D-07 | Next intended session is database backup, restore and data integrity | Prepare bounded EF-08 recovery handoff only; implement nothing from it during finalization |
| D-08 | Owner approved bounded EF-08a implementation on 2026-11-23 | Full SQLite plus unchanged CSV in atomic bundles; new-target-only restore; count retention opt-in (minimum two); no production/deployment/mail redesign |
| D-09 | EF-08b uses explicit all-writer maintenance quiescence, observed change checks and a distinct application bundle contract | No online/DB-lock-only consistency claim; preserve event CSV→PDF→SMTP→commit behavior; exact artifact relocation only, no side-effect redesign |
| D-10 | Application recovery core is filesystem/one-shot CLI only, atomic no-replace publication on Linux/Windows; no new retention | Scheduling/transport/encryption/independent copies remain operator-controlled; unsupported publication semantics fail closed; no production adoption |
| D-11 | EF-08c optional encrypted filesystem replicas use established external age and standard tar, unchanged EF-08b bundle inside; PR #5 correction makes producer public-key-only | v2 marker means encrypted transfer only; separate private-key full verification, explicit trusted independent/offsite receipts; combined verification opt-in, no immutable/geography proof |
| D-12 | Complete installation-loss rehearsal removes only owned synthetic source storage, preserves compatible image/key escrow independently and gates network-disabled startup on explicit synthetic reconciliation | Synthetic RPO/RTO reported separately from operational guarantees; Windows EF-08a rename issue remains a separate reliability follow-up |
| D-13 | RL-01 preflight is standalone, explicit isolated EF-08b bundle only, exact identities/schema/installation/config and trusted key/compatibility evidence; unknown non-success | No live-state/default discovery, migrations, deployment or automatic rollback; readiness approves rehearsal only. Existing startup/deployment defaults preserved. |
| D-14 | RL-01 characterizes existing partial DDL and repeatable purchase-cost backfills without rewriting migrations; digest/version evidence remains nullable until actually available | Synthetic fixtures are not authentic release evidence. Versioned migrations/pre-write gate and tested-image promotion require separate RL-02/release decisions. |

## Unresolved decisions (not implementation authorization)

**D-17 RL-05 owner decision (2026-11-24):** normal consumption reports use actual net
consumption after approved erroneous-booking corrections, original-period attribution
and separate immutable originals/correction audit. Negative admin identity/purpose
mandatory, explicit correction-only pay success; no unkeyed retry guarantee. Addendum:
round cancellation is coordinated, stable unit/deduction provenance and exact once-only
compensation; paid/closed/unknown/legacy ambiguity fail closed, no provider refund,
inventory return or reopened settled debt. Actual additive v2 authorized only synthetic
implementation; no extra historic fingerprint/production migration/merge approval.
OQ-06 remains open for other policies/adoption/historical gaps; FH-05 remains open.

**RL-04 D-16 (2026-11-24):** owner approves routine historical snapshot preservation
only, including zero/nonzero/unusual round snapshots; missing defaults initialize,
existing default zero master is retained. Admin edits and startup do not infer past
costs. Paid reports read present stored profit including zero; operational formulas
stay unchanged. FH-04 characterization only: signed correction-detail semantics are
not unambiguous. No historical repair/reconstruction/inferred-cost storage/additional
adoption/v2/production operations. This supersedes RL-03 NOT-approved wording below
only for this bounded authorization. **OQ-06 remains OPEN** for separate questions;
FH-04/05 and EF-08a Windows WinError 5 remain unresolved. See rl-04-contract and
correction-audit-contract for exact boundaries.

RL-03 integration (2026-11-24): owner completed independent PR #8 evidence review
and explicitly approved guarded merge of reviewed `0b43f379...`; merged
`9d09015b2d83d652d88b283ef9f5ab45050128bf`, exact reviewed tree preserved.
**OQ-06 remains OPEN.** This approval accepts the evidence package only, **not**
snapshot rewrite prevention, accounting/reporting policy, inferred-cost storage,
append-only corrections, historical repair, new migrations/schema allowlists or
production rollout. FH-01..FH-06 and severities remain open; preserve-original
recommendation below stays **PROPOSED/NOT APPROVED**. No next work package authorized.

RL-03 proposal (2026-11-23), **not approved**: [financial-history decision record](financial-history-policy.md)
compares A exact originals, B separate provenance-labelled inference, C controlled
corrections. Recommend A preservation invariant plus separately authorized B;
defer C, prefer additive corrections if required. Existing legacy startup **and served
item-update API** overwrite historical zeros/cost/profit; versioned startup does not
protect the API. No accounting/migration/adoption implementation here. Source-only
inventory finds eight fresh schemas and an ALTER-fee variant, **no authenticated
historical DB/release image**; no support widened. OQ-06 remains owner-pending.

RL-02 D-15 (2026-11-23): implement smaller opt-in baseline contract rather than
mandatory historical migrations. Fresh explicit initialization and exact-current
metadata-only adoption → v1, DELETE journal mode, no repeated existing financial/
default normalization, transactional ledger, no automatic WAL recovery. Default
legacy remains unchanged. Rollout must be separately reviewed. OQ-06's ledger seam
is implemented, but authentic historical support, adoption breadth, legitimate-zero/
round-cost/prototype-history policy and production adoption remain **unresolved**.
No new accounting interpretation is authorized by implementation/test success.

- **OQ-01 — agent financial authority:** Should token-operating agents immediately
  charge rounds or require a separate consent/role? Current behavior is confirmed
  but can incur debt. Owner must decide; EF-05, not this foundation.
- **OQ-02 — uncertain SMTP side effects:** What retry/reconciliation policy is
  acceptable when files/mail precede DB closure? No exactly-once claim; avoid blind
  retries or duplicate invoices. EF-08 needs explicit acceptance.
- **OQ-03 — recovery scope:** What retention/export verification is required for
  all operational tables and separate event files? Synthetic rehearsal first;
  production recovery remains independently authorized.
- **OQ-04 — legacy module ownership:** Which one seam should migrate first after
  parity coverage? Extracted helpers are not automatically runtime equivalents.
- **OQ-05 — release protection:** Owner must configure required reviewers for
  `production-images` and select merge-required checks. No settings change or
  production release is authorized by this PR.
- **OQ-06 — financial preservation and adoption breadth:** RL-02 opt-in ledger/
  transaction gate is integrated. Remaining owner choice: original zero/nonzero/
  round snapshots, explicit unknown/inference provenance, corrections/report basis,
  authentic historical sources and exact supported adoption paths. RL-03 supplies
  evidence/options, not approval. Image downgrade on newer state is not safe rollback.
- **OQ-07 — product release identity:** Choose human version/channel/support policy,
  authenticated historical fixtures and exact tested-artifact promotion/provenance/
  digest receipt. Current mutable base/dependencies and separate publish rebuild
  do not prove reproducibility; no registry publication is authorized in RL-01.

Unresolved entries stay visible; they do not block adding the non-invasive
foundation or become inferred requirements just because they appear here.
