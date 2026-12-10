# WP-03 · Require exact settlement proof

**Priority P0.** [Audit F02](web-upgrade-audit-2026-12-10.md) · DP-007, DP-013.

Both absent provider amount and absent currency closed debt and recorded
`PAID_SUMUP` through mocked transport and actual normalization. The complete
matching success control settled once, including replay.

- **Scope.** Define the valid proof model at the SumUp adapter and served
  settlement seam. Bind normalized evidence to the persisted checkout/session
  and approved provider identity. Validate present amount and units, currency,
  and stable provider transaction evidence in the shape supported by the actual
  integration. Confirm supported currency with the owner and checked provider
  contract. Coordinate unresolved status with WP-02.
- **Acceptance.** Missing, malformed, contradictory, stale or mismatched
  proof yields a durable unresolved outcome with the original debt intact and
  no paid event or paid snapshot. Exact matching proof settles at most once
  under replay and preserves fees, correct projections and audit. A response
  may keep follow-up inspection possible without creating another charge.
- **Verification.** Reproduce the matching and omitted-field cases recorded
  in audit finding F02.
  Extend only for the chosen identity contract, amount parsing, differing
  currency and late/repeated proof. Exercise the real adapter with mocked I/O.
  Run Standard Checks and exact-head non-publishing CI.
- **Boundary.** Existing history and real provider operations are separate.
  If the accepted proof needs new persisted fields, characterize old pending
  rows and migration first.


[Adapter](../app/services/sumup.py) · [Served settlement](../app/legacy_main.py)
