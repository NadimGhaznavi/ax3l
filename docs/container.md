# Ax3l 6.x dashboard container

[UC-04](up/UC-04.md#persistent-6x-dashboard) covers the private `ax3l6/dev`
dashboard. The [recipe](../container.json) names the `ax3l6` repository.
The release image contains one verified HTML snapshot and its
[read-only backend](../evaluation/serve_dashboard.py). The backend listens
on container port 8080. The only intended viewer route is GET /.
The root varies by Accept. Browsers requesting `text/html` receive the
dashboard. A request without Accept returns exactly `{"app":"ax3l6"}`.
Both include `Vary: Accept`. Private GET /health returns exactly
`{"status":"ok","components":{"http":"ok"}}` after the page loads.
Neither JSON response has a trailing newline. An additional browser GET /
with Accept `application/vnd.ax3l.metrics+json` reads the current feed.
This representation uses no-store and returns 503 for missing or invalid
data. A feed outage leaves identity, readiness and archived scores intact.

The builder checks the archived reports and loads the hash-locked chart
asset, logo and landscape. The final stage runs as 65532 on a read-only
root. The ETag changes with the page bytes. The image cannot ingest simulations.
Do not expose the backend directly or reuse the 5.x hostname.

The [confirmed delivery contract](https://github.com/NadimGhaznavi/bmops/issues/17#issuecomment-8303349691)
mounts a read-only directory at `/run/ax3l6`. Deliver `dashboard.json` with
read permission for UID 65532. The file contains only `updated` in UTC
and `records`, at most 512 KiB total. Mount the directory so atomic replacement
is visible. Keep the [metrics reader](../evaluation/README.md#live-dashboard-reader)
outside the web workload. This needs a new release and managed activation.
The accepted 6.0.4 release serves only the original archive.

## Managed delivery

[BMOps #16](https://github.com/NadimGhaznavi/bmops/issues/16#issuecomment-8302377363)
assigns `https://ax3l6.lab.osoyalce.com/` and backend `ax3l6-v1`.
BMOps owns the initial reservation. Keep the [manifest](../bmops.json)
intact and never re-enroll. On Sally select the approved client per
[UC-05](up/UC-05.md#development-inference-access). Check the scoped
catalog, then `bmops inventory bmops.json --lab --json --details`.
Confirm the subscription and publication, including tag, commit and digest.
Record the publication event for BMOps.

Use the [activation template](../evaluation/container/activation.json.in)
only with the verified tag. Validate with `bmops validate-plan` and
follow the [activation procedure](../.agents/skills/bmops/SKILL.md#request-application-activation)
under owner authorization. The event cursor starts at zero only when
there is no previous activation. Wait for operator verification before
checking the certificate and dashboard through the assigned URL.
Recheck after a workload restart and verify that /health stays private.

## Container troubleshooting

Request publication through BMOps for the approved GitHub tag and environment.
Use the project's approved BMOps skill. If unavailable, stop and report the
gap. Give the operator the event ID if the request stalls or fails. Wait for
a verified publication and match the repository, commit and digest before
requesting a separately authorized rollout.

## Operator checks on Sally

Only the BMOps operator invokes `scripts/publish-container.sh` through the
approval workflow. A direct push skips replication and inventory.
Set `BMCONHUB_RECORDER` to the absolute executable
path of BMConHub's `scripts/record-publication` with its Python environment
active. Keep the existing publisher certificate, key, CA and writer
credential in their private stores. Use the default recorder credential
file unless the site provides a configured recorder command.

## Diagnose a failed release

| Last completed stage | Evidence and recovery |
| --- | --- |
| Checkout | Compare the remote tag's commit with the expected release. Inspect that commit's container.json, Containerfile and this document. |
| Tests or build | Check the released test command, pinned inputs and target platform. The test copy is separate from the image context. |
| Smoke test | Check the image entry point with the configured arguments, no network and a read-only root. |
| Push | Inspect the release receipt and the registry manifest. Never overwrite an existing tag or invent a lost digest. |
| Pull or record | Restore access to the registry or catalog and resume through BMOps. A matching receipt skips the build and push. |
| Replication | Ask the operator to reconcile the recorded digest and verify both copies before rollout. |

For a permission error, inspect file owners and modes in the image as
well as the runtime UID. A normal checkout inside the private workspace
uses 0755 for directories and tracked executables and 0644 for other
regular files. Check the executable bit in the tag and the Containerfile
copy destinations. Keep credentials, locks and receipts private.

Receipts live on Sally in
`~/.local/state/bmconhub/publications/REPOSITORY/TAG/`. Match the commit,
platform and timestamp in `build-inputs`, the Podman version and the digest
against the catalog. A missing or conflicting receipt requires reconciliation
with the original publication evidence. Report failures without secrets.

## Deployment checks

Keep a record of the deployed digest and verify workload health after rollout.
Use BMOps for infrastructure.
For HTTPS verify the client route and certificate separately from issuance.
For a database verify delivery and migration state. Retain data and access on removal.
