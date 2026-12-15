# Product operability specification — owner-approved target

Owner-approved targets with explicit catalog lifecycle; acceptance remains pending.
Current implementation/evidence and session boundaries are in [STATUS](STATUS.md);
priorities, deferred comprehensive design/operational GUIs and package gates are in
[ROADMAP](ROADMAP.md). Deferral does not waive technical financial/recovery safety.
The rejected mockup supplies no acceptance evidence. Resolve affected choices just
in time; open recommendations are not selected architecture or authorization.

## Authority and reading map

The binding goal is **Paste Compose → Start → Open Browser → Complete Setup →
Operate Drink-POS**. An ordinary association administrator must install, configure,
maintain and recover the product without SSH, CLI commands, manual SQLite editing
or developer assistance. Technical runbooks remain useful for maintainers, not a
prerequisite for routine use. Prefer concise, guided German workflows with explicit
states and actionable messages; preserve EUR and decimal-comma presentation.

This is the focused acceptance specification for DP-026–DP-046. The authoritative
catalog is [requirements.json](requirements.json); context is
[REQUIREMENTS.md](REQUIREMENTS.md), architecture boundaries are
[ARCHITECTURE.md](ARCHITECTURE.md), binding decisions and **unapproved options**
are in [DECISIONS.md](DECISIONS.md), sequencing/gates in
[ROADMAP.md](ROADMAP.md). A requirement approval is not
approval of a recommended technical solution or permission to implement/deploy it.

## Inspected implementation versus target

Source inspection only; no running NAS, financial database or provider was accessed.
The served seam is `app/main.py → app/application.py → app/routes/registry.py →
app/legacy_main.py`; independent prototype routers/services are not substitutes.

| Surface at the inspected baseline | Implemented evidence and limits | Future delta |
| --- | --- | --- |
| Installation | `compose.yaml` / `compose.synology.yaml`: app plus Friday DB-backup service, ENV settings, mutable stable pulls. `Dockerfile` owns code; only data mounted. | One simple safe bootstrap project; no manual operational ENV maintenance. Existing templates are not the new product experience. |
| RL-06 test delivery | `compose.synology.test.yaml`, `app/synology_test.py`, exact tested AMD64 archive, isolated internal network, explicit synthetic v2 initializer and CLI recovery/preflight. | Preserve these artifacts unchanged. Their safety-focused CLI procedure is valid test tooling, not the final administrator journey. DSM/device acceptance is pending. |
| Administrator | `app/core/security.py`, served settings update/login and `app/admin.html`: PIN checks, production default/placeholder rejection, in-memory login limit; stored `admin_pin` TEXT and browser-held PIN. | Strong identity/credential bootstrap, action-specific fresh authorization and independent recovery authority. Existing checks do not establish this stronger model. |
| Settings | General settings, invoice settings and SMTP GUI exist via served `/api/admin/settings/update`, `/api/admin/invoice-settings/update`, `/api/admin/mail-settings/update`. SMTP uses DB values with per-field ENV fallback. | Versioned secure settings foundation; do not duplicate the existing invoice/SMTP interfaces. SMTP password currently stored as TEXT, not encrypted credential persistence. |
| SumUp configuration | `sumup_payment_settings` / `sumup_config_from_settings` read all nine payment values from ENV. Admin page states ENV configuration and offers status, not editable provider settings. | Dedicated secure GUI with draft/verification/activation and configuration identities. |
| Reader APIs | PIN-protected `/api/admin/sumup/readers`, `/api/admin/sumup/pair-reader`, `/api/admin/sumup/status`; service supports list/pair/status/checkout/terminate/transaction polling. Pair response does not persist selected reader. | GUI discovery/pairing, independent diagnostics and safe reader replacement. Existing status route returns provider data, not a complete readiness assessment. |
| Gating | `require_self_payment_available` rejects disabled/incomplete creation; public config separates enabled/configured/available. Normal-list member panel uses enabled, cashier buttons can remain visible disabled; kassa rounding controls depend on amount/selection. Admin labels completeness as “SumUp bereit”. | Complete UI/backend activation gating; completeness must never mean terminal readiness. |
| Fake provider | `test_card_payment_mode` rejects fake/test providers in production even with the allow-test flag; served regression evidence is recorded for partial DP-033. | Preserve this fail-closed guard. Full activation/UI/backend gating and PO-V08 acceptance remain pending. |
| Payment records | `self_payment_sessions` stores durable client ID, amount/currency/revision/provider reference, status and raw results. Once-only creation by client ID and settlement transaction exist; known mismatches leave debt open. | Immutable configuration/merchant/reader binding, stricter exact success evidence and isolated acceptance records; no claim the current session model meets these new requirements. |
| Uncertainty | Existing statuses include CREATED/SENT_TO_READER/PENDING/PAID/FAILED/CANCELLED/TIMEOUT/UNKNOWN/EXPIRED. Local cancel is recorded before terminate acknowledgement; late success can still settle. Poll deadline returns TIMEOUT; old active states expire locally. | Cancellation/expiry/deadline cannot establish a definitive provider failure; unresolved identities and holds survive until reconciliation. Missing amount/currency fallback in current success handling is not the future exact-evidence contract. |
| Backup/recovery | EF-08a SQLite/CSV bundles and EF-08b whole DB/events/messages/config bundles; EF-08c external-age encrypted replicas and independent verification; all standalone tools. Admin CSV exports are not a whole-application restore GUI. | Orchestrated GUI over these contracts, independent DB-unavailable recovery and protected secret/key recovery. Age is currently external, not embedded in image. |
| Updates | `app/core/build.py`, `/api/config`, admin build labels, offline release identity/preflight and synthetic rehearsals. Runtime image-ref ENV is an assertion, not authenticated installed digest. Podman updaters pull/recreate/prune without the full safety protocol. | Readiness/identity center plus restricted execution boundary; no existing safe one-click updater claimed. |

Prior contracts remain authoritative for their implemented scope:
[release safety](release-safety.md), [migration safety](migration-safety.md),
[EF-08a](recovery.md), [EF-08b](application-recovery.md),
[EF-08c](disaster-recovery.md), [RL-06](rl-06-contract.md),
[existing SumUp usage](self-payment-sumup.md). Historical descriptions in those
documents are dated evidence, not instructions to restore former defects.

## DP-026 — simple safe installation and routine operability

### PO-V01 — planned acceptance: installation

- A first-time association administrator uses DSM Container Manager **Project →
  Create**, one understandable Compose YAML, starts the service, opens the browser
  and finishes setup. No SSH, shell, `.env` file, SQLite editor or developer step.
- Require only unavoidable infrastructure inputs: trusted exact image/platform,
  port/exposure and persistent volume/location/access. Prefer fixed safe defaults
  and one application service; justify an extra service only for a demonstrated
  safety-critical isolation need. No privileged container or Docker socket by default.
- Data survives image replacement and container restart; no host application-code
  mount, automatic reseed, shared default PIN or production activation on mere start.
- Verify image identity/version rather than trusting mutable names. Other
  Docker-compatible self-hosting uses the same product contract; DSM is principal.
- Ordinary ongoing configuration, backup, recovery and maintenance use guided GUIs,
  not YAML/ENV/DB/Docker editing. Infrastructure replacement may use Container
  Manager GUI; a running app cannot change every Docker-level setting.

## DP-027 — first-run setup and safe bootstrap

### PO-V02 — planned acceptance: setup

Wizard steps: installation/association identity; initial named administrator and
strong credential/PIN; language (German default) and IANA timezone; currency (EUR
default and initially supported) and financial defaults; basic display/booking
settings; intentional initial members/items/data; backup/recovery preparedness;
optional SumUp; optional SMTP; final review and explicit operational activation.

