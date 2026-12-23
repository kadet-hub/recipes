# Kafka

Covers: the recipes `kafka` and `strimzi`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [included-recipes.md](../included-recipes.md): DEC-13, RCP-55
- [migration.md](../migration.md): RCP-14
- [proof.md](../proof.md): RCP-9, RCP-11
- [recipe-format.md](../recipe-format.md): DEC-2, RCP-3, RCP-35, RCP-42
- [renovate.md](../renovate.md): RCP-16
- [security.md](../security.md): RCP-18
- [sources.md](../sources.md): DEC-14, RCP-58

Strimzi runs Apache Kafka on Kubernetes through its Cluster Operator. It
publishes the operator's chart `strimzi-kafka-operator`, Apache-2.0, at
`oci://quay.io/strimzi-helm/strimzi-kafka-operator`. The package of 1.3.0
is the release asset `strimzi-kafka-operator-helm-3-chart-1.3.0.tgz`, SHA-256
`42677cec73d2122f4a395d9891bbccfae18ec16b3582174d49ca04695f351192`. For a
Kafka cluster Strimzi ships no chart. Its release archives carry example
resources in `examples/kafka/`, which show features such as a plain
listener without authentication. Strimzi 1.3.0 of 2026-10-12 is the newest
release. It supports Kubernetes 1.32 and later and Kafka 4.2.0 to 4.3.1,
with 4.3.1 as the default (`kafka-versions.yaml`). The `strimzi` generator
1.1.2, built for Strimzi 1.3.1 with the CRDs of 1.3.0, renders Kafka,
KafkaNodePool, KafkaTopic and KafkaUser resources. Kafka therefore moves
from kadet-hub/examples as two
recipes (DEC-14):

| Recipe | Source | Role |
|---|---|---|
| `strimzi` | `oci://quay.io/strimzi-helm/strimzi-kafka-operator:1.3.0@sha256:08852fb5aca9782750ec1698616cad0efe15d5eef1a366d124373129ff9c29ea`, Apache-2.0 | prerequisite of `kafka`: the Cluster Operator, its RBAC and the CRDs |
| `kafka` | `quay.io/strimzi/kafka:1.3.0-kafka-4.3.1@sha256:1f189b1f0f32684302d8b018b1d21b411e2469a9c465fbdc18fa3599cb5bbdad` | one Kafka cluster with its node pool, requires `strimzi` |

The example resources were considered as the source of `kafka`. They would
need a source form of their own, and `check` would compare the recipe with
an example that it deviates from on purpose, such as the plain listener.

## The operator

`tests/values.yaml` sets `watchAnyNamespace: true`, as the examples class
did. The operator then watches every namespace and binds its ClusterRoles
with ClusterRoleBindings, so one installation serves a Kafka in any
namespace (DEC-13). The chart's default watches only the release
namespace. `tests/target.yml` installs the operator in the namespace
`strimzi`.

The chart keeps its CRDs in `crds/`, which helm installs with the first
release and never upgrades. The recipe copies the release asset
`strimzi-crds-1.3.0.yaml`, SHA-256
`09f6db7000e27d6121e02334e666a55f06f8d62a9124e66adee6c84ec010bf41`, with
Strimzi's LICENSE. strimzi/strimzi-kafka-operator has no NOTICE (RCP-35).
The asset holds the chart's ten CRDs without the chart's `component` label
(RCP-9). The chart has no value that leaves them out, so they belong to the
recipe and are no option (DEC-2).

The operator binds the ClusterRoles `strimzi-kafka-broker`,
`strimzi-entity-operator` and `strimzi-kafka-client` by name to the pods it
starts. Kubernetes lets it grant only what it holds, so the chart binds the
three to the operator as well. The recipe keeps their names. Its bindings
take the names of its `rbac` entries, which the README lists (RCP-11).

The Deployment passes the images the operator starts in environment
variables. The recipe pins the operator image by digest in the container
and in the three variables that run it as the Topic Operator, the User
Operator and the Kafka init container, as the examples class did.
The images of Kafka Bridge, Buildah and the Maven builder are pinned as well.
`tests/values.yaml` sets the same references as the tags of these six, so
the chart renders them alike. The chart appends the Kafka version to the
tag of each Kafka image and drops it when the values set a tag. The
version maps `STRIMZI_KAFKA_IMAGES`, `STRIMZI_KAFKA_CONNECT_IMAGES` and
`STRIMZI_KAFKA_MIRROR_MAKER_2_IMAGES` therefore stay as the chart renders
them, by tag, and `kafka` names its image itself. Kafka Exporter and Cruise
Control run the same Kafka images and stay by tag with them.

