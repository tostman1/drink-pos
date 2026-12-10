# WP-08 · Improve day-to-day navigation and settings

**Priority P1.** [Audit F08](web-upgrade-audit-2026-12-10.md#settings-and-operator-tasks)
· DP-001, DP-006–012, DP-016, DP-017.

The admin app currently distributes settings across general, display and
invoice/event tabs. Mail has its own form inside invoice/event. Frequent Kassa
and event actions must be discoverable without navigating through those forms.

- **Scope.** Map each current settings field/action in the selected screens to
  its proposed location. Prototype the first-level Kassa, Betrieb, Verwaltung,
  Auswertungen and Einstellungen labels from the audit. Start implementation
  with common operator flows and a bounded settings group. Use current routes,
  labels and business authority as compatibility checks.
- **Browser review before Unslop.** In a later authorized session, start a fresh
  isolated instance of the selected SHA through the usual app entry point with
  disposable synthetic people, unpaid and paid
  bookings, one event and representative settings. Use a fresh browser profile.
  Codex walks through member booking, cash desk, event close and admin settings
  on desktop, tablet and phone sizes. Cover empty, error, disabled, busy and
  offline/reconnect states where appropriate. When available, include the new
  person record, credit, rule preview and event invoice lines. Capture the route,
  role, viewport, before screenshot and reproducible task steps for each finding.
- **Design pass.** Rank the browser findings by task impact and use Unslop for
  the selected screens' hierarchy, spacing, typography, labels and interaction
  states. Keep large touch targets, obvious totals and clear payment status.
  Capture the same task and viewport after each bounded change. Use existing
  Python Playwright for repeatable flows and traces. Use axe-core for targeted
  checks of dialogs and forms and verify keyboard focus and touch on a device.
- **Acceptance.** An occasional operator can find payment, correction and event
  controls from the relevant first-level entry. Booking remains short and usable
  on the shared tablet. Keyboard paths, focus and progress/error feedback support
  recovery. Saved and unsaved mail/invoice/display values behave consistently.
  Show actual availability and uncertainty, including offline booking status.
- **Verification.** Record representative member, cashier and admin tasks on
  desktop and the target tablet/mobile. Use the existing browser smoke and targeted
  DOM flows for moved settings, invalid input and changed route entry. Compare
  steps, navigation depth and recovery before and after the design pass. Review
  the worker shell and rehearse installed-device cache update if UI assets change.
- **Dependencies.** Use approved state labels from WP-02/05. Keep host settings,
  production credential editing and recovery automation within the separately
  approved operability roadmap.

[Admin markup](../app/admin.html) · [Kassa](../app/kassa.html) · [RL-07 design review gate](../IMPLEMENTATION_PLAN.md#rl-07-intended-deliverables-and-design-acceptance)

[Unslop](https://github.com/heydamir/unslop/) · [Playwright Trace Viewer](https://playwright.dev/python/docs/trace-viewer-intro) · [axe-core integration](https://playwright.dev/docs/accessibility-testing)
