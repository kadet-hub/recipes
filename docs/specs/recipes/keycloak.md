# Keycloak

Covers: the recipes `keycloak` and `keycloak-operator`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [included-recipes.md](../included-recipes.md): DEC-4, DEC-12, DEC-13, RCP-48, RCP-49, RCP-51, RCP-55, RCP-56
- [migration.md](../migration.md): RCP-14
- [proof.md](../proof.md): RCP-9
- [recipe-format.md](../recipe-format.md): RCP-6, RCP-35
- [security.md](../security.md): RCP-17, RCP-18
- [sources.md](../sources.md): DEC-14, RCP-23, RCP-58
- [postgresql.md](postgresql.md): RCP-60

The Keycloak project's guides deploy Keycloak on Kubernetes through the
Keycloak Operator. The one exception is the getting-started guide, which
applies an example manifest from the `main` branch of
keycloak/keycloak-quickstarts. The project ships no chart, Kustomize base or
compose file for a Keycloak server. With each release it ships the operator
three ways: an OLM bundle, which its installation guide recommends, a
Kustomize base in keycloak/keycloak-k8s-resources, and a Helm chart at
`oci://quay.io/keycloak/keycloak-operator-helm`, which the guide calls
experimental (`docs/guides/operator/installation.adoc` of keycloak/keycloak
26.8.1). The Quarkus Helm extension generates the chart from the same
manifests as the Kustomize base, and the chart names the Keycloak Team as
maintainer (`operator/README.md`). quay.io lists it from 26.8.0 on. The
`keycloak` generator 1.1.2, built for operator 26.8.2 with the CRDs of
26.8.1, renders Keycloak's resources. Keycloak therefore moves from
kadet-hub/examples as two recipes
(DEC-14):

| Recipe | Source | Role |
|---|---|---|
| `keycloak-operator` | `oci://quay.io/keycloak/keycloak-operator-helm:26.8.1@sha256:779b9309eb6fb3710110b2a92af2ca34b845c1f156fdbfef994efa7158e4fc71`, from keycloak/keycloak, Apache-2.0 | prerequisite of `keycloak`: the operator, its RBAC and, as option `crds`, its four CRDs |
| `keycloak` | `quay.io/keycloak/keycloak:26.8.1@sha256:3f3c5f8e03c614774b4bd9173b88391fefa4153bfc010d8012d59ad825377332` | one `Keycloak` resource and its certificate and, as option `route`, an HTTPRoute; includes `postgresql`, requires `keycloak-operator`, `cert-manager` and `gateway-api` |

## The operator

The chart installs the operator cluster-wide. Its four controllers watch
every namespace (`JOSDK_ALL_NAMESPACES`) with ClusterRoles. The guide calls
that mode a preview. In it a `Keycloak` resource cannot set its own
ServiceAccount, and one operator supports only the Keycloak version it was
released with. The recipe keeps the chart's default, because a
prerequisite runs once per cluster in a target of its own (DEC-13). Its
`tests/target.yml` installs it in the namespace `keycloak-operator`, as the
guide does. A target narrows the watch through the four `*_NAMESPACES`
variables.

The Kustomize base was considered as the source. Its operator watches only
its own namespace, so it would have to run in the namespace of every
Keycloak it serves, and `check` takes no Kustomize source (RCP-23). OLM
would have to be installed on the cluster first.

The kadet-hub/examples recipe installed the operator from this chart through
a `helm` compile entry, which RCP-17 rules out here, and restricted its
controllers to their own namespace.

The recipe rebuilds the chart's objects with the `kubernetes` generator.
The four CRDs are vendored from keycloak/keycloak-k8s-resources at tag
26.8.1, whose files equal the chart's and which carries the Apache-2.0
license that RCP-35 asks for. The chart package has no license file. The
chart passes the default Keycloak image to the operator by tag, in
`RELATED_IMAGE_KEYCLOAK` and `kc.operator.keycloak.image`. The recipe pins
both by digest (RCP-6), and `tests/values.yaml` sets the same values. The
chart's Deployment, pod template, Service and ServiceAccount carry
`app.quarkus.io/*` annotations with the build's commit and time. RCP-9
compares them, so the recipe writes them as the chart renders them.

The project rebuilds a release from the same source revision and moves the
version tag to the new build. On 2026-10-25 the image tag `26.8.1` pointed
to the build of 2026-10-23, also tagged `26.8.1-1`. `26.8.1-0` is the build
of the release day, 2026-10-13. The chart's 26.8.1 was also created on
2026-10-23, so its digest and build annotations change with a rebuild.

## The Keycloak resource

`keycloak` renders one `Keycloak` resource in the target's namespace, named
`keycloak` unless the target sets another name (RCP-61). The operator
creates the StatefulSet `<name>`, the Services `<name>-service` and
`<name>-discovery`, and the Secret `<name>-initial-admin` with a generated
password for a temporary admin.
The resource sets the image of the `Source` line (RCP-58). With an image
set, the operator starts Keycloak with `--optimized`, which assumes an
image built for its configuration (`KeycloakDeploymentDependentResource.java`).
The project's image is not built for PostgreSQL, so the recipe sets
`startOptimized: false` and Keycloak builds at start, as in the examples
recipe.

