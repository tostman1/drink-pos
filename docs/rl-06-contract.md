# RL-06 ready gate — isolated Synology test deployment

Implemented package contract; current integration/acceptance is in `STATUS.md`.
Historical ready-gate baseline was `25a78ba6606e74760969cce7c993d60d3a139f2e`.
Its approval-time scope does not renew authorization for installation or production.

## Inspection and concise implementation plan

- Served seam remains `main -> application -> routes/registry -> legacy_main`.
  Docker copies `app/` to `/app`; no host application-code mount is needed.
- Both existing Compose files pull GHCR `stable`, port 8088; production Podman
  updater pulls/recreates/prunes and its timer schedules daily work. **Unchanged
  and excluded**. New project/container `drink-pos-test`, AMD64,
  one application service, internal network, no pull/build/scheduler/socket.
  CI demonstrated internal-only Docker does not publish host ports reliably:
  no host mapping; fixed dedicated non-overlapping internal IP:8000 is the DSM
  reverse-proxy target. Optional DSM proxy listener 8089 is not an app mapping.
- CI already builds a local verification image and exercises financial,
  migration, EF-08b/c and dependency gates. Save **that tested image**, retagged
  with exact checkout SHA, only after all gates. Downloadable Actions artifact
  includes archive SHA-256, Docker config ID, runtime/release identity, CI receipt,
  deployment files and German guide. No registry publication or reproducibility
  assertion. PR checkout SHA may be GitHub's merge SHA, not branch head.
  Actual update evidence uses separately built immutable main baseline image
  `25a78ba...` and older v1 `2cc36fd...` for unsupported downgrade/startup rejection;
  only candidate is distributed, no old image publication.
- Dedicated absolute NAS test root with separate data/backups/recovery/evidence;
  private untracked `.env.test`. No production imports, secrets, invoices/messages,
  volumes or keys. Production runtime mode preserves PIN protection and ordinary
  behavior; no real provider/mail/Agent API. Internal network prohibits outbound
  provider/SMTP connections (including later UI configuration).
- New offline/test-only command entrypoint validates identity, strong PIN,
  timezone, fixed DB, isolation marker and strict v2. Explicit synthetic-only
  initialization accepts an empty target once; it reuses existing fresh v2/default
  synthetic seed, then writes marker. `serve` never grants fresh/adopt permission.
  Existing application entrypoint/startup/defaults stay unchanged.
- Read-only identity/inspection/verification/preflight are separate from explicit
  initialize/backup/restore mutations. Reuse unchanged EF-08a/b/c bundles and
  independent encrypted rehearsals. Backup requires stopped writers. Preflight
  operates only on an isolated verified backup, exact current/candidate identities,
  explicit compatibility/operator evidence; it never starts/migrates live state.
- Operator-controlled update: drain/stop, capture full state, independent verify,
  isolated candidate rehearsal, approve exact image, start without fresh permission,
  integrity/health/functional/financial checks, retain receipt. Failures preserve
  state; image rollback only with proven same-schema compatibility. Full pre-update
  restore uses new roots and old exact image, never overwrites post-backup activity.
- Add failing DP-001/008/009/016/024 regressions before behavior implementation,
  then actual deliverable Compose/image installation, persistence, isolation,
  update/preflight/downgrade and independent recovery checks in CI. Run complete
  Python 3.12/3.13 Standard Checks plus all existing container gates.

## Evidence boundaries and acceptance

Actual DSM/Container Manager documentation is checked against Synology Knowledge
Center: image file import, project Compose creation, Login Portal reverse proxy
and certificate assignment. Version-sensitive `.env.test` interpolation receives
an explicit NAS CLI alternative; Windows requires only browser/File Station and
PowerShell `Get-FileHash`, not Python/Node/Git/Docker. Never assert GUI testing on
hardware from documentation or CI. Desktop/tablet/mobile/installed-PWA, trusted
HTTPS, offline queue, cache transition, full round block/reversal matrix and
operator restore/key/ACL/reconciliation acceptance remain **PENDING** until owner
execution. No UI source change planned; service-worker version reviewed, not
gratuitously changed. Existing historical/OQ/Windows recovery gaps remain open.

## Preserved installation artifact evidence

Historical verified receipt, not a new download or availability claim. Original
delivery: https://github.com/tostman1/drink-pos/pull/11#issuecomment-7132981565.
The reviewed installation artifact remains the original branch artifact:
https://github.com/tostman1/drink-pos/actions/runs/45402852539/artifacts/14924980940.

- ID `14924980940`; source/tag `3f9e9d36f572072600390dbdfff3dc611a1e24e6`.
- TAR SHA-256 `67781222ccc0c7b16c3ba42f2989f612496d245eca0fdb0b741d14ad934577d3`.
- Docker config `sha256:d55086d9c2259d4d48358caed54eaa63ce91aef41146a36557878fe2e9ac29a4`.
- CI Docker index `sha256:4560aa33c6df7da07b5235cccc43d50f3f3f660849542160821a4027b3c6fed6`.
- Historical pre-merge download independently verified all 13 checksums, TAR,
  config, platform, source and tag. Outside-Git retention was
  `rl06-premerge-preserved-14924980940/` with `VERIFICATION-RECEIPT.json`.
  Expiry `2026-12-08T13:25:50Z` has passed; present survival/durable retention is
  unverified. Temporary local storage is not offsite/immutable acceptance.
- Merge-main artifact `14925933170`, source
  `d647cfc958b7d23d917904af00ef166b7fecef14`, is different: TAR
  `67ca7cd2d42f5de8e452d3f94183a7b11daa1a7299833efa24165d2b98336f26`, config
  `sha256:5ba0dfa61054b0077c917bab9572fc4fad5521d28109ab66f2223f391dc1fc77`.
  Its independent historical checksum/identity verification does not establish
  byte identity with the reviewed branch artifact.

Do not replace/retag the installation artifact with newer main images or mix
receipts. Same-tree builds need not have identical image/archive bytes. Preserve
private copies independently; this receipt supplies no keys or production data.

Earlier pre-review artifact (distinct, not the installation identity above):
https://github.com/tostman1/drink-pos/actions/runs/45401715029/artifacts/14924186574,
ID `14924186574`, source/tag `8ca880b7ac48d1d26ad2570c20bd707a598f1297`;
TAR `73ae5ce76255dcb86c41ec6baa7690bfb4527499ba17ca32491a4a46a084941a`,
config `sha256:0429d3f9dd17d28dae8d2679f3cfa09211cbee06a6f1647f6ccc5c1742e8baf2`,
CI index `sha256:d218b0549be9e712a9036469dd9aab053d9392a4f43f2fe058ab9aa90006c025`.
Historical independent verification covered all 13 checksums and archive/config/
source/platform/tag; its 14-day retention is not current availability evidence.
