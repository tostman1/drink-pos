# Drink-POS engineering contract

## Start with bounded context

1. Startup: read this file and `docs/STATUS.md`; inspect Git status.
2. Planning: relevant sections of `docs/ROADMAP.md`, `docs/REQUIREMENTS.md`,
   `docs/DECISIONS.md` and `docs/PROCESS.md`.
3. Implementation: affected specifications, source, tests and interface contracts.
   Find mandatory financial/security/migration requirements via `docs/README.md`.
4. History: Git/PR evidence or archives only for a specific question. Historical
   instructions never renew authorization.

Expand reading only for scope/conflicts; on resume refresh only changed state.
This is rehabilitation, not permission to rewrite or import another application's
business rules. Agent instructions are English; product UI remains German.

## Ownership and delegation

- Coordinator owns scope, product/architecture decisions, preservation,
  integration, review and final verification.
- Delegate only with explicit current user authorization. Prefer
  `implementer-qwen` for bounded inventory, mechanical changes, routine code,
  tests and docs; use Sol for difficult diagnosis and high-risk independent review.
- Give a complete bounded task contract upfront: goal, owned files, interfaces,
  invariants, acceptance tests, verification scope and stopping condition, not
  whole-repository reading lists. At most one active subagent and one writer
  per shared file; branches do not remove schema/financial/integration dependencies.
- Both implementers execute autonomously. Never edit their active owned files;
  read-only findings wait for completion. No routine mid-task requirements, test
  suggestions or progress requests; interrupt only for safety/security, destructive
  action, ownership conflict, an invalid fundamental assumption or a safe-progress
  blocker. Review the returned diff/evidence, then send one consolidated bounded
  correction task if needed. Preserve useful step-limited work and continue with
  concise context where appropriate; do not automatically switch models. Give
  low-marginal-cost Qwen room to finish before spending on repeated intervention.

## Permissions and repository safety

- Do not request wildcard permissions outside the project unless strictly
  necessary. Prefer narrow permissions, explicit paths and specific commands.
- If outside access is unavoidable, explain why and request only the minimum.
  Never request broad home-directory, drive or unrelated-repository access for
  convenience. These rules apply to the coordinator and every subagent.
- Preserve uncommitted/untracked user work, credentials, DBs, backups, unmerged
  branches and uncertain worktrees. Inspect status before edits.
- Use a separate branch from verified current `origin/main`; reconcile current
  verified main before delivery without discarding valid work.
- No destructive reset, indiscriminate cleanup, forced worktree removal,
  unreviewed branch deletion, remote branch deletion or history rewriting.
- Delete only confirmed disposable explicit paths; report uncertain artifacts
  instead. Never modify global agent configuration.
- Do not commit secrets, `.env`, runtime messages, DBs, invoices, backups,
  temporary receipts or generated tools. Use disposable state/outside-Git results.
- No production DB access, deployment, image publication, real payment or email
  delivery without separate explicit authorization. Never use production
  Compose/update/restore scripts as verification shortcuts.

## Preserve runtime and financial behavior

- Follow `app/main.py` → `app/application.py` → `app/routes/registry.py` →
  `app/legacy_main.py`; extracted modules are not automatically equivalent.
- Preserve REST/request compatibility, imports `main`/`app.main`, SQLite
  migrations, snapshots, immutable audit history and idempotency.
- Open debt, `event_open` tally and named `event_sessions`/`event_lines` are
  distinct; none is interchangeable with payment or settlement.
- Totals are server-calculated. Uncertain results never mark debt paid; never
  blindly retry payment creation or assume cancellation/timeout means failure.
- Offline writes: ordinary member drink bookings only. Payments, rounds,
  corrections, event controls and administration remain online-only.
- Preserve German wording, EUR, decimal comma and CSV encoding. UI changes need
  service-worker cache-version review and actual device checks.
- Financial changes require correction/audit, round cancellation, financial
  history and payment contracts. Migration/recovery changes require migration,
  release and EF-08 contracts. Never infer unresolved accounting policy.

## Binding product and safety boundaries

