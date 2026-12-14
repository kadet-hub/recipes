# kube-prometheus-stack

Covers: the recipes `kube-prometheus-stack` and `kube-prometheus-stack-crds`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [included-recipes.md](../included-recipes.md): DEC-4, RCP-48, RCP-54

kube-prometheus-stack of prometheus-community/helm-charts installs
Prometheus Operator and lets it run Prometheus and Alertmanager from
custom resources. Chart 94.4.2 was the newest on 2026-12-04, with Prometheus
Operator v0.95.2, Prometheus v3.16.0 and Alertmanager v0.35.1. Its
subcharts are `crds`, `grafana` of grafana-community/helm-charts 14.7.1,
`kube-state-metrics`, `prometheus-node-exporter` and
`prometheus-windows-exporter`.

DEC-390: The subchart `crds` is the recipe `kube-prometheus-stack-crds`,
as DEC-4 makes every subchart a recipe of its own.
`kube-prometheus-stack` requires it (RCP-54) instead of including it,
because CRDs exist once per cluster and every Prometheus Operator in it
reads the same ones.

- RCP-470: `kube-prometheus-stack-crds` MUST copy the ten CRDs of the
  chart's `charts/crds/crds/` unchanged, one file each, with its SHA-256
  in `init.yml`.

  - Test: `check kube-prometheus-stack-crds --level renders`
  - Since: #221

DEC-387: The recipe covers the operator, one Prometheus and one
Alertmanager with their Services, ServiceMonitors and RBAC. It requires
`kube-prometheus-stack-crds` for the CRDs (DEC-390). `tests/values.yaml`
switches off the subcharts, the default PrometheusRules, the dashboard and
datasource ConfigMaps, the ServiceMonitors and Services of the cluster's
components and the admission webhooks. The deployment the recipe was written for runs its own exporters
and its own rules, and adds cluster monitors later by allowlist. Each of
these parts can follow as an option or an included recipe.

DEC-388: Grafana is not part of the recipe yet. With the sidecars that
kube-prometheus-stack enables, the grafana chart puts the containers
`grafana-sc-dashboard` and `grafana-sc-datasources` before `grafana`.
The `kubernetes` generator renders a component's main container first, up
to 1.18.0, and `check` compares containers by position. The chart also
writes `shareProcessNamespace: false`, which the generator renders from
1.15.0 on. Every recipe pins 1.18.0 since #229 (RCP-48), so a Grafana recipe
without the sidecars can follow. Including Grafana with
the sidecars would need a generator change first.

DEC-389: The admission webhooks are off. The chart creates their
certificate with two Jobs that are Helm hooks, which a recipe does not
keep, or with cert-manager, which would make `cert-manager` a prerequisite
of every target. Without them the operator still skips a PrometheusRule
whose rules do not parse and logs it, so a broken rule does not stop
Prometheus. The operator's TLS is off with them
(`prometheusOperator.tls.enabled: false`), because the chart takes its
certificate from the same source.

- RCP-467: `kube-prometheus-stack` MUST render the Deployment
  `kube-prometheus-stack-operator` with the chart's ClusterRole, the
  Prometheus `kube-prometheus-stack-prometheus` and the Alertmanager
  `kube-prometheus-stack-alertmanager` with their ServiceAccounts, Services
  and ServiceMonitors, and the Alertmanager configuration Secret
  `alertmanager-kube-prometheus-stack-alertmanager` from
  `applications.kube-prometheus-stack.alertmanager_config` (DEC-387).

  - Test: `check kube-prometheus-stack --level renders`
  - Since: #222

- RCP-468: Prometheus MUST select ServiceMonitors, PodMonitors, Probes,
  ScrapeConfigs and PrometheusRules in every namespace by the label
  `release` with the value `applications.kube-prometheus-stack.release`,
  default `kube-prometheus-stack`, and the recipe's ServiceMonitors MUST
  carry it.

  - Test: RCP-469
  - Since: #222

- RCP-469: The `tests/smoke` of `kube-prometheus-stack` MUST wait for the
  StatefulSets the operator creates, find the jobs of the operator,
  Prometheus and Alertmanager up in Prometheus, and find the alert of a
  PrometheusRule with the label `release: kube-prometheus-stack` in
  Alertmanager.

  - Test: CI `check` job, report line `smoke`
  - Since: #222

- AC-467 (RCP-467 to RCP-469): `check kube-prometheus-stack --level
  deploys` passes in CI on each Kubernetes minor, with only the classes
  Selector scheme and Derived name left.

Not proven: Grafana, the default rules and dashboards, the exporters, the
admission webhooks, storage for Prometheus and Alertmanager, more than one
replica, and an Alertmanager configuration with receivers.

## Implementation inventory

| Value | Setting |
|---|---|
| kube-prometheus-stack-crds | the ten CRDs of the subchart `crds` of chart `kube-prometheus-stack` 94.4.2, Prometheus Operator v0.95.2 (DEC-390), no generator, level `renders` (RCP-470) |
| kube-prometheus-stack | chart `kube-prometheus-stack` 94.4.2 of prometheus-community/helm-charts, Prometheus Operator v0.95.2, Prometheus v3.16.0, Alertmanager v0.35.1, no Grafana, exporters, default rules or admission webhooks (DEC-387 to DEC-389), requires `kube-prometheus-stack-crds` (DEC-390), `kubernetes` generator 1.18.0, `prometheus-operator` generator 1.1.7, level `deploys` (RCP-467 to RCP-469) |
