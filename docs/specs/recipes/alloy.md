# Grafana Alloy

Covers: the recipe `alloy`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [proof.md](../proof.md): RCP-9
- [recipe-format.md](../recipe-format.md): RCP-6

Grafana Alloy collects telemetry and forwards it, here syslog to Loki.
`alloy` deploys it from the chart `alloy` 1.16.0 of grafana/helm-charts,
Apache-2.0, which runs Alloy v1.22.0. 1.16.0 was the newest chart on
2026-12-04. grafana publishes it in the HTTP repository
`https://grafana.github.io/helm-charts` and at
`oci://ghcr.io/grafana/helm-charts/alloy`, the same archive. The `Source`
line takes the OCI form, as for `blackbox-exporter`.

DEC-400: `alloy` is a syslog receiver: one Deployment with the listeners
`syslog-tcp` and `syslog-udp` on 1514, behind the ClusterIP Service
`alloy`, pushing to the Service `loki` in its namespace.
`tests/values.yaml` sets `controller.type: deployment`, the configuration
and the two ports, and switches off `crds.create` and `rbac.create`. The
chart's defaults run an empty configuration as a DaemonSet with the CRD
`PodLogs` and a ClusterRole for Kubernetes discovery, which a target would
have to undo before Alloy did anything. The deployment the recipe was
written for receives syslog from network devices and calls no Kubernetes
API. Collecting pod logs per node, with the DaemonSet, its RBAC and the
CRD, can follow as an option.

DEC-401: `tests/values.yaml` sets the config reloader's image to the tag
`v0.94.2`. The chart's default pins it as `v0.94.2@sha256:a1897c...`, and
`check` drops image digests on the recipe side only (RCP-9), so the
comparison reported the digest as a difference. The recipe pins the same
digest (RCP-6). Changing `check` to drop digests on both sides was
considered. It would also hide a chart that moves a digest under an
unchanged tag.

DEC-402: The configuration pushes with the tenant `fake` in the header
`X-Scope-OrgID`. A Loki with auth on rejects a push without a tenant.
`fake` is the tenant Loki uses when auth is off, so the logs stay
readable if a target switches auth off. The Grafana data source that
reads them sends the same `X-Scope-OrgID`. A target that needs another
tenant replaces the whole configuration.

- RCP-480: `alloy` MUST render the Deployment `alloy` with the sidecar
  `config-reloader`, its ServiceAccount, the ConfigMap `alloy` with
  `config.alloy`, and the Service `alloy` with the ports `http-metrics`
  12345, `syslog-tcp` 1514/TCP and `syslog-udp` 1514/UDP (DEC-400).

  - Test: `check alloy --level renders`
  - Since: #217

- RCP-481: The `tests/smoke` of `alloy` MUST send one RFC 5424 message
  over TCP and one over UDP to port 1514 of the Service `alloy` and find
  both in a Loki with auth on, behind the Service `loki`, under
  `job="syslog"` for the tenant `fake` (DEC-402).

  The smoke test starts Loki 3.7.11 as a pod for this, because `alloy`
  does not include the recipe `loki`. Finding the messages in Loki shows
  that both listeners receive and that Alloy pushes to the Service the
  configuration names, with the tenant. The smoke test fails with the push
  URL pointing at a Service that does not exist, and without `tenant_id`
  in the configuration.

  - Test: CI `check` job, report line `smoke`
  - Since: #217

Not proven: a configuration other than the recipe's, the reloader applying
a changed configuration, more than one replica, and Pod Security
`restricted`, which the chart's Alloy container does not meet.

## Implementation inventory

| Value | Setting |
|---|---|
| alloy | chart `alloy` 1.16.0 of grafana/helm-charts, Alloy v1.22.0 as a syslog receiver on 1514/TCP and 1514/UDP pushing to the Service `loki`, one Deployment without the PodLogs CRD and RBAC (DEC-400), reloader image by tag in `tests/values.yaml` (DEC-401), tenant `fake` (DEC-402), `kubernetes` generator 1.18.0, level `deploys` (RCP-480, RCP-481) |
