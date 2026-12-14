# Grafana

Covers: the recipe `grafana`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [security.md](../security.md): RCP-19
- [kube-prometheus-stack.md](kube-prometheus-stack.md): DEC-388

Grafana shows dashboards over data sources such as Prometheus and Loki.
`grafana` deploys it from the chart `grafana` 14.7.1 of
grafana-community/helm-charts, Apache-2.0, which runs Grafana 13.3.2,
AGPL-3.0. 14.7.1 was the newest chart on 2026-12-07, and kube-prometheus-stack
94.4.2 takes the same chart as its subchart (DEC-388). grafana-community
publishes it at `oci://ghcr.io/grafana-community/helm-charts/grafana`, which
the `Source` line takes, as for `alloy`.

DEC-440: `grafana` renders Grafana without the sidecars, as DEC-388 allows,
and provisions data sources and dashboards from files.
`tests/values.yaml` sets the chart's `datasources`, which renders
`datasources.yaml` into the ConfigMap `grafana`, and `dashboardProviders`
with the provider `default` that reads `/var/lib/grafana/dashboards/default`.
The dashboards come from the ConfigMap `grafana-dashboards-default`, which
`dashboardsConfigMaps` mounts there and `extraObjects` renders on the
chart's side. The chart's `dashboards` value renders such a ConfigMap
itself, but also the init container `download-dashboards` with a curl
image, which a dashboard from inline JSON does not need. The data sources
are the mapping `applications.grafana.datasources`, rendered with
`${yaml:...}` as for litellm, so a target appends its data sources to the
list. A dashboard is one key of the ConfigMap, so a target adds one without
repeating the others.

DEC-441: The local admin's password is `applications.grafana.admin_password`,
which the target sets as a ref (RCP-19), in place of the chart's random
one. The local admin stays next to single sign-on, as the login for when
the OpenID Connect provider is down.

DEC-442: The option `oidc` sets `[auth.generic_oauth]` and the server's
`root_url` through Grafana's environment variables `GF_<SECTION>_<KEY>`,
and `tests/values.yaml` sets the same through the chart's `env` and
`envValueFrom`. The client secret comes from the key `client-secret` of the
Secret `grafana-oidc`, which the option renders from
`applications.grafana.oidc.client_secret`. A target sets more keys of the
section, such as the role mapping, as more variables. Writing the section
into `grafana.ini` was considered. The file is one string, so a target
that changes one key would repeat the whole file.

Without the sidecars the chart's ClusterRole `grafana-clusterrole` has no
rules. The recipe leaves it and its binding out, and `check` finds the same
permissions on both sides.

- RCP-520: `grafana` MUST render the Deployment `grafana` with the
  container `grafana` alone, the ConfigMap `grafana` with `grafana.ini`,
  `datasources.yaml` from `applications.grafana.datasources` and
  `dashboardproviders.yaml`, the ConfigMap `grafana-dashboards-default`
  mounted at the provider's path, the Secret `grafana` with the password
  from `applications.grafana.admin_password`, its ServiceAccount and the
  Service `grafana` on port 80 (DEC-440, DEC-441).

  - Test: `check grafana --level renders`
  - Since: #234

- RCP-521: The option `oidc` MUST set `GF_AUTH_GENERIC_OAUTH_ENABLED`, the
  client ID, the scopes, the authorization, token and userinfo endpoints
  and `GF_SERVER_ROOT_URL` from `applications.grafana.oidc`, and
  `GF_AUTH_GENERIC_OAUTH_CLIENT_SECRET` from the Secret `grafana-oidc`
  (DEC-442).

  - Test: `check grafana --level renders`, whose target includes the
    option; RCP-522
  - Since: #234

- RCP-522: The `tests/smoke` of `grafana` MUST find `/api/health` ok with
  the version of the image tag, read the provisioned data source, its
  health check and the provisioned dashboard as the local admin, find
  `[auth.generic_oauth]` on with the client ID and a client secret in
  `/api/admin/settings`, and find that `/login/generic_oauth` redirects to
  the authorization endpoint with the client ID and the redirect URI
  `<root_url>/login/generic_oauth`.

  The smoke test runs no OpenID Connect provider. It proves the redirect
  and that Grafana holds a client secret, not a login.

  - Test: CI `check` job, report line `smoke`
  - Since: #234

- AC-520 (RCP-520 to RCP-522): `check grafana --level deploys` passes in
  CI on each Kubernetes minor, with only the classes Selector scheme and
  Derived name left.

Not proven: a login through an OpenID Connect provider, persistence, the
sidecars, more than one replica, and data sources other than TestData.

## Implementation inventory

| Value | Setting |
|---|---|
| grafana | chart `grafana` 14.7.1 of grafana-community/helm-charts, Grafana 13.3.2 without sidecars, data sources from `applications.grafana.datasources` and dashboards from the ConfigMap `grafana-dashboards-default` (DEC-440), admin password from the target (DEC-441), option `oidc` through `GF_AUTH_GENERIC_OAUTH_*` (DEC-442), `kubernetes` generator 1.18.0, level `deploys` (RCP-520 to RCP-522) |