The database is the included recipe `postgresql` (DEC-4, DEC-12). Keycloak
connects to the Service `<cluster>-rw` and the database
`applications.postgresql.database`, where `<cluster>` is
`applications.postgresql.cluster` (RCP-60). The user and password are the
keys `username` and `password` of the Secret `<cluster>-app`, the keys the
generator's `credentials_secret` reads. With `postgresql`'s defaults these
are `postgresql-cluster-rw`, `app` and `postgresql-cluster-app`.
Keycloak 26.8.1 is tested against PostgreSQL 18
(`postgresql.version` in its `pom.xml`), the version `postgresql` runs.

Keycloak serves HTTPS on port 8443 with the Secret `keycloak-tls`. The
cert-manager Certificate `keycloak-tls` issues it for the host and for
`<name>-service.<namespace>.svc`, from an issuer the target names. The
certificate's common name is the host. The examples recipe set it because
Keycloak rejected its self-signed certificate with an empty issuer DN.

The operator renders an Ingress unless `ingress.enabled` is false. The
recipe turns it off, as the examples recipe did. A route to a Gateway is
the option `route` (The route).

The target sets `applications.keycloak.host` and
`applications.keycloak.issuer`, the issuer's `name` and `kind`.
`postgresql` requires no parameter (RCP-51).

- RCP-61: `keycloak` MUST take the name of its `Keycloak` resource from
  `applications.keycloak.name`, `keycloak` by default, and its certificate
  MUST name `<name>-service.<namespace>.svc`.

  The generator entry keeps the key `keycloak` (RCP-18) and passes the
  name as `name`, which the `keycloak` generator reads since 1.1.0, as
  `kafka` keeps `events`. The Certificate and its Secret stay
  `keycloak-tls`.

  - Test: `check keycloak`; manual: compile of the README's `Replaces`
    snippet
  - Since: #38

## The route

The option `route`, which a target includes as `recipes.keycloak.route`,
renders the HTTPRoute `keycloak` for the host, with one rule to
`<name>-service` on port 8080 (DEC-17). The `kubernetes` generator 1.18.0
renders it, which the option pins at the source `postgresql` pins
(RCP-48). As for Nextcloud, TLS, the certificate and the listener belong to
the Gateway, and the listener must admit routes from the target's
namespace. The target names the Gateway in
`applications.keycloak.gateway.name` and `.namespace`, and optionally the
listener in `.section`, the route's `sectionName`.

The option sets `spec.http.httpEnabled`, on which the operator adds port
8080 to `<name>-service` (`KeycloakServiceDependentResource.java` of the
operator 26.8.1). HTTPS on port 8443 stays. It also sets
`spec.proxy.headers` to `xforwarded`, so Keycloak takes the client's
address from the `X-Forwarded-For` header that the Gateway sets. Keycloak
builds its links from `hostname`, which stays `https://<host>`.

Keycloak accepts these headers from every client that reaches port 8080.
Its reverse proxy guide limits them to the proxy's addresses with the
option `proxy-trusted-addresses`. Those addresses depend on the Gateway
implementation, as for Nextcloud's `TRUSTED_PROXIES`, so the recipe sets
none.

`check` installs a prerequisite only from the `Requires:` line (RCP-55),
and `tests/target.yml` includes the option, so keycloak's README names
`gateway-api`. A target without the option needs no Gateway API.

- RCP-62: With the option `route`, `keycloak` MUST render an HTTPRoute for
  `applications.keycloak.host` to port 8080 of `<name>-service`, attached
  to the Gateway `applications.keycloak.gateway.name` in
  `applications.keycloak.gateway.namespace`, and to the listener
  `applications.keycloak.gateway.section` when it is set. It MUST enable
  Keycloak's HTTP listener with the proxy headers `xforwarded`.

  - Test: `check keycloak`; CI `check` job, `tests/smoke` through the
    Gateway
  - Since: #42

- RCP-63: Without the option `route`, `keycloak` MUST compile to the same
  files as before the option existed.

  A target that leaves the option out keeps a Keycloak that serves HTTPS
  only, and its `Keycloak` resource does not change, so the operator does
  not restart Keycloak.

  - Test: manual: compile of `tests/target.yml` without the option,
    compared with its compile at #41
  - Since: #42

## Moving from kadet-hub/examples

The examples recipe rendered the Namespace `keycloak`, the three operators
from their charts, the CloudNativePG Cluster `keycloak-db`, the self-signed
Issuer `keycloak-selfsigned`, the Certificate `sso-tls` and the Keycloak
`sso`. The operators become the prerequisites `keycloak-operator`,
`cert-manager` and `cnpg`, each in a target of its own. The old
operator in the namespace `keycloak` has to be gone before
`keycloak-operator` starts, or both reconcile the same resource.

