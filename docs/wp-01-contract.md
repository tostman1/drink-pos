# WP-01 · Identify the running installation

**Priority P0.** [Audit F00](web-upgrade-audit-2026-12-10.md) · DP-015, DP-023, DP-025.

The prior operator log and registry metadata authenticate the November production
build `fb08128`. The RL-06 receipt and operator transcript identify the separate
test build `3f9e9d3`. Obtain a current matching record for the production
installation that would actually be upgraded.

- **Scope.** Use current deployment receipts or operator-provided redacted
  app and backup image identities, running Docker image config ID and manifest
  digest or archive receipt. `build.commit` and `build.runtime_image_ref` are visible in
  `/api/config` where present. Establish schema version, fingerprint and mode
  from the existing verified isolated backup or its evidence manifest.
- **Acceptance.** Record the installation identifier, collection time, source
  SHA, exact image identity, schema evidence and provenance. Distinguish archive
  checksum, config ID, manifest digest and mutable tag. Correlate with Git and
  the release or archive receipt. If a necessary value is missing, record which
  value and why the remaining evidence cannot establish it.
- **Verification.** Recalculate the local tree delta for that SHA and classify
  migration inputs with the existing isolated preflight. Compare app code,
  deployment inputs, media/DB paths and relevant named configuration settings.
  Capture only settings presence and effective modes, with secret values omitted.
- **Boundary.** Owner-supplied data or separately authorized read-only evidence
  is the input. The package yields identity and comparison for WP-11.

[Release safety](release-safety.md) · [Synology guide](synology-test-deployment.md)
