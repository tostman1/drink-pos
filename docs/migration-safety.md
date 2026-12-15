# RL-02 — implemented migration contract and opt-in startup gate

## DP-045 additive v16 irreversible synthetic checkout creation (local candidate)

Current local schema v16 is `0016-synthetic-hosted-creation`, fingerprint
`32b97795157944e4b6aae7851011f57a0cec6889a05c0ad20a6fe8b2409f317d`.
Frozen v1–15 contracts remain unchanged. Three strictly additive companions retain
immutable creation attempts, event history and sanitized acknowledged results.
Release identity includes `db/hosted_creation_schema.py`.

`SQLiteHostedCreationStore.issue_synthetic` binds the existing exact active local
claim, provider/configuration, reference, EUR amount and original expiry before
outbound creation. A committed attempt is an irreversible creation fence, not a
lease that permits another POST after timeout. The required synthetic adapter is
invoked once outside SQLite write transactions. UNKNOWN, cancellation, conflict,
lost responses and unsafe URLs retain holds without releasing claims or recreating
through replacement requests. A sanitized acknowledged result is committed before
idempotent attachment to the existing central debt intent; restart can complete
attachment without another provider creation call. No raw provider response or
credential is persisted, and no creation/URL/acknowledgement proves payment.

`tests/test_hosted_creation_store.py` and `tests/test_hosted_creation_migration.py`
cover pre-I/O durability, concurrency, lost responses, immutable replay, replacement
claim rejection, clock/fence validation, attachment restart and frozen v15 upgrade
rollback. All-table EF-08 fixtures seed the three companions through the public
synthetic API and preserve them during isolated restore. Independent Qwen review
passed 21 tests and 22 adversarial probes with no blockers; all seven reviewed blobs
match application/test checkpoint `f134ed9`. Its final unprofiled Standard Checks
passed 952 tests run, 946 passed, zero failed and six platform skips, including
migration/recovery and served Chromium checks. Runtime and live provider execution
are absent; explicit safe recovery of an UNKNOWN creation is not yet an implemented
journey. This scoped review does not approve the later reminder intervention slice.

## DP-045 additive v15 synthetic credit top-up (frozen candidate contract)

The frozen top-up schema v15 is `0015-synthetic-hosted-topup`, fingerprint
`e8a23236022e8c5240fbe737dc1c457f5a23453e439a907f89dfd99ea0f2f303`.
Frozen v1–14 contracts remain unchanged. Five strictly additive companions retain
top-up intents, leases, events, receipts and funding markers. Release identity
includes `db/hosted_topup_schema.py`; no historical debt request or permission is
fabricated for a credit top-up.

`bind_synthetic_topup` fixes the member, positive EUR cents, provider/configuration,
checkout/reference and funding operation identity. The existing central reconcile
algorithm routes by purpose, commits a durable fenced lease before bounded injected
lookups outside SQLite transactions, and retains uncertain evidence without funding.
Cross-purpose identity and merchant/transaction collision guards prevent a debt
receipt or another member's receipt from becoming top-up credit.

`fund_synthetic_topup` atomically posts through the existing fund_card ledger writer,
funding marker, audit and operation receipt under BEGIN IMMEDIATE. Exact replay
returns the original result before later balance or hold changes. UNKNOWN, mismatched
evidence and unresolved financial holds cannot authorize funding. The result keeps
`synthetic_only=True` and `provider_verified=False`; no beverage revenue, consumption,
named-event or live-provider effect is created. Runtime wiring remains absent.

The top-up and migration tests cover exact funding, immutable targets, collisions,
lease fencing, restart, concurrent funding and financial/evidence rollback. All-table
EF-08 fixtures contain synthetic funded top-up evidence through these public APIs.
Independent Qwen review at `b19a722` passed without blockers, including frozen
contracts, cross-purpose collisions and atomic funding. Final exact-candidate
verification remains required; this does not establish authentic live-payment
proof or operational acceptance.

## DP-045 additive v14 exact synthetic allocation (frozen candidate contract)

The frozen allocation schema v14 is `0014-synthetic-hosted-allocation`, fingerprint
`21a121adb4278b60960819540ee4550b17d6bf9e2729ec4fba20c575f0171cf5`.
Frozen v1–13 contracts remain unchanged. Two strictly additive companions,
`hosted_allocations` and `hosted_allocation_sources`, bind original booking sources,
verified-held synthetic receipts, existing payment details and operation receipts.
Release identity includes `db/hosted_allocation_schema.py`; fault rollback preserves
schema, financial rows, source evidence and reservation history atomically.

Explicit `allocate_synthetic_receipt` remains test-only and runtime-unwired. Under
BEGIN IMMEDIATE it verifies the exact active unexpired local claim, held receipt,
integer-cent source totals and absence of competing credit/correction/round/provider
effects. It writes existing PAID_SUMUP financial evidence, immutable source allocation
and exact replay receipt, closes only the claimed quantities and invalidates the
original local reservation together. Original CONSUME and NONPAYABLE / NOT_ISSUED
history remain unchanged. UNKNOWN, late SOURCE_DRIFT and ambiguous historical payment
attribution reject without financial writes; no source identity is invented.
These are disposable synthetic allocations, not authentic live-payment proof.
Self-top-up, payable links, provider activation and runtime financial callers remain
unimplemented. Independent allocation review at `8dbf052` passed without blockers;
synthetic evidence still does not close operational/provider acceptance.

`tests/test_hosted_allocation.py` and `tests/test_hosted_allocation_migration.py`
cover conservation, replay, concurrency, fault rollback and frozen migration receipts.
All-table EF-08 recovery fixtures now contain exact synthetic allocation evidence as
well as verified-held late receipts; restores preserve both new companion tables.

