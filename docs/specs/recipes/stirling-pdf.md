# Stirling-PDF

Covers: the recipe `stirling-pdf`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [proof.md](../proof.md): DEC-166
- [recipe-format.md](../recipe-format.md): RCP-40, RCP-42
- [recipes.md](../recipes.md): DEC-38
- [renovate.md](../renovate.md): RCP-16
- [security.md](../security.md): RCP-19
- [sources.md](../sources.md): DEC-10, RCP-23

Stirling-PDF is a web UI and HTTP API that merges, splits, converts and
edits PDF files. One Java process does the work, with LibreOffice,
Tesseract, qpdf and other tools from its image. It keeps `settings.yml`,
an H2 database with its users and its keys in `/configs`.
Stirling-Tools/Stirling-PDF is MIT except the directories its `LICENSE`
names, such as `app/proprietary/`, which holds the login.

DEC-160: `stirling-pdf` is a chart recipe on the chart
`stirling-pdf-chart` 4.0.0 of Stirling-Tools/Stirling-PDF-chart, MIT. The
project keeps the chart in its own GitHub organization. Its release
workflow publishes each version with chart-releaser as a GitHub release
asset and in the HTTP repository `https://docs.stirlingpdf.com/Stirling-PDF-chart`,
the URL the chart's README gives to `helm repo add`. It pushes no OCI
artifact, so the `Source` line takes the HTTP form of RCP-23. The compose
files below `docker/compose/` of Stirling-PDF were considered as the
source. DEC-10 puts the project's chart first. The chart lags behind the
application: from 2026-02-19 to 2026-10-21 it stayed at Stirling-PDF
2.5.1, while the project released 2.5.2 to 3.2.0. Version 4.0.0 of
2026-10-21 moved it to 3.2.0.

DEC-161: `stirling-pdf` runs Stirling-PDF 3.2.0, the chart's
`appVersion`, pinned to its index for amd64 and arm64. 3.2.2 of 2026-10-24
was the newest release on 2026-11-05. No advisory of
Stirling-Tools/Stirling-PDF on 2026-11-05 names a release after 3.0.0 as
affected. Running the image ahead of the chart, as gitea does for an
advisory, was considered. Without an advisory it would run a version that
the chart's release was not made for.

DEC-162: `tests/values.yaml` sets `image.registry: docker.io`, so the
recipe runs `docker.io/stirlingtools/stirling-pdf`. The chart's default
registry `docker.stirlingpdf.com` forwards to Docker Hub. It answered three
anonymous manifest requests for `3.2.0` on 2026-11-05 with 429 Too Many
Requests, and its responses name one address as Docker Hub's rate limit
source, so all anonymous clients of the proxy share one limit. The
installation guide on docs.stirlingpdf.com names Docker Hub and
`ghcr.io/stirling-tools/stirling-pdf` for when `docker.stirlingpdf.com` is
unreachable. Both served the same index as the proxy's tag. GHCR was
considered. Docker Hub keeps the chart's `image.repository`, so only the
registry changes.

DEC-163: `tests/values.yaml` turns on the chart's claim with
`persistence.enabled`, as the chart's `examples/single-node.yaml` does.
With the chart's default, an `emptyDir` at `/configs`, every new pod starts
with new keys, the default settings and the default admin password again.
The claim `stirling-pdf-stirling-pdf-chart` asks for 8Gi with
ReadWriteOnce. With it the chart sets the Deployment's strategy to
`maxSurge: 0`, so one pod at a time opens the database, and
`STORAGE_LOCAL_BASEPATH` to `/configs/storage`. The example's `resources`,
2Gi of memory, were considered as well. The chart's default sets none, and
the README names them as a setting.

DEC-164: `stirling-pdf` runs as `stirlingpdfuser`, UID, GID and `fsGroup`
1001, under `security_profile: restricted`, by `securityContext` and
`containerSecurityContext` in `tests/values.yaml`. The chart then renders
its init container `prepare-non-root`. It copies `/usr/local/bin` into an
`emptyDir` that the container mounts there, because the image's start
script links into that directory, which belongs to root. The chart's
default `fsGroup` 1000 and its comment name UID 1000 as the image's user.
In the 3.2.0 image UID 1000 is `ubuntu` and `stirlingpdfuser` is 1001. On
kind with Kubernetes 1.37, the container as UID 1000 could not write
`/logs` or create `/tmp/stirling-pdf` and restarted. As 1001 it became
ready after 47 seconds. Started as root, the chart's default, the start
script switches to `stirlingpdfuser` with `setpriv` and runs LibreOffice as
a second user, `stirlingofficeuser`. As 1001 it cannot switch, so
LibreOffice runs as `stirlingpdfuser`, and its log reports the image's
LibreOffice sandbox with Landlock and seccomp as active. The chart's
default was considered. It needs Pod Security `baseline`, and the start
script runs as root with the runtime's default capabilities until it
switches users.