Approved targets: `docs/product-operability.md`; lifecycle/evidence:
`docs/requirements.json`. Planned is not implemented/accepted because docs or CI
exist. Open decisions stay open; current scope and priorities live in STATUS/ROADMAP.

- Routine administrators must eventually install/configure/maintain/recover in
  the browser without developer help, SSH or manual SQLite/YAML/.env operations.
  DSM Container Manager is principal; other Docker-compatible hosts stay supported.
  Runbooks supplement, not replace, planned GUI journeys.
- Prefer one simple Compose/app service. No shared default PIN, activation on
  start, privileged container or Docker socket. A web app cannot change all host
  settings; additional isolation needs a safety justification.
- Settings need typed/versioned persistence, explicit precedence and migration.
  Secrets need approved server-only protection, masking, rotation and independent
  key/new-hardware recovery; no plaintext provider settings or stored-secret
  responses/browser state/JS/logs/CSV/receipts. Legacy SMTP/PIN TEXT is a risk.
- Sensitive payment settings need fresh action-bound server PIN verification,
  warnings, confirmation and secret-free audit; serialize against active/unresolved
  payments. Session/reused browser PIN is insufficient. Retain original provider
  identities and reconciliation access on disablement.
- Incomplete/unverified/inactive/unavailable SumUp: no normal card/Self-Pay/
  fee/rounding controls or card-creation calls; fail closed, no fake payment.
  Cash remains subject to holds. Production rejects fake/test providers.
  Completeness/connectivity is not readiness/payment.
- Live acceptance requires separate approval, fresh PIN and durable isolated
  records, not member debt/beverage revenue. Require exact provider success;
  UNKNOWN stays held/intervention. No unsafe replay or automatic refund.
- Backup/restore/update drain every writer, use isolated new state, preserve
  old/failed/post-backup activity and reconcile before activation. Independent
  browser recovery works without the main DB. Readiness is not replacement
  permission; updates need a restricted execution boundary.
- Preserve EF-08/RL-01–06 contracts and unchanged RL-06 artifacts. CI cannot close
  DSM/mobile/PWA/provider/mail/operator acceptance gaps.

## Verification and integration

- Task workflows in `.agents/skills/**` summarize bounded steps for
  verification, delivery, financial, migration and browser work; the linked
  authoritative documents take precedence on any conflict.
- Identify requirement ID and write a failing regression before behavior changes.
  Keep coherent increments; no speculative layers or repo-wide formatting.
- Run `python scripts/standard_checks.py` and applicable checks from
  `docs/standard-checks.md`; targeted `--profile` runs are iteration evidence
  only — the un-profiled full gate is required before remote delivery. Missing
  tools, skips and warnings are evidence gaps.
- Update traceability and `docs/STATUS.md`; review relevant full diffs and
  `git diff --check`. Use `git commit -F`; commit/push only when authorized.
- Waiting is not reasoning: one `scripts/wait_for_ci.py` operation per phase,
  exact SHA/mandatory checks and final JSON outside Git. No model-driven polling.
- Where supported use a 600-second execution timeout and compatible shorter
  internal budget; otherwise checkpoint. Tool timeout is an evidence gap, not
  CI failure or reason to duplicate waits/rerun successful workflows.
- Missing/skipped/stale/failed checks are not success; only deliberately skipped
  publication is exempt. Honor provider retry instructions and bounded backoff.
- Merge needs current authorization, required independent review, exact-HEAD CI,
  normal protection/thread/mergeability gates and no bypass. Reverify exact
  resulting main CI and stop at the authorized boundary.

## Documentation hygiene

- One authority per category; link rather than duplicate. Keep agent rules
  timeless, concise and context task-oriented.
- Update current status, not chronological appendices. Temporary prompts, logs
  and generated artifacts stay out of tracked documentation.
- Create docs only when existing authorities cannot reasonably hold the content.
  Archive only independent historical value; otherwise rely on Git/PR history.
- Keep root to essential entry points, application/configuration and tooling.
  Check consistency and remove confirmed disposable task artifacts before delivery.