- Show defaults and consequences before saving. No hard-coded association identity
  or demo members silently become production data. Resume interrupted steps without
  duplicate creation or losing the administrator's draft; reject conflicting setup.
- Until ownership is securely claimed, normal production and sensitive APIs remain
  unavailable. Claiming bootstrap is not “first visitor owns it”: PO-ADR-01 must
  establish installation-specific proof, concurrency protection and credential
  recovery without SSH or a public default secret. Credentials use an approved
  strong verifier, never casual plaintext PIN storage; lost credentials have a
  separately protected recovery path.
- Skipped or incomplete SumUp/SMTP never blocks cash-only use after core setup.
  Explicitly state that mail and card operations remain off. Validate timezone,
  currency/support and financial defaults without relabeling historical records.
- The wizard uses reviewed versioned initialization/migrations and exact compatibility
  checks. Existing/unknown/corrupt/future/WAL state cannot be treated as fresh or
  reset to get through setup. Migration permissions are scoped and revoked after use.
- Bootstrap and recovery must start a protected browser surface even if the main DB
  cannot open. The independent authentication/state/execution design is a blocking
  RL-07 choice, not an implemented guarantee (PO-ADR-01/09/10).

## DP-028 — visible configuration, activation and intervention states

### PO-V03 — planned acceptance: state matrix

Represent these states independently for core setup and each integration:

| State | Required meaning / next action |
| --- | --- |
| Not configured | Missing required values; guided setup available, integration off. |
| Partially configured | Draft incomplete; identify missing fields; no readiness inference. |
| Configured but unverified | Valid persisted values, no sufficient current verification/acceptance; off. |
| Operational and explicitly activated | Required policy met for exact configuration; administrator approved activation. |
| Degraded or unavailable | Previously configured/activated but current communication, terminal or storage evidence inadequate; state why and block unsafe operations. |
| Intervention required | Unresolved payment, failed migration/restore/update, key loss or contradictory evidence; preserve evidence and guide reconciliation. |

Persistence completeness, activation permission, freshness of diagnostics and current
capability are distinct. Missing/stale/unsupported diagnostic evidence cannot be ready.
Offline or busy terminal is explicitly unavailable for a new checkout. Cash can remain
usable during integration failures **only** if core/financial holds allow it; never
use cash as an override for an unresolved payment on the same debt.

## DP-029 — GUI-managed operational settings and transition

### PO-V04 — planned acceptance: settings inventory and precedence

A/B describe placement; C/D are additional protection classes, not alternatives.

| Class | Setting candidates / boundary |
| --- | --- |
| A — bootstrap/infrastructure outside GUI | Image acquisition/exact identity/platform, container port/bind, persistent volume/host permissions, network/firewall/reverse proxy/TLS trust, host limits and restricted executor installation. Build identity and DB/migration paths are diagnostic/internal authority, not editable business settings. Infrastructure uses Container Manager/host GUIs; no promise of web-app control of host settings. |
| B — normal operational GUI | Association/app identity, supported language/timezone/currency/defaults, member/item initialization, display settings, invoicing, SMTP, payment provider, reader, timeout/affiliate options, backup schedule/preferences, supported retention, optional integration activation, bounded maintenance options. Existing invoice/SMTP settings are reused. No arbitrary path or command input. |
| C — fresh administrator authorization | All payment changes (including disable/activation, endpoint, merchant/reader, timeout/currency, affiliates, keys), admin identity/credential/recovery changes, SMTP credentials/delivery destination, bank/invoice identity, backup export/restore, retention deletion, key/escrow changes and update approval. Harmless display settings need normal authorization. |
| D — protected server secrets | SumUp API/affiliate keys, SMTP passwords, agent tokens, private encryption/recovery keys and any later integration credential. Admin credential verifiers are protected authentication data, not exportable secret settings. |

Transition inventory: `DRINK_POS_IMAGE`/`DRINK_POS_IMAGE_REF`/`APP_BUILD_*`, container
ports/mounts/network/UID/GID, `DRINK_POS_ENV`, DB/messages/backup root paths and
migration mode/permissions remain A/internal deployment authority, not GUI-editable
arbitrary paths or bypass switches. `DRINK_POS_PIN` bootstrap becomes the secure
enrollment/credential flow (C; no continuing ENV PIN management). `DRINK_POS_AGENT_TOKEN`
is a B/C/D optional-integration candidate with unchanged narrow authority pending
separate review. All nine SumUp values below are B/C (keys D). Existing
`DRINK_POS_SMTP_*` values become B/C/D as applicable, reusing invoice/SMTP settings
and replacing unsafe per-field secret fallback deliberately. `DRINK_POS_BACKUP_KEEP`
and current Friday scheduler/timezone become bounded B/C preferences under the
reviewed maintenance/retention contract. Test-only flags and RL-06 isolation markers
are not production GUI switches. External TLS keys/registry/executor credentials
stay in their independently managed infrastructure trust boundary.

- Review every current ENV/YAML operational setting as a migration candidate; document
  each exception. Host `TZ` is infrastructure today; intended application timezone
  becomes operational only after consistent timestamps/schedules/report boundaries
  are defined. Currency choices beyond EUR require separate financial approval, not
  a relabel of existing amounts. Retention cannot remove immutable financial audit.
- Use typed, validated, versioned settings with installation/config revision, source
  and effective value. Atomic changes include secret references and redacted audit;
  stale concurrent edits fail rather than overwrite. Failed validation leaves prior
  effective settings intact. Restart-required items are explicit, never silently ignored.
- ENV→GUI precedence/import is **unresolved** (PO-ADR-04/05). Preview effective
  sources/conflicts, explicitly approve import, protect existing secrets and active
  provider operations; a blank GUI secret is keep, not implicit erase/fallback.
  Restart/update/restore cannot silently select different payment credentials.

## DP-030 — protected credentials, persistence and recovery

### PO-V05 — planned acceptance: secret lifecycle

- Use reviewed established cryptography/credential storage, server-only decryption
  and least privilege. Do not put API keys/passwords in plaintext `settings` TEXT or
  embed the decrypting key in the same ordinary settings/backup payload. Define key
  hierarchy, installation binding, key IDs and independent protected recovery material
  before persistence implementation (PO-ADR-02/03).
- Stored secrets are write-only in GUIs: set/not-set/masked state, replacement and
  explicit deletion, never read-back. Never expose stored provider credentials in
  ordinary API responses, JavaScript, browser persistence/state, logs, CSV or evidence
  receipts. A newly entered secret may transit a dedicated HTTPS input/request only;
  no echo, caching, local/session storage or analytics. Minimize its input lifetime.
- Redact error/provider data with an allowlist, not raw credential-bearing responses;
  audit actor/time/config ID/changed field names and non-secret identifiers, not
  secret values or low-entropy secret hashes. Credentials must not enter source/docs.
- Encrypted export/backup, independent key escrow, new-NAS restore/rebinding, rotation,
  revocation and loss reporting must be designed and rehearsed. Preserve old key
  versions needed to decrypt retained backups; key rotation must not strand them.
- Missing/wrong/revoked keys cannot silently yield empty/default/live credentials.
  Restore starts integrations disabled/unverified until recovery and reconciliation
  are approved. Plaintext legacy SMTP/PIN data are a controlled migration risk; do
  not redact/rewrite original recovery bundles or claim they were already encrypted.

## DP-031 — fresh sensitive-action authorization and configuration holds

### PO-V06 — planned acceptance: fresh authorization

