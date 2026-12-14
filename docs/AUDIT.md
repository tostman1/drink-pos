# Technical findings and evidence limits

This register records risks and unresolved evidence, not implementation authority.
Current integration and operational state: [STATUS](STATUS.md). Product targets:
[product-operability](product-operability.md). Decisions: [DECISIONS](DECISIONS.md).
Completed delivery receipts remain in Git/PR history; historical reproductions do
not describe current code after the scoped RL-04/RL-05 fixes.

## Current findings

| Finding | Disposition and mandatory boundary |
| --- | --- |
| SYN-001 — initialization diagnostics | OPEN. Owner reports insufficient diagnostics during successful isolated DS224+ initialization. No transcript or specific failing input supplied; do not invent a cause. Future authorized work needs synthetic stage/cause/recovery and safe-repeat evidence, without secrets. Startup success does not close this. |
| EF-08a Windows publication denial | OPEN. Directory rename intermittently raised `WinError 5`; successful reruns are not a fix. Independent recovery does not change EF-08a or authorize retries. Retain platform-specific reproduction and operator acceptance gaps. |
| Compatibility shell / partial extraction | Served `main → application → routes/registry → legacy_main` remains authoritative. Extracted orders/payments/rounds and unreferenced static modules are not equivalent implementations. Characterize actual HTTP/lifecycle behavior before replacing a seam. |
| Agent immediate round charge / OQ-01 | Served agent delegation immediately approves/charges a round request. Confirmed behavior and potential authorization risk, not permission to silently change it. Resolve intended policy before implementation. |
| Limited authorization / privacy | Local-network PIN/token and in-memory rate limits are not proof of public-product security. PIN-only private contact maintenance is integrated; fresh action-bound settings authorization and protected secrets remain planned. Legacy SMTP/PIN TEXT storage is a migration risk. |
| Non-atomic invoice/mail/DB effects | Existing CSV → PDF → SMTP → close ordering can leave uncertain delivery. Preserve behavior and failure evidence; no blind retry or exactly-once promise. OQ-02/03 remain unresolved. |
| Configuration/import/lifecycle coupling | Reloaded globals and duplicate configuration require isolated tests and one-seam parity, not speculative DI/ORM replacement. Existing FastAPI/TestClient deprecations remain visible. |
| Legacy production updater | Mutable `stable`/always-pull, force-recreate/prune/timer defaults are unchanged, not safe test/update defaults. Release preflight and strict migration tools do not authorize arbitrary live upgrade/downgrade or rollback. |
| Product gaps | Private contacts, zero-opening credit ledger, bounded reminder rules/manual no-link synthetic previews and attempt history, and local exact nonpayable payment claims are integrated partial functionality. Payable links, credit settlement/allocation and live reminder delivery remain absent; SumUp/events remain partial. Local credit/reminder UI work is not yet integrated (STATUS). Existing events/discounts/invoices, exports, messages, polling and recovery tools must be extended, not declared missing or replaced wholesale. Production fake-provider guard is implemented, not full activation acceptance. |
| External acceptance | Owner-reported NAS initialization/install/startup/health/proxy/access closes only those steps. Trusted TLS/ACL/devices/installed-PWA/offline/full finance/provider/SMTP/independent keys/images/offsite/immutability/timed recovery/reconciliation remain pending or partial. All PO-V01–21 pending. |

## Financial-history findings: scoped fixes versus unresolved history

Engineering severity is prioritization, not CVSS, observed production loss, legal
accounting policy or permission to repair data. High means original preservation
or adoption-readiness risk; medium means reporting/audit interpretation risk.

