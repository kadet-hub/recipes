# cAdvisor

Covers: the recipe `cadvisor`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [sources.md](../sources.md): DEC-11, DEC-15, RCP-23, RCP-44

cAdvisor reads the cgroups of the containers on the node it runs on and
serves their resource usage as Prometheus metrics on port 8080.
google/cadvisor, Apache-2.0, builds the image `ghcr.io/google/cadvisor`,
which its Kubernetes base and `deploy/kubernetes/README.md` run. `cadvisor`
runs release 0.61.1 of 2026-11-18, the newest on 2026-11-28, pinned to the
index `sha256:4929b70e82079d001d0028b85d6a4dd25ad4666b719455c9542b983489963916`
for linux/amd64 and linux/arm64. The image reports the revision `ddc2d54`
in `cadvisor_version_info`, the commit of the tag v0.61.1. google/cadvisor
had published no security advisory by 2026-11-28.

DEC-466: `cadvisor` is a designed recipe on the image ([Designed recipes](../sources.md#designed-recipes)),
although google/cadvisor ships a Kustomize base in `deploy/kubernetes/base`.
`check` takes no Kustomize source (RCP-23), and DEC-15 kept kustomize out
of `check` and the registry gate. The base at the tag v0.61.1 also runs
`ghcr.io/google/cadvisor:0.54.0`, so it does not describe the release, and
its README has the user set the image with `kustomize edit set image`. The
release attaches only the binaries for amd64 and arm64, so there is no
release manifest either. The recipe follows the base where the image leaves
a choice open: a DaemonSet that runs the image as root, with the node's `/`
at `/rootfs` and `/sys` at `/sys`, both read-only, port 8080, and no API
credentials.

| Alternative | Why it was not taken |
|---|---|
| The Kustomize base as the source | `check` and the gate would need kustomize (DEC-15), and the base runs 0.54.0 at the tag v0.61.1. |
| A chart of a third party | DEC-11 rejects it. google/cadvisor ships no chart. |

DEC-467: `cadvisor` mounts the node's `/`, `/sys` and `/run/containerd`
read-only as `hostPath` volumes and nothing else. The base also mounts
`/var/run`, `/var/lib/docker` and `/dev/disk`. The first two are the paths
of the Docker runtime, which the kubelet has not had built in since
Kubernetes 1.24. `/dev/disk` names the devices of disk metrics, which the
recipe does not enable (DEC-468). In `/run/containerd` cAdvisor finds the
socket at its default `--containerd=/run/containerd/containerd.sock` and
reads each container's labels through it. Without the socket it reports
the cgroups by path only, with no pod, namespace or container name. A
read-only mount does not stop a process from connecting to a socket, so the
pod can use containerd's API, and through it every container of its node.
The README says so. Pod Security `baseline` forbids `hostPath` volumes, so
the namespace needs the level `privileged`.

The pod runs as root, the image's user, with `seccompProfile: RuntimeDefault`,
and its container with `allowPrivilegeEscalation: false`. The base sets
neither field. Its annotation `seccomp.security.alpha.kubernetes.io/pod`
sits on the DaemonSet's metadata, where it does not reach the pod.
`cadvisor` tolerates every `NoSchedule` taint, so it also runs on
control-plane nodes, and renders no ServiceAccount: the pod mounts no token
and is bound to no role.

DEC-468: `cadvisor` enables only the metric family `memory` by default,
through `applications.cadvisor.enable_metrics` in `--enable_metrics`. A
target sets the parameter to cAdvisor's comma-separated list for more. On
the kind node of the proof in #208, with 10 running containers, a
pod served 1401 series with `memory` and 2926 with cAdvisor's default set.
`--housekeeping_interval=10s`, `--store_container_labels=false` and
`--whitelisted_container_labels` with `io.kubernetes.container.name`,
`io.kubernetes.pod.name` and `io.kubernetes.pod.namespace` come from
upstream's example overlay `deploy/kubernetes/overlays/examples/cadvisor-args.yaml`,
whose comment says it mirrors the kubelet's cAdvisor. Metrics then carry
the pod, namespace and container name as `container_label_*` labels, and
no other label of the container.

The readiness probe runs the image's `HEALTHCHECK`, `/usr/bin/healthcheck.sh`,
every 30 seconds with a timeout of 3 seconds, and there is no liveness
probe, as Designed recipes map a `HEALTHCHECK`. The base has no probe. The
Service `cadvisor` of type `ClusterIP` on port 8080 comes from the image's
`EXPOSE`. The base requests 400m CPU and 400Mi and limits them to 800m and
2000Mi. `cadvisor` requests 50m and 128Mi and limits memory to 512Mi. On
the kind node of the proof, cAdvisor's working set was 24 MiB, which is no
measurement of a busy node.

- RCP-551: `cadvisor` MUST run the image of its `Source` line as the
  DaemonSet `cadvisor` with the node's `/`, `/sys` and `/run/containerd`
  as read-only `hostPath` volumes at `/rootfs`, `/sys` and
  `/run/containerd`, and the Service `cadvisor` on port 8080 of type
  `ClusterIP`. The DaemonSet MUST tolerate every `NoSchedule` taint. It
  MUST NOT render another `hostPath` volume, a host namespace, a privileged
  container, an added capability or an RBAC object (DEC-466, DEC-467).

  - Test: `check lint` (RCP-23, RCP-44); manual: review; RCP-553
  - Since: #208

- RCP-552: The DaemonSet `cadvisor` MUST pass `--enable_metrics` with
  `applications.cadvisor.enable_metrics`, `memory` by default, and
  `--store_container_labels=false` with `--whitelisted_container_labels`
  of the three names of DEC-468.

  - Test: RCP-553
  - Since: #208

- RCP-553: The `tests/smoke` of `cadvisor` MUST require
  `cadvisor_version_info` with the version of the DaemonSet's image through
  the Service `cadvisor`, and a toleration of the DaemonSet with operator
  `Exists`, effect `NoSchedule` and no key. For every pod of the DaemonSet
  it MUST read `/metrics` through the API server's pod proxy and require
  `container_memory_working_set_bytes` of the pod's container `cadvisor`
  with the pod's name and namespace, and it MUST fail on a label
  `container_label_io_kubernetes_pod_uid` or a series
  `container_cpu_usage_seconds_total`.

  On kind 1.37.0, the test failed with the volume `containerd` removed from
  the running DaemonSet, because the series carried only the cgroup's path.
  It failed without `--enable_metrics`, on the CPU series, and without
  `--store_container_labels=false`, on the label of the pod's UID.

  kind removes the control-plane taint when a cluster has a single node, as
  the clusters of `check` have, so the pod of the proof runs there without
  the toleration. The test therefore reads the toleration from the DaemonSet.

  - Test: CI `check` job, report line `smoke`
  - Since: #208

- AC-530 (RCP-551 to RCP-553): `check cadvisor --level deploys` passes in
  CI on each Kubernetes minor.

Not proven: the metric families other than `memory`, nodes with the Docker
runtime or CRI-O, cgroup v1, the resources on a node with many containers,
and a pod on a node with a `NoSchedule` taint.

## Implementation inventory

| Value | Setting |
|---|---|
| cadvisor | `ghcr.io/google/cadvisor` 0.61.1, designed on the image although google/cadvisor ships a Kustomize base (DEC-466), DaemonSet as root with the node's `/`, `/sys` and `/run/containerd` read-only under Pod Security `privileged` (DEC-467), memory metrics labelled with pod, namespace and container (DEC-468), `kubernetes` generator 1.18.0, level `deploys` (RCP-551 to RCP-553) |
