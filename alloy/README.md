# alloy

Grafana Alloy 1.22.0 as one Deployment that receives syslog on port 1514
over TCP and UDP and pushes it to the Service `loki`, rendered by the
kadet-hub `kubernetes` generator 1.14.0 from the grafana chart `alloy`
1.16.0.

Source: `oci://ghcr.io/grafana/helm-charts/alloy:1.16.0@sha256:b55a879497d59b66b65c9147d1e4fe3d25f93e18aff046bdf014fbcf8871ea87`

Level: `deploys`

The chart comes from [grafana/helm-charts](https://github.com/grafana/helm-charts),
tag `alloy-1.16.0`. Its HTTP repository `https://grafana.github.io/helm-charts`
serves the same archive, SHA-256
`efb95c875245af3c73a93b50331dfcece7cd573d5f788d934748a741c9c1747a`. The
chart and Alloy are Apache-2.0.

The recipe follows `tests/values.yaml`: a Deployment in place of the
chart's default DaemonSet, a syslog configuration in place of the chart's
empty one, and no PodLogs CRD and no RBAC (see Not covered). With the
release name `alloy` the chart names every object `alloy`, and so does
the recipe.

## Include

```yaml
classes:
  - recipes.alloy
parameters:
  namespace: alloy
  kapitan:
    vars:
      target: alloy
```

## Required parameters

No parameter has to be set.

## Settings

`<c>` stands for `components.alloy`.

| Chart value | Inventory |
|---|---|
| `alloy.configMap.content` | `<c>.config_maps.config.data["config.alloy"].value`, the whole configuration as text |
| `alloy.extraPorts` | `<c>.ports.<name>` with `service_port` and, for UDP, `protocol: UDP` |
| `alloy.stabilityLevel` | `<c>.args.stability-level`, such as `--stability.level=experimental` |
| `alloy.enableReporting` | `<c>.args.disable-reporting: --disable-reporting` turns the usage reports off |
| `alloy.extraArgs` | `<c>.args.<key>` |
| `image.tag` | `<c>.image`, tag and digest |
| `controller.replicas` | `<c>.replicas` |
| `alloy.resources` | `<c>.resources` |
| `alloy.securityContext` | `<c>.security_context` |
| `service.type` | `<c>.service.type` |
| `controller.nodeSelector`, `tolerations`, `affinity` | `<c>.node_selector`, `<c>.tolerations`, `<c>.affinity` |

The configuration pushes to `http://loki:3100/loki/api/v1/push`, the
Service `loki` in the same namespace, with the tenant
`applications.alloy.tenant` in the header `X-Scope-OrgID`. The tenant is
`fake`, Loki's tenant when auth is off, unless the target sets another.
The Grafana data source that reads these logs sends the same
`X-Scope-OrgID`. A target with Loki elsewhere replaces the whole
configuration. Each `listener` of the configuration
needs a port of the same number and protocol in `<c>.ports`, so that the
Service `alloy` passes it on. The sidecar `config-reloader` makes Alloy
reload a changed configuration without a restart.

`args` is a mapping. A string value is one argument and `~` drops it.
Any other list set in the target is appended to the recipe's list. To
replace one, set the key to `~` in a class included after the recipe and
the new list in the target.

## Not covered

The recipe renders what the chart renders with `tests/values.yaml`. These
parts of the chart's defaults are off there and not rendered:

- the DaemonSet with one Alloy per node (`controller.type: daemonset`),
  and the StatefulSet. A syslog receiver needs one pod behind a Service.
- the CRD `PodLogs` of the subchart `crds` (`crds.create`).
- the ClusterRole, ClusterRoleBinding and their rules for Kubernetes
  discovery, pod logs and the Prometheus Operator's resources
  (`rbac.create`). Receiving syslog does not call the Kubernetes API.

The ServiceMonitor, Ingress, HorizontalPodAutoscaler,
VerticalPodAutoscaler, PodDisruptionBudget, NetworkPolicy and clustering
are off in the chart's defaults and not part of the recipe either.

## Proof

`check alloy --level deploys` with `tests/values.yaml` and
`tests/target.yml`, on kind for each Kubernetes minor CI tests.
`tests/values.yaml` sets the reloader's image to its tag, because the
chart pins it by tag and digest and `check` drops digests on the recipe
side only. The recipe pins the same digest. The four objects differ only
in these classes:

- Selector scheme: the Deployment and the Service select on `name`, the
  chart on `app.kubernetes.io/name` and `instance`. Both select the same
  pod.
- Explicit default: the pod sets `automountServiceAccountToken: true`,
  which the chart leaves unset, and the container `alloy` an empty
  `securityContext`.
- Port by name: the Service's `targetPort`s are `http-metrics`,
  `syslog-tcp` and `syslog-udp`, the chart's 12345 and 1514.

Neither side binds a role. `tests/smoke` starts a Loki 3.7.11 pod with
auth on as the Service `loki`, sends one RFC 5424 message over TCP and
one over UDP to port 1514 of the Service `alloy`, and finds both in Loki
under `job="syslog"` for the tenant `fake`.

## Replacing a Helm release

Not tested. A release named `alloy` with the values of
`tests/values.yaml` has the same object names.

1. Delete the Deployment `alloy` with `--cascade=orphan`, because its
   selector changes.
2. Delete the release's Helm secrets `sh.helm.release.v1.alloy.*`.
3. Apply the recipe with `kubectl apply --server-side --force-conflicts`.
4. Once the recipe's pod is ready, delete the orphaned ReplicaSet.
