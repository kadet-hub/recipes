# loki

Loki 3.7.11 in Monolithic mode, one pod with every Loki target and its
chunks and index on a claim, rendered by the kadet-hub `kubernetes`
generator 1.16.0 from the grafana-community Helm chart loki.

Source: `oci://ghcr.io/grafana-community/helm-charts/loki:21.6.5@sha256:2c25657ab685be939d1938fa3522f6db0ef56a4a2cf3d52770d68c3860bb0979`

Level: `deploys`

The chart comes from
[grafana-community/helm-charts](https://github.com/grafana-community/helm-charts),
tag `loki-21.6.5`, and is Apache-2.0. Loki is AGPL-3.0. The recipe runs
`docker.io/grafana/loki:3.7.11`, the chart's `appVersion`, pinned to its
index for amd64 and arm64. `tests/values.yaml` selects filesystem storage
and turns off the gateway, the caches, the canary, the rules sidecar and the
chart's test, so the recipe renders one StatefulSet with its Services and
ConfigMaps. The pod passes the Pod Security level `restricted`.

## Include

```yaml
classes:
  - recipes.loki
parameters:
  namespace: loki
  kapitan:
    vars:
      target: loki
```

## Required parameters

No parameter has to be set.

## Settings

| Chart value | Inventory |
|---|---|
| `loki.image.tag` | `components.loki.image`, tag and digest |
| `loki.auth_enabled`, `loki.limits_config`, `loki.compactor`, `loki.schemaConfig` and every other Loki setting | the key `config.yaml` of `generators.kubernetes.configs.loki.data`, the whole file |
| `loki.runtimeConfig` | the key `runtime-config.yaml` of `generators.kubernetes.configs.loki-runtime.data` |
| `singleBinary.persistence.size` | `components.loki.volume_claims.storage.spec.resources.requests.storage`, and the pod annotation `storage/size` |
| `singleBinary.persistence.storageClass` | `components.loki.volume_claims.storage.spec.storageClassName` |
| `singleBinary.resources` | `components.loki.resources` |
| `singleBinary.extraArgs` | `components.loki.args.<key>` |
| `singleBinary.extraEnv` | `components.loki.env.<variable>` |
| `singleBinary.podAnnotations` | `components.loki.pod_annotations` |
| `singleBinary.nodeSelector`, `tolerations`, `affinity` | `components.loki.node_selector`, `components.loki.tolerations`, `components.loki.affinity` |

The config is the chart's for `tests/values.yaml`: no retention, and
`auth_enabled: true`, so a client sends its tenant in the header
`X-Scope-OrgID`. To change a setting, set `config.yaml` in the target to
the whole file. Keep `${namespace}` in the addresses of
`common.compactor_grpc_address` and `memberlist.join_members`. Retention
needs `compactor.retention_enabled: true` with a
`compactor.delete_request_store` and `limits_config.retention_period`.

The pod annotation `checksum/config` is the chart's hash for
`tests/values.yaml`. It does not change with the ConfigMaps, so after
changing one restart the pod with `kubectl rollout restart statefulset/loki`.

The claim keeps the chart's template `storage` without labels. The API
rejects a change of a StatefulSet's claim templates, so a new size applies
to new claims only.

`args` is a mapping. A string value is one argument and `~` drops it. Any
other list set in the target is appended to the recipe's list. To replace
one, set the key to `~` in a class included after the recipe and the new
list in the target.

## Left out

With the rules sidecar off, the chart renders `ClusterRole/loki-clusterrole`
with no rules and `ClusterRoleBinding/loki-clusterrolebinding` to the
ServiceAccount `loki`. They grant nothing, and the recipe does not render
them.

## Proof

`check loki --level deploys` with `tests/values.yaml` and
`tests/target.yml`, on kind for each Kubernetes minor CI tests. The seven
objects outside RBAC differ in two classes `check` accepts. The
StatefulSet selects on `name`, the chart on `app.kubernetes.io/*`, and
both select the same pod. The container ports are sorted by name. The
ServiceAccount `loki` has no permissions on either side.

`tests/smoke` pushes a line for the tenant `smoke` through the Service
`loki` and gets it back from a query of that tenant, and nothing for
another tenant. It requires the image tag's version from
`/loki/api/v1/status/buildinfo`. It deletes the pod `loki-0`, waits for
its successor on the same claim, and gets the line again. It requires
that the namespace would pass Pod Security `restricted`.

## Replacing a Helm release

Not tested.

1. Delete the StatefulSet `loki` with `--cascade=orphan`, because its
   selector changes.
2. Delete the release's Helm secrets `sh.helm.release.v1.loki.*`.
3. Apply the recipe with `kubectl apply --server-side --force-conflicts`.
4. Delete the orphaned pod `loki-0`, so the StatefulSet starts it again on
   the claim `storage-loki-0`.
5. Delete `ClusterRole/loki-clusterrole` and
   `ClusterRoleBinding/loki-clusterrolebinding`.