## DP-045 additive v13 synthetic hosted reconciliation (frozen candidate contract)

The frozen reconciliation schema is v13, `0013-synthetic-hosted-reconciliation`,
fingerprint `31303328d0d5e19e1a73b39f53c51523cd485f902662311cbe787c7e1c16052d`.
Frozen v1–12 contracts and receipts remain unchanged. Fresh establishment uses
v13; recognized historical states append the four companions atomically:
`hosted_provider_intents`, `hosted_reconciliation_leases`,
`hosted_reconciliation_events` and `hosted_verified_receipts`. No provider intent,
receipt or success is inferred from old debt. Release identity includes
`db/hosted_reconciliation_schema.py`. Pre-commit faults roll back DDL, data and
receipts together; unknown or tampered historical identities reject before writes.

Explicit synthetic intents reference existing immutable local request IDs and bind
their exact payload hash, merchant, configuration revision, checkout/reference,
EUR amount and provider. Original NONPAYABLE / NOT_ISSUED history stays intact.
Only an explicit in-process synthetic lookup capability is accepted. Each pass
commits a fenced lease before at most two lookup calls outside SQLite transactions,
then revalidates owner, epoch, expiry and identities before committing evidence.
Expired/stale owners cannot publish receipts. UNKNOWN, cancellation and 404 never
prove failure or release claims. Exact verified evidence remains held; late,
invalidated or drifted source evidence is marked SOURCE_DRIFT. Merchant/transaction
collisions require intervention. No financial allocation, credit funding, live
issuance, runtime activation or second payment architecture is implemented here.

`tests/test_hosted_reconciliation.py` and
`tests/test_hosted_reconciliation_migration.py` cover fenced concurrency, restart,
immutable receipts, collision/uncertainty and migration rollback. All-table EF-08
recovery fixtures include a verified-held late receipt against an invalidated local
request; snapshots/isolated restores preserve all four companions. These synthetic
checks do not authorize production migrations, payable links or live charges.

## DP-044 additive v12 private synthetic reminder policy (frozen candidate contract)

The frozen reminder-policy schema is v12,
`0012-private-synthetic-reminder-policy`, fingerprint
`fe0915e088568c0d13d025543908939df1e8aa001e19f1a4e5691e44d75ea045`.
Frozen v1–11 DDL, checksums, fingerprints and receipt tuples remain unchanged.
Fresh initialization establishes direct v12; exact recognized historical suffixes
append the four empty companions under the existing strict migration transaction:
`reminder_policy_events`, `reminder_permission_events`,
`reminder_proposal_metadata` and `reminder_schedule_slots`. No prior recipient
permission, policy activation, delivery or scheduling slot is inferred.
Release identity includes `db/reminder_policy_schema.py` alongside the v11 module.
Pre-commit faults roll back schema, data and receipt metadata together; altered
historical receipts reject before writes. Original RL-06 v2 artifacts stay unchanged.

Policy and permission changes are immutable typed revision events with confirmed
operation identities; server endpoints require fresh PIN verification and no-store
responses. Permission evidence remains server-only. Scheduling and direct activation
default OFF. Policy proposals bind configuration, permission, contact, exact residual
ordinary debt, claims, cooldown and rule evidence. Confirmation revalidates these
bindings under BEGIN IMMEDIATE; drift rejects rather than rewriting a proposal.
Unchanged ineligible bulk recipients are suppressed individually. Durable UTC slot
identities deduplicate concurrent/restarted synthetic scheduling calls. UNKNOWN
recipient outcomes remain held, never automatically retried.

The subsequent local dispatch increment reuses these unchanged tables for atomic
selected-batch receipts and recipient-specific synthetic intents/outcomes. Batch
identities use a separate hashed namespace in the immutable scheduling evidence;
exact replay returns the original outcomes, including UNKNOWN. Permission, debt,
configuration and contact drift reject the whole batch before commit. A sequential
application-lifecycle worker delegates slot decisions to the store and drains on
shutdown. Explicitly enabled direct mode executes deterministic synthetic outcomes
only; scheduling and direct activation still default OFF. There is no SMTP delivery,
retention deletion, provider link or live activation. Retention assessment alone
never authorizes destruction. The frozen v9 manual synthetic interface remains
compatible; a prior manual preview identity cannot be repurposed as a policy proposal.
Later local code adds a separate immutable synthetic-intervention namespace: one
reason-bearing, explicitly fresh-PIN-confirmed resend per original UNKNOWN recipient,
with current permission/debt/provider/rule/cooldown revalidation and exact replay.
Original UNKNOWN and the automatic hold are never removed; unresolved hosted
creation remains a hold after local reservation release. No real SMTP or automatic
UNKNOWN retry is authorized. Final delivery corrections seal the exact immutable
intervention audit/result before confirmation in the same transaction: a freely
registered internal context cannot authorize an unaudited exemption. Contact/link
reasons and falsy metadata fail closed; HTTP-200 UNKNOWN mutations hold the UI.
The dedicated pre-existing-policy-target forgery regression fails before the audit
fix and passes after it. Final review/gate evidence is recorded in `STATUS.md`;
this does not alter the frozen v9 contract or authorize real delivery.
All-table EF-08 snapshots and isolated new-root restore must preserve v11 allocations,
original ledger/receipts and all four v12 companions. Populated v11 upgrade, rollback,
restart, immutable evidence and isolated restore are covered by
`tests/test_reminder_policy_migration.py`; policy drift and tamper rejection by
`tests/test_reminder_policy_store.py`. These tests do not authorize historical
production upgrades, image-only downgrade, real email or operational acceptance.

## DP-043 additive v11 credit settlement (candidate)

