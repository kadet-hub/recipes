# kube-prometheus-stack-crds

The ten CRDs of Prometheus Operator v0.95.2 that the chart
kube-prometheus-stack 94.4.2 installs through its subchart `crds`. They
define ServiceMonitor, PodMonitor, Probe, ScrapeConfig, PrometheusRule,
Prometheus, PrometheusAgent, Alertmanager, AlertmanagerConfig and ThanosRuler.

Source: `oci://ghcr.io/prometheus-community/charts/kube-prometheus-stack:94.4.2@sha256:3627502b6b85e2499172fb4685161b14ab6f20427075502959d72f155744aae1`

Level: `renders`

CRDs are cluster-scoped. Install the recipe once per cluster, in a target
of its own, before `kube-prometheus-stack`, which requires it.

## Include

```yaml
classes:
  - recipes.kube-prometheus-stack-crds
parameters:
  namespace: monitoring
  kapitan:
    vars:
      target: kube-prometheus-stack-crds
```

`init.yml` copies one file per CRD from `vendor/`, each the file of the
chart's `charts/crds/crds/` unchanged, with its SHA-256 in a comment.
Most are larger than the 262,144 bytes of the annotation that
`kubectl apply` writes, so apply them with `kubectl apply --server-side`.

## Required parameters

No parameter has to be set.

## Proof

`check kube-prometheus-stack-crds --level renders` renders the chart with
`tests/values.yaml`, which switches off everything but the subchart
`crds`. Both sides have the same ten CRDs.

## Replacing a Helm release

Not tested. Helm never deletes or upgrades CRDs it installed from a chart's
`crds/`, so the recipe takes them over with
`kubectl apply --server-side --force-conflicts`.
