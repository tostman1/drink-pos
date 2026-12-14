# Engineering process

## Scope and authority

Current owner instructions define authorization. Requirements, plans and historical
delivery receipts do not themselves authorize implementation, merge, live tests,
publication or deployment. No framework migration, ORM or database redesign is
implicitly approved.

Evidence order: current owner instructions; verified commits/PR descriptions;
served code plus tests; current operational docs; historical YAML/review/ideas.
Contradictions are recorded, not silently turned into requirements. Automated
tests characterize behavior; they do not prove target-device usability or real
external-service behavior.

Approved product targets are in `product-operability.md`; implementation lifecycle
and acceptance evidence are in `requirements.json`. GUI-only routine administrator
journeys are requirements, not implemented features or approval of open PO-ADRs.
Current state and owner priorities live in `STATUS.md` and `ROADMAP.md`.

## Ready gate

1. Read `AGENTS.md` and `docs/STATUS.md`; inspect Git state, base, affected
   code, tests, and CI once. Refresh only state that may have changed.
2. Identify `DP-*` requirements and one bounded `EF-*`, `RL-*` or documentation
   package.
3. Describe scope, acceptance, risks, exclusions, and verification before editing.
4. For structural work, first demonstrate behavior parity at the actual runtime
   seam; do not substitute an extracted prototype based only on its name.
5. Anything changing business rules, deployment, or destructive recovery needs
   owner approval. Historical baseline requirements are reconstructed observations;
   explicitly approved product targets are separately labeled planned, not completion.

## Implementation loop

