# Backlog

Intentional follow-up work and optional ideas, kept out of source comments and out
of active work packages. Active packages, dependencies and gates live in
`ROADMAP.md`; current state and evidence live in `STATUS.md`; delivery evidence
lives in Git/PR receipts.

## Keep open

- Improve the iPad landscape layout with a denser two-column bill/detail view.
- Consider SSE or WebSocket live sync so browsers receive changes immediately
  instead of polling `/api/sync-status`.
- Add a native MCP server wrapper if AI clients should connect through MCP
  directly instead of the current Agent REST API.
- Retire compatibility handler bodies from `legacy_main.py` gradually after each
  domain has service coverage and behavior tests. The runtime app is already
  assembled through modular routers.

## Optional product features

- Cash balance module with start cash, count, difference and close report.
- Add Gmail/Google Workspace mail sending with OAuth instead of SMTP app passwords.
- Add optional IMAP upload to the provider's Sent folder after SMTP mail delivery.