Every sensitive payment configuration change requires **fresh server-side admin
PIN verification**, explicit confirmation and prominent warnings. Existing login
or a browser-reused PIN/session alone is insufficient. Verification is action- and
configuration-revision-bound, short-lived, non-replayable, rate-limited and invalid
after credential/config change; missing/wrong/expired/reused authorization rejects
before any mutation/provider call. Exact protocol/expiry is an RL-07/08 decision.
Apply CSRF/origin protections, online-only access and least privilege; member,
cashier and token-agent access cannot change provider administration implicitly.

Warn that wrong settings may disable card payments, prevent terminal access, fail
new checkouts, interrupt ongoing work, make results uncertain and require manual
reconciliation. Show affected configuration and unresolved operations before approval.
Audit successful and rejected sensitive changes without secrets.

Serialize settings commits against checkout creation/active tests and maintenance.
Reject unsafe changes while active **or unresolved** provider work exists, including
local TIMEOUT/CANCELLED/EXPIRED without definitive provider evidence. Disabling may
stop **new** work but cannot discard reconciliation capability/old configuration.
No silent overwrite of merchant/reader/checkout identities; PO-ADR-07 resolves the
exception/hold policy and concurrency proof. Key rotation/reader replacement:
drain new work → inventory/reconcile old operations → retain required restricted
old identity/access → verify replacement → rerun affected acceptance → explicit
activation. If immediate credential revocation is necessary, retain metadata and
intervention state; never mark unknown debt paid/failed to unblock a change.

## DP-032 — SumUp settings, discovery and endpoint protection

### PO-V07 — planned acceptance: SumUp administration

Target navigation: **Administration → Settings → Card Payments → SumUp**
(localized German UI; this is not a claim those menus currently exist).

| Compatibility name | GUI intent / default |
| --- | --- |
| `PAYMENT_PROVIDER` | Disabled/cash-only default; explicitly select SumUp; production never selects fake/test. |
| `SUMUP_API_BASE` | Official `https://api.sumup.com`; advanced restricted endpoint policy only. |
| `SUMUP_API_KEY` | Write-only protected credential; no shared default. |
| `SUMUP_MERCHANT_CODE` | Validated merchant identity. |
| `SUMUP_READER_ID` | Discover/select/pair reader where supported; ID is not serial number. |
| `SUMUP_AFFILIATE_KEY` | Optional protected credential when required by provider. |
| `SUMUP_AFFILIATE_APP_ID` | Optional validated affiliate identity; validate required key/app pairing. |
| `SUMUP_CURRENCY` | EUR default/initial supported currency. |
| `SUMUP_TIMEOUT_SECONDS` | 120s default; validated range with provider contract (current parser clamps 30–600s; not proof of provider-accepted limits). |

Do not require ENV edits/restart for ordinary supported payment changes. Show
validation, draft/effective configuration identity, key-set flags, selected merchant/
reader, pairing outcome and exact state. Discovery/pairing may communicate with
provider but must not create a charge. Preserve unresolved identities on replacement.

Advanced endpoint editing is separate from ordinary setup, with fresh authorization,
explicit credential-exfiltration warning and a reviewed allowlist/HTTPS policy.
Prevent localhost/private/metadata endpoints, userinfo, malicious DNS rebinding,
cross-origin redirects or forwarding secrets to unapproved endpoints. Provider test
endpoints cannot be silently used in production. Endpoint permission is not an
arbitrary URL fetcher; unsupported customization fails closed (PO-ADR-06).

## DP-033 — complete card/self-payment feature gating

### PO-V08 — planned acceptance: fail-closed matrix

For unconfigured, partial, unverified, disabled, degraded/unavailable or intervention
states, normal member/list/admin-cashier/kassa card buttons are **not displayed**;
Self-Pay entry links are not advertised and direct page visits cannot start payment.
Hide card fee/rounding controls where no card payment can be used. Keep configuration/
diagnostics in administration visible and explain status there, not via misleading
normal-view “ready” or unexplained silently disabled controls.

All card-creation APIs independently enforce effective activation/current capability,
online access, exact configuration and financial holds. Stale UI/cached PWA/direct
HTTP requests cannot bypass them. Rejection creates **zero provider requests, zero
fake PAID records and no member-debt mutation**. Production rejects fake/test/mock/
demo providers even with a development/test flag accidentally set. Preserve existing
server fee/rounding rules for ordinary supported card payments; changing fees is not
authorized by this package.

Cash remains available for eligible debt without card fees. Historic unresolved
provider work remains readable/reconcilable by authorized admins after disabling;
normal creation gating cannot hide it or charge again. Refresh capability on config/
availability changes, recheck on each create and invalidate stale readiness; no
provider call merely to render hidden normal controls.

## DP-034 — connectivity diagnostics without payment

### PO-V09 — planned acceptance: Test connection

Provide **Test connection** in SumUp administration. Independently report, where
provider API supports it: completeness, authentication, merchant validity, API
communication, reader discovery, pairing, availability and idle/busy state. Give
timestamp/config identity, supported/unsupported/unknown results and actionable
German guidance. A HTTP 2xx is connectivity evidence only, not payment readiness or
transaction success. Missing capability must be explicit, not a fabricated pass.

Sanitize sensitive responses/credentials; no charge, refund or member-debt operation.
Keep diagnostics separate from the explicit live acceptance wizard. Verify official
provider API behavior/permissions/limits in RL-08 before promising unsupported
discovery, cancellation or transaction evidence; none was probed here.

## DP-035 — isolated durable acceptance-test operations

The next bounded implementation is a server-only durable store: isolated operation
identity is persisted before any checkout boundary, observations are append-only,
and unresolved operations remain discoverable across configuration changes/restart.
Synthetic records do not authorize live tests or activation. Store/recovery evidence
does not complete the wizard, terminal-ownership integration or PO-V10 acceptance.

### PO-V10 — planned acceptance: records and replay

Provide a clearly labeled administrator-only **live-terminal payment acceptance
wizard** requiring fresh PIN and separate explicit live-test authorization. Tests
use an isolated acceptance-test record model, **never a member/drink debt** or normal
beverage revenue. Accounting treatment of real test funds/fees remains PO-ADR-08;
separation is not permission to omit them from financial reconciliation.

Persist before creating any checkout: durable unique operation identity/test kind,
installation and immutable config revision, non-secret merchant/reader identity,
amount/currency/timeout and relevant exact request parameters, expected outcome,
start time/operator authorization. Persist provider checkout/transaction references,
observed status/evidence, observation/completion UTC timestamps, reconciliation
state and operator guidance. A local workflow completion timestamp is **not** final
provider completion; record provider-final time separately or unknown.

No secrets in test records/reports. Preserve immutable original request/evidence and
append reconciliations. Reload/restart/replay returns the same operation; conflicts
on same ID/changed parameters reject. A lost checkout response may mean money was
charged: retain UNKNOWN/intervention, block unsafe duplicate creation, no blind
POST retry. Each A/B/C is a new separately identified operation. Resolve provider
identity and stale/recovered-session access before moving on; never discard an
unresolved test to finish the wizard. Serialize terminal ownership with normal
payments; no competing cashier/member checkout during acceptance.

## DP-036 — guided successful, cancellation and timeout tests

### PO-V11 — planned acceptance: live tests A/B/C

All three default to **EUR 1.00**, configurable only within independently verified
provider-accepted limits; no guessed minimum or “free test”. Show money/fees and
potential uncertainty warning **before each** separately authorized checkout.
This documentation assignment authorizes **none** of these tests or credentials.

**A — successful payment:** explicitly authorize/start new transaction; instruct
operator to pay with real card/supported method on terminal; reconcile definitive
SumUp SUCCESSFUL status and **exact amount, currency, merchant and transaction
identity** against immutable request/config. Missing/mismatched evidence is not a
pass. Only verified matching success passes A. No automatic refund; no member debt
change or beverage-revenue entry. Real charged money/provider fees remain visible.