The frozen v11 credit schema is `0011-credit-debt-settlement`, fingerprint
`33cffad7930f3d8d553425f0073f8a5a7c471ca6941d27c32a8c7763471bc721`.
Frozen v1–10 DDL, fingerprints, checksums and receipts remain unchanged; v10's
checksum explicitly binds `V10_SCHEMA`, not the moving current fingerprint.
Fresh initialization establishes direct v11; exact recognized historical suffixes
append the four empty companion tables atomically. No historical credit/debt
inference or original booking/price rewrite. Original RL-06 v2 artifacts unchanged.

Immutable policy events default absent/OFF. Settlement companions classify the
frozen v4 ledger debit as settlement (not an arbitrary adjustment) with distinct
manual PIN versus cashup-policy authorization, exact original booking IDs and
integer-cent allocations. Monetary residual readers subtract allocations once;
full settlement closes remaining debt quantity without changing original TI.
Allocation/debit/audit/receipt share the caller's BEGIN IMMEDIATE and commit.
Replaying a committed operation returns its original response. Adjustment
compensation of a settlement is prohibited; no refund/payout policy is inferred.

Pending corrections, active/UNKNOWN provider sessions, overlapping local claims,
stale revisions/balances and ambiguous original-source quantities reject. A line
with ambiguous attribution for an auto-use member blocks and rolls back the entire
cashup transaction, including other members, until administrator reconciliation;
it is not silently skipped. Automatic use defaults OFF. A line
with credit allocations cannot merge newer drinks or undergo ordinary correction
or round removal. Matching, unreversed round deductions are reserved newest-source
first in immutable companion evidence, leaving the oldest original consumption
eligible for credit. Snapshot mismatch or incomplete quantities fail closed;
reserved round sources cannot be automatically restored. Current v8 full-quantity
claims refuse partially settled lines until exact provider integration. Reminder
snapshots preserve original quantity and price plus exact allocated cents, and
validate/revalidate the residual debt rather than inflate the claim. Beverage
consumption and credit settlement remain distinct;
credit settlement is not added to paid-cash/card revenue or tax recognition.

Use protected all-table EF-08 snapshots and isolated new-root recovery; credit
policy, allocations, original ledger and operation receipts must all survive.
No image-only downgrade, production upgrade, external transfer or device/provider
acceptance is authorized by this candidate migration.

## DP-046 additive v10 successful NO-EMAIL finalization

The frozen v10 schema is `0010-no-mail-event-end-receipts`, fingerprint
`651414f35080ee9e26af2e3adff4cac5da334cc9ddd2aa3c1e9d86e05645cddd`.
Frozen v1–9 literal DDL, fingerprints, checksums and receipt tuples remain unchanged.
Fresh state establishes direct v10; exact historical suffixes append v10 under the
unchanged strict migration transaction. Release identity includes the new DDL;
current-candidate rehearsals/recovery are not historical upgrade acceptance.
Original RL-06 v2 artifacts are unchanged.

Optional `operation_id` on `POST /api/admin/event/end` requires both preview bindings
and explicitly false `email_invoice` and `copy_invoice_to_sender`. Any effective
send flag rejects before artifacts/SMTP. Every call, including replay, verifies PIN.
Exact validated request JSON excluding PIN/key binds the immutable receipt (defaults
are included; monetary strings versus numbers remain distinct retry payloads).
Same key with changed event/revision/options conflicts. BEGIN IMMEDIATE serializes
lookup, revision validation, close, audit and receipt; unique event ownership prevents
two successful keyed closes. Unkeyed/SMTP behavior remains legacy compatible.

Successful close, audit and original complete response commit together. Replay
returns that response before ACTIVE lookup, with no artifact/audit/data rewrite,
even after restart or when another event is active. Each keyed attempt writes below
a newly exclusively-created `events/close-*/events/` subtree, never over an earlier
attempt's artifacts. A failure rolls DB state back and leaves owned orphan artifacts
for preservation/reconciliation; a retry uses a new subtree, not those files.

**Not full DB/filesystem power-loss atomicity:** no fsync/durable publication protocol,
pending-operation recovery or automatic orphan cleanup is claimed. Interrupted
uncommitted files never prove finalization. Preserve complete state and quiesce all
writers under EF-08 before inspection/recovery; do not regenerate finalized artifacts.
Whole-state recovery preserves receipt JSON unchanged and relocates only existing
`event_sessions` references per EF-08b. A replay therefore retains original response
paths, not relocated download paths; use restored event references for file access.
No durable mail claim, UI retry workflow, tax/refund policy or device acceptance.

## RL-15 DP-044 additive v9 MANUAL NO-LINK synthetic foundation

Frozen schema is v9, `0009-manual-synthetic-reminders`, fingerprint
`dd87282477e5fbabbb7398ff06fe01ac075bf8e3ba3e84fdd89929f837c86abd`.
Frozen v1–8 fingerprints, checksums, literal DDL and original receipts remain
unchanged. Fresh state establishes direct v9; exact historical suffixes append
v9 atomically under the unchanged strict gate. Release identity includes its DDL.
Current synthetic migration/restart/populated whole-state recovery targets v9,
not a historical deployment upgrade. Original RL-06 v2 artifacts are unchanged.

`SQLiteReminderStore` durably freezes an explicit list of 1–100 members, up to
1,000 positive ordinary order-line debt claims per member, exact server EUR cents
and domain-separated SHA256 normalized contact fingerprints. No contact address,
message body, payment link or provider claim is stored in reminder evidence or
returned. Contact fingerprints remain server-only; they are not anonymization
or evidence authenticity. Missing/invalid contacts suppress their member only.
Private member amounts are available only through freshly PIN-protected no-store
`POST /api/admin/reminders/synthetic`; the service requires an authorized caller.
No new browser state, UI or service-worker change is included.

