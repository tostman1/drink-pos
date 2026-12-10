# WP-02 · Retain holds until card finality

**Priority P0.** [Audit F01](web-upgrade-audit-2026-12-10.md) · DP-004–007, DP-024.

The served cancel path changes local status before the provider termination
returns. A local timeout or expiry also ends the active selection. The attached
audit reproduced alternative settlement while provider outcome was uncertain.

- **Decision.** Agree on terminal provider evidence, what a successful cancel
  acknowledgement proves, and who can reconcile an unresolved payment. Define
  the response to late success and uncertain restarts before implementation.
- **Scope.** Cover session transitions and all debt-changing entry points that
  touch the same bill, including normal cash, Kassa, corrections and a new card
  charge. Preserve the original session/checkout identity. Persist sufficient
  evidence for a restart. Coordinate proof rules with WP-03. Broader payment
  credentials and the settings GUI follow the operability roadmap.
- **Acceptance.** A lost response, local deadline or checkout expiry keeps
  the unresolved bill fenced. Confirmed terminal failure/cancellation allows
  the defined recovery. Late valid success settles the still-bound obligation
  at most once or enters explicit reconciliation. No conflicting paid rows or
  silent release across retries, simultaneous cash/card actions or restart.
- **Verification.** Add a served-state matrix with mocked transport and a
  two-client race. Include the current cancel-unlock and late-success tests in
  `test_backend.py` and update their expectations only according to the agreed
  policy. Add startup tests for old unresolved sessions if any persisted state
  mapping changes. Run Standard Checks and exact-head non-publishing CI.

[Served payment logic](../app/legacy_main.py) · [Existing tests](../tests/test_backend.py)
