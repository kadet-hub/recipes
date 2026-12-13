# RabbitMQ

Covers: the recipes `rabbitmq` and `rabbitmq-cluster-operator`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [included-recipes.md](../included-recipes.md): RCP-55
- [migration.md](../migration.md): RCP-14
- [proof.md](../proof.md): RCP-11, RCP-12
- [recipe-format.md](../recipe-format.md): RCP-3, RCP-35
- [sources.md](../sources.md): DEC-11, DEC-14, DEC-15, RCP-58

The RabbitMQ Cluster Operator runs RabbitMQ from a RabbitmqCluster
resource. It ships as a release manifest and no chart ([Release manifests](../sources.md#release-manifests)).
The `rabbitmq` generator 1.1.2, built for the operator 2.23.2 with the
RabbitmqCluster schema of 2.23.1, renders its resources. RabbitMQ
therefore moves from kadet-hub/examples as two recipes
(DEC-14, DEC-15):

| Recipe | Source | Role |
|---|---|---|
| `rabbitmq-cluster-operator` | `https://github.com/rabbitmq/cluster-operator/releases/download/v2.23.1/cluster-operator.yml@sha256:ae35a547751656bc64bb734026249a845d226d96aba5a73783e05c5ec3444687`, MPL-2.0 | prerequisite of `rabbitmq`: the operator, its webhooks, RBAC and the CRD, requires `cert-manager` |
| `rabbitmq` | `docker.io/library/rabbitmq:4.3.6-management@sha256:54cb013d76cd1fd6c0a0708f34062ad61c452bb6f016b434c6c33f1a765d2b58` | one RabbitmqCluster of three nodes, requires `rabbitmq-cluster-operator` |

A target with `rabbitmq` needs `rabbitmq-cluster-operator` installed first,
and that one `cert-manager` ([Prerequisites](../included-recipes.md#prerequisites)).

The RabbitMQ Cluster Operator, MPL-2.0, is the first. rabbitmq/cluster-operator
publishes no chart, and its install guide applies `cluster-operator.yml`
from the latest release. The only chart for the operator is Bitnami's
`rabbitmq-cluster-operator`, a third-party chart (DEC-11). The release
build renders the Kustomize base `config/installation` and sets the
operator image with a ytt overlay (`generate-installation-manifest` in its
Makefile). Release v2.23.1 of 2026-10-13 is not immutable. It attaches
`cluster-operator.yml` and `cluster-operator-ghcr-io.yml` with the same
SHA-256, `ae35a547751656bc64bb734026249a845d226d96aba5a73783e05c5ec3444687`,
and `cluster-operator-quay-io.yml` with the image on quay.io. The file
holds the CRD `rabbitmqclusters.rabbitmq.com`, the operator's Deployment
and RBAC, a mutating and a validating webhook configuration, and two
cert-manager Certificates with their Issuer, so the recipe
`rabbitmq-cluster-operator` requires `cert-manager` ([Prerequisites](../included-recipes.md#prerequisites)).

## The operator

The recipe renders the manifest's objects with the `kubernetes` generator
1.18.0, and its two Certificates and the Issuer with the `certmanager`
generator 1.1.0. That generator sets `privateKey.rotationPolicy: Always`,
which the manifest leaves to cert-manager (RCP-12). The recipe therefore
needs cert-manager 1.18 or later with the feature gate
`DefaultPrivateKeyRotationPolicyAlways` on, its default, and its README says
so. The `cert-manager` recipe installs 1.21.2.

`tests/target.yml` installs the operator in `rabbitmq-system`, the namespace
the manifest names, and the recipe renders that Namespace as the manifest
does. The CRD is `config/crd/bases/rabbitmq.com_rabbitmqclusters.yaml` of
v2.23.1, SHA-256
`6203b7216bbb76aa6eeedc8ee3d07e4750b8ed66c9498346e6098be9a89c309e`, the same
object as in the manifest, copied with the repository's `LICENSE.txt`.
rabbitmq/cluster-operator has no NOTICE (RCP-35).

The webhook configurations keep the manifest's names. The generator's
`<namespace>-<component>` would start with neither the recipe's name nor a
name of the manifest (RCP-3). The two bindings take the names of their
`rbac` entries, which the README lists (RCP-11).

The manifest's webhook Service has one port without a name. The
`kubernetes` generator names every Service port after its key, so the
recipe gives the port an empty key, which the API stores as no name. An
RCP-12 class for a port name the generator adds was considered. It would
need a new `check` release before the registry gate accepts the recipe
(REC-9 there).

## The RabbitMQ cluster

`rabbitmq` renders the RabbitmqCluster `rabbitmq` in the target's namespace
with three nodes and the requests and limits of the examples class. Each
node keeps the operator's default claim of 10Gi. The resource sets the
image of the `Source` line as `spec.image` (RCP-58), the `management`
variant the examples class ran. The operator creates the default user and
its Secret `rabbitmq-default-user`, so no parameter has to be set.

## Moving from kadet-hub/examples

The examples class rendered the Namespace `messaging` and the
RabbitmqCluster `production` and included cert-manager's class. The
operator was installed from its release manifest by hand. A target that
moves sets `name: production` on the entry `rabbitmq`. The `rabbitmq`
generator then names the resource as the examples class did, and the
operator derives the same StatefulSet `production-server`, Secret
`production-default-user` and claims `persistence-production-server-<n>`, so
the cluster keeps its queues and messages. The Namespace `messaging` has to
outlive the examples class, because deleting it deletes the claims.
cert-manager and the operator move to targets of their own. The move is not
tested (RCP-14).

Renaming `production` to `rabbitmq` was considered. As for Kafka, the new
cluster would start empty.

## Proof

Both are at level `deploys`. `rabbitmq-cluster-operator`'s `tests/smoke`
creates a RabbitmqCluster in another namespace. The webhooks admit it with
the CA that cert-manager injected, the mutating webhook sets its image, and
its replicas become ready.

For `rabbitmq`, `check` installs `cert-manager` and then
`rabbitmq-cluster-operator` (RCP-55). `tests/smoke` is the examples check,
all replicas ready and `rabbitmq-diagnostics check_running`. Through the
Service `rabbitmq` it then sends a message through a quorum queue over the
HTTP API and reaches the AMQP and Prometheus ports.
