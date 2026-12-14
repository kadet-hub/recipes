# Loki

Covers: the recipe `loki`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [included-recipes.md](../included-recipes.md): RCP-48
- [proof.md](../proof.md): RCP-11

Loki stores log lines as streams, each named by a set of labels, and
answers LogQL queries over them. Clients push to `/loki/api/v1/push` or
over OTLP to `/otlp`, and Grafana queries it, all on port 3100. `loki`
deploys it from the chart `loki` of grafana-community/helm-charts, which
the project publishes as an OCI artifact at
`ghcr.io/grafana-community/helm-charts/loki`. The chart is Apache-2.0 and
Loki is AGPL-3.0.

The chart renders Loki in three modes. Monolithic, its default, runs every
Loki target in one process. Simple scalable and distributed split the
targets into Deployments and StatefulSets and need object storage. Next to
Loki the chart renders by default a gateway nginx, two memcached caches, a
canary DaemonSet, a sidecar that loads rules from ConfigMaps with a
ClusterRole on ConfigMaps and Secrets, and a Helm test.

DEC-458: `loki` is a chart recipe on the chart `loki` 21.6.5, the newest
release on 2026-12-04, in Monolithic mode with filesystem storage. It runs
Loki 3.7.11, the chart's `appVersion` and the newest 3.x tag of
`docker.io/grafana/loki` that day. `tests/values.yaml` sets
`deploymentMode: Monolithic`, one replica of `singleBinary`, zero
replicas of `write`, `read` and `backend`, `loki.storage.type:
filesystem` and the chart's example schema `v13` on `tsdb` from
2024-04-01. Chunks, index, WAL and compactor state live on the claim
template `storage`, 10Gi with ReadWriteOnce. The deployment this recipe
was written for runs one Loki with filesystem storage and no object store.

DEC-459: `tests/values.yaml` turns off the gateway, both caches,
memcached, the canary, the rules sidecar and the test. The gateway only
routes paths of one Loki process in Monolithic mode, and the caches and
the canary are separate workloads a small installation does without.
Without the sidecar the chart still renders the ClusterRole
`loki-clusterrole` with no rules and its binding to the ServiceAccount
`loki`. They grant nothing, so the recipe leaves them out, and `check`
compares RBAC by what it grants (RCP-11).

DEC-460: The recipe renders the StatefulSet with the generator's
`statefulset_service_name: loki-headless` and
`pod_management_policy: Parallel` (K8S-17 and K8S-23 in
kadet-hub/generators), and `loki`, `loki-headless` and
`loki-memberlist` as standalone Services. The chart's headless Service has
a port `grpclb` on 9096 that targets the container port `grpc` and the
labels `prometheus.io/service-monitor: "false"` and `variant: headless`,
which a component's own Service cannot carry. `pod_management_policy`
needs the `kubernetes` generator 1.16.0 or later, and every recipe pins
1.18.0 (RCP-48). The pod carries the chart's four labels as `pod_labels`, so
the Services and the chart's required anti-affinity select it unchanged.

DEC-461: The Loki configuration is the chart's `config.yaml` for
`tests/values.yaml`, as text in the ConfigMap `loki`, with
`${namespace}` in the two addresses that name the namespace. It keeps the
chart's `auth_enabled: true`, so each client sends its tenant in the
header `X-Scope-OrgID`, and sets no retention. A target that changes a
setting sets the whole file. Kapitan's resolver `yaml`, which `litellm` and
`grafana` use, could write the file from a mapping, so that a target sets
only the keys it changes. `check` compares the text of a ConfigMap
literally, and `renders` would fail on it. For any values the chart starts
the file with an empty line and writes empty strings and the schema's date
in double quotes. The resolver writes single quotes and no empty line.
The pod annotation `checksum/config` is the chart's hash for
`tests/values.yaml` in the namespace of `tests/target.yml` and does not
follow a change of the ConfigMap.

- RCP-540: `loki` MUST render the chart's StatefulSet `loki` with
  `docker.io/grafana/loki:3.7.11` pinned to its index, one replica,
  `podManagementPolicy: Parallel`, the governing Service `loki-headless`
  and the claim template `storage` of 10Gi, the Services `loki`,
  `loki-headless` and `loki-memberlist`, the ConfigMaps `loki` and
  `loki-runtime` and the ServiceAccount `loki` (DEC-458, DEC-460).

  - Test: `check loki --level renders`; CI `check` job
  - Since: #216

- RCP-541: `loki` MUST NOT render the gateway, the caches, the canary,
  the rules sidecar or a role (DEC-459).

  - Test: `check loki --level renders`, report lines
    `objects outside RBAC` and `permissions`
  - Since: #216

- RCP-542: `loki` MUST interpolate `${namespace}` into
  `common.compactor_grpc_address` and `memberlist.join_members` of its
  `config.yaml` (DEC-461).

  Loki stops at start when it cannot join the memberlist it names.
  `tests/target.yml` sets the namespace `logging`, so the checks catch
  addresses with the literal namespace `loki`. Addresses with the literal
  `logging` still pass, because `check` renders the chart in that namespace.
  A chart bump, which copies the rendered `config.yaml`, needs the review.

  - Test: `check loki --level renders`; CI `check` job, report line
    `smoke`; manual: review of the two addresses on a chart bump
  - Since: #216

- RCP-543: The `tests/smoke` of `loki` MUST push a line for the tenant
  `smoke` through the Service `loki` and get it back from a query of that
  tenant, get nothing for another tenant, and require the image tag's
  version from `/loki/api/v1/status/buildinfo`. Once the pod `loki-0` was
  deleted and its successor is ready, it MUST get the line again. It MUST
  require no Pod Security warning from a server-side dry run of the label
  `pod-security.kubernetes.io/enforce: restricted` on its namespace.

  The successor reads the line from the claim of the deleted pod, either
  from the chunks flushed on shutdown or from the WAL, so the line after the
  restart shows that the claim keeps the data.

  - Test: CI `check` job, report line `smoke`
  - Since: #216

- AC-527 (RCP-540 to RCP-543): `check loki --level deploys` passes in CI
  on each Kubernetes minor, with differences of the classes Selector
  scheme and Derived name only.

Not proven: retention, the OTLP endpoint, more than one replica, object
storage and the modes other than Monolithic.

## Implementation inventory

| Value | Setting |
|---|---|
| loki | chart `loki` 21.6.5 of grafana-community/helm-charts, Loki 3.7.11 in Monolithic mode on filesystem storage (DEC-458), no gateway, caches, canary or rules sidecar (DEC-459), governing Service `loki-headless` by `statefulset_service_name` (DEC-460), the chart's `config.yaml` with `auth_enabled: true` (DEC-461), `kubernetes` generator 1.18.0, level `deploys` (RCP-540 to RCP-543) |
