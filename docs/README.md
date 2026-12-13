# Documentation index

One authority per category; link rather than duplicate. Current state: `STATUS.md`;
packages and priorities: `ROADMAP.md`; process and delivery gates: `PROCESS.md`;
authoritative machine catalog: `requirements.json`; owner-approved product targets:
`product-operability.md`. Start with root `AGENTS.md` and `STATUS.md`.

## Authorities

| Document | Owns |
| --- | --- |
| `../AGENTS.md` | Agent rules, session start, boundaries |
| `STATUS.md` | Current state, verified integration, open gaps |
| `ROADMAP.md` | Work packages, dependencies, deferred packages |
| `REQUIREMENTS.md` | Observed baseline and approved targets, context |
| `ARCHITECTURE.md` | Served runtime map and planned boundaries |
| `DECISIONS.md` | Confirmed decisions; OPEN PO-ADR/OQ choices |
| `PROCESS.md` | Increment workflow, CI waiting, delivery gates |
| `requirements.json` | Stable IDs, lifecycle, source/test/acceptance mapping |
| `product-operability.md` | DP-026–046 specification, PO-V01–21 acceptance |
| `standard-checks.md` | Repeatable checks, manual register MV-01–06 |

## Mandatory before financial, security, migration or recovery changes

- Financial: `financial-history-policy.md` (write matrix, preservation decisions),
  `correction-audit-contract.md` (FH-04 correction lifecycle),
  `round-cancellation-contract.md`, `financial-schema-inventory.json` and
  `legacy-adoption-inventory.md` (adoption boundary, provenance).
- Security: `product-operability.md` DP-030/DP-031 (protected credentials, fresh
  action-bound authorization), `release-safety.md` (identity, preflight, upgrade
  runbook), `self-payment-sumup.md` (provider boundary and session lifecycle).
- Migration: `migration-safety.md` (RL-02 contract, strict opt-in gate, rehearsals).
- Recovery: `recovery.md` (EF-08a database recovery), `ef-08b-contract.md` and
  `application-recovery.md` (portable whole-state recovery), `ef-08c-contract.md`
  and `disaster-recovery.md` (independent source-loss recovery), `rl-06-contract.md`
  and `synology-test-deployment.md` (isolated test deployment and artifacts).

## Operational and agent-facing

`agent-api.md`, `ai-agent-manual.md`, `mcp.md`, `messages.md`, `BACKLOG.md`.

Historical receipts are not kept here; use Git/PR evidence for completed deliveries.