The endpoint accepts exactly `action=preview`, `pin`, `operation_id`, `member_ids`,
`mode=MANUAL_NO_LINK`; `action=confirm`, `pin`, `preview_id`, `operation_id`,
`confirmed=true`, `synthetic_outcomes` (member-ID keys and exact statuses); or
`action=read`, `pin`, `preview_id`. Both individual and bulk require confirmation.
Confirmation re-reads debt and contacts under BEGIN IMMEDIATE: changed debt,
new debt or material normalized contact drift rejects the entire stale confirmation,
requiring a NEW preview. It never silently changes frozen evidence. Suppressed
recipients have no attempt; all eligible recipients must have an explicit outcome.

Only `SIMULATED_SUCCESS`, `SIMULATED_FAILURE` and `UNKNOWN` are accepted, distinct
from real delivery. Each confirmation and recipient attempt commits atomically once;
different per-member outcomes are isolated. Payload-bound operation replay returns
the original result even after drift; another confirmation/resend cannot reuse the
preview. Immutable SQL guards reject update/delete/replacement and late recipient
append. Canonical read validation checks columns, ownership, exact snapshots,
amounts, timestamps, confirmation and complete attempts; malformed evidence fails
closed. Public response mutation cannot poison later reads. No financial/audit,
credit, event, payment, provider or debt-source records are changed.

All synthetic attempts enforce a conservative fixed 24-hour technical cooldown;
UNKNOWN permanently holds that member, including across restart/restore, with no
override or automatic resend. This is **synthetic-only**, not an approved live
operational policy. There is no SMTP/network sender, arbitrary sender injection,
scheduler activation, consent inference or automatic rule execution. Real delivery,
consent/templates/retention, protected SMTP settings, approved live cooldown/resend
and UNKNOWN intervention, active-request warnings/links and device/operator PO-V19
acceptance remain separate gaps. Whole-state backups still contain private contacts
in their original table and must remain protected under EF-08; no retention approval
or source-loss automatic delivery replay is implied.

## RL-14 DP-045 additive v8 LOCAL foundation (not deployment acceptance)

Frozen schema is v8, `0008-local-payment-request-claims`, exact fingerprint
`ab9298fb1a9b84b3a2d239ad8a7a7fed3da01fa800d1f3c0c1da8220d247a3bb`.
Frozen v1–7 DDL, fingerprints, checksums and receipts and literal base DDL remain
unchanged. Fresh state establishes direct v8; exact historical suffixes append v8
atomically under the unchanged strict gate. Release identity includes the new DDL.
Populated all-table EF-08 recovery and current synthetic rehearsal preserve claims,
local invalidation history and operation replay. Same-candidate recovery is not
historical deployment-upgrade acceptance; original RL-06 v2 artifacts are unchanged.

`SQLitePaymentRequestStore` is a service-only, unissued **NONPAYABLE local intent**,
not an actual payment request, hosted link or provider readiness. No routes, URLs,
provider calls/evidence, funds, settlement, refund, credit, top-up, delivery or
scheduler execution are implemented. Ordinary consumption/debt/payment/history and
all served debt writers stay untouched; making these intents payable is prohibited
until every source writer and provider integration is separately safely integrated.

Explicit exact order-line IDs are frozen with all source columns (including quantity,
price, member, item snapshots and timestamps). Positive outstanding quantities and
exact integer EUR cents are calculated server-side under BEGIN IMMEDIATE; sub-cent
legacy prices reject instead of introducing a rounding policy. Amounts are positive
and bounded to 99,999,999 cents, with at most 1,000 claims. No tax, price or allocation
policy is inferred; newer unrelated debt is never included or settled. Configuration
revision/provider/merchant references are immutable, not credentials or verification.
Validity defaults to 14 days (1–90); reconciliation interval defaults to 60 minutes
(5–1440), persisted per intent as future policy metadata, subject to independently
verified provider limits before execution. There is no scheduled job in this slice.

Each mutation owns a separate serialized durable transaction. Operation IDs bind
canonical payloads; exact replay retains the original request even after drift,
expiry or invalidation, while changed payloads conflict. Different operations can
reuse an equivalent unexpired ACTIVE exact snapshot; all other overlapping ACTIVE
reservations reject. Local expiry alone does **not** release reservations or declare
provider failure/cancellation. Explicit reason-bearing invalidation releases only
local reservation and retains original claims/history for future reconciliation.
Reads expose source drift without changing claims. The only history states are
ACTIVE and INVALIDATED; provider state is always NOT_ISSUED, payable always false,
and reconciliation evidence is retained. SQL guards forbid evidence update/delete/
replacement, late claim append, overlapping reservations and invalid sequencing;
reads fail closed on malformed or inconsistent payloads/columns/history/ownership.
PIN-only API, action authorization, payable-source race integration, provider
reconciliation/late funds and DSM/operator acceptance remain explicit gaps.

## RL-08 DP-035/036/037 frozen additive v7 (not deployment acceptance)

Frozen schema is v7, `0007-durable-acceptance-store`, exact fingerprint
`67b7c4428b912baeb660ea6f7076cc1d06c071094d48ceb3590885a9c0b3df58`.
Frozen v1–6 fingerprints/checksums/receipts and literal base DDL are unchanged.
Fresh state establishes a direct v7 receipt; exact historical suffixes append
v7 atomically under the existing strict gate. The release identity includes its DDL.