The ConfigMap `strimzi-cluster-operator` holds the chart's log
configuration, text of its templates (RCP-42).

## The Kafka cluster

`kafka` renders the Kafka `kafka` and the KafkaNodePool `kafka-dual` in the
target's namespace. The pool has three nodes with the roles controller and
broker and a 10Gi claim each, the sizes of the examples class. Kafka is
4.3.1 with the metadata version `4.3-IV0`. The `strimzi` generator adds one
internal listener `tls` on port 9093 with mutual TLS, simple authorization
and the Entity Operator, and derives the replication settings from the
three brokers.

The Kafka sets the image of the `Source` line as `spec.kafka.image`
(RCP-58). Strimzi then runs that image in place of the one its version map
names. The Topic and User Operator images come from the operator. The
Kafka init container runs only for rack awareness or a node port listener
(`KafkaCluster.java`), which the recipe does not render. Because Strimzi
builds its Kafka images per release, `kafka` moves together with `strimzi`
(RCP-16).

The recipe renders no KafkaTopic and no KafkaUser. A target sets its own
under `generators.strimzi.topics` and `users`, and the generator assigns
them to the only Kafka. `tests/target.yml` adds the examples class's topic
`orders` as the KafkaTopic `kafka-orders` and its user as
`kafka-orders-app`, because RCP-3 holds for the test target's objects too.

## Moving from kadet-hub/examples

The examples class rendered the Namespace `kafka`, the operator from its
chart in the namespace `strimzi`, the Kafka `events` with the node pool
`dual`, the topic `orders` and the user `orders-app`. The recipe renders no
Namespace, and the target sets `namespace`. The Namespace `kafka` has to
outlive the examples class, because deleting it deletes the claims. The
operator becomes the prerequisite `strimzi` in a target of its own. Its
Deployment `strimzi-cluster-operator` selects on `name` only, so the
examples Deployment is deleted first, and the bindings the README lists are
deleted by their chart names.

The recipe keeps the keys `kafka` and `kafka-dual` (RCP-3, RCP-18). A
target that moves from the examples class sets `name: events` on the Kafka
and `name: dual` on its node pool. The `strimzi` generator then names the
resources as the examples class did, and Strimzi derives the same objects
from them: the Service `events-kafka-bootstrap`, the Secret
`events-cluster-ca-cert` and the claims `data-0-events-dual-<n>`. The
Kafka keeps its claims and with them its messages. The topic `orders` and
the user `orders-app` become entries the target sets, so their clients
keep the bootstrap address, the CA and their certificates. The move is not
tested (RCP-14).

Renaming `events` to `kafka` and `dual` to `kafka-dual` was considered. The
new cluster would start empty, because the claims of `events` would not
carry over, and only a KafkaMirrorMaker2 from `events` would keep the
messages. An exception to RCP-3 and RCP-18 for the names of a replaced
examples recipe was considered too. `check lint` and the registry gate
check the names of every recipe, and `name` keeps the old names without
one.

## Proof

Both are at level `deploys`. `strimzi`'s `tests/smoke` creates a single-node
Kafka on ephemeral storage in another namespace than the operator's and
waits until it is Ready, which needs the CRDs, the cluster-wide watch and
the ClusterRoles.

For `kafka`, `check` installs `strimzi` first (RCP-55). `tests/smoke` is
the examples check: the Kafka, the topic and the user are Ready, and a
client with the user's certificate writes a message to the topic and reads
it back over mutual TLS through the bootstrap Service.

## Verification

- AC-22 (RCP-9, RCP-16, RCP-55, RCP-58): `check`'s tests drop the labels
  `chart`, `release`, `heritage` and `component`. `check lint` accepts a
  Kafka whose `spec.kafka.image` is the `Source` image and fails on one
  that names it only as the Topic Operator's image. `check strimzi --level
  deploys` and `check kafka --level deploys` pass in CI, and the report of
  the latter lists `strimzi` as installed. A local Renovate dry run puts
  both `Source` lines into one update.

## Implementation inventory

| Value | Setting |
|---|---|
| strimzi | chart `strimzi-kafka-operator` 1.3.0 of strimzi/strimzi-kafka-operator, Strimzi 1.3.0, watches every namespace, CRDs of the 1.3.0 release, level `deploys` |
| kafka | `quay.io/strimzi/kafka` 1.3.0-kafka-4.3.1, Kafka 4.3.1, `strimzi` generator 1.1.2, requires `strimzi`, level `deploys` |