- Characterize the old behavior, then make the smallest change.
- During iteration run targeted tests via
  `python scripts/standard_checks.py --profile <name>` (profiles and module
  lists in [Standard Checks](standard-checks.md#targeted-profiles-iteration));
  the un-profiled full gate is required before remote delivery. Keep CI
  read-only/non-publishing for branches and PRs. Do not hide errors with
  `continue-on-error` or skipped tests.
- Update requirements/test references and architecture when applicable.
- Record command, environment, result, warnings, and manual gaps in
  the PR delivery receipt and compact current `docs/STATUS.md`. Review
  `git diff --check`, the full diff, and tracked-file
  status for secrets or generated data. Commit coherent increments with intent
  and evidence (`git commit -F`).

## Delivery and CI waiting

The delivery path is: implement → test → commit → PR → CI → review →
conditional merge → exact main CI.

Accumulate related verified changes into one meaningful functional delivery
increment with coherent authorized local commits (`git commit -F`); do not open
a PR per tiny step. The un-profiled full local gate is required before push/PR
delivery; exact-candidate CI is required before integration readiness and merge.

1. With owner authorization, commit and push the locally verified candidate and
   open its coherent PR. Feature pushes alone do not trigger full CI; use PR
   discovery for the candidate and push discovery for resulting main.
2. Capture the full HEAD SHA once. Invoke `python scripts/wait_for_ci.py` exactly
   once per required CI phase — the branch/PR run for the candidate, then the
   exact post-merge main run after an approved merge — bound to that
   SHA and the required jobs. Usage, defaults, and the exit/status contract are
   in [Standard Checks](standard-checks.md#deterministic-ci-waiting--ef-03).
3. Success must match the exact HEAD, workflow, event, attempt and all mandatory
   jobs/checks. Missing, skipped, stale, neutral or unrelated checks are never
   passes; only the intentionally skipped publication job is exempt. A timeout,
   rate limit, or pending result is not success or merge permission.
4. On failure, get targeted failed-job/step evidence for the recorded attempt,
   diagnose, and change the actual problem. Repeat verification only for a
   changed commit, failed check, tooling fix or another meaningful state change;
   preserve failed evidence, never retry to hide it.

Waiting is mechanical work for the deterministic helper, not model turns: no
tight LLM-driven GitHub polling, no repeated `gh run view`/`gh pr checks` while
pending, no short sleeps followed by model turns, no re-requesting unchanged
status or full PR inspections, no repeated full CI logs, and no progress
commentary without an actionable state change. Use targeted files/searches,
concise outputs, and batched independent read-only queries. Use existing
DP/EF/RL/decision IDs; persist important knowledge in the authoritative docs
rather than duplicate lists. Quality, coverage and accurate reporting take
precedence over brevity.

Where supported, use a 600-second execution-tool timeout with a shorter compatible
helper budget (for example `--max-wait 540`, leaving shutdown overhead). The tool
timeout and helper timeout are distinct; default helper budgets may require a
longer supported execution boundary. A terminated waiter is an evidence gap, not
confirmed CI failure. Never rerun successful workflows because a local wait ended.
If the execution environment cannot reliably outlive the wait, record a durable
checkpoint and stop; a timeout is not success and never restarts the wait as a
model loop.

## Review and merge

Before an approved merge, refresh HEAD/base, reviews, unresolved threads,
protection rules and mergeability exactly once at that boundary; use the
established normal merge with the exact-head guard and no bypass. If GitHub is
still computing mergeability, checkpoint or stop rather than polling. The
helper performs no dispatch, rerun, cancel, merge, or rule change; it does not
replace review, protection, artifact-authenticity, or deployment authorization.
Approval for one PR is not standing approval for future PRs or any
release/deployment.

## Durable checkpoint and recovery

Maintain ONE concise current checkpoint in `docs/STATUS.md`; completed/failed
delivery evidence belongs in the corresponding Git/PR receipt. Preserve unique
historical evidence only when it is not already recoverable there. Historical
receipts are not automatically reread and are not renewed authority.
Update the checkpoint on interruption, a rate limit, a dependency or tool
failure, or a meaningful transition — not on each poll. On resume, read the
checkpoint first, verify branch/HEAD/worktree, refresh only external state that
could have changed, and perform one identity check after an interruption before
starting any watcher. Do not restart the package or repeat verified work without
a concrete reason. Never automatically resume a merge or deployment.

```text
Work package: EF/RL/docs ID; implementation status; authorized scope
Branch / current full commit SHA: ... (uncommitted changes explicitly noted)
PR: number + URL / none; run: ID + URL / not yet discovered
Completed verification: exact SHA/tree/environment/result + evidence path
Pending verification: required local/branch/PR/final-head/post-merge/manual checks
Blocker: specific GitHub REST/GraphQL/secondary / provider request/token / tool / other
Next action: exact command/approval needed; permitted retry time if supplied
Monitor: tool job + PID/start/target/result/log paths / none
Integration: merge occurred? SHA / no; deployment/publication occurred? / no
```

## Failure, limits, and diagnostics

The helper is read-only: explicit `gh api` GETs, bounded internal delays,
header-aware bounded retries, one final JSON line, distinct terminal statuses.
Its outside-Git result file records identity (PID/start/expected SHA) immediately
and is atomically replaced by the terminal result; an existing result path is
never overwritten, and a pending record after forced termination is not success.

| Limit/failure | Correct response |
| --- | --- |
| GitHub REST primary/secondary | Follow `Retry-After` and quota reset information; the helper waits until the latest permitted time, then bounded exponential backoff. No extra reset probes. |
| Transient API/network failure | Bounded backoff honoring retry instructions; authentication/permission/unrecognized evidence is unavailable, not a retry campaign. |
| LLM provider request limits | Stop unnecessary model interactions; preserve the checkpoint and resume when available; no quota bypass. |
| LLM provider token limits | Reduce context/output duplication; preserve the checkpoint and stop. A fixed delay never guarantees recovery. |
| Tool execution timeout | Execution boundary, not CI/provider failure: use the supported completion notification or a clean checkpoint; no repeated short polling. |

For a failed run, query failed jobs/steps for the recorded attempt first,
download `--log-failed` for only the failed job once, store large logs outside
Git, and search them once. Escalate to complete logs only when targeted data is
insufficient. For success, report run ID/URL, exact verified SHA, workflow/check
names and conclusion; do not dump complete logs or PR JSON.

## Traceability maintenance

`docs/requirements.json` is the authoritative machine-readable lifecycle and
traceability catalog; `docs/REQUIREMENTS.md`
provides context and limitations. Each requirement has a stable ID, observable
statement, source paths, verification test references and/or manual checks, and
scope. Validate links with `python scripts/check_traceability.py`; update
references when tests move. New unresolved requirements must be marked as such,
never given fictitious tests.

DP-026–046 uses `planned_requirements` with explicit implementation lifecycle,
PO-V01–21 acceptance references and owning RL package. The extended schema-v1 checker
validates both partitions while preserving the 25 baseline contract. Partial code/test
evidence is not overall product acceptance; keep pending acceptance explicit and review
combined IDs/source/status/spec/package consistency. Do not weaken checks or cite old
mocks as evidence for planned GUIs. RL-07a/comprehensive RL-07b GUI design is deferred;
authorized functional RL-07b requires no prior design approval.
The rejected prior prototype remains discarded. Future local designs need separate
authorization and proportionate checks;
record approved decisions durably, not disposable sources/tests/screenshots/launchers.
This policy does not weaken Standard Checks or required CI for durable deliverables.

## Integration / release boundaries

PR and main integration runs use the same non-publishing quality/container jobs.
An image publication requires separate owner approval, successful checks and an
explicit main workflow dispatch; production deployment remains a separate human
operational decision. Never dispatch publication as a verification shortcut.