`SQLiteAcceptanceStore.begin` durably commits immutable version-1 intent before
any hypothetical checkout: exact operation/config revision/provider/merchant/reader/
kind/synthetic identity and fixed EUR 100 cents. No provider calls, authorization,
routes, activation, secret fields or member revenue/debt/credit changes exist here.
Caller-supplied definitive evidence must already be independently provider-verified;
typed observations are not authenticity verification. UNKNOWN/terminate ACK remain
held; only exact definitive evidence on the same operation may close that uncertainty.
Receipt reuse across operations (same provider/merchant/synthetic namespace), mismatched
identity/amount/currency/reference, future dates and contradictory final results reject.
Receipt keys are exact, bounded visible ASCII without whitespace; unsupported formats
reject atomically at service and SQL boundaries rather than being silently normalized.
This conservative storage domain is not verified live-provider compatibility.
No refund, allocation or credit policy is inferred. A cancellation-test charge and
any recorded unsafe hold remain globally unresolved, even after definitive evidence.

Intent and observations are append-only with SQL update/delete/replacement guards.
Each store mutation owns a separate serialized transaction, atomic replay/append and
commit; it never commits a caller's transaction. Payload-bound replay is read-only.
`load_observations` is complete audit history; `load_evidence` is a validated terminal
reconciliation projection for the unchanged pure policy, not arbitrary latest evidence.
Callers must also pass `load_unresolved_operation_ids()` to policy: global holds never
filter by current config, disablement or evidence eligibility. Malformed persisted
payloads fail closed. Synthetic evidence stays separate and cannot authorize activation.
This minimal boundary deliberately does not implement the Protocol's report persistence;
reports, runtime authorization and live orchestration remain separate work.

Populated all-table EF-08 bundles and current rehearsal fixtures preserve acceptance
identities, UNKNOWN and replay across restart/isolated restore. Same-candidate recovery
is not historical deployment-upgrade approval; original RL-06 v2 artifacts are unchanged.
Device/DSM/provider/operator acceptance, real funds/fees and protected settings remain
open and are not established by this store or synthetic tests.

## DP-046 frozen additive v6 contract (not deployment acceptance)

Frozen schema is v6, `0006-event-manual-positions`, exact fingerprint
`212fb1a4c73cb824a72171195ab53d711dbf10eda10cf775462158c4091c6f67`.
Frozen v1–5 fingerprints/checksums, exact historical ledger suffixes and literal
base DDL remain unchanged. Fresh state establishes a direct v6 receipt; upgrades
append v6 in the same strict migration transaction without rewriting old rows.

PIN-only `POST /api/admin/event/manual-position` appends an independent immutable
position to the specified ACTIVE event. Fields: `event_id`, `description` (1–180),
`quantity`, `unit` (1–40), `unit_price_eur`, `operation_id` (1–128), and fresh `pin`.
Decimal inputs accept German comma, up to six integer and six fractional digits,
without grouping/exponents. Quantity is strictly positive, price nonnegative;
boolean/nonfinite/negative (including negative subcent)/oversized inputs reject.
Quantity and price persist as canonical decimal TEXT; their exact product rounds
HALF_UP to integer line cents before summing. Units imply no VAT or conversion.

Payload-bound operation IDs durably replay the original result (even after close);
changed normalized payload conflicts, new stale/closed writes reject. Audit and
receipt append under BEGIN IMMEDIATE; SQL guards forbid replacement/update/delete
of positions and linked audit. No member consumption/debt/payment/credit rows change.
Invoice-only projections include positions once; drink quantity totals exclude
manual units. Manual response IDs/discount keys are `manual:<id>` to avoid collision
with integer drink IDs; `manual_position_id` retains the actual SQL ID. Quantity
and `unit_price_decimal` are exact strings, monetary JSON retains compatible float
fields alongside integer `subtotal_cents`. Manual line percentage discounts and
existing overall percentage OR fixed EUR discounts retain approved cent rules.
CSV/PDF distinguish `Manuell` and preserve explicit units and exact unit-price text.

Full-state EF-08 recovery and current rehearsals include populated positions,
original drinks, immutable audit and durable receipts. Exact-candidate recovery
is not historical deployment upgrade approval. Original RL-06 v2 artifacts remain
unchanged. Close acquires BEGIN IMMEDIATE before ACTIVE lookup/projection to serialize
against new appends. No UI, new tax/refund/credit-note policy or durable artifact/mail repair.

## DP-046 frozen additive v5 contract (not deployment acceptance)

Frozen schema is v5, `0005-event-quantity-provenance`, exact fingerprint
`6050262b7372a553a50e817fd25a4bbb0ce49d01793283a26ecfc49d7978cd62`.
Frozen v1–4 fingerprints, checksums, literal base DDL and historical receipts are
unchanged. Every valid historical direct/sequential suffix upgrades additively in
one `BEGIN IMMEDIATE`; fresh state receives only its direct v5 receipt.

Original `event_lines` are immutable, including zero-quantity historical sources.
New drink additions append booking rows. Legacy remove appends a source-linked
minus-one adjustment against the latest positive **effective** source at its
recorded price. It retains legacy unkeyed retry semantics and event-mode authority,
not shared-admin identity. Dedicated PIN-authorized
`POST /api/admin/event/adjust-quantity` requires event/line IDs, desired integer
`quantity`, `expected_revision`, bounded `reason` and `operation_id`. Exact replay
returns the committed receipt; changed payload or stale new revision conflicts.
No-op corrections reject. SQL guards preserve sources, adjustments and linked audit,
validate ACTIVE/source ownership/revision and nonnegative effective quantities.
Audit uses `now_text` and fixed operator labels without PIN/contact fields.