**B — manual cancellation on terminal:** authorize a new checkout, instruct
operator to cancel directly on SumUp terminal, observe/reconcile supported definitive
result and verify no successful payment. Pass only the explicitly documented
provider cancellation contract; terminate request acknowledgement or local CANCELLED
alone is not final proof. Any success is a failed cancellation objective and must
remain reconciled as real money; unresolved result is intervention required.

**C — timeout:** authorize a new checkout, instruct operator not to interact, wait
configured deadline, observe/reconcile provider response and validate application
timeout behavior. A local deadline proves neither failure nor cancellation. If no
definitive result exists, outcome is **UNKNOWN / intervention required**, no paid
debt and no unsafe duplicate attempt. C may pass its **safety objective** for correct
UNKNOWN preservation/holds while remaining unresolved and blocking activation.
Do not fake provider cancellation/success; a late definitive success must be
matched/reconciled even after a timeout/cancel, never lost or blindly charged again.

## DP-037 — final acceptance report and explicit activation

### PO-V12 — planned acceptance: activation policy

Report connectivity, A success, B cancellation and C timeout results separately;
expected/observed outcomes and safety-vs-business objective; all unresolved operations,
provider references, amount/currency/time details, installation/configuration identity,
operator confirmation and final readiness/blocker list. Exported evidence is redacted,
not a secret/config dump. Records survive restart, config disable and backup/restore.

Enable card payments only after the required documented acceptance policy for the
**exact effective configuration** is met, current readiness is adequate, no unresolved
blocker remains and a freshly authorized admin explicitly activates. Defaults are
off. Successful diagnostics alone cannot activate; a passed C safety objective with
UNKNOWN cannot activate. Stale evidence/material config changes invalidate relevant
readiness and require revalidation. RL-08 must resolve policy freshness, which tests
are mandatory and evidence for definitive cancellation/timeouts; no generic skip/
force-green bypass. Owner approval for real tests is independent from PR review.

Owner-approved functional bounds (2026-12-13): initial activation evidence may be
at most 90 days old and must match the exact effective configuration, merchant,
reader and relevant provider identities. Material changes invalidate affected
evidence. Age alone must not interrupt already active operations; availability,
unresolved operations and configuration integrity remain independent safeguards.
Synthetic EUR 1.00 tests are authorized, not live charges. See the bounded functional
decisions in `DECISIONS.md`; persistence and operational acceptance remain separate.

## DP-038 — application backup, controlled restore and DB-unavailable recovery

### PO-V13 — planned acceptance: Backup & Recovery

Target **Administration → Backup & Recovery**: create consistent complete backups,
history with creation/verification/independent-copy/rehearsal status, encrypted
download, upload, integrity/compatibility/source-target version/schema preview,
consequences and post-backup loss window, fresh authorization, controlled restore,
progress/result and preserved old state for rollback/investigation. Download/export
is sensitive even without restoration. No arbitrary filesystem paths/commands.

Reuse EF-08a DB and EF-08b complete application contracts plus EF-08c encrypted
envelope; no incompatible second backup format or silent claim CSV is complete.
Any settings/secret payload extension requires a reviewed versioned compatible
evolution with old-bundle handling. Encryption/key loss handling follows DP-030;
retain independent compatible image/provenance and protected recovery keys.

Planned control flow: **requested → authorized → draining → writes-held →
backup/staging/validation → isolated restored-not-started → verified →
reconciliation-required → activation-approved → operational**. Failure/interruption
transitions to held/intervention, not “restore successful” or auto-resume. Durable
operation journal outside the failing main DB records stage/identity, not secrets.
This is the restore path; backup-only creation instead completes verification/
protected publication and explicitly releases maintenance after its own checks,
without selecting/restoring any state. Diagnostic read-only checks never grant
restore permission. Fresh approval binds backup ID, installation and selected target.

- Stop/drain **all** writers, workers/schedulers, event artifact/mail/payment work,
  imports and client queue acceptance; prove held state before complete backup or
  restore. SQLite-only locks/observed change checks are insufficient orchestration.
- A running DB must never overwrite itself while serving writes. Use isolated
  maintenance execution (PO-ADR-09), restore to a new root via existing verifier,
  verify full tables/ledger/audit/IDs/events/messages/settings, then controlled state
  selection/restart. Preserve original DB/sidecars/files, no silent destructive replace.
- Upload has bounded size/entry/resource limits, safe archive parsing, no traversal/
  links/reparse/commands, private encrypted scratch, exact installation/version/schema
  compatibility and authenticity/integrity checks. Checksums alone are not sender trust.
- Inventory post-backup bookings/payments/provider results/mail/browser IDs. Do not
  silently discard financial activity, auto-replay charges/offline queues, resend
  invoices or rewrite immutable history. Holds and reconciliation require approval.
- If normal DB/app fails, ordinary admin opens a protected recovery browser surface;
  if needed uses Container Manager GUI to start an exact trusted recovery-capable
  image/project with new storage, uploads independent backup and supplies protected
  recovery material, validates/restores and explicitly resumes after reconciliation.
  PO-ADR-10 must deliver this executable GUI-only journey, including authority when
  stored admin verifier is unavailable; no assumed main-DB login or SSH fallback.
- Complete NAS/storage/key loss is not magically recoverable by a GUI: independent
  restorable backups, compatible images and keys must survive. Report missing items
  as unrecoverable/intervention, never reset an installation to conceal loss.

## DP-039 — restricted updates and maintenance

### PO-V14 — planned acceptance: System & Updates

Target **Administration → System & Updates** shows installed human version, exact
application/image identity with evidence trust, candidate availability, compatibility,
DB schema version, backup verification, storage health, failed/pending maintenance
and recovery readiness. Unknown identity/quota/status is unknown, not healthy.
Update discovery uses authenticated metadata; unavailable registry access is explicit.

GUI-led workflow: candidate selected → exact identity/compatibility preview → fresh
admin approval → drain/hold writers → verified current complete/independent backup
and keys → isolated compatibility rehearsal → separately authorized restricted
installation/restart → health/schema/full financial+artifact verification →
reconciliation/approval → release writers. Drift invalidates approval/preflight and
requires a new boundary. Durable progress survives container replacement; failure/
interruption preserves old/failed state and enters intervention, not blind retries.

Readiness is not execution permission. No unrestricted Docker socket, privileged
container, shell/path/Compose injection, general host control or silent pull/prune.
PO-ADR-12 chooses a restricted external executor or Container Manager GUI approval
boundary; bind commands to one installation, approved digest, bounded action and
one-time authorization, authenticated channel/least privilege/replay protection.
An app must not directly replace its own running container under unrestricted trust.

Preserve compatible old image and full state, and all post-backup operations. An
image-only rollback is unsafe across incompatible schemas; use verified separate-root
recovery and human reconciliation when necessary. No unattended update/schedule is
approved. Existing updaters remain unchanged and are not the secure architecture.

## DP-040 — real operator, Synology, mobile and PWA acceptance

### PO-V15 — planned acceptance: operational evidence

2026-12-13 scope override: RL-11 remains future final acceptance. The dedicated
RL-09/10 backup/recovery/update GUI journeys below are deferred and are not
prerequisites for acceptance of the authorized functional subset. Their original
targets remain future deliverables, not waived or completed. Existing operational
workflows, migration/financial/restart safety and applicable recovery evidence
remain mandatory for new functionality.

