# WP-05 · Make event close and invoice delivery retry-safe

**Priority P1.** [Audit F04](web-upgrade-audit-2026-12-10.md) · DP-011, DP-012, DP-017.

A local event-close audit failure returns 500 after a mocked successful mail.
Retry returns 200 and calls the mail boundary again. CSV/PDF creation and mail
currently happen before the local close/audit commit.

- **Decision.** Agree on durable close/receipt state, how to present delivery
  uncertainty and when a cashier may explicitly retry or reconcile delivery.
  SMTP success and local database commit are separate failure boundaries.
- **Scope.** Cover close command identity, DB commit versus file/mail boundary,
  audit and status presentation. Preserve invoice numbering, discounts,
  CSV/PDF availability, selected recipients and existing optional mail.
  Keep the independent SMTP test flow outside this change.
- **Acceptance.** Retrying one logical close cannot duplicate a confirmed
  send or create conflicting invoices. An audit failure before completion leaves
  recoverable close state. A lost provider response has an explicit uncertain
  state and cannot trigger automatic resend. Preserve one stable artifact set
  and an inspectable outcome through process restart.
- **Verification.** Reproduce audit finding F04 with disposable data and mocked mail. Add success, no-mail, retry, mid-write failure and ambiguous
  SMTP outcomes for the selected design. Run Standard Checks, exact-head CI and
  separately accepted MV-03 before enabling changed operators' flow.


[Event service](../app/services/events.py) · [Served close](../app/legacy_main.py)