Keycloak keeps its realms, users and sessions in the database, so a target
moving from the examples recipe keeps the names that hold them. It sets
`name: sso` on `keycloak` (RCP-61). The operator then keeps the StatefulSet
`sso`, the Services `sso-service` and `sso-discovery` and the Secret
`sso-initial-admin`. On `postgresql` it sets `cluster: keycloak-db`,
`database: keycloak`, `owner: keycloak`, `storage: 10Gi` and
`instances: 2` (RCP-60), so the Cluster keeps its claims `keycloak-db-<n>`
and Keycloak its database. Nothing is renamed or imported. The certificate
moves from `sso-tls` to `keycloak-tls` for the same DNS names. The recipe
renders no Issuer, so a target that keeps `keycloak-selfsigned` renders it
as `tests/target.yml` does. The README's `Replaces` section gives the
values and the order. The move is not tested (RCP-14).

Renaming `sso` to `keycloak` and importing `keycloak-db` into
`postgresql-cluster` with CloudNativePG's import bootstrap was considered.
The import runs once, when the new Cluster is created, so Keycloak would
have to stay stopped from the import until it starts on the new Cluster,
and the move would depend on an untested step. A Cluster `keycloak-db`
rendered by `keycloak` itself was considered too. It would keep the data in
place, but repeat the Cluster that `postgresql` proves and pins, so
Keycloak and Nextcloud would run their databases two ways.

## Proof

Both are at level `deploys`. `keycloak-operator`'s `tests/smoke` creates a
`Keycloak` resource in another namespace than the operator's and waits for
its StatefulSet, which needs the CRDs, the cluster-wide watch and the
ClusterRoles.

For `keycloak`, `check` installs `keycloak-operator`, `cert-manager`,
`gateway-api` and, through `postgresql`, `cnpg` (RCP-55), and applies
`postgresql` with the recipe (RCP-49). `tests/target.yml` adds the
self-signed Issuer `keycloak-selfsigned` and sets it as the issuer, and it
includes the option `route` towards the Gateway of `check`. `tests/smoke`
waits for the Cluster and the `Keycloak` to be ready. Through
`keycloak-service`, with the host name and the CA of `keycloak-tls`, it
then gets `/realms/master` and a token for the temporary admin of
`keycloak-initial-admin`, which needs the database. Through the Gateway,
with the route's host name, it gets `/realms/master` and a token again
(RCP-56). The examples recipe checked the readiness and `/realms/master`
over TLS.

## Decisions

DEC-17: `keycloak` renders a route to a Gateway the target names,
formerly OQ-16, only as its option `route`. The Gateway terminates TLS and
forwards plain HTTP to Keycloak's port 8080 (Keycloak). Keycloak's reverse
proxy guide calls this edge termination generally less secure than
re-encrypt (`docs/guides/server/reverseproxy.adoc` of keycloak/keycloak
26.8.1). Re-encrypt needs a BackendTLSPolicy towards port 8443, and
passthrough a TLSRoute on a `TLS` listener. cloud-provider-kind 0.12.0,
which provides `gateway-api` to `check`, installs both CRDs and implements
neither. It watches no BackendTLSPolicy or TLSRoute
(`pkg/gateway/controller.go`), builds every backend without TLS
(`translateBackendRefToCluster` in `pkg/gateway/gateway.go`) and accepts
only HTTP and HTTPS listeners, so `check` could not prove a route in either
mode. A target that needs TLS up to Keycloak leaves the option out and
exposes `<name>-service` on port 8443 itself.

## Verification

- AC-18 (RCP-55, RCP-58, RCP-61): `check lint` fails on a designed recipe
  whose `Source` image neither a container runs nor a `spec.image` sets,
  and passes on keycloak. `check keycloak-operator --level deploys` and
  `check keycloak --level deploys` pass in CI, and the latter's report
  lists `postgresql` as included and `keycloak-operator`, `cert-manager`
  and `cnpg` as installed. keycloak's README `Replaces` snippet compiles
  to the Keycloak `sso` on the Service `keycloak-db-rw`, and its
  certificate names `sso-service.keycloak.svc`.

- AC-23 (RCP-56, RCP-62, RCP-63): `check keycloak --level deploys` passes
  in CI, its report lists `gateway-api` as installed, and its smoke test
  gets `/realms/master` and a token through the Gateway of `check` with
  the route's host name. keycloak's `tests/target.yml` without the option
  `route` compiles to the same files as at #41.

## Implementation inventory

| Value | Setting |
|---|---|
| keycloak-operator | chart `keycloak-operator-helm` 26.8.1 of keycloak/keycloak, Keycloak Operator 26.8.1, cluster-wide, CRDs of keycloak/keycloak-k8s-resources 26.8.1, level `deploys` |
| keycloak | `quay.io/keycloak/keycloak` 26.8.1, `keycloak` generator 1.1.2, `certmanager` generator 1.1.0, includes postgresql, requires `keycloak-operator`, `cert-manager` and `gateway-api`, level `deploys` |
| keycloak option `route` | `recipes.keycloak.route`, `kubernetes` generator 1.18.0, HTTPRoute `keycloak` to `<name>-service` port 8080, `applications.keycloak.gateway.name`, `.namespace` and `.section` (unset by default), `spec.http.httpEnabled: true`, `spec.proxy.headers: xforwarded` |