RL-11 measures a nondeveloper administrator's GUI-only installation/setup/configuration,
backup, application-DB-unavailable recovery, new-hardware/key/image retrieval and
update/failure/reconciliation journeys. Record assistance/errors/time separately;
any mandatory SSH/CLI/manual DB or developer step fails the product journey. Use
synthetic financial data; operator-approved real integration tests require separate
explicit authorization/accounts. No real acceptance was performed by this package.

Verify actual DSM/Container Manager/volume permissions/security, nonprivileged
execution, HTTPS trust and private LAN/VPN access, supported desktop/tablet/mobile
portrait/landscape/touch/accessibility, installed-PWA upgrade/cache/ordinary-only
offline recovery, gating under stale clients and new states. Include net-correction/
round cancellation before/after deductions, overlap and paid/closed/settled/UNKNOWN/
unattributed blocks; cash/card/fees and external reconciliation remain distinct.

Test backup corruption/wrong key/unavailable DB/failed update/storage faults, retained
post-backup operations and independent/offsite/immutable copies where claimed.
Report actual RPO/RTO with retrieval and human reconciliation, not synthetic CI times
as an SLA. Keep [MV-01–MV-06](standard-checks.md) open/partial until their specific
evidence is actually obtained; RL-11 adds product journeys, not retroactive passes.

## Additional owner product targets — 2026-12-11

These extend the existing application, not another application's business model.
All six IDs are new after a bounded collision check; existing DP/PO-V/PO-ADR IDs
are unchanged. 2026-12-13: the owner rejected the RL-07a mockup; DP-044/DP-045
below were reconciled in that documentation-only replacement. RL-07a retains its
future local design identity, not current software delivery. Subsequent bounded
functional decisions and partial implementations are recorded in DECISIONS,
STATUS and the catalog; these targets alone neither establish implementation nor
approve unresolved financial semantics. A replacement design will be separately
commissioned later; the rejected prototype supplies no acceptance evidence.

## DP-041 — product experience and navigation

### PO-V16 — planned acceptance: task-focused experience

Member booking/selection/debt/credit, cashier settlement/holds and administrator
master data/system journeys have coherent German navigation, EUR decimal-comma
formatting, searchable representative long lists and fewer routine settings levels.
Remove duplication only after inventorying required behavior, preserving reports,
rounds, corrections and distinct ordinary debt/current tally/named events. Test
desktop, tablet landscape, mobile portrait and installed PWA, keyboard/touch and
actionable offline/error/unavailable states. Existing authorization boundaries remain;
perspective selection in any future design is not a new role or public
authentication system. This December 13 package is documentation-only reconciliation;
RL-07a's rejected mockup supplies no design evidence, and a replacement design is
separately commissioned later. PO approval and production/device verification
remain separate, pending gates.

## DP-042 — member master data and private contacts

### PO-V17 — planned acceptance: member contacts

Consolidate person/member master data rather than duplicate name management.
Authorized administrators maintain optional email with bounded syntax/length,
normalization policy, readable validation and duplicate handling chosen explicitly.
Public booking/member views never expose private contacts, including APIs, exports,
search results, logs and shared-device browser state. Define purpose/access,
retention/deletion and correction audit without unnecessary contact copies;
reminder permission is owner-approved 2026-12-14 as valid email + documented
purpose + legal permission + current debt + cooldown readiness (DECISIONS,
normative). Preserve financial
history on member rename/deactivation; contact deletion must not erase ledger history.

## DP-043 — personal credit and auditable ledger

### PO-V18 — planned acceptance: credit accounting

Show credit separately from outstanding debt, consumption and payment settlement.
The owner-approved initial policy is an append-only auditable ledger with zero
opening credit for existing members unless a separately authorized migration supplies
independently verified opening balances. Balances must remain non-negative. Owner-approved 2026-12-14 (DECISIONS,
normative): optional per-member credit consumption applies at cashup only and
consumes the minimum of available credit and eligible consumption, leaving the
unpaid remainder as ordinary debt; a disabled member keeps the existing cashup
unless a separately authorized manual settlement applies. This cashup-only
exception supersedes the general no-automatic-netting prohibition; ordinary
booking and tally stay unchanged, and no general historical netting, refund or
cash-out is approved. Explicit existing-debt partial settlement is approved:
oldest eligible booking first with deterministic tie-breaks, exact booking IDs,
immutable price/consumption/source and settlement evidence; stale, overlapping,
paid and unresolved-provider claims are rejected; manual and automatic
settlement carry distinct authorization. Authorized administrative adjustments
require a reason and immutable audit; corrections use compensating entries.
Automatic refunds and cash-out are not approved. Fee/tax and report semantics
remain a narrow gate for the affected operations. Derive balances from auditable entries; never
overwrite historical snapshots or infer credit from old paid consumption. Each
verified top-up/settlement/allocation/reversal is idempotent and serialized; no double
credit or double debt settlement across retries, concurrency, recovery or late events.

Cash/card credit deposits, reason-bearing corrections and manual payout records
are separately approved operations under the 2026-12-14 decision; a manual
payout record neither executes nor proves an external transfer. Funding must not
double-count beverage revenue or claim unverified card settlement. Member popup
credit uses the existing amount-visibility mechanism with equivalent server-side
privacy; disabling that visibility must suppress the credit disclosure itself.
Test reconciliation/conservation and safe migration on disposable
state; broader historical adoption FH-05/OQ-06 remains open.

The bounded first ledger increment covers zero-opening balances, authorized
reason-bearing administrative adjustments and source-linked compensating entries.
It does not implement credit settlement, provider-funded top-up, cash-out or refunds,
and it must not alter member debt, consumption or historical payment snapshots.
Automated migration/recovery and concurrency evidence does not close PO-V18.

