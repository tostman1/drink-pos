# WP-04 · Block synthetic production settlement

**Priority P0.** [Audit F03](web-upgrade-audit-2026-12-10.md) · DP-007, DP-009.

Production provider selection can currently honor an explicit test override.
The established test expects that option. The supplied audit reproduced paid
history with a synthetic match. DP-033 records an owner-approved target that
prohibits production fake payment.

- **Decision.** Confirm the smallest production response for an invalid test
  configuration. Preserve usable cash when card setup is absent if that is
  the chosen startup policy, while honoring unresolved debt holds.
- **Scope.** Update the provider selection and readiness boundary and its
  relevant status text. Keep synthetic operation confined to disposable test
  modes. Leave secure GUI credentials and broader configuration precedence to
  the product roadmap.
- **Acceptance.** Production configurations requesting the mock provider cannot
  create a synthetic checkout or paid entry. Incomplete real configuration
  reports unavailable before checkout creation. An isolated test environment can
  still run with its approved fake provider. Credential strings stay server-side.
- **Verification.** Replace the existing production-override characterization
  with the chosen guard assertion. Cover a strong-PIN production app with
  disposable state, enabled/incomplete/disabled configuration, and an isolated
  test-mode positive control. Verify both visible availability and served
  behavior with mocked boundaries. Run Standard Checks and exact-head CI.

[Existing policy test](../tests/test_backend.py) · [DP-033 feature gating](product-operability.md#dp-033--complete-cardself-payment-feature-gating)