| ID / severity | Distinct original finding | Current disposition / preservation gate |
| --- | --- | --- |
| FH-01 — High | Admin master edits overwrote historical zero EK, purchase totals and profit, including paid/closed/versioned rows; master audit lacked affected before-images. | RL-04 removes routine historical UPDATEs and adds preservation/audit-fault/concurrent-booking regressions. Master editing remains; no recovery of already overwritten originals claimed. |
| FH-02 — High | Legacy startup reset nonzero round O/TI snapshots without correction provenance, leaving RE/event populations asymmetric. | RL-04 removes snapshot resets. Retain recorded zero/nonzero originals; no assumption that nonzero is erroneous or retrospective correction. |
| FH-03 — Medium | Read-time zero-profit fallback and differing report bases reinterpreted stored zero without a DB write. | RL-04 reads stored paid profit including zero in statistics/preview/export. Raw item exports and cross-concept accounting are not silently reconciled; old exports are not restated. |
| FH-04 — Medium | Member/payment/admin negative corrections reduced O quantities but omitted signed TI; T-only records existed, not an absence of all audit. | RL-05 appends source-linked signed details for new operations with serialized/idempotent decisions and correction-only payment. Round addendum preserves exact tracked deduction/reversal provenance. Historical T-only, partial or NULL-parent records remain unverified, never reconstructed; broader OQ-06 remains OPEN. |
| FH-05 — High conditional adoption readiness | Authentic historical installation/release provenance and a supported historical fingerprint are not established. This is not a defect in the strict gate: unknown shapes reject. | OPEN. Eight source-defined fresh schemas from 113 reachable commits and synthetic S5→S6→S7→S8 ALTER shapes do not authenticate an installation. ALTER `c07c9c55…` differs from fresh S8 `090ea55a…`. Require authenticated source/image/DB provenance and sanitized metadata for separately approved one-fingerprint investigation. Matching columns, mutable tags and synthetic fixtures are insufficient. |
| FH-06 — High | Routine zero-cost inference/default replacement changed signed historical linked TI asymmetrically versus NULL-ID/manual/RE/event populations, without provenance. | RL-04 removes routine inference while retaining default-zero master and existing additive compatibility. No numeric-zero-as-missing assumption, current-cost reconstruction, automatic prototype adoption or invented historical facts. |

Source/write/population matrix and policy options:
[financial-history-policy](financial-history-policy.md). Exact correction contract:
[correction-audit-contract](correction-audit-contract.md). Schema provenance:
[legacy-adoption-inventory](legacy-adoption-inventory.md) and its JSON inventory.
Historical reproduction methods remain in `tests/test_financial_history.py` and
Git history; current preservation methods characterize the scoped fixes.

R5-01/02 are resolved and integrated, not pending second review. New round reversal
contributes opposite VK rather than +abs(VK) twice; stored cost/profit/paid snapshots
and physical consumption remain unchanged. Read-time complete ordinary/round
relationship validation rejects missing/contradictory links. New member-decision
receipts carry exact parent transaction identity; old NULL-parent receipts remain
unverified. `tests/test_review_reporting.py` covers reporting, replay, incomplete
provenance, malformed/multi-parent records and timestamp boundaries. No historical
repair or provider effects follow from these fixes.

## Verification limits

- Strict opt-in migrations cover approved fresh/exact-current paths and later
  additive v2 only. Unknown/custom/prototype/future/partial/WAL states fail closed;
  no universal historical support or accounting approval. See
  [migration-safety](migration-safety.md) and RL-02/RL-05 contracts.
- All financial repro/recovery fixtures are synthetic. Authentic historical
  adoption and OQ-06 remain unresolved; no test recreates overwritten originals.
- Automated ASGI/browser/container/rollback/lock/permission/recovery checks do not
  establish target iPad/mobile, installed-PWA upgrade, real provider/mail or timed
  operator readiness. Manual MV-01–06 live in [Standard Checks](standard-checks.md).
- Dependency audit checks advisory databases, not penetration testing or complete
  supply-chain assurance. Test counts are not line/branch coverage percentages.
- Empty GitHub release/deployment observations do not inventory registries or
  external runtimes. No credentials, production DB, NAS or real services were
  accessed during hygiene. Unchanged RL-06 installation evidence is preserved in
  [its contract](rl-06-contract.md#preserved-installation-artifact-evidence).