Summary/CSV/PDF read original quantity plus signed adjustments once, retaining
original quantity and revision in the line response. No member consumption/debt,
payment, tax, refund or credit-note effect is introduced. Full-state EF-08 bundles
retain the new table, audit and receipts; restore remains isolated and requires
post-backup reconciliation. Same-candidate restart/recovery is v5; no historical
deployment upgrade approval or change to the original RL-06 v2 artifact is implied.
Manual positions, browser correction controls, finalization-wide revisions and
durable CSV/PDF/SMTP close repair remain outside this slice.

## DP-043 frozen additive v4 contract (not deployment acceptance)

Frozen schema v4 is `0004-personal-credit-ledger`, exact fingerprint
`18ee9efd5405fe904cc2a1c858b4fe7bd0bbcb05bf1bb1757646c005c84d9808`.
Frozen v1/v2/v3 fingerprints, literal DDL and receipt checksums remain unchanged.
Every valid historical direct/sequential ledger suffix migrates additively in one
`BEGIN IMMEDIATE`; existing financial/contact/history rows are retained. Fresh
current state receives a direct v4 receipt, never fictional historical transitions.
Existing members start with an empty credit ledger (zero credit): no historical
inference, debt netting, provider top-up, settlement, refund or cash-out.

`credit_entries` holds exact signed integer EUR cents and durable payload-bound
operation IDs, balance snapshots, original-source and audit FKs. SQL guards reject
UPDATE/DELETE, replacement of originals, invalid source compensation, negative or
overflowing balances; linked audit rows are immutable. PIN-protected
`POST /api/admin/people/credit` offers `read`, `adjust`, `correct` only, with no-store
responses. Mutations require a freshly submitted PIN, explicit `confirmed=true`,
bounded reason and operation ID; corrections exactly compensate one original
adjustment once. Check, append and secret-free shared-admin audit are transactional;
exact replay returns its original result, changed payload conflicts. An optional
`expected_balance_cents` rejects stale new operations, not successful replay.
No contact fields are returned and credit never changes debt, events or payments.

Current migration/restart/recovery rehearsals target the same exact v5 candidate,
including populated original/compensating entries. These do not approve historical
deployment upgrades, and the original RL-06 schema-v2 NAS artifact is unchanged.
Legacy partial CSV is not full credit recovery; use the existing protected all-table
EF-08 snapshots/whole-state recovery into isolated new state. Post-backup activity
still requires reconciliation; no automatic replay or reversal is authorized.

## DP-042 frozen additive v3 contract (not deployment acceptance)

Frozen schema version 3 is `0003-private-member-contacts`, hash
`3c0e3fa8dadd069b1d09bc5338ed51ae3247187a2040b60e9499217d58d0ba00`.
It adds only `member_contacts`; no financial rows, base DDL or v1/v2 receipts
are rewritten. The checksum binds the frozen v2 source, v3 target and contact DDL.
Exact v1/v2 historical direct/sequential ledgers upgrade in one transaction;
recognized unversioned v1/v2 require explicit adoption then additive transitions.
Fresh/current-unversioned v3 establishes a direct v3 receipt, not fictional history.
All strict schema/ledger/timestamp/sidecar/future gates remain; replay is read-only.
The original RL-06 NAS artifact remains commit `3f9e9d36f572072600390dbdfff3dc611a1e24e6`,
schema 2. Current synthetic tooling targets the current v4 candidate only: it does not
retag that image, grant deployment/upgrade permission or prove device acceptance.
The current-image migration rehearsal verifies v1→v2→v3→v4 and reports actual version.
The Synology Compose rehearsal uses exact candidate v4 for same-schema restart
and independent recovery, and separately rejects frozen v2/v1 image downgrades
without state changes. It deliberately does **not** fabricate a v2→v3 deployment
preflight: that requires a separately reviewed migration compatibility decision.
Private contact responses are PIN protected and no-store; contacts are excluded
from exports/audit. Whole-state backups necessarily retain the contact table and
must stay protected under the existing recovery contracts. Clearing a contact does
not erase historical backups; broader retention/consent acceptance remains pending.

The following RL-02–05 sections retain historical contract descriptions; the v4
contract above supersedes their then-current version numbers, not their safety gates.

## RL-05 real additive transition (under verification)

v1 exact `090ea55a…`/original ledger/checksum retained. v2 adds nine empty provenance/
receipt/round tables, indexes and immutable/snapshot guards; no original rows/table
rebuild/source reconstruction. Exact v2 hash is frozen in migrations.V2_SCHEMA;
transition ID `0002-transaction-integrity` checksum binds source/target and literal DDL.
Current v2 exact schema:
`39dbd90c2aaefdc7437aef27e5ad16bb21db8b1583d2c51d855e50bec32209c5`.
Verified v1→v2 uses BEGIN IMMEDIATE, old row unchanged plus real second completion row;
fresh/current-unversioned v2 records direct establishment, not fictitious v1 execution.
Old exact unversioned v1 adoption establishes metadata then applies real additive v2.
Legacy default adds extension transactionally after old compatibility helpers; if a
versioned header exists dispatches to strict gate before SQLite opens, never WAL
recovery/behind-ledger normalization. Unknown/custom v1/partial/future/sidecars reject.
No new historical fingerprint. Independently prepared v1 fixtures test all original
tables/sequence and SQL faults/abrupt exit/repeat; recovered state remains separate.
Older application cannot be assumed safe on v2; image-only rollback unsupported.

## RL-04 current compatibility note (2026-11-24)

The historical RL-02/RL-03 descriptions below document their then-unchanged legacy
baseline. RL-04 now removes routine existing O/TI cost inference and round reset,
and retains existing default-product zero master costs. Missing default creation,
round master normalization, additive schema/prototype compatibility remain; no
history reconstruction or new adoption is authorized. Later served admin product
edits now also preserve historical snapshots **after strict adoption**.

