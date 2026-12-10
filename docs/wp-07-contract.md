# WP-07 · Consolidate the served debt-read rule

**Priority P1.** [Audit F06](web-upgrade-audit-2026-12-10.md) · DP-003, DP-006, DP-013, DP-015.

The served query selects positive debt across both tally states. An extracted
prototype with the same function name filters out closed-tally lines. This
gives a concrete deviation to resolve before wiring a new implementation.

- **Scope.** Inventory callers of both queries and related totals. State which
  callers request debt and which request the active tally. Choose an owner for
  the authoritative debt rule and characterize the existing data and ordering
  contract. Leave unrelated legacy extraction to its own evidence-backed work.
- **Acceptance.** In an identical fixture, open and closed positive lines appear
  where payable and remain correctly ordered. Closed-tally debt remains payable.
  Active tally and named-event reporting keep their independent meaning. Existing
  server authorization, stale checks, REST shapes and import modes still pass.
- **Verification.** Use the served cashup/payment and archived-item tests.
  Add a parity fixture for the actual caller seam before consolidating or removing
  a prototype. Run initial/closed/archived combinations and compare report and
  preview totals. Run Standard Checks and exact-head CI.
- **Dependency.** Coordinate overlapping served-handler changes with WP-02/03.
  Decide removal versus explicit separate tally behavior based on actual callers.

[Served rule](../app/legacy_main.py) · [Prototype](../app/services/orders.py) · [Runtime checks](../tests/test_runtime_contracts.py)
