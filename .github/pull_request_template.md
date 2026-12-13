## Outcome and scope

- Work package(s): EF-...
- Requirement(s): DP-...
- Behavior changed / preserved:
- Exclusions and migration/rollback considerations:

## Evidence

- [ ] Standard Checks: command, environment, result recorded in the PR delivery receipt and docs/STATUS.md
- [ ] Non-publishing container/Compose verification passed
- [ ] Exact final HEAD branch/PR CI: run IDs/URLs, SHA, workflow/checks and conclusions recorded
- [ ] Waited once per CI phase with `scripts/wait_for_ci.py` bound to the exact HEAD (no LLM polling), per docs/standard-checks.md; failures diagnosed with targeted saved logs
- [ ] Relevant test links and architecture updated
- [ ] Full diff and generated-state/secrets reviewed
- Manual/device/external-service checks completed or explicitly pending:

## Safety and handoff

- [ ] Prior owner integrations and user work preserved; latest verified main integrated
- [ ] docs/STATUS.md updated (and docs/ROADMAP.md if scope/packages changed)
- [ ] No production DB, deployment, image publication, live payment/email activity
- [ ] No merge without owner's explicit approval
- [ ] Review/protection/manual gates unchanged; exact resulting main CI required if merge is authorized