No schema change: exact fingerprint `090ea55a…`, ledger ID/checksum, v1, opt-in,
pre-write inspection, metadata-only adoption, DELETE journal, repeat validation,
WAL rejection/no recovery and fail-closed support are unchanged. No dummy v2,
additional fingerprint or default activation. RL-04 full-state legacy/repeat,
independent prepared strict copy/API/new booking/payment/cashup/recovery scenario
uses synthetic data only; authenticity/FH-05/OQ-06/operational rollout remain open.

## Deliberately bounded rollout

**Default `legacy` startup is unchanged.** It still enables WAL, runs all existing
helpers, and may rewrite historical zero purchase-cost/profit snapshots. RL-02
does not approve that accounting interpretation or silently change every deployed
installation. No production migration/deployment/updater activation is included.

`DRINK_POS_MIGRATION_MODE=versioned` selects the separate contract. It is NOT a
drop-in mandatory upgrade: strict mode requires clean rollback-journal SQLite,
exact schema recognition and explicit adoption. It uses SQLite DELETE journal
mode (fresh SQLite default); existing WAL state is rejected before SQL opens.
Journal-mode concurrency/performance is an opt-in operational tradeoff requiring
isolated rehearsal. Normal request connection FK/busy-timeout semantics remain.
Do not remove the flag to bypass failed metadata checks or start older code on
versioned state: legacy/older code does not enforce this ledger.

## State machine and supported transitions

| Observed state | Decision / implemented transition |
| --- | --- |
| Path absent, no sidecars | `fresh-permission-required`; only explicit `DRINK_POS_ALLOW_FRESH=1` permits authoritative initialization → v1 |
| Exact recognized current application schema; user_version/application_id=0; no ledger | `recognized-unversioned`; only explicit `DRINK_POS_ADOPT_LEGACY=1` permits **metadata-only** adoption → v1 |
| Exact application + ledger definitions, complete matching v1 record, PRAGMAs consistent | `versioned-current`; verify and start, **no migration or normalization repeated** |
| user_version > 1 | `future-version`; reject, no downgrade |
| Missing/contradictory/empty/unknown-ID/checksum/incomplete ledger, foreign application ID | Non-success; reject, never manufacture old records |
| Unknown/equivalent-but-different schema, custom object, prototype, partial/empty existing file | Non-success; no initialization/reset/automatic import |
| WAL header or any -wal/-shm/-journal file, including orphan sidecars without main DB | `recovery-required`; no SQL opens, preserve evidence |
| Corruption/FK violation, inaccessible path, concurrent observed change, links/reparse points | Non-success; preserve state and investigate |

No v1→v2 business/schema upgrade is implemented or claimed. The single ordered ID
`0001-establish-current-baseline` establishes a **new** contract, not fictional
historical execution. Source version 0 means unversioned recognized schema or fresh
absence, not a supported historical release number.

## Ledger / authority

SQLite `PRAGMA user_version=1`, `PRAGMA application_id=0x44504F53` and the exact
`schema_migrations` table/row must agree. None is authoritative alone. One row:

- target_version=1, source_version=0, ordered migration_id above;
- checksum: SHA-256 of frozen ID, recognized schema and exact ledger DDL;
- source_schema_sha256: exact current fingerprint for adoption, empty only fresh;
- target_schema_sha256: exact application fingerprint (ledger objects excluded);
- kind=`initialize` or `adopt`, actual timezone-aware completion timestamp.

Only complete records commit. There is no persisted `running`/failed record that
can be mistaken for completion; transaction failure leaves old metadata. The
filesystem lock/hot journal can identify interrupted execution. Unknown ledger
objects/rows/IDs/checksums/timestamps reject. Checksums are integrity evidence,
**not authenticity** or hash of all executed initialization/helper code. RL-01
release identity separately hashes named migration dependencies including the new
module. A future migration needs its own reviewed frozen ID/checksum/transition.

Recognized exact schema fingerprint:
`090ea55aa19289c833f2010950722d4eb443c1b567068cbdc04217e1a25256a2`.
It is SHA-256 of ordered sqlite_master(type,name,tbl_name,sql), canonical JSON,
including indexes/sequence, excluding only ledger objects. Verified synthetic
current schema from baseline `65d7a869854a15cfa5ef78c98153bc35306f629b`;
**no authentic published historical artifact has been verified**. Standard fixtures,
fresh initialization and actual image rehearsal independently reproduce it.
Custom audit triggers/indexes, missing payment index, equivalent SQL spelling and
prototype tables deliberately fail strict adoption. No universal release support.

## Read-only gate and execution boundary

`python -B -m app.db.migrations <explicit-state.db>` (image: `python -B -m
db.migrations <explicit-state.db>`) prints sanitized state/version/evidence JSON,
deployment_authorized=false. Exit 0 means recognized schema or valid ledger only,
NOT authorized migration/rehearsal/deployment; other states exit 2. No runtime or
environment-default DB discovery/import, no files created, no repair, no providers.

Before any write, guard explicit path/parents, sidecars and rollback-journal header;
open `mode=ro`, query_only/trusted_schema=OFF, BEGIN read transaction and verify
integrity/FKs/exact schema/ledger. No immutable reads. Observe size/mtime/identity
and recheck sidecars after read; trusted quiesced parent/storage remains necessary
(not hostile-directory-owner or arbitrary active-writer consistency proof).

Only after positive permission/compatibility: create parent if fresh, exclusive
0600 `<db>.migration-lock`, fsync PID, re-inspect. Existing SQLite opens `mode=rw`
so disappearance never creates replacement; fresh uses O_EXCL 0600. BEGIN IMMEDIATE,
timeout 0 rejects concurrent SQLite writers, recheck prerequisites inside transaction.
Fresh authoritative SQL/helpers execute without their old WAL/files/commit side
effects. Adoption executes **only ledger DDL/DML/PRAGMAs**, never business tables.
Verify exact target schema/full integrity/FKs/ledger before COMMIT. Rollback on
Python errors/interruptions; no retries. Ordinary cleanup removes only owned lock.