Minimal individual administrator controls expose that existing ledger
(integrated via PR #37): private balance/history reads, explicitly confirmed
reason-bearing adjustments and linked compensation. Uncertain writes must retain
their exact operation identity for retry; changing visible inputs must not
silently create another adjustment. These controls do not implement the
owner-approved cashup settlement; inferred credit, refunds and cash-out remain
unapproved. Device/PWA and
operator acceptance remain separate from synthetic browser evidence.

## DP-044 — manual and automatic reminders and bounded rules

### PO-V19 — planned acceptance: reminder rules and delivery

Partially implemented (RL-15): bounded rules, manual no-link synthetic
previews, attempt history and minimal individual/bulk simulation controls are
integrated (PR #37); live delivery, scheduling and verified links remain
planned. The catalog/STATUS distinguish local UI evidence from integration.
Reminders cover ordinary member debt only; they
are online-only, sent by authorized administrators, and change nothing about the
ordinary member booking offline rule.

Bounded implementation increment: durable manual no-link previews and synthetic
attempt history may proceed without SMTP or automatic sending. Persist exact debt
claims and contact fingerprints, not contact copies or message bodies; material
contact/debt drift requires a new preview. Explicit bulk confirmation and isolated
recipient outcomes remain mandatory. Synthetic results are not delivered email,
consent evidence, operational cooldown approval or PO-V19 acceptance.

**Owner-approved 2026-12-14 dispatch, permission, cooldown and retention policy
(DECISIONS, normative).** Sending permission is the conjunction of a valid email,
documented purpose, legal permission, current debt and cooldown readiness,
retained as a bounded, private, auditable record. A rule match is not permission:
contact, debt, permission, cooldown, payment claims and readiness are revalidated
immediately before dispatch; material drift refreshes the preview and requires
confirmation again. Both dispatch modes are required: approval-based mode is the
default and creates a private queue that needs explicit authorized selected/bulk
confirmation before sending; direct mode requires explicit administrator
activation and is OFF by default. Scheduling is OFF by default, manual and
independent of both modes; mode changes need server-side administrator
authentication and audit. Cooldown is manually configurable, bounded, validated
and audited, with no mandatory 10 EUR / 30 day or 14 day defaults. Bounded restart
deduplication and observability apply; UNKNOWN delivery never auto-resends, and an
intentional resend is authorized with a warning and confirmation as a new audited
attempt. Retention is 12 months after the associated debt is fully settled: no
financial, provider or reconciliation record deletion, unresolved or held records
retained, and legal validation before destructive retention; the approval is
policy, not execution. A genuine payment link attaches only for a verified,
enabled, valid exact claim with frozen amount/ID/expiry; otherwise the reminder
is explicitly no-link, with no fabricated link or ambiguous allocation.

**Local non-destructive retention foundation (not operational acceptance).**
`app/services/reminder_retention.py` assesses a review deadline 12 calendar months
after authoritative full settlement, at the same UTC time with end-of-month
clamping. Unsettled/unknown debt, missing/future settlement evidence, any financial,
provider, reconciliation or legal hold (including unknown holds), and absent
explicit legal validation never grant review eligibility. This pure assessment
does not infer settlement from credit balance, last-reminder dates or callbacks;
it has no database, network, scheduler or deletion capability. Runtime evidence
integration and any legally approved retention execution remain separate work.

**Manual reminders (available even while automatic scheduling is disabled).**
Single-recipient and bulk sending from the member detail and debt views, German
wording with EUR decimal-comma amounts. Before sending, each recipient shows a
preview with recipient, exact current debt and immutable request amount (explicitly
distinguished if newer bookings exist), a link only for a valid request (DP-045),
request/link expiry, reminder history and independent delivery/payment statuses.
Revalidate authorization, debt/revisions, contacts, cooldown and request eligibility
at dispatch; material preview drift requires reconfirmation, never silent mutation.
Messages are individualized and private: a recipient never sees another member's
data. Warnings are shown for missing or invalid email, a recently sent duplicate
reminder and an already active payment request; bulk sending requires explicit
confirmation and isolates per-recipient failures, so one bad address never blocks
the others, and per-recipient delivery status is recorded. Apply server-side
permissions/cooldown/deduplication to manual and automatic sends; any deliberate
resend override needs separately approved authority, warning and audit. SMTP ambiguous
delivery is UNKNOWN/intervention, never a blind resend or false delivered status.

**Automatic reminders.** Simple mode supports explicit outstanding threshold, time
since payment and supported overdue fields with schedule/timezone, preview,
cooldown and recipient eligibility. Advanced mode alone exposes a structured
bounded AND/OR tree, typed allowlisted fields/operators and readable
natural-language explanation. Set limits on tree depth/count, input length and
execution cost. Regex, if justified, needs a reviewed safe subset/engine and
bounded input; never arbitrary evaluation or SQL. Unknown fields, invalid rules
or unavailable financial evidence fail closed. Version rules, freeze intended
debt/contact/template/request identities, deduplicate scheduled runs and delivery
attempts, audit preview/approval/suppression/error, handle retries without
duplicate mail, and report failures to administrators. The owner-approved
2026-12-14 policy above (DECISIONS, normative) governs dispatch modes,
permission, cooldown clock and retention; protected SMTP operational readiness
and legal operational permission/retention validation remain the open queue.

The initial rule-engine implementation is deliberately narrower than delivery:
versioned AND/OR groups over nonnegative outstanding cents, days since payment
and overdue days, with bounded integer comparisons and a German explanation.
It accepts no contact predicates, regular expressions, executable expressions or
SQL. Whole-tree validation and unavailable-evidence rejection apply even where
an OR branch would otherwise match. These technical limits do not establish
consent, financial eligibility, a delivery schedule or permission to send.

**Bounded follow-up.** Automatic follow-up is bounded in count and spacing, then
stops and escalates to the owner/administrators for intervention; reminders are
never run on the full debt history at per-hour frequency. Expired requests or unknown
financial state stop link-bearing automatic follow-up (fail closed); debt itself does
not expire with a request. A late payment arriving after a
reminder is preserved for reconciliation (DP-045) and never auto-credits or
auto-refunds.

**Link attachment.** When SumUp is configured, VERIFIED and ENABLED under RL-08
gating, a reminder automatically attaches the durable payment request (DP-045
record) for that member. With SumUp absent/unready/inactive, the reminder carries
no fake link. Show the unavailable reason; fail closed with no provider creation
when a link is required. An explicitly configured and previewed no-link alternative
may send a debt reminder without suggesting card readiness or payment. This mode is
not an implicit fallback. Links reuse RL-14; absence of SumUp never pays debt.

**PO-V19 measurable scenarios (pending):** with automation OFF, send one eligible
manual reminder and an explicitly confirmed bulk batch; each retains its own preview,
history and independent delivery/payment status. In a batch with valid, missing and
invalid addresses, recent duplicates and active requests, show every suppression or
warning and deliver eligible recipients independently with zero cross-recipient data.
Deny unauthorized/cooldown-bypassing sends server-side; concurrent scheduled/manual
sends produce at most one permitted intent/attempt. With SumUp unready make zero
checkout calls: required-link sending fails closed, explicitly selected no-link mode
is clearly previewed. Preview drift requires reconfirmation; ambiguous SMTP produces
one UNKNOWN attempt with no automatic resend. Exercise bounded rules, follow-up limit,
restart deduplication and late payment without duplicate delivery or financial mutation.
Approval-based mode holds every queue item until explicit selected/bulk confirmation;
direct mode stays OFF until explicit administrator activation, and mode changes are
server-audited. Material drift between preview and dispatch revalidates contact, debt,
permission, cooldown, payment claims and readiness and requires reconfirmation.
Retention eligibility begins 12 months after the associated debt is fully settled;
unresolved or financially held evidence remains retained. This is the approved
policy, not evidence of an implemented deletion procedure. Destructive enforcement
requires legal validation and never touches financial/provider/reconciliation records.

## DP-045 — payment links, reconciliation and self-top-up

### PO-V20 — planned acceptance: correlated remote payments

Partially implemented (RL-14): the local nonpayable intent/claim store is integrated;
payable provider links, central reconciliation and self-top-up remain planned.
Persist a unique local request before provider
creation with purpose (debt or top-up), and keep it durable across restarts:

The first bounded implementation increment is a local-only debt intent/claim store:
immutable exact source snapshots, server-calculated cents, duplicate/overlap protection
and durable invalidation history. It does not issue a payable link, call a provider,
settle debt or execute reconciliation. Local expiry/invalidation never proves provider
failure. Actual payable integration must serialize against every debt writer and retain
late reconciliation; synthetic local storage is not PO-V20 operational acceptance.

| Request field (planned) | Rule |
| --- | --- |
| Local request ID, member | Unique local intent bound to one member |
| Bookings | Exact booking IDs and revisions frozen at creation |
| Amount, currency | Immutable exact intended amount in EUR |
| Merchant, configuration | Exact merchant ID and setting version actually used |
| Provider checkout IDs, verified transaction | Retain every hosted-session attempt and authoritative transaction ID/code from verified retrieval; never overwrite earlier identities |
| Created, expires | Creation time and per-request expiry |
| Status | Independent request, checkout, delivery and settlement lifecycles; audit transitions and reasons |
| Last/next reconciliation | Server-side reconcile bookkeeping |
| Delivery history | Which reminders attached/used this request |
| Settlement audit | Verified success, allocation and late-event evidence |

Creation/initiation/browser redirect/notification alone never settles debt or
credits a balance. Verify exact provider success server-side; apply once under
ledger/debt serialization. Cover partial payments, changed debt, concurrent
cash/card/link, duplicated/out-of-order callbacks, creation response loss,
expired/deactivated links, late success and restore reconciliation (scenario
table below). Preserve original provider identities/access and immutable
evidence after disable or replacement. Use bounded event-triggered verified
retrieval if feasible, otherwise controlled backoff/deadlines; stop routine
checks for definitive settled/expired/deactivated requests while preserving
unresolved outcome intervention and exceptional late-event reconciliation. Never
blindly recreate a payment after uncertain creation.

Debt requests freeze exact booking claims/revisions; top-up requests have an explicit
top-up purpose and amount, not invented beverage bookings. Suggested state vocabulary
is a recommendation: request ACTIVE/EXPIRED/OBSOLETE/INTERVENTION; checkout
CREATING/PENDING/PAID/FAILED/EXPIRED/UNKNOWN; delivery
NOT_SENT/SUPPRESSED/SENT/FAILED/UNKNOWN (SENT is not proof of inbox receipt);
settlement UNSETTLED/APPLIED/HELD_UNAPPLIED/REVERSED. Request expiration, successful
SMTP submission and checkout initiation never imply financial settlement.

**Expiry semantics — distinct states.** *Local expiry*: the local request is no
longer usable and no new hosted session is created for it. *Provider expiry*:
the provider checkout/`valid_until` lapsed; the local request stays recorded and
reconcilable. *Verified deactivation*: unprocessed checkout deactivation returned
EXPIRED and subsequent retrieval was checked; this is not record deletion or an
atomic cancellation guarantee. *Settlement*: exact verified success applied exactly
once. Only settlement moves funds; local expiry or deactivation never by itself
proves non-payment, and UNKNOWN results stay held for intervention.

**Request lifetime configuration.** Owner-approved default lifetime is 14 days;
the configurable range is 1–90 days. Lifetime is persisted **per request** at creation; later
global setting changes never alter existing requests. The documented hosted
checkout session window (30 minutes) does not extend with the local lifetime, so
the recommendation is a server landing request: the stored local link opens a
server page that re-validates the exact booking/revision, amount and debt online
and creates a short hosted session at click time. Repeated clicks first reuse/check
any live session; serialize creation by request and exact booking claims so multiple
live hosted checkouts cannot cover the same payable bookings. Persist creation intent
and a unique max-64 reference before the network call; on response loss look up the
existing checkout by reference and retrieve by ID. Reference uniqueness/duplicate 409
is not generic idempotency or permission to recreate. A replacement session is unsafe
until previous creation/outcome and claims are resolved. No indefinite hosted URL is
assumed and no provider duration promise is made. Landing links need protected,
unguessable scoped tokens, minimum member data and no secrets; token/ingress/abuse
policy remains a security decision before implementation.

**Reconciliation scheduler.** Reconciliation is server-scheduled, not
browser-polled: no continuous client polling from member or admin browsers.
Owner-approved default cadence is 60 minutes, with advanced range 5–1440 minutes
subject to verified provider limits. One central FastAPI/SQLite scheduler
persists jobs durably across restarts, runs each job under a single-worker lease
with atomic uniqueness (a request/reminders state is scheduled once), executes
idempotent handlers, applies bounded backoff and rate limits to provider calls,
and verifies callback-triggered work with authenticated GET retrieval (callbacks
are untrusted, not success evidence). Bounded follow-up windows end in explicit
expired/unknown intervention states; late funds are preserved for
reconciliation; there is no hourly all-history scanning forever. Persist lease expiry,
attempt/last/next check and escalation reason; recover expired leases after crashes
and fence stale workers from committing newer state. No SQLite write transaction spans
provider/SMTP calls. Verify amount, currency, original merchant/configuration, checkout
and authoritative transaction ID/code on authenticated GET before financial allocation.
Unique provider-receipt keys and transactional unique booking-claim allocations protect
once-only local effects even though external calls cannot be exactly once. Invalid,
duplicated/out-of-order callbacks only enqueue bounded work, get a quick 2xx when safely
accepted and never settle directly. Terminal requests leave routine schedules, but
retain bounded late checks/callback handling and explicit escalation/reconciliation
access under an approved retention budget.

**Exact booking allocation.** Payments allocate to the exact frozen
booking/revision, never to "the debt" abstractly. Worked example (consistent
with the owner-approved 2026-12-14 partial-settlement semantics in DECISIONS):
original booking 25 EUR plus a later booking 8 EUR (33 EUR total); a verified
25 EUR payment claiming the original frozen booking allocates only to that booking, leaving the
later 8 EUR outstanding. No booking is ever deleted or
rewritten; remainders stay booking-bound and every allocation is source-linked
and auditable.

**Link reuse.** A follow-up reminder may reuse the same request only for the same
booking claims/revisions and exact amount/currency while sufficient local lifetime
remains under an owner-approved minimum-validity rule;
existing requests are never extended. A new request is created only through a
safe claim that prevents two active payable links covering the same debt;
overlapping payable amounts are never allowed.

**Concurrency and races.** Concurrent cash/card settlement, link payment and
cancellation preserve funds and settle at most once under serialization.
Cancellation/deactivation races must not invalidate already-processed
operations, and blocking is scoped to the affected member/booking/request — no
unnecessary blanket block of the club. Cashier previews warn about active requests;
serialize local settlement with the claims and block new request/session use before
attempting provider deactivation/retrieval. Before, during and after local expiry,
a cancellation acknowledgement/timeout cannot prove payment failure. UNKNOWN outcomes
retain affected member/booking/request holds until verified resolution; unrelated
eligible bookings remain usable. Changed/corrected revisions, overlapping allocations
and amount/currency/merchant mismatches hold for review, never silently move verified
funds to different/newer bookings.

**Separation of steps.** Reminder email, checkout creation and payment
verification are separate server operations; an unknown/uncertain outcome of any
step never auto-resends mail or auto-recreates a payment.

**Planned acceptance scenarios (measurable, pending execution):**

| Scenario | Required result |
| --- | --- |
| 25 EUR request, then 8 EUR new booking | Verified 25 EUR settles only original frozen claims; exactly 8 EUR remains outstanding; all original records/revisions retained |
| Duplicated/out-of-order callbacks and concurrent workers | One unique verified receipt and one allocation per claim; zero duplicate credit/settlement; ordering anomalies audited |
| Local expiry before/during/after cancel or provider success | Zero new sessions after local expiry; expiry/ack/timeout never proves failure; verified money applied only to eligible exact claims or held unapplied |
| Cash/card locally while request open; cancel races | Active-request warning, serialized claims, no second settlement; late remote receipt held unapplied, not credited/refunded; UNKNOWN holds only affected claims |
| Added/corrected bookings after a link was issued | Old request stays bound to its frozen revision/amount; a new revision needs a new or revalidated request; no silent drift |
| Overlapping links for the same debt | Prevented by the safe claim; payable amount never exceeds actual debt |
| Amount/currency/original merchant mismatch vs local intent | Zero allocations; held for intervention with immutable evidence and original reconciliation access |
| Unknown creation/payment result | UNKNOWN hold; no auto recreation/refund; manual intervention path |
| Lost creation response and repeated landing clicks | Persisted intent/reference looked up then GET verified; zero blind recreation or simultaneous payable checkouts for same claims |
| Crash/restart during creation, GET or allocation | Lease recovery/fencing resumes durable work; no network-held write transaction; one receipt/allocation after crash between verification and commit |
| Email failure per recipient | Isolated per recipient; others delivered; failure audited; no ambiguous blind resend |
| Late/excess/partial receipt or reversal/chargeback | Preserve actual verified funds and original receipts; approved policy controls partial allocations/reversal entries; zero automatic credit/refund or rewritten paid history |
| Restored backup older than a provider payment | Local/provider state reconciled before activation; late funds preserved; no double settlement |
| Reminder reuse/settings change/new revisions | Same exact claims/revisions/amount with sufficient validity reuses unchanged request; old expiry/config never extended/rewritten; overlaps prevented; drift requires review |
| Provider outage/invalid callback/rate limit/terminal history | Bounded GET retries honor provider limits, callback never settles, last/next checks survive restart; finite follow-up then escalation, no hourly full-history scan |
| Provider disabled/replaced or restore/update drain | Original merchant/configuration/checkouts and reconciliation access retained; all scheduler/reminder/ledger writers drained; no unsafe activation or automatic external replay |

Across all scenarios, held/unapplied funds are never auto-credited or
auto-refunded until the approved DP-043 accounting policy says otherwise.

When local settlement makes a request obsolete, first prevent new local uses and
request supported provider deactivation; processed/in-flight operations may not be
invalidated. Do not claim atomic cancellation across provider and local DB. Late or
excess funds go to a held unapplied-receipt/reconciliation workflow, not a second debt
payment, silent credit or automatic refund until accounting policy is approved.

Public documentation capability inspection (read-only; no authenticated/live API calls):

| Capability | Official documentation evidence | Remaining gate |
| --- | --- | --- |
| Hosted online URL | [Hosted Checkout](https://developer.sumup.com/online-payments/checkouts/hosted-checkout/) uses `hosted_checkout.enabled`, returned ID/URL; page documents 30-minute hosted session | Not a 14-day URL guarantee. Merchant eligibility/real behavior unverified; recommend durable local landing request with short sessions only after claim safety checks. |
| Correlation/expiry | [Create](https://developer.sumup.com/api/checkouts/create/) documents max-64 `checkout_reference`, returned ID, optional `valid_until`, duplicate 409 `DUPLICATED_CHECKOUT` | Reference uniqueness is not generic idempotency. Response-loss list lookup then authenticated GET must be verified before safe replacement. |
| Retrieval/list | [Checkouts](https://developer.sumup.com/api/tags/checkouts/) documents authenticated GET by ID (PENDING/PAID/FAILED/EXPIRED), list filtered by checkout reference, authoritative transaction ID/code | Exact success/amount/currency/merchant verification, limits and retry budget remain gates. |
| Deactivation | Same API documents DELETE by ID for unprocessed checkout, returning EXPIRED | Not record deletion, unconditional cancellation or atomic cancel-race guarantee; retrieval and late outcomes need verification. |
| Callback | [Webhooks](https://developer.sumup.com/online-payments/webhooks/) documents `return_url`, `CHECKOUT_STATUS_CHANGED`/ID, quick 2xx and retries at 1m/5m/20m/2h; always GET verify | No signature guarantee inferred. Secure ingress/private DSM, eligibility, abuse/rates, actual retention and provider behavior remain open. Callback is untrusted acceleration only. |

Recommendation: server-owned local request link plus Hosted Checkout, verified
callback-triggered retrieval and bounded fallback; do not collect raw card details.
Private-LAN installations may need an explicitly approved restricted ingress/relay or
bounded polling. This is a recommendation, not a selected provider architecture.

## DP-046 — extended named-event billing

### PO-V21 — planned acceptance: event invoice adjustments

Extend served `event_sessions`/`event_lines` and existing line/total discounts,
CSV/PDF/optional invoice mail, not ordinary member debt or `event_open` tally.
Finalization displays original booked quantities and editable plus/minus controls;
source-linked signed adjustments record reason/operator/time, preserving originals.
Manual positions are additive with description, quantity, unit price and discount,
never automatic replacements for booked drinks. Server computes authoritative preview
and final totals on a revision-bound request. Approved bounds: nonnegative integer
drink quantities; positive decimal manual quantities with an explicit unit and
nonnegative unit price; either percentage or fixed EUR final discount after eligible
line totals, never a negative invoice. Round each line and discount commercially to
cents before summation, then round the final discount. Preserve existing tax treatment;
unresolved tax/reporting behavior blocks only the affected accounting extension.
Post-finalization corrections require separate immutable audit evidence; refunds and
credit-note/reissue policies are not authorized by these foundations.
The quantity-provenance increment is limited to original drink bookings and
source-linked signed integer adjustments with nonnegative effective quantities.
Existing booking/removal paths must preserve that provenance; effective quantities
feed invoice totals exactly once without changing member consumption, debt or payment.
Manual positions form a separate additive increment: immutable, operation-bound
positions with bounded description/unit, positive decimal quantity and nonnegative
price. They contribute to invoice totals once and remain distinct from drink counts
and member financial history. Synthetic CSV/PDF/recovery coverage is not operator
acceptance or permission for actual invoice delivery. Finalization's active check and
projection must serialize against manual appends; durable artifact/mail orchestration
remains a separate increment. A migration
must not invent previously lost booking history or replace the original RL-06 artifact.
Revision binding can use a deterministic server-derived token over the exact event,
invoice sources and monetary options, validated under the finalization writer lock.
Bound requests reject changed or foreign previews before artifact creation; legacy
unbound request compatibility does not establish that safeguard for older clients.
This token alone is not durable once-only artifact or email orchestration.
An independently reviewable increment may add durable payload-bound replay for
explicitly no-email finalization. Replay must reverify authorization and return
the committed original result without regenerating finalized artifacts or audit.
It must not claim that a database receipt resolves filesystem crash recovery or
external email uncertainty; those require their own recovery and delivery contracts.
Preview drift requires reconfirmation; closing/retries/concurrent changes must not
duplicate invoice, payment or mail. Preserve artifact originals and existing recovery
contracts; CSV→PDF→SMTP→DB is not currently a distributed atomic transaction.
Minimal functional controls may reuse the existing event dialog and PIN endpoints
for quantity adjustments, manual positions and final-discount selection. Display
server preview totals and preserve original/effective quantity distinctions and manual
units. These controls are not the rejected redesign, finalization-wide revision binding,
durable mail orchestration or device/PWA/operator acceptance.

## Documentation-package verification and future gate ownership

All PO-V01–PO-V21 above are **planned acceptance, pending execution**, not fabricated
test methods. Every DP-026–DP-046 catalog entry maps to one PO-V ID and owning RL
package. Automated regressions must be written before implementing each behavioral
change; live-provider and target-device evidence cannot be supplied by mocks.

The extended schema-v1 catalog/checker validates both `requirements` (DP-001–025)
and `planned_requirements` (DP-026–046), preserving the baseline contract. Planned
and deferred entries may have no tests; partial/implemented lifecycle claims require
resolvable real test evidence. Acceptance remains pending independently of automated
implementation verification. Run `scripts/check_traceability.py` for combined IDs,
source/test references, specification anchors, package mappings and lifecycle gates;
supplement it with semantic dependency/decision review. Do not weaken CI or fabricate
runtime/device evidence to promote entries. Record current evidence in STATUS and
the PR receipt, not a separate progress authority.

Required review gates: consistent binding-vs-proposed language across authoritative
docs; all unresolved PO-ADR choices have options/trade-offs/recommendation/owner;
no collisions/history loss; dependency-aware RL-07a/07b–15 roadmap with RL-11 last;
preserve DP-001–025
financial/security invariants and EF-08a/b/c/release/migration guarantees while
explicitly distinguishing owner-approved future behavior from observed behavior.
Full Standard Checks and
unchanged branch/PR container CI remain separate software gates, not implementation
or device acceptance of the planned GUIs. Documentation-only corrections do not
require a worker bump; accompanying served-UI changes require cache review and
separate installed-PWA/device evidence.