DEC-165: `stirling-pdf` creates the first admin from the required
parameters `applications.stirling-pdf.admin.username` and `.password`,
through the Secret `stirling-pdf-admin` that the recipe renders.
`tests/values.yaml` sets the chart's `envs` `SECURITY_INITIALLOGIN_USERNAME`
and `SECURITY_INITIALLOGIN_PASSWORD` from its keys `username` and
`password`, so `check` accepts the Secret as a Referenced Secret
(DEC-166). Stirling-PDF 3.2.0 turns the login on by default
(`security.enableLogin` in `settings.yml.template`), and every API call
needs a session or an API key. On its first start, while the database
holds no user, it creates an admin from both variables when both are set,
and otherwise the user `admin` with the password `stirling`
(`initializeAdminUser` in `InitialSecuritySetup.java`). On kind with the
variables set, the log named only the configured admin, and a login as
`admin` with `stirling` got 401. Stirling-PDF does not write the variables
into `settings.yml`. A later change of the parameters does not reach the
account, which the README says.

Stirling-PDF has no self-registration to switch off. `/api/v1/user/register`
creates a disabled user, and it is not among the endpoints that
`RequestUriUtils.isPublicAuthEndpoint` opens without a login, so it
answered 401 without one. The default account, as the chart leaves it, was
the first version of this recipe. A known password would hold every
installation until its first login, also on a Service exposed before that.
Plain `envs` values were considered. The target's ref would then end up in
the Deployment, which DEC-38 rejects for gitea.

The chart's Ingress, HTTPRoute, ServiceMonitor, PodDisruptionBudget,
HorizontalPodAutoscaler and cluster mode, which needs PostgreSQL, Valkey,
S3 and a licence, are off by default and not part of the recipe. The chart
renders no hook. The ServiceAccount has no role. The init container's
command is text of the chart's `templates/deployment.yaml`, so
`stirling-pdf.yml.LICENSE` carries the chart's license (RCP-42). Renovate
moves the `Source` line through the `helm` datasource (RCP-16).

- RCP-240: `stirling-pdf` MUST render the chart's Deployment, Service,
  ServiceAccount and claim `stirling-pdf-stirling-pdf-chart` with the
  values of DEC-162 to DEC-165, and
  `docker.io/stirlingtools/stirling-pdf:3.2.0` pinned to its index.

  - Test: `check stirling-pdf`; CI `check` job
  - Since: #98; DEC-165: #105

- RCP-241: `stirling-pdf` MUST run as UID, GID and `fsGroup` 1001 under
  `security_profile: restricted`, with the init container
  `prepare-non-root` of DEC-164.

  - Test: `check lint`; CI `check` job, report line `smoke`
  - Since: #98

- RCP-242: The `tests/smoke` of `stirling-pdf` MUST require no Pod
  Security warning from a server-side dry run of the label
  `pod-security.kubernetes.io/enforce: restricted` on its namespace, and
  `status: UP` with the version of the image tag from
  `/api/v1/info/status` through the Service. It MUST get 401 from
  `/api/v1/general/merge-pdfs` and from `/api/v1/user/register` without a
  login, and from a login as `admin` with `stirling`. It MUST log in with
  the username and password of the Secret `stirling-pdf-admin`, and as
  that admin it MUST merge two one-page PDFs that it writes itself, and require from `qpdf --check`
  and `pdftotext` in the image a valid file of two pages with the first
  file's text on the first. It MUST change `ui.appNameNavbar` through
  `/api/v1/admin/settings`. Once the pod was deleted and its successor is
  ready, it MUST log in as that admin again and read the new value from
  `/api/v1/admin/settings/key/ui.appNameNavbar`.

  Stirling-PDF applies a changed setting only at its next start
  (`AdminSettingsController.java`), from `settings.yml` on the claim, so
  the value after the restart shows that the claim keeps the settings. On
  kind the key still read as unset before the restart. The test
  writes the PDFs with a correct cross-reference table, so the merge gets
  well-formed input. qpdf and pdftotext come from the image, so the runner
  needs no PDF tool.

  - Test: CI `check` job, report line `smoke`
  - Since: #98; admin of the Secret and sign-up: #105

- RCP-244: `stirling-pdf` MUST put `applications.stirling-pdf.admin.username`
  and `.admin.password` into the keys `username` and `password` of the
  Secret `stirling-pdf-admin`, MUST set `SECURITY_INITIALLOGIN_USERNAME`
  and `SECURITY_INITIALLOGIN_PASSWORD` from them, and MUST leave both
  parameters unset.

  The compile then stops with `Interpolation key ... not found` until the
  target sets each of them, the password as a ref (RCP-19, RCP-40).

  - Test: CI `check` job, report lines `difference: Referenced Secret` and
    `smoke`; manual: a compile of `tests/target.yml` without each
    parameter stops with `Interpolation key` and its name
  - Since: #105

- AC-145 (RCP-240 to RCP-242, RCP-244): `check stirling-pdf --level
  deploys` passes in CI on each Kubernetes minor, with differences of the
  classes Selector scheme, Derived name, Explicit default and Referenced
  Secret only, and its smoke test logs in as the admin of the Secret and
  reads the setting after the restart.

## Implementation inventory

| Value | Setting |
|---|---|
| stirling-pdf | chart `stirling-pdf-chart` 4.0.0 of Stirling-Tools/Stirling-PDF-chart from its HTTP repository (DEC-160), Stirling-PDF 3.2.0 (DEC-161) from Docker Hub (DEC-162), claim `stirling-pdf-stirling-pdf-chart` 8Gi at `/configs` (DEC-163), UID 1001 under `restricted` (DEC-164), first admin from `applications.stirling-pdf.admin` through the Secret `stirling-pdf-admin` (DEC-165), `kubernetes` generator 1.18.0, level `deploys` (RCP-240 to RCP-242, RCP-244) |