Valid v1 repeat startup is inspection-only for SQLite. Optional message initialization
runs **after** success/commit via unchanged helper (bundled defaults if I/O fails).
It remains outside SQLite atomicity and retains its old check/write race. WAL is
never enabled in the opt-in path. No financial/table/default normalization on repeat.

## Financial preservation: findings, not approved accounting policy

Legacy backfill predicate is zero/current item EK>0, not row provenance. It updates
order_lines.unit_purchase_price_eur, transaction_items.unit_purchase_price_eur,
purchase_total_eur and profit_eur; signed quantities are multiplied by current EK.
Nonzero snapshots are usually retained, but round-name/item-ID rows are unconditionally
reset to zero cost/profit=sales. Default product zero EK becomes configured default,
round product cost is forced zero/active/unarchived. Prototype positive orders use
current date/prices/EK; originals retained but this is inferred, not old evidence.

**Implemented preservation**: existing strict adoption/repeat never invokes these
helpers or changes historical/master financial data, including ambiguous zeros,
nonzero round snapshots, signed transaction details, payments, audit, debt and
sequences. Fresh initialization retains original defaults/calculations with no
preexisting history. No approved cost calculation rule is introduced. Missing
defaults/normalization in an adopted installation remain as found; runtime setters
and current booking/payment calculations remain unchanged. OQ-06 is still open.

**Proposal only**: retain all factual snapshots including zero; represent inferred
costs separately with provenance after explicit owner decision. No in-place history
repair or automatic old-prototype import is authorized/implemented in strict mode.

## Recovery and rollout prerequisites

1. Obtain separate operator approval, identify all writers/config/images/secrets/
   artifacts/queues. Stop/drain all writers; preserve exact DB AND sidecars before
   recovery. Never delete WAL/journal files merely to pass the gate.
2. Resolve journal/WAL recovery using SQLite and verified EF-08b/EF-08c procedures
   on isolated copies. Explicitly checkpoint/close/prepare clean DELETE-journal
   state for strict rollout; not performed by gate. Verify integrity/FKs/full state.
3. Create/verify EF-08b all-writer-quiesced bundle and independent EF-08c recovery
   evidence. Run unchanged isolated RL-01 preflight rules and a separately approved
   synthetic/installation-specific rehearsal. Strict extra-schema rejection requires
   its own fingerprint/path review, never dropping production audit objects.
4. Only with separate activation authorization select versioned mode and exact
   adoption flag. Remove fresh/adoption permissions after completion. Keep writers
   held until ledger/state/API/artifact/financial acceptance. No automatic upgrades.

Failure before decision/first-write leaves all state untouched. After permission,
new dirs/lock/empty fresh DB can remain independently of rolled-back SQLite; fresh
failure can leave zero-length or schema-empty file that is NOT fresh on next run.
Process kill before commit leaves hot journal/stale lock, no completed ledger; gate
refuses until explicit recovery. Ordinary lock cleanup failure after commit can
report failure with completed DB: inspect, don't blindly rerun. Prove no lock owner
runs before any separately authorized lock cleanup. No automatic deletion/reset.

Restore pre-migration EF-08b bundle into an **independent nonexistent root**, verify
all tables/sequence/schema and exact artifacts with bounded event-path relocation;
preserve failed original. Binding compatible image/code is separate. Image-only
downgrade is NOT DB rollback. Post-snapshot payment/mail/transactions/client queues
require human reconciliation, no payment retry/reversal/invoice resend. Controller/
power-loss fsync/locks/remote storage/capacity and Windows ACLs need operational proof.

## Evidence and limits

DP-024 deterministic tests cover fresh/current/missing ledger/valid/future/unknown/
prototype/partial/corrupt states, NULL and duplicate payment IDs, active WAL/journal,
DDL/data/precommit exceptions, abrupt exit 37, actual two-process migration contention,
existing SQLite writer, storage/permission faults and separate EF-08b recovery.
Real ENOSPC is **simulated**; no disk filling. POSIX read-only permission exercised
on Linux non-root; Windows ACL not inferred. Original legacy risk tests remain.
Served financial regressions run additionally under versioned fresh startup;
actual image rehearsal verifies all original tables, costs/zero snapshots/API/repeat/
independent recovery with network disabled. Full image/start/restart/DR gates remain.
Results/exact final SHA/CI receipts are in progress/handoff and PR, not assumed here.

### Recommended next bounded package (proposal only)

RL-03 owner-authorized decision package now documents the source-only compatibility
inventory and proposed A/B/C financial policy in `financial-history-policy.md` /
`legacy-adoption-inventory.md`. No option approved, no extra adoption fingerprint
implemented. **Important scope clarification:** strict adoption/repeat preserves DB
values at startup, but served `admin_update_drink` still rewrites historical zero
costs/profit in either mode. Exact preservation of all future API writes requires
a separately approved financial change, not merely the RL-02 flag.

RL-03: explicit owner decision for preservation of zero/nonzero round snapshots and
prototype inference; inventory only sanitized schema metadata or independently
authorized historical artifacts; approve one additional exact legacy fingerprint
and metadata-only adoption fixture if warranted. Prove an actual required v1→v2
transition with its own failing regression/atomicity/recovery contract only after
that policy. Do not manufacture a dummy accounting migration or turn this optional
gate into mandatory deployment orchestration. Tested-artifact promotion/provenance
and EF-08a Windows publication reliability can be separately bounded packages.
