# Blackbox exporter

Covers: the recipe `blackbox-exporter`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [migration.md](../migration.md): RCP-14
- [recipe-format.md](../recipe-format.md): RCP-42
- [sources.md](../sources.md): RCP-23
- [memcached.md](memcached.md): RCP-232

The Prometheus blackbox exporter probes a target that a request names,
such as `/probe?target=<url>&module=http_2xx`, and answers with metrics
like `probe_success`. Prometheus scrapes it once per target.
`blackbox-exporter` deploys it from the chart `prometheus-blackbox-exporter`
11.20.2 of prometheus-community/helm-charts, Apache-2.0, which runs
blackbox_exporter 0.29.1.

prometheus-community publishes the chart in the HTTP repository
`https://prometheus-community.github.io/helm-charts` and at
`oci://ghcr.io/prometheus-community/charts/prometheus-blackbox-exporter`.
Both serve the same archive. The `Source` line takes the OCI form, because
`check` pulls an OCI chart by its digest, and an HTTP repository has no
digest a client checks (RCP-23).

`tests/values.yaml` keeps the chart's defaults, except the pod's seccomp
profile (DEC-205). The chart then renders a Deployment, its Service and
ServiceAccount, and a ConfigMap with the module `http_2xx`, all named
`<release>-prometheus-blackbox-exporter`. With the release name
`blackbox-exporter` that is
`blackbox-exporter-prometheus-blackbox-exporter`, which the recipe keeps as
its component's name. A release of that name installed with the chart's
defaults then keeps its object names when the recipe replaces it.
`fullnameOverride` in `tests/values.yaml` was considered. It would shorten
the names, but such a release would get new ones.

The chart's ServiceMonitor, PodMonitoring, PrometheusRule, Ingress, route,
NetworkPolicy, PodDisruptionBudget and config reloader are off by default
and are not part of the recipe. A ServiceMonitor needs the CRDs of the
Prometheus Operator, which no recipe of this repository installs and
`check` does not provide. The module configuration is the chart's `config`
value as its template renders it, carried with the chart's license
(RCP-42).

DEC-205: The pod of `blackbox-exporter` sets `seccompProfile.type:
RuntimeDefault` through the generator's `workload_security_context`, and
`tests/values.yaml` sets the chart's `podSecurityContext` to the same. The
chart's defaults give the container `runAsNonRoot`,
`allowPrivilegeEscalation: false` and `capabilities.drop: [ALL]`, but no
seccomp profile on the pod or the container. 11.20.2 is still the newest
chart on 2026-11-05. Pod Security `restricted` requires the profile
`RuntimeDefault` or `Localhost` on the pod or on every container. A
namespace that enforces it therefore rejected the pods of
blackbox-exporter 1.0.0, which the Argo CD example of
kadet-hub/examples#144 ran into. `RuntimeDefault` is the seccomp filter of
the container runtime. The pod level follows the chart, whose
`podSecurityContext` value is empty by default and meant for such
settings. The generator's `security_profile: restricted` was considered.
It also sets the pod's `runAsNonRoot`, which the chart sets only on the
container, so `tests/values.yaml` would have to differ from the chart's
defaults in a second field.

The recipe is at level `deploys`. check 0.14.0 fails every recipe at
`migrates` (RCP-14).

- RCP-71: The `tests/smoke` of `blackbox-exporter` MUST call `/probe` with
  the module `http_2xx` through the exporter's Service against an HTTP
  endpoint in the cluster that the recipe does not render, and require
  `probe_success 1`. It MUST also require `probe_success 0` for a target
  that answers with a status outside 2xx.

  The target is CoreDNS's metrics endpoint, port 9153 of the Service
  `kube-dns` in `kube-system`, which kubeadm sets up in every kind cluster. A
  probe of another Service shows that the exporter reaches the cluster
  network, not only its own pod. The failing probe of a path CoreDNS does
  not serve shows that `probe_success` follows the target's answer.

  - Test: CI `check` job, report line `smoke`
  - Since: #62

- RCP-285: The pod of `blackbox-exporter` MUST set `seccompProfile.type:
  RuntimeDefault`, and `tests/values.yaml` MUST set the chart's
  `podSecurityContext` to the same (DEC-205).

  - Test: `check blackbox-exporter`, which compares the Deployment with the
    chart's; RCP-286
  - Since: #106

- RCP-286: The `tests/smoke` of `blackbox-exporter` MUST require no Pod
  Security warning from a server-side dry run of the label
  `pod-security.kubernetes.io/enforce: restricted` on its namespace.

  PodSecurity admission checks the running pods of a namespace on that dry
  run and warns about each violation, as for `memcached` (RCP-232). With
  blackbox-exporter 1.0.0 on kind 1.37 it warned about the pod's
  `seccompProfile` and nothing else.

  - Test: CI `check` job, report line `smoke`
  - Since: #106

## Implementation inventory

| Value | Setting |
|---|---|
| blackbox-exporter | chart `prometheus-blackbox-exporter` 11.20.2 of prometheus-community/helm-charts with its defaults and the pod's seccomp profile `RuntimeDefault` (DEC-205), blackbox_exporter 0.29.1, `kubernetes` generator 1.18.0, level `deploys` (RCP-71, RCP-285, RCP-286) |
