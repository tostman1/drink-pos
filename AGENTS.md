# Drink-POS engineering contract

## Read first

Read the current checkpoint at the top of `docs/HANDOFF.md` and `docs/PROCESS.md`
first. On first inspection of a work package, read the relevant sections of
`REQUIREMENTS.md`, `ARCHITECTURE.md`, `DECISIONS.md`, `docs/AUDIT.md`,
`IMPLEMENTATION_PLAN.md`, and `docs/standard-checks.md`. Expand to full files only
when scope/conflicts require it; do not reload historical receipts or reconstruct
unchanged context. On resume refresh only state that could have changed. This is
rehabilitation of an existing application, not permission to rewrite it. Use
Drink-POS code, tests and requirements as the application baseline; do not import
another application's architecture or business rules. Historical agent prompts are
background, not approval to execute every proposed refactoring.
Also read `docs/product-operability.md`: owner-approved target requirements,
explicitly planned, with open architecture choices and acceptance gates.

Codex/fresh-environment setup is in `docs/standard-checks.md#fresh-codex-environment`.
Use the branch/exact delivery SHA in the current handoff PR, not stale historical
branch instructions. On 2026-12-13 the Product Owner rejected the existing RL-07a
mockup; a new local design will be separately commissioned later. Current authority
is functional RL-07b and RL-08/12–15 implementation, delegation, commits/pushes/PR
preparation and non-publishing CI. PR #17 is merged; PR #16 is closed as superseded.
RL-07a/comprehensive RL-07b GUI/UX and dedicated RL-09/10 GUIs are deferred; minimal
functional existing-UI access requires no mockup/design approval. Preserve financial,
migration, restart and recovery safety. Resolve affected PO-ADRs just in time.
Do not preserve, extend, commit or launch the rejected prototype.
No merge/deployment/live payment/mail is authorized. Agent execution
instructions stay English; product GUI stays German.

## Preserve behavior

- Follow the served runtime through `app/main.py`, `app/application.py`,
  `app/routes/registry.py` and `app/legacy_main.py`. Extracted modules are not
  automatically equivalent to the current handlers.
- Keep REST paths, request compatibility, import modes (`main` and `app.main`),
  SQLite migrations, snapshots, immutable audit history, and idempotency intact.
- Open debt and the current `event_open` tally are different. Named events use
  separate `event_sessions`/`event_lines`; do not conflate either with payment.
- Payment totals are server-calculated. Uncertain SumUp results never justify
  marking debt paid. Do not blindly retry payment-creating network calls.
- Offline writes remain limited to ordinary member drink bookings. Payments,
  rounds, corrections, event controls, and admin operations stay online-only.
- Preserve German UI wording, EUR, decimal-comma display, and CSV encoding.
- UI changes require a service-worker cache-version review and device checks.

## Safe execution

- Inspect Git status before editing; never discard somebody else's changes.
- Original handoff branch preserves `250a4e6d3e4180b469d4f2a91623b60f2fd1ed72`;
  owner merged PR #1 as `052c2bbc54f05f7c7d850feb8ad597a4e4868670`. Do not
  rewrite that branch or undo the owner merge.
- Work on separate feature branches from verified `main`; before delivery
  reconcile current verified main into the active branch, preserving valid work.
- No deployment, production image publication, production DB access, real
  payment, or email delivery without separate explicit authorization.
- Use disposable databases/message/artifact directories. Never run production
  Compose/update/restore scripts as a verification shortcut.
- Do not commit `.env`, secrets, runtime messages, databases, invoices, or backups.
- Do not delegate agents unless the user explicitly requests delegation.

## CI waiting is deterministic

Waiting is not reasoning: waiting for GitHub CI is mechanical work for the
deterministic helper, and LLM polling is forbidden. Use one
`python scripts/wait_for_ci.py` invocation per CI phase (branch/PR run, then
exact post-merge main), bound to the exact expected commit SHA and the required
jobs; the result is one final JSON stored outside Git. Defaults, flags, and the
exit/status contract are in [Standard Checks](docs/standard-checks.md#deterministic-ci-waiting--ef-03).
Missing, skipped, stale or failed checks are never success, and success is never
merge permission: review, exact-head guard, protection, and approval gates stay
unchanged.

## Binding product operability (owner approved 2026-11-24)

- Ordinary association administrators must install, configure, maintain and recover
  without SSH/CLI, manual SQLite/YAML/.env operations or developer assistance.
  Target: Paste Compose → Start → Browser → Guided Setup → Operate. DSM Container
  Manager is principal; support other Docker-compatible systems. Runbooks supplement,
  not replace, routine GUI journeys. These are future requirements, not a claim
  existing deployment/recovery interfaces already meet them.
- One simple Compose, minimal unavoidable image/port/persistent-volume inputs,
  one app service by default; justify extra isolation only for safety. No shared
  default admin PIN, activation on container start, default privileged container
  or Docker socket. A web app cannot change all host/container settings.
- GUI settings require typed/versioned persistence and explicit precedence/migration.
  Secrets need approved server-only protection, masking, rotation and independent
  key/new-hardware recovery; never plaintext API-key settings or stored-secret
  responses/browser state/JS/logs/CSV/receipts. Existing SMTP/PIN TEXT storage is a
  migration risk, not an approved secure-secret implementation.
- Every sensitive payment setting change requires fresh action-bound server-side
  admin PIN verification, warnings, confirmation and secret-free audit. Session or
  reused browser PIN alone is insufficient. Serialize against active/unresolved
  payments; retain original provider identities/reconciliation access on disable.
- SumUp incomplete/unverified/inactive/unavailable means no normal card/Self-Pay/
  fee/rounding controls or card-creation calls; backend fails closed/no provider
  request/fake payment. Cash remains subject to financial holds. Production must
  reject fake/test providers. Completeness/connectivity is not readiness/payment.
- Live acceptance tests use separate durable records, not member debt/beverage
  revenue; explicit live-test approval and fresh PIN required. Verify exact provider
  success; cancel acknowledgement/local timeout never proves failure. UNKNOWN stays
  held/intervention; no unsafe replay or automatic refund. Docs approval is not
  permission to run SumUp/SMTP tests or use credentials.
- Backup/restore/update GUIs reuse EF-08 and exact release/migration contracts.
  Drain all writers; restore to isolated new state, preserve old/failed/post-backup
  financial activity and reconcile before activation. Independent browser recovery
  must work without the main DB. Readiness is not container replacement permission;
  updates need a restricted execution boundary, not unrestricted host access.
- RL-07–RL-11 are planned and separately authorized; resolve PO-ADR gates before
  implementing recommendations. Preserve RL-01–06/EF-08 evidence and unchanged
  RL-06 artifacts. CI does not close DSM/mobile/PWA/provider/operator acceptance.

## Reviewable increments

Workflow: implement → test → commit → PR → CI → review → conditional merge →
exact main CI. Details, the failure path, and the durable checkpoint format are
in `docs/PROCESS.md`.

- Before a behavior change, identify a requirement ID and write a failing
  regression test.
- Keep one work package/small concern per commit; avoid repo-wide formatting or
  speculative layers.
- Missing tools, skipped checks, and warnings are evidence gaps, not passes.
- Update traceability, `docs/PROGRESS.md`, and `docs/HANDOFF.md`; use
  `git commit -F`, commit/push only when authorized and never merge a PR
  without approval.
