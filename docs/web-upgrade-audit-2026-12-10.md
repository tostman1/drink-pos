# Drink POS web app and Synology upgrade audit

**Upgrade verdict: hold pending current installation evidence and acceptance.**
The last recorded production image resolves to `fb08128`. The separate RL-06
test installation was verified on the DiskStation at `3f9e9d3`. Three local
source rehearsals pass against target `613ff71`. The audit also confirms
payment and event delivery defects in the target runtime. Confirm the current
production image, schema and relevant flows before an upgrade decision.

This record preserves historical source and reproduction evidence at
`613ff7195428063e875b9b5d301273c1b4613407`. The
[retrospective evidence map](web-upgrade-requirements.md) links DP-001–025 to
observed flows. The [work package index](web-upgrade-work-packages.md) tracks
proposed remediation and acceptance. The [current handoff](HANDOFF.md) records
the later documentation integration and CI outcome.

## Reviewed revisions and deployment evidence

| Revision | Provenance and comparison | Conclusion |
| --- | --- | --- |
| `613ff7195428063e875b9b5d301273c1b4613407` | `refs/heads/main` returned by Git and GitHub. Clean clone before audit edits, local branch `audit/independent-web-upgrade-20261210`. | Audited main and runtime baseline. [Source](https://github.com/tostman1/drink-pos/tree/613ff7195428063e875b9b5d301273c1b4613407) |
| `fb0812837694949dc6d228b781f2aa7af2b29d98` | Owner's Docker record for the running production `drink-pos` on November 22 at 23:47 UTC pins a public GHCR digest. Matching OCI and runtime config metadata independently identify this SHA. Target delta is 91 commits and 111 files. | Last historically verified production image. Its local synthetic legacy upgrade adds nine tables and preserves selected existing financial fields, debt, reports and event files. Confirm the live deployment and schema separately. [Delta](https://github.com/tostman1/drink-pos/compare/fb0812837694949dc6d228b781f2aa7af2b29d98...613ff7195428063e875b9b5d301273c1b4613407) |
| `3f9e9d36f572072600390dbdfff3dc611a1e24e6` | Owner's November 24 DSM transcript records `verified-test-installation` after synthetic v2 initialization and a healthy `drink-pos-test` container. Branch artifact `14924980940` is separately identified by the retained RL-06 receipt. Git comparison to target is 7 commits and 15 files. | Historical **test** installation. App, PWA worker, migrations, requirements files, Dockerfile, Compose, deploy scripts and workflows have zero diff. The differences are governance/docs and the CI waiter/test. [Receipt](HANDOFF.md) · [Delta](https://github.com/tostman1/drink-pos/compare/3f9e9d36f572072600390dbdfff3dc611a1e24e6...613ff7195428063e875b9b5d301273c1b4613407) |
| `250a4e6d3e4180b469d4f2a91623b60f2fd1ed72` | Preserved original handoff. Git comparison to target is 90 commits and 110 files. | Historical comparison shows substantial changes to financial history, keyed corrections, round attribution, schema gating, PWA behavior, recovery and image verification. Installed provenance remains open. [Delta](https://github.com/tostman1/drink-pos/compare/250a4e6d3e4180b469d4f2a91623b60f2fd1ed72...613ff7195428063e875b9b5d301273c1b4613407) |
| `28f3baa4f6186fda334173c546ba784df50c57d2` | PR #15 candidate reviewed against audited main. The exact PR #12 head `ac5b7e73fd12e67ac66e427abc93b5a524e650ca` is its second parent. | Both are now integrated through the PR #15 merge at `d749d21e7b4a2fa010fff2e43733641a139fc5d5`. DP-026–040 and RL-07–11 describe planned behavior. The integration changed 13 documentation files. [PR #15](https://github.com/tostman1/drink-pos/pull/15) · [PR #12](https://github.com/tostman1/drink-pos/pull/12) |

Production image provenance comes from the owner's previously supplied Docker
inspect output. The immutable reference was
`ghcr.io/tostman1/drink-pos@sha256:b81bf0a91f693122aa69167773843e4268f493c3ac1c1ab7f9cbf8bba74cfd43`.
The registry index selects AMD64 manifest
`sha256:4be085c6b4fed92de734b99e2891dcaf692c06a42ed413c319aa1dd4634e162c`, with
config `sha256:a5a41327436ef3bf8d0f453313b54687ae16df85b9546696d9e65cdc09643097`.
The hash of each returned object matched its reference. The config ID matched
the owner's container record. Both OCI revision and `APP_BUILD_COMMIT` in the
config resolve to `fb08128`. The owner's record also showed the backup container
using `stable`; verify both services' current identity before rollout. Registry
verification used only public metadata for the exact digest.

The RL-06 handoff records archive, config and index identities separately, plus
the **December 8, 2026** artifact expiry. The November 24 owner transcript is
stronger evidence for test installation and startup than the then-pending Git
handoff. It does not report completed HTTPS, device, offsite or operator work.
Availability of the retained archive remains unverified. For current deployment,
match the running image ID to verified metadata and obtain schema mode and
fingerprint from an authorized isolated backup. `/api/config` includes build
metadata. `/health` checks basic availability. [Build metadata](../app/core/build.py)
· [Release safety](release-safety.md) · [WP-01](wp-01-contract.md)

If the installation uses the historical handoff or another pre-v2 build,
perform the real source-to-target reconciliation from a disposable copy. The
strict migration recognizes exact schema states, initializes explicitly, and
adds v2 provenance while preserving older records. Legacy startup remains the
default and has a partially applied DDL failure case. An older image may reject
an advanced schema. Rehearse restore of the exact old image and verified state
into a separate root, with post-backup writes retained for reconciliation.
[Migration safety](migration-safety.md) · [Named release rehearsal](synology-test-deployment.md)

## Historical verification

Local runs used an isolated Linux checkout, Python 3.12.16, Node 24.22.3,
checksum-verified age v1.3.2 and a fresh dev environment. FastAPI 0.166.0,
Pydantic 2.14.4 and Playwright 1.65.2 reflect the local resolution. Verification
used synthetic data and mocked provider/mail boundaries. The prior OpenCode
report supplies the Windows browser run and the independent cancellation and
production-override evidence. The two checkouts remain distinct.

| Check | Result and coverage |
| --- | --- |
| Local HTTP smoke, `test_runtime_contracts.py` | **8 passed.** Fresh startup, public pages, ordinary booking, cashup/debt, correction failure, archived history and authorization boundaries. |
| Local `python scripts/standard_checks.py` | Ruff, formatting, Python and JavaScript syntax, 25-ID traceability, **350 passed / 1 Windows-only skip** and `pip_audit` passed. Overall exit 1 at browser launch. Chromium download returned HTTP 403 and the host launcher lacked its executable. Final local diff check was run separately. |
| Exact main GitHub Actions | Run `45582091244`, attempt 1, **success** for both Python 3.12 and 3.13 on Node 24 and non-publishing container verification. Publication job skipped as configured. Already completed on the verified SHA, so one retrieval of run and jobs sufficed. [Run](https://github.com/tostman1/drink-pos/actions/runs/45582091244) |
| Last recorded production source rehearsal | **Passed**, `fb08128` → `613ff71` with disposable data and default legacy startup. 17 source tables grew to 26. Selected fields from five original financial and event tables, open totals EUR 0.00 and 2.50, net quantity 2 and the CSV/PDF hashes matched. SQLite integrity and foreign keys passed. Both revisions ran locally from source with current resolved dependencies. |
| Local same-data RL-06 source rehearsal | **2 passed.** Legacy `user_version=0` preserved 26 tables. Strict v2 preserved 27 including the ledger. Candidate-source setup, target startup and old-source startup returned identical schema and logical hashes, open totals EUR 0.00 and 2.50, and CSV/PDF hashes for each mode. One keyed replay, one signed correction, cashup, one cash payment and a separate event close went through served routes. SQLite integrity and foreign keys passed. |
| Local opt-in financial and delivery regression checks | **1 positive control passed, 3 intentional failures.** A complete card success settles once including keyed replay. A success missing amount and a success missing currency each produced a paid entry and closed debt. Initial event close returned 500 during the audit write, retry returned 200, and the mocked mail boundary was called twice. |
| Local platform and actual deployment | Local Docker and Chromium were unavailable. The attached OpenCode report records a successful loopback Chromium smoke on Windows. The exact-SHA CI container checks corroborate the committed source. DSM permissions, HTTPS, mobile and installed PWA/offline, real integrations and operator restore remain open. |

The source rehearsals and opt-in checks record findings from the isolated
audit environment. The maintenance session used those results as historical
evidence. The completed run above covers the audited SHA. See the
[integration receipt](PROGRESS.md#pr-integration-and-web-upgrade-documentation--2026-12-10)
for later exact-main CI.
For subsequent authorized code changes use [the deterministic waiter](standard-checks.md#deterministic-ci-waiting--ef-03)
once per required run, bound to the exact candidate SHA and required jobs.

## Findings and ownership

F00–F10 and WP-01–11 retain the IDs from the supplied audit. Priority describes
impact on the flow or upgrade. A source-level maintenance risk can be real even
when the unused code never executes in the current app.

| Finding | Evidence and consequence | Confidence / work package |
| --- | --- | --- |
| F00 · P0 · Current installed identity | Prior Docker evidence and the registry identify the November production image. The test transcript identifies the separate RL-06 build. Current production source, schema, volume and restore evidence remain open. | Historical identity confirmed. Current evidence gap remains. [WP-01](wp-01-contract.md) · [WP-11](wp-11-contract.md) |
| F01 · P0 · Card finality | Cancellation marks the session locally before termination completes. Active holds select only created/sent/pending, and timeout/expiry move sessions outside that selection. Cash can proceed while an external card outcome is still uncertain. The existing manual-cancel test expects local unlock and the late-success test retains card settlement. [Served logic](../app/legacy_main.py) · [Existing tests](../tests/test_backend.py) | Prior controlled reproduction corroborated by source and passing characterization tests. [WP-02](wp-02-contract.md) |
| F02 · P0 · Settlement proof | Service normalization yields an absent amount or currency, while settlement checks amount only when present and falls back to configured currency. Both simulated responses closed real local debt and wrote a paid row. Provider currency is ENV input while booking and reporting use EUR. Confirm supported currency before promising portability. [Normalization](../app/services/sumup.py) · [Settlement](../app/legacy_main.py) | Independently reproduced for omitted fields. Currency support is a configuration decision. [WP-03](wp-03-contract.md) |
| F03 · P0 · Production mode | A production override can select the mock provider. The established test explicitly expects that mode. The supplied audit reproduced paid history without real payment. The existing status panel distinguishes configuration fields and reader status imperfectly. [Provider selection](../app/legacy_main.py) · [Policy conflict](../tests/test_backend.py) | Prior controlled reproduction and direct source confirmation. [WP-04](wp-04-contract.md) |
| F04 · P1 · Invoice delivery | Event close generates CSV/PDF, sends mail, then commits the close/audit. Database audit failure after the send leaves a retryable event. The served fault test records two mocked sends. [Event service](../app/services/events.py) · [Close route](../app/legacy_main.py) | Independently reproduced. [WP-05](wp-05-contract.md) |
| F05 · P1 · Roadmap drift | The audited main checkpoint still described PR #14 as pending after its merge. PR #15 brought the reconciliation of PR #12 and integrated governance into main. [PR #15](https://github.com/tostman1/drink-pos/pull/15) | Resolved by the documentation integration. [WP-06](wp-06-contract.md) |
| F06 · P1 · Duplicated rules | Served `get_open_lines` uses positive quantity across open and closed tallies. The extracted `services.orders.get_open_lines` filters on `event_open = 1`. Wiring it at the cash seam would hide valid unpaid closed-tally debt. [Served rule](../app/legacy_main.py) · [Extracted rule](../app/services/orders.py) | Source divergence, reproduced legacy behavior in standard test. [WP-07](wp-07-contract.md) |
| F07 · P1 · Agent scope | The supplied OpenCode audit reports an active global wildcard grant. That grant is wider than the requested named-path and command permissions. The Drink POS repository has its own instructions. | Host configuration reported in original audit. Effective local OpenCode permissions need a named-scope check on that host. [WP-06](wp-06-contract.md) |
| F08 · P1 · Operator navigation | Admin has eight tabs, with event controls and invoices together and mail under that same tab. Display has its own simple/expert controls. The normal list also enters event/admin work. Operators need to locate daily operations quickly and understand uncertain outcomes. [Admin](../app/admin.html) · [Booking](../app/index.html) · [Kassa](../app/kassa.html) | Source inspection and established browser smoke. Device ergonomics unmeasured. [WP-08](wp-08-contract.md) |
| F09 · P2 · Artifact identity | Synology Compose uses mutable `stable` with `pull_policy: always`. Dockerfile base and runtime requirements use floating ranges. Different dependency resolution can produce different artifacts from the same commit. [Synology Compose](../compose.synology.yaml) · [Dockerfile](../Dockerfile) · [Runtime dependencies](../requirements.txt) | Confirmed source evidence. [WP-09](wp-09-contract.md) |
| F10 · P2 · Reuse | Admin can edit people, drinks, prices, messages and invoicing. Initial seeds, `1 Runde`, EUR, fee/default rounding policy and shared PIN boundaries encode specific product assumptions. Reported consumption is not a physical stock ledger. [Requirements](../REQUIREMENTS.md) · [Runtime](../app/legacy_main.py) | Source inventory. [WP-10](wp-10-contract.md) |

The served seam runs `app/main.py` → `app/application.py` → the route registry
and `app/legacy_main.py`. Route groups organize metadata. Protection and
business rules live in the served handlers and services. A normal booking
checks a stable person/item/operation, records the consumption-time snapshot
and committed result, and feeds reports. The signed linked correction preserves
original records. Cashup groups the current tally, while debt remains payable.
The standard tests exercise concurrency, stale revisions, duplicate operation
keys, and injected database-write failures. Named-event adjustments take a
different additive/aggregate route with stale-event protection and no replay
key. A repeated successful +1 has another effect. Clarify recovery feedback and
intended input semantics before introducing deduplication to that flow.
[Runtime assembly](../app/application.py) · [Integrity tests](../tests/test_transaction_integrity.py)

## Settings and operator tasks

| Actor and task | Current entry | Proposed location and acceptance |
| --- | --- | --- |
| Member books or checks a balance | Main list, person popup, separate Self-Pay | **Buchen** and **Mein Stand** keep the normal booking path short. Show pending offline bookings and payment availability on the task that needs the state. |
| Cashier settles or reviews a change | `/kassa`, detail actions and changes elsewhere in admin | **Kassa** → Offene Beträge, Anfragen, Bezahlen. Preserve server revision checks, payment holds and existing shortcuts. |
| Operator closes a tally or named event | Event controls on main/admin, event-settings tab | **Betrieb** → Tagesabschluss, Veranstaltung. Give event close, artifacts and delivery state clear labels. Preserve review before close. |
| Admin maintains people and catalog | Namen, Artikel & Preise, Nachrichten | **Verwaltung** → Personen, Getränke & Preise, Nachrichten. Preserve archived records and invoice history. |
| Admin finds reports and files | Statistik, Verlauf & Export | **Auswertungen** → Verbrauch, Zahlungen & Korrekturen, Exporte. Keep consumption and settlement totals distinguishable. |
| Admin configures the app | Einstellungen, Darstellung, Rechnung / Veranstaltung | **Einstellungen** → Verein & Rechnung, E-Mail, Darstellung, Zugang, Zahlungen. Keep low-frequency provider credentials and delivery settings under their own task with existing and planned authority clearly indicated. |
| Deployment operator reviews maintenance | CLI and deployment guides | **System** can be evaluated under the operability roadmap once status, recovery and update permissions are decided. |

Use the existing routes/deep links and German labels. Measure navigation depth
on the actual tablet and phone. In keyboard-only runs verify focus, operation
feedback, return from dialogs and recovery after an uncertain response. Preserve
unsaved invoice and SMTP edits and the distinct test recipient. The current
`sessionStorage` PIN is a present implementation detail. PR #15 documents a
future stronger authorization model. [Work on navigation](wp-08-contract.md)
· [Operability specification](product-operability.md)

## Coordinator and implementer evidence

The supplied OpenCode audit attributes cashier/event/settings/UX review to
Implementer Qwen and the independent payment reproductions to Implementer Sol.
It found generic role definitions, with no inherited Notenarchiv-specific
paths or test commands, and a global wildcard permission in the OpenCode
configuration. The Windows configuration and OpenCode runtime were unavailable
in this workspace. The local coordinator reviewed the repository and ran the
checks above without fresh delegation. WP-06 records how to verify the effective
permissions with the actual host definitions. The Notenarchiv quality standard
here is clear ownership, exact revision evidence, durable receipts, executable
regressions and independently reviewable packages.

The next decision is authentic deployment identity in parallel with WP-03 and
the bounded production-provider rule in WP-04. Decide provider finality in
WP-02 before changing when alternative settlement is allowed. WP-05 can proceed
independently as an event delivery contract and regression.
