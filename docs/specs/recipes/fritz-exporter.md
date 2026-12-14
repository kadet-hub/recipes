# fritz_exporter

Covers: the recipe `fritz-exporter`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [recipe-format.md](../recipe-format.md): RCP-40, RCP-262
- [security.md](../security.md): RCP-19
- [sources.md](../sources.md): DEC-9, DEC-10, RCP-23

fritz_exporter is a Prometheus exporter for AVM Fritz!Box routers and
repeaters. It reads their metrics over TR-064 and their web interface and
serves them on `/metrics`, port 9787. pdreker/fritz_exporter is
Apache-2.0 and builds the image `docker.io/pdreker/fritz_exporter`.
Release `fritzexporter-v4.0.3` of 2026-11-06, at commit
`11c92f0163c5c9c4786f12af4014542fdd83c497`, was the newest on
2026-12-04. Its tag `4.0.3` is an index for linux/amd64, linux/arm64,
linux/arm/v6 and linux/arm/v7,
`sha256:abe49b0f6b9d6e951c2b926ad030c5a771011abddb8a2018416ba6f7fbcafd4c`,
which `latest` pointed to on 2026-12-04. The image carries no
`org.opencontainers.image.revision` label. pdreker/fritz_exporter had
published no security advisory on 2026-12-04. Docker Hub listed 69 tags
of `pdreker/fritz_exporter`, fewer than the 1000 past which Renovate gets
no release timestamps, so the image needs no package rule.

DEC-462: `fritz-exporter` is a designed recipe on
`docker.io/pdreker/fritz_exporter:4.0.3` ([Designed recipes](../sources.md#designed-recipes)). The
repository carries the chart `helm/fritz-exporter` 4.0.3, but its release
workflow `.github/workflows/release.yaml` publishes only the image, the
PyPI package and the documentation. No OCI or HTTP repository serves the
chart, and the branch `gh-pages` holds the documentation only. No source
type of DEC-9 takes a chart from a Git tree, so `check` cannot render it.
Where the documentation leaves a choice, the recipe follows the chart's
`templates/deployment.yaml`: the config file from a Secret at
`/etc/fritz/config.yaml`, the port name `metrics` and UID 65534. A new
source type for a chart in a Git tree was considered. It would change
`check` for one recipe, and the recipe moves to the chart once a
repository serves it (DEC-10).

The Deployment `fritz-exporter` runs the image's entrypoint
`python -m fritzexporter` with `--config=/etc/fritz/config.yaml` in one
replica. Port 9787 of the image's `EXPOSE` becomes port `metrics` of the
Service `fritz-exporter`. The image's `USER` is 65534:65534, so
`security_profile: restricted` holds without a `runAsUser`. The recipe
renders no probe. The documentation names no health endpoint, the image
has no `HEALTHCHECK`, and a probe on
`/metrics` would poll every device each period. At its start the
exporter sets up each device before it listens, which takes up to the
device's `connection_timeout`, 10 seconds by default, for a device that
does not answer. The chart's ServiceMonitor is not rendered. It needs the
CRDs of the Prometheus Operator, and how Prometheus finds the Service is
the target's choice.

DEC-463: `fritz-exporter` requires `applications.fritz-exporter.config`,
the exporter's whole config file, and writes it as the key `config.yaml`
of the Secret `fritz-exporter`, mounted at `/etc/fritz`. The file holds
the devices' passwords, as in the chart's Secret. The file has to set
`listen_address: 0.0.0.0`. The exporter listens on 127.0.0.1 without it,
and the image's `FRITZ_LISTEN_ADDRESS` applies only to the configuration
from environment variables (`docs/running.md`). The chart merges the
address into its Secret, which a text parameter cannot do. A device's
`password_file` names a further key of the same Secret, which the pod
sees as a file below `/etc/fritz`. The environment variables were
considered. They configure one device only. Parameters per device were
considered too. The recipe would have to write YAML from a list, which
omegaconf does only with a custom resolver (RCP-19).

- RCP-544: `fritz-exporter` MUST run the image of its `Source` line as the
  Deployment `fritz-exporter` under `security_profile: restricted` with the
  argument `--config=/etc/fritz/config.yaml`, and with port 9787 named
  `metrics` on the Service `fritz-exporter` (DEC-462).

  - Test: `check lint` (RCP-23); RCP-546
  - Since: #218

- RCP-545: `fritz-exporter` MUST mount the Secret `fritz-exporter` at
  `/etc/fritz`, with the key `config.yaml` from
  `applications.fritz-exporter.config`, and MUST leave the parameter unset
  (DEC-463).

  The compile stops with `Interpolation key ... not found` until the
  target sets it, as a ref (RCP-19, RCP-40).

  - Test: `check lint` (RCP-262); RCP-546
  - Since: #218

- RCP-546: The `tests/smoke` of `fritz-exporter` MUST require no Pod
  Security warning from a server-side dry run of the label
  `pod-security.kubernetes.io/enforce: restricted` on its namespace.
  Through the API server's service proxy to port `metrics` of the Service
  `fritz-exporter`, `/metrics` MUST report
  `fritz_device_reachable{friendly_name="smoke"} 0.0` for the device of
  `tests/target.yml`.

  kind has no Fritz!Box, so the test device is 127.0.0.1 on port 1, which
  refuses at once. Its name exists only in the config file, so the line
  shows that the exporter read the Secret. Without `listen_address` in the
  test's config, the exporter listened on 127.0.0.1 and the smoke test
  failed with `connection refused` through the Service.

  - Test: CI `check` job, report line `smoke`
  - Since: #218

- AC-528 (RCP-544 to RCP-546): `check fritz-exporter --level deploys`
  passes in CI on each Kubernetes minor, and its smoke test reports the
  device `smoke` as unreachable. The Include snippet without
  `applications.fritz-exporter.config` stops the compile with
  `Interpolation key` and that key.

Not proven: metrics from a real Fritz!Box over TR-064 or the web
interface, `password_file`, `use_tls`, remote access, `host_info` and a
scrape by Prometheus.

## Implementation inventory

| Value | Setting |
|---|---|
| fritz-exporter | `docker.io/pdreker/fritz_exporter` 4.0.3, designed on the image (DEC-462), UID 65534 of the image under `restricted`, the config file from `applications.fritz-exporter.config` in the Secret `fritz-exporter` (DEC-463), `kubernetes` generator 1.18.0, level `deploys` (RCP-544 to RCP-546) |
