# smartctl_exporter

Covers: the recipe `smartctl-exporter`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [proof.md](../proof.md): RCP-12

The Prometheus smartctl exporter runs `smartctl` of smartmontools on every
disk of the node it runs on and serves their SMART data, such as health,
temperature, power-on hours and media errors, as metrics on port 9633.
`smartctl-exporter` deploys it from the chart
`prometheus-smartctl-exporter` 0.19.2 of prometheus-community/helm-charts,
Apache-2.0, which runs smartctl_exporter 0.15.0 as
`quay.io/prometheuscommunity/smartctl-exporter:v0.15.0`, the newest
release on 2026-11-18. Chart 0.19.2 of 2026-11-10 was the newest as well.
The `Source` line takes the OCI form, as for `blackbox-exporter`, and the
archive has the SHA-256 of the release asset in the HTTP repository.

The chart renders one DaemonSet per entry of its instances, the default
one and those of `extraInstances`, named `<fullname>-<index>` with the
label `idx: i<index>`, behind one Service and one ServiceAccount named
`<release>-prometheus-smartctl-exporter`. With the release name
`smartctl-exporter` and no further instance, the DaemonSet is
`smartctl-exporter-prometheus-smartctl-exporter-0`, the component's name,
and carries `idx: i0` as the chart's does. The Service has port 80 to the
container port `http`, so it is an entry of `generators.kubernetes.services`,
as for `jellyfin`. The ServiceMonitor and PrometheusRule are off by default
and not part of the recipe.

DEC-486: The container of `smartctl-exporter` runs privileged as root and
mounts the node's `/dev` at `/hostdev` as a `hostPath` volume, as the
chart's template does without a value to change it. smartctl opens the
device files of the disks and sends them ATA, SCSI or NVMe commands. That
needs capabilities such as `CAP_SYS_RAWIO` for ATA pass-through, and for
each disk its device node, which a privileged container gets from the
node. The exporter runs `smartctl --scan` and then, per disk, `--info
--health --attributes --capabilities` (`readjson.go` at v0.15.0), which
read SMART data and write nothing to the disks.
`--smartctl.powermode-check=standby` skips a disk in standby instead of
waking it. Pod Security `baseline` forbids privileged containers
and `hostPath` volumes, so the namespace needs the level `privileged`.
`hostNetwork` stays off, the chart's default, and is a component key a
target sets to scrape each node at its own address.

DEC-487: `tests/values.yaml` sets `rbac.create: false`, so the recipe
renders no RoleBinding. The chart's default binds its ServiceAccount to the
ClusterRole `rbac.podSecurityPolicy`, `unrestricted-psp`, which the chart
does not render. It is the role through which a cluster granted the use of
a PodSecurityPolicy, and Kubernetes removed PodSecurityPolicy in 1.25. The
binding grants nothing on a current cluster, and it would grant whatever a
ClusterRole of that name holds once one exists. Keeping the chart's default
was considered. The binding would be a `rbac` entry with `cluster_role:
unrestricted-psp`, a permission the recipe cannot name.

- RCP-574: `smartctl-exporter` MUST run the image
  `quay.io/prometheuscommunity/smartctl-exporter:v0.15.0` as the DaemonSet
  `smartctl-exporter-prometheus-smartctl-exporter-0`, privileged as UID 0
  with the node's `/dev` at `/hostdev`, and the Service and ServiceAccount
  `smartctl-exporter-prometheus-smartctl-exporter` (DEC-486).

  - Test: `check smartctl-exporter --level renders` (RCP-12); RCP-576
  - Since: #200

- RCP-575: `tests/values.yaml` of `smartctl-exporter` MUST set
  `rbac.create: false`, and the recipe MUST render no Role, ClusterRole or
  binding (DEC-487).

  - Test: `check smartctl-exporter --level renders`, permissions equal for
    no subject
  - Since: #200

- RCP-576: The `tests/smoke` of `smartctl-exporter` MUST require
  `smartctl_exporter_build_info` with the version of the DaemonSet's image
  through the Service and `smartctl_devices` above 0.

  A kind node is a privileged container that sees the devices of its
  host, so the exporter finds the host's disks. On a workstation with two
  NVMe disks it reported both. With `privileged: false` on the running
  DaemonSet, `smartctl_devices` was 0 and the test failed. CI runners have
  disks of their own, which the test needs.

  The exporter counts every disk that `smartctl --scan` lists. It serves a
  disk's series, the exit status among them, only once a smartctl run on
  the disk neither failed to open it nor reported an error (`main.go` and
  `readjson.go` at v0.15.0). In a CI run on 1.36 the exporter logged
  `Device open failed` for the runner's `/dev/sda` and served no exit
  status for it, and earlier runs on 1.35 had none for that disk either.
  The count is what the privileged
  container proves, so the test requires the count and reports how many
  disks have an exit status. It scrapes for up to a minute, and on a
  failure prints the last 20 lines of the exporter's log.

  - Test: CI `check` job, report line `smoke`
  - Since: #200

- AC-535 (RCP-574 to RCP-576): `check smartctl-exporter --level deploys`
  passes in CI on each Kubernetes minor.

Not proven: SMART values of a failing disk, disks behind a RAID controller,
which need `--smartctl.device` with a `-d` type, further instances, and
the replacement of a Helm release.

## Implementation inventory

| Value | Setting |
|---|---|
| smartctl-exporter | chart `prometheus-smartctl-exporter` 0.19.2 of prometheus-community/helm-charts without its PodSecurityPolicy binding (DEC-487), smartctl_exporter 0.15.0 as a privileged DaemonSet with the node's `/dev` under Pod Security `privileged` (DEC-486), `kubernetes` generator 1.18.0, level `deploys` (RCP-574 to RCP-576) |
