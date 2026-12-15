# Backlog

Intentional follow-up work and optional ideas, kept out of source comments and out
of active work packages. Active packages, dependencies and gates live in
`ROADMAP.md`; current state and evidence live in `STATUS.md`; delivery evidence
lives in Git/PR receipts.

## Future Codex UI/UX tasks — owner feedback 2026-12-15

Deferred **RL-07a / DP-041**, with related **RL-12 / DP-046** and
**RL-13 / DP-043** traceability. This list captures future implementation, not
authorization to change application code now or revive the rejected prototype.
Approved behavior is recorded in [DECISIONS.md](DECISIONS.md#future-ui-business-behavior--owner-approved-2026-12-15);
financial/security contracts remain binding. No new requirement IDs are introduced.

1. **Discount per distinct article — named-event closing (DP-046).** Group
   equivalent articles/products and configure percentage discounts per article,
   not per booked line. Acceptance: equivalent articles share one discount control;
   immutable original booking/source identities remain intact; preview and final
   totals are server-calculated. **Technical review before implementation:** exact
   equivalence keys, allocation to source lines, cent rounding and CSV/PDF/reporting.
2. **Cancellation without extra reason — named-event administration (DP-046).**
   Remove the additional free-text reason in an already authenticated, authorized
   cancellation workflow. Acceptance: authorization and mandatory audit/provenance
   remain; financial corrections retain their separate required evidence. Review
   cancellation-versus-correction boundaries before changing request compatibility.
3. **Automatic authoritative preview — named-event manual invoice positions
   (DP-046).** Refresh the server preview after adding a manual position; remove
   the separate “Vorschau aktualisieren” action. Acceptance: the new position and
   totals appear automatically; revision checks, stale-response rejection and
   visible failure feedback remain; no browser-calculated financial substitute.
4. **One round-debt presentation — cash-up (DP-041).** Remove the redundant
   “Noch offene Rundenzahlungen” table. Acceptance: outstanding round debt remains
   clearly attributable under the paying member's existing open items, without
   omission or duplicate totals; underlying debt, round records and provenance
   are unchanged. Review attribution against existing round contracts.
5. **Compact credit submenu — member/admin credit views (DP-041 / DP-043).**
   Replace the excessively long, inconsistent presentation with task-oriented
   grouping and progressive disclosure. Acceptance: balance, funding, settlement
   and payout tasks are discoverable; financial actions retain safe confirmations,
   exact server amounts, privacy, replay and uncertainty handling.
6. **Coherent settings/navigation — administrator settings (DP-041).** Reorganize
   related options, reduce nesting and duplicated controls, and separate routine
   settings from sensitive administration. Acceptance: each setting has a clear
   home; authorization, fresh action-bound verification, secret protection and
   online-only boundaries are preserved. Review security-sensitive groupings.
7. **Credit in cashier workflow — `/kassa` (DP-041 / DP-043).** Expose credit
   balance, cash/card funding, explicit settlement and relevant manual payout
   recording through existing secure backend contracts. Acceptance: no second
   ledger/payment implementation; server authorization, reason-bearing payout
   evidence and confirmations remain; recorded card funding/payout is not falsely
   presented as verified provider payment or executed transfer. Review cashier
   authorization and financial holds before wiring controls.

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
