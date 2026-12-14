# opnsense-exporter

Covers: the recipe `opnsense-exporter`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [pihole.md](pihole.md): DEC-28
- [sources.md](../sources.md): DEC-9

opnsense-exporter of AthennaMind reads the state of an OPNsense firewall
from its REST API and exports it as Prometheus metrics. v0.0.22 was the
newest release on 2026-12-04. The project ships no chart and no Kustomize
base. `deploy/k8s/deployment.yaml` holds a Deployment and a Service as
plain manifests, which no source type of DEC-9 takes. The README has two
compose examples under "Docker Compose", and the recipe takes the first,
"With environment variables", from the README at the tag `v0.0.22`
(DEC-28). The second, "With docker secrets", names Swarm secrets the file
does not define, and `docker compose config` stops on it with
`refers to undefined secret opnsense-api-key`.

The exporter starts and serves `/metrics` without reaching the firewall.
Each scrape calls the API once per enabled collector and counts failed
calls in `opnsense_exporter_endpoint_errors_total`.

DEC-464: `opnsense-exporter` runs as UID and GID 65534, `nobody` in the
image's `/etc/passwd`, under `security_profile: restricted`. The compose
example sets no `user`, and the distroless image has no `USER`, so it
starts as root. The project's own manifest runs the exporter as UID 65534
with `runAsNonRoot`. The exporter listens on port 8080 and writes no file.
Root was considered. Pod Security `restricted` refuses it, and the
exporter needs no privilege.

DEC-465: `--opnsense.address` takes the required parameter
`applications.opnsense-exporter.address`. The compose example writes the
placeholder `ops.example.com`, which every installation replaces. Keeping
the placeholder as a default was considered. The exporter would then start
and fail every call to a host that does not exist, and nothing in the
compile would point at the missing setting.

- RCP-547: `opnsense-exporter` MUST run the Deployment
  `opnsense-exporter` with UID and GID 65534 under
  `security_profile: restricted` (DEC-464), the compose example's command
  as the `args` keys `protocol`, `address`, `instance-label` and
  `listen-address`, and port 8080 of the Service `opnsense-exporter`.

  - Test: `check lint`; RCP-549
  - Since: #219

- RCP-548: `opnsense-exporter` MUST take `--opnsense.address` from
  `applications.opnsense-exporter.address` (DEC-465), and
  `OPNSENSE_EXPORTER_OPS_API_KEY` and `OPNSENSE_EXPORTER_OPS_API_SECRET`
  from the Secret `opnsense-exporter`, whose values are
  `applications.opnsense-exporter.api_key` and `api_secret`. It MUST
  leave the three parameters unset.

  - Test: `check lint`; RCP-549
  - Since: #219

- RCP-549: The `tests/smoke` of `opnsense-exporter` MUST check that the
  pod passes Pod Security `restricted`, get `/metrics` through the
  Service `opnsense-exporter` with series of the compose example's
  `opnsense_instance` `instance1`, and find the exporter's request to a
  fake API with the key and secret of `tests/target.yml` as HTTP basic
  auth.

  - Test: CI `check` job, report line `smoke`
  - Since: #219

- RCP-550: The `Source` line of `opnsense-exporter` MUST name `README.md`
  of AthennaMind/opnsense-exporter at the commit of the release tag
  `v<version>` whose version the image's tag names, with the file's
  SHA-256, and `opnsense-exporter` MUST run
  `ghcr.io/athennamind/opnsense-exporter` with that tag, pinned to its
  index.

  - Test: `check lint`; CI `check` job, report line `compose`
  - Since: #219

- AC-529 (RCP-547 to RCP-550): `check opnsense-exporter --level
  deploys` passes in CI on each Kubernetes minor. `tests/target.yml`
  without `applications.opnsense-exporter.address` stops the compile with
  `Interpolation key` and that key.

Not proven: a real OPNsense, HTTPS to the firewall, and the metrics of
each collector.

## Implementation inventory

| Value | Setting |
|---|---|
| opnsense-exporter | compose example "With environment variables" in the README of AthennaMind/opnsense-exporter v0.0.22 (DEC-28), UID 65534 under `restricted` (DEC-464), the API's address, key and secret from required parameters (DEC-465), `kubernetes` generator 1.18.0, level `deploys` (RCP-547 to RCP-550) |
