# grafana

Grafana 13.3.2 without sidecars, its data sources and dashboards provisioned from files, with the option `oidc` for single sign-on over OpenID Connect next to the local admin, rendered by the kadet-hub `kubernetes` generator 1.18.0 from the chart grafana 14.7.1.

Source: `oci://ghcr.io/grafana-community/helm-charts/grafana:14.7.1@sha256:6d0e648156e25bf2080b343cb5e27de29f0346fb6b9cf3e9988b49b31f995719`

Level: `deploys`

The chart comes from
[grafana-community/helm-charts](https://github.com/grafana-community/helm-charts),
tag `grafana-14.7.1`, and runs `docker.io/grafana/grafana:13.3.2-distroless`,
pinned to its index. The chart is Apache-2.0, Grafana AGPL-3.0. With the
release name `grafana` the chart names its objects `grafana`, and so does
the recipe.

The recipe follows `tests/values.yaml`: no sidecars, data sources from the
chart's `datasources`, and dashboards from a ConfigMap that the chart's
`dashboardsConfigMaps` mounts for the provider `default`. The chart's
`dashboards` value is not used, because it adds the init container
`download-dashboards` with a curl image to the pod.

## Include

```yaml
classes:
  - recipes.grafana
  - recipes.grafana.oidc
parameters:
  namespace: monitoring
  kapitan:
    vars:
      target: grafana
  applications:
    grafana:
      admin_password: <ref>
      oidc:
        client_id: grafana
        client_secret: <ref>
        auth_url: https://keycloak.example.com/realms/staff/protocol/openid-connect/auth
        token_url: https://keycloak.example.com/realms/staff/protocol/openid-connect/token
        api_url: https://keycloak.example.com/realms/staff/protocol/openid-connect/userinfo
        root_url: https://grafana.example.com
```

Leave out `recipes.grafana.oidc` and the keys below `oidc` for a Grafana
with the local login only.

## Required parameters

`applications.grafana.admin_password` is the password of the local admin
`admin`. It stays valid next to single sign-on, as the login for when the
OpenID Connect provider is down. Set it as a ref with the backend of your
choice. The recipe puts it into the Secret `grafana`, key `admin-password`.
Grafana sets it when it creates its database, so a later change needs
`grafana cli admin reset-admin-password` or the emptyDir to start over.

The option `oidc` needs the client Grafana has at the OpenID Connect
provider and the provider's endpoints:

- `applications.grafana.oidc.client_id` and `applications.grafana.oidc.client_secret`,
  the secret as a ref. It goes into the Secret `grafana-oidc`, key
  `client-secret`.
- `applications.grafana.oidc.auth_url`, `applications.grafana.oidc.token_url`
  and `applications.grafana.oidc.api_url`, the authorization, token and
  userinfo endpoints. For Keycloak they are
  `<realm URL>/protocol/openid-connect/auth`, `/token` and `/userinfo`.
- `applications.grafana.oidc.root_url`, the URL users open Grafana at.
  Grafana sends `<root_url>/login/generic_oauth` as the redirect URI, so the
  client at the provider allows that URI.

Without one of them the compile stops with
`Interpolation key '<key>' not found`.

## The option `oidc`

`recipes.grafana.oidc` turns on Grafana's `generic_oauth` login through
environment variables. Grafana reads `GF_<SECTION>_<KEY>` as the key of a
section of `grafana.ini`, here `[auth.generic_oauth]` and `[server]`. The
scopes are `openid email profile`, from
`applications.grafana.oidc.scopes`. Further settings of the section are
further variables, such as
`components.grafana.env.GF_AUTH_GENERIC_OAUTH_ROLE_ATTRIBUTE_PATH`, a JMESPath
over the userinfo that maps a role or group to `Admin`, `Editor` or
`Viewer`. Without it every user who signs in gets the role `Viewer`.
Grafana's
[generic OAuth documentation](https://grafana.com/docs/grafana/latest/setup-grafana/configure-access/configure-authentication/generic-oauth/)
lists the keys.

## Settings

| Chart value | Inventory |
|---|---|
| `image.tag` | `components.grafana.image`, tag and digest |
| `adminPassword` | `applications.grafana.admin_password` |
| `datasources` | `applications.grafana.datasources`, the content of `datasources.yaml` as a mapping. Data sources set in the target are appended to its list `datasources`. |
| `dashboards`, `dashboardsConfigMaps` | `generators.kubernetes.configs.grafana-dashboards-default.data["<name>.json"].value`, one key per dashboard |
| `grafana.ini` | `components.grafana.env.GF_<SECTION>_<KEY>` per key, or `generators.kubernetes.configs.grafana.data["grafana.ini"].value` as the whole file |
| `env`, `envValueFrom` | `components.grafana.env.<variable>` |
| `resources` | `components.grafana.resources` |
| `service.type` | `generators.kubernetes.services.grafana.type` |
| `nodeSelector`, `tolerations`, `affinity` | `components.grafana.node_selector`, `components.grafana.tolerations`, `components.grafana.affinity` |

A credential of a data source goes into an environment variable from a
Secret, as `components.grafana.env.<variable>.secretKeyRef`, and into the
data source as `$<variable>`, which Grafana replaces when it reads the
file.

The pod annotations `checksum/config` and `checksum/secret` are the
chart's hashes with `tests/values.yaml`. They do not follow a change of the
recipe, so Grafana restarts on a changed data source or setting only once
the pod is deleted. Grafana reads new dashboards from the ConfigMap without
a restart.

## Not covered

The recipe renders what the chart renders with `tests/values.yaml`. These
parts of the chart's defaults are left out:

- the ClusterRole `grafana-clusterrole` and its ClusterRoleBinding
  `grafana-clusterrolebinding`. Without the sidecars the chart renders the
  ClusterRole with no rules, so it grants nothing.
- the test pod of `helm test`, which only calls `/api/health`. `tests/smoke`
  checks that and more. It is not rendered: `ServiceAccount/grafana-test`,
  `ConfigMap/grafana-test`, `Pod/grafana-test`.

The sidecars for dashboards, data sources, alerts, notifiers and plugins,
persistence (`persistence.enabled`), the Ingress, the image renderer, LDAP,
SMTP and more than one replica are off in the chart's defaults and not
part of the recipe either. Grafana keeps its SQLite database in an
emptyDir, so users, preferences and dashboards saved in the UI are lost
when the pod is replaced. Data sources and dashboards from files come back.

## Proof

`check grafana --level deploys` with `tests/values.yaml` and
`tests/target.yml`, on kind for each Kubernetes minor CI tests. The target
includes the option `oidc`, a data source of type
`grafana-testdata-datasource` and one dashboard. In `tests/values.yaml`,
`extraObjects` renders the dashboard ConfigMap and the Secret
`grafana-oidc` on the chart's side. The seven objects outside RBAC differ
only in these classes:

- Selector scheme: the Deployment and the Service select on `name`, the
  chart on `app.kubernetes.io/name` and `instance`. Both select the same
  pod.
- Derived name: the container ports are sorted by name.

The ServiceAccount `grafana` has the same permissions on both sides.
`tests/smoke` checks `/api/health` and the version of the image tag, then
as the local admin reads the provisioned data source and its health check
and the provisioned dashboard. It finds `[auth.generic_oauth]` on with the
client ID and a client secret in `/api/admin/settings`, and that
`/login/generic_oauth` redirects to the authorization endpoint with the
client ID and the redirect URI below `root_url`.

## Replacing a Helm release

Not tested. A release named `grafana` with the values of
`tests/values.yaml` has the same object names.

1. Delete the Deployment `grafana` with `--cascade=orphan`, because its
   selector changes.
2. Delete the release's Helm secrets `sh.helm.release.v1.grafana.*`.
3. Apply the recipe with `kubectl apply --server-side --force-conflicts`.
4. Once the recipe's pod is ready, delete the orphaned ReplicaSet, the
   ClusterRole `grafana-clusterrole` and the ClusterRoleBinding
   `grafana-clusterrolebinding`.
