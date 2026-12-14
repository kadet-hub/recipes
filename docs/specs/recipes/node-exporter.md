# Node exporter

Covers: the recipe `node-exporter`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [home-assistant.md](home-assistant.md): DEC-132
- [proof.md](../proof.md): RCP-12

The Prometheus node exporter reads the kernel's statistics of the node it
runs on, such as CPU, memory, file systems, network interfaces, hardware
sensors and CPU package power, and serves them as metrics on port 9100.
`node-exporter` deploys it from the chart `prometheus-node-exporter` 6.0.0
of prometheus-community/helm-charts, Apache-2.0, which runs node_exporter
1.13.1 as `quay.io/prometheus/node-exporter:v1.13.1`. Chart 6.0.0 of
2026-11-22 was the newest on 2026-12-11. govulncheck 1.11.0 in binary mode,
with its database of 2026-12-10, reports 25 vulnerabilities of the Go
standard library in the v1.12.1 binary of chart 5.1.0, built with Go
1.26.5, and 6 in the v1.13.1 binary, built with Go 1.27.4.
prometheus/node_exporter#3903 asks for a release built on a fixed Go.
Chart 6.0.0 moved the two `--collector.filesystem.*` arguments from
`extraArgs` to the new `defaultArgs` and renders them as 5.1.0 did, so
the recipe's `args` stay the same. The `Source` line takes the OCI form, as for `blackbox-exporter`.
The archive that `helm pull` takes from
`oci://ghcr.io/prometheus-community/charts/prometheus-node-exporter` has
the SHA-256 of the release asset in the HTTP repository.

`tests/values.yaml` keeps the chart's defaults. The chart then renders a
DaemonSet, its Service and its ServiceAccount, all named
`<release>-prometheus-node-exporter`, which with the release name
`node-exporter` is `node-exporter-prometheus-node-exporter`, the
component's name. The chart's ServiceMonitor, PodMonitor, NetworkPolicy,
VerticalPodAutoscaler, kube-rbac-proxy and extra manifests are off by
default and not part of the recipe.

DEC-457: `node-exporter` is the first recipe whose pod shares the node's
process namespace and mounts `hostPath` volumes. `home-assistant` with
its option `host-network` already runs on the node's network (DEC-132).
The node-exporter pod sets `hostNetwork` and `hostPID` and mounts the node's `/proc`, `/sys` and
`/` read-only as `hostPath` volumes below `/host`, the root with
`mountPropagation: HostToContainer`, as the chart's defaults do. The
exporter reports the node, not its pod, so it needs the node's process
table, network devices and mounts, and Prometheus scrapes each node at its
own address. The `kubernetes` generator sets none of these by default, and
the recipe sets them as component keys. Pod Security `baseline` forbids
host namespaces and `hostPath` volumes, so the namespace needs the level
`privileged`, which the README says. The exporter keeps the chart's UID
65534 with every capability dropped and a read-only root file system. The
`rapl` collector then reports no CPU package power, because the kernel
makes `energy_uj` readable by root only since CVE-2020-8694. The README
shows the three keys of `workload_security_context` with which a target
runs the pod as root.

| Alternative | Why it was not taken |
|---|---|
| Root by default | The chart runs as 65534, `check` compares the pod with the chart's, and root reads every file of the mounted host root. |
| An option class `rapl` that runs the pod as root | Three keys in the target do the same, and an option would be a class the chart has no value for. |
| The chart's `permissionInitContainer.fixes.rapl`, an init container `permission-fix` that gives the group 65534 read access to `energy_uj` | The init container runs as root, and the group read is what CVE-2020-8694 removed, for every process of group 65534 on the node. The chart renders it only when a target sets the value. |
| `--path.rootfs=/host` with the root alone, as the image's README runs it in Docker | The chart's layout below `/host` is what `check` compares. Both report the same mount points. |

- RCP-538: `node-exporter` MUST run the image
  `quay.io/prometheus/node-exporter:v1.13.1` as the DaemonSet
  `node-exporter-prometheus-node-exporter` with `hostNetwork`, `hostPID`,
  the node's `/proc`, `/sys` and `/` read-only below `/host`, UID 65534,
  and the Service and ServiceAccount of the same name (DEC-457).

  - Test: `check node-exporter --level renders` (RCP-12); RCP-539
  - Since: #199

- RCP-539: The `tests/smoke` of `node-exporter` MUST require
  `node_exporter_build_info` with the version of the DaemonSet's image
  through the Service. On every node it MUST read port 9100 of the node's
  address through the API server's node proxy and require
  `node_uname_info` with the node's name and a series of
  `node_filesystem_size_bytes`.

  The node proxy reaches the exporter only on the host network, and the
  node's name comes from the node's UTS namespace, which a pod on the host
  network shares. With `hostNetwork` removed from the running DaemonSet,
  the node's port refused the connection and the test failed.

  - Test: CI `check` job, report line `smoke`
  - Since: #199

- AC-526 (RCP-538, RCP-539): `check node-exporter --level deploys` passes
  in CI on each Kubernetes minor.

Not proven: the `rapl`, `hwmon` and other hardware collectors, which kind
nodes do not expose as a host does, the pod as root, and the replacement
of a Helm release.

## Implementation inventory

| Value | Setting |
|---|---|
| node-exporter | chart `prometheus-node-exporter` 6.0.0 of prometheus-community/helm-charts with its defaults, node_exporter 1.13.1 as a DaemonSet with `hostNetwork`, `hostPID` and the node's `/proc`, `/sys` and `/` below `/host` under Pod Security `privileged` (DEC-457), `kubernetes` generator 1.18.0, level `deploys` (RCP-538, RCP-539) |
