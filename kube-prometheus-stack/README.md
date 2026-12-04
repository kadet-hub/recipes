# kube-prometheus-stack

Prometheus Operator with one Prometheus and one Alertmanager, their Services,
ServiceMonitors and RBAC, and optionally the CRDs, rendered by the kadet-hub
`kubernetes` generator 1.14.0 and `prometheus-operator` generator 1.1.7.

Derived from the prometheus-community chart kube-prometheus-stack 94.4.2:

Source: `oci://ghcr.io/prometheus-community/charts/kube-prometheus-stack:94.4.2@sha256:3627502b6b85e2499172fb4685161b14ab6f20427075502959d72f155744aae1`

Level: `deploys`

The chart runs Prometheus Operator v0.95.2, Prometheus v3.16.0 and
Alertmanager v0.35.1. The recipe follows `tests/values.yaml`: the chart's
subcharts, default rules, Grafana dashboards, admission webhooks and the
ServiceMonitors of the cluster's components are off (see Not covered).

## Include

```yaml
classes:
  - recipes.kube-prometheus-stack
  - recipes.kube-prometheus-stack.crds   # the chart's crds.enabled
parameters:
  namespace: monitoring
  kapitan:
    vars:
      target: kube-prometheus-stack
```

`crds.yml` copies the ten CRDs of the chart's subchart `crds` from
`vendor/`, each with its SHA-256. They are larger than the 262,144 bytes of
the annotation that `kubectl apply` writes, so apply them with
`kubectl apply --server-side`.

## Required parameters

No parameter has to be set.

## Settings

| Chart value | Inventory |
|---|---|
| `prometheusOperator.image`, `prometheus.prometheusSpec.image`, `alertmanager.alertmanagerSpec.image` | `components.kube-prometheus-stack-operator.image`, `generators.prometheus_operator.prometheuses.kube-prometheus-stack-prometheus.spec.image` and `.version`, the same below `alertmanagers.kube-prometheus-stack-alertmanager`, tag and digest each |
| `prometheus.prometheusSpec.retention` | `generators.prometheus_operator.prometheuses.kube-prometheus-stack-prometheus.spec.retention` |
| `prometheus.prometheusSpec.storageSpec` | `generators.prometheus_operator.prometheuses.kube-prometheus-stack-prometheus.spec.storage` |
| `prometheus.prometheusSpec.resources` | `generators.prometheus_operator.prometheuses.kube-prometheus-stack-prometheus.spec.resources` |
| `prometheus.prometheusSpec.*Selector` | `spec.serviceMonitorSelector` and its siblings of the same entry |
| `alertmanager.config` | `applications.kube-prometheus-stack.alertmanager_config`, the whole `alertmanager.yaml` as a string, or a ref when it holds credentials |
| `alertmanager.alertmanagerSpec.storage` | `generators.prometheus_operator.alertmanagers.kube-prometheus-stack-alertmanager.spec.storage` |
| `prometheusOperator.resources` | `components.kube-prometheus-stack-operator.resources` |
| `prometheusOperator.extraArgs` | `components.kube-prometheus-stack-operator.args.<key>` |
| `nodeSelector`, `tolerations`, `affinity` | `applications.kube-prometheus-stack.component_defaults` for the operator, `spec.nodeSelector`, `spec.tolerations` and `spec.affinity` of the two custom resources |

Prometheus selects ServiceMonitors, PodMonitors, Probes, ScrapeConfigs and
PrometheusRules in every namespace by the label
`release: kube-prometheus-stack`, as the chart does. The label's value is
`applications.kube-prometheus-stack.release`.

The image digests of the Prometheus and the Alertmanager resource pin the
images the operator runs. The operator keeps `spec.version` as the version
it configures them for, so change both together.

`args` is a mapping. A string value is one argument and `~` drops it. Any
other list set in the target is appended to the recipe's list. To replace
one, set the key to `~` in a class included after the recipe and the new
list in the target.

## Not covered

The recipe renders what the chart renders with `tests/values.yaml`. These
parts of the chart's defaults are off there and not rendered:

- Grafana, the subchart `grafana`, and the chart's datasource and dashboard
  ConfigMaps for it. The `kubernetes` generator renders a component's main
  container first and the chart puts the sidecars that load dashboards and
  datasources before it. Grafana's chart also sets `shareProcessNamespace`,
  which the generator renders from 1.15.0 on. A Grafana recipe follows.
- The subcharts `kube-state-metrics` and `prometheus-node-exporter`.
  Their recipes are separate and include their own Services.
- The default PrometheusRules (`defaultRules.create`) and the
  ServiceMonitors and Services of the API server, kubelet, CoreDNS,
  kube-controller-manager, etcd, kube-scheduler and kube-proxy.
- The admission webhooks with their certificate Jobs, which are Helm hooks,
  and the operator's TLS (`prometheusOperator.tls.enabled: false`).

## Proof

`check kube-prometheus-stack --level deploys` with `tests/values.yaml` and
`tests/target.yml`, on kind for each Kubernetes minor CI tests. The 24
objects outside RBAC differ only in these classes:

- Selector scheme: the operator's Deployment and Service select on `name`,
  the chart on `app` and `release`.
- Derived name: the operator's container is named
  `kube-prometheus-stack-operator`, the chart's `kube-prometheus-stack`.

The ServiceAccounts of the operator and of Prometheus have the same
permissions on both sides. `tests/smoke` waits for the StatefulSets the
operator creates, checks that Prometheus scrapes the operator, itself and
Alertmanager through the recipe's ServiceMonitors, and that an alert of a
PrometheusRule with the release label reaches Alertmanager.

## Replacing a Helm release

Not tested.

1. Delete the Deployment `kube-prometheus-stack-operator` with
   `--cascade=orphan`, because its selector changes.
2. Delete the release's Helm secrets
   `sh.helm.release.v1.kube-prometheus-stack.*`.
3. Apply the recipe with `kubectl apply --server-side --force-conflicts`.
4. Once the operator's pod is ready, delete the orphaned ReplicaSet.

The Prometheus and Alertmanager StatefulSets belong to the operator and keep
their names and claims.
