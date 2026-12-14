# MongoDB

Covers: the recipe `mongodb`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [ci.md](../ci.md): RCP-50
- [included-recipes.md](../included-recipes.md): RCP-49
- [recipe-format.md](../recipe-format.md): RCP-7, RCP-43
- [sources.md](../sources.md): DEC-14

mongodb was the second. The charts of mongodb/helm-charts, Apache-2.0,
install MongoDB's operators or resources those operators manage. One of
them, `enterprise-database`, renders a `MongoDB` resource for the
Enterprise Operator and needs Ops Manager or Cloud Manager. The chart of
MongoDB Controllers for Kubernetes, `mongodb-kubernetes`, is also published
at `oci://quay.io/mongodb/helm-charts/mongodb-kubernetes`. None of them
deploys a server on its own, and a recipe on the operator would need an
operator recipe and a generator for its resources (RCP-7). The recipe runs
`docker.io/mongodb/mongodb-community-server`, which MongoDB builds, on the
9.0 major release that the kadet-hub/examples recipe followed. The Docker
Official Image `mongo` is built by docker-library.

MongoDB rebuilds a release under the same tag: Docker Hub listed 14 builds
of `9.0.4-ubi9-slim` between 2026-10-14 and 2026-10-25, each also tagged
with its build time, such as `9.0.4-ubi9-slim-20261020T065348Z`. The
recipe pins the digest of that build, the one the examples recipe ran. The
examples recipe's check, `ping` after mongosh authenticates as `root`, is
the recipe's `tests/smoke`.

## MongoDB as a replica set

A replica set is MongoDB's unit of replication. Its oplog lets clients
open change streams on collections, and MongoDB runs multi-document
transactions only on replica sets and sharded clusters. `mongodb` runs one
server without a replica set ([Designed recipes](../sources.md#designed-recipes)). Rocket.Chat opens a
change stream at startup and uses transactions ([Rocket.Chat](rocketchat.md)), so
`mongodb` has the option `replica-set`, which a target or a parent
includes as `recipes.mongodb.replica-set`.

DEC-320: The replica set is an option of `mongodb`, not its default. A
target that includes `recipes.mongodb` alone compiles the same
StatefulSet as before this change, so its pod does not restart and
nothing changes for clients that need no replica set.

| Alternative | Why it was not taken |
|---|---|
| A replica set by default | Every target of `mongodb` would get the init container, the hook and a restart for a feature that only `rocketchat` asks for. |
| A recipe of its own | It would render the StatefulSet, Service and Secret `mongodb` a second time, and two recipes in one target would collide. |
| MongoDB's operator, MongoDB Controllers for Kubernetes | No kadet-hub generator renders its resources (DEC-14, [Designed recipes](../sources.md#designed-recipes)). |

DEC-321: The replica set has one member, named `localhost:27017`, and
clients connect through the Service `mongodb` with
`directConnection=true`. mongod looks for itself among the members'
addresses when the replica set is initiated and on every start.
`localhost` reaches only its own pod, so mongod finds itself whatever DNS
and the Service answer. A client that connects with `replicaSet=rs0`
would take the member's address from the server and could not reach it.

| Alternative | Why it was not taken |
|---|---|
| The member named after the Service, `mongodb:27017` | mongod could recognize itself only by connecting through the Service to its own pod, which needs the pod to be an endpoint first. Not tested. |
| The member named after the pod, `mongodb-0.<headless Service>`, with `replicaSet=rs0` in the clients' URL | The layout for several members. It adds a headless Service for a second member that nothing else in the recipe supports, such as a shared key (DEC-322). |

DEC-322: An init container generates the key file on every pod start.
mongod 9.0.4 refuses to start with authorization and a replica set but no
key file, with `BadValue: security.keyFile is required when authorization
is enabled with replica sets`. It also refuses a key file its group may
read, with `permissions on <file> are too open`. Both came from the pinned
image under Docker, the second for a file of mode 0440 owned by root and
the group 1000, which is what the kubelet makes of a Secret volume under
the pod's `fsGroup`. The init container `key`, on the same image, writes
756 random bytes as base64, 1008 characters, into the `emptyDir` `key` and
sets the mode 0400 for the UID 1000. With one member the key authenticates
no other server, so a new key per pod changes nothing. A key as a required
parameter, copied from a Secret by the init container, was considered. The
target would keep a ref that no server reads.

DEC-323: A postStart hook initiates the replica set. The image's
entrypoint passes `--replSet` to mongod but does not initiate the replica
set: under Docker, mongod 9.0.4 stayed uninitialized with and without
authorization. MongoDB's guide "Install MongoDB Community with
Docker" shows `--replSet` for a single-node replica set and does not say
who initiates it. The entrypoint, a Rust binary, also has an undocumented
path behind `MONGODB_INITDB_REPL_SET_HOST`, which stopped the container
with `Could not find replSetName in configuration` when tried, so the
recipe does not use it.

The hook runs mongosh as `root` against `localhost` every 2 seconds, up to
90 times. While the entrypoint's first mongod creates `root` without the
replica set, the call fails and the hook tries again. When `rs.status()`
answers `NotYetInitialized`, the hook calls `rs.initiate()` with the one
member. It ends once `db.hello().isWritablePrimary` is true, also on every
later start. Kubernetes documents that a container does not reach the
running state before its postStart hook returns, and that it kills the
container when the hook fails. The pod therefore becomes ready only with a
primary, and after 90 failed tries the container starts again.

| Alternative | Why it was not taken |
|---|---|
| A Job that initiates the replica set | It would have to wait for the pod, and a Job's pod template cannot change, so a new image needs the Job deleted first (`kubernetes` generator README). |
| An exec probe that initiates the replica set | A probe with a side effect, and its timeout would cut mongosh's start. |

With the option `replica-set`, the container `mongodb` starts like this:

```mermaid
flowchart TD
    accTitle: The start of mongodb with the option replica-set
    accDescr: The postStart hook initiates the replica set on the first start and ends once the member is primary, so the pod cannot become ready before. The option users, whose container has a hook of its own, is left out.
    key["Init container key writes a new key file"]
    start["Container starts, its hook runs mongosh"]
    answers{"mongod answers root?"}
    initiated{"Replica set initiated?"}
    initiate["rs.initiate with the one member"]
    primary{"Member is primary?"}
    tries{"90 tries failed?"}
    done["Hook ends, the pod can become ready"]
    key --> start
    start --> answers
    answers -->|"yes"| initiated
    answers -->|"no"| tries
    initiated -->|"no"| initiate
    initiated -->|"yes"| primary
    initiate --> primary
    primary -->|"yes"| done
    primary -->|"no"| tries
    tries -->|"no, again after 2 seconds"| answers
    tries -->|"yes, the hook fails"| start
```

- RCP-400: With the option `replica-set`, `mongodb` MUST run mongod with
  `--replSet` and the name `applications.mongodb.replica_set`, `rs0` by
  default, and with `--keyFile` on a file of mode 0400 that an init
  container generates in the pod. Without the option it MUST render
  neither.

  - Test: `rocketchat/tests/smoke`; manual: a compile of
    `mongodb/tests/target.yml`, which leaves the option out
  - Since: #129

- RCP-401: The postStart hook of the option MUST initiate the replica set
  with the one member `localhost:27017` when it is not initiated, MUST
  leave an initiated replica set unchanged, and MUST NOT end before the
  member is primary.

  - Test: `rocketchat/tests/smoke`, the member primary before and after
    its pod is replaced; CI `check` job of `rocketchat`
  - Since: #129

`tests/target.yml` of `mongodb` leaves the option out, so `check mongodb`
keeps proving the server without a replica set. `check rocketchat` proves
the option, and CI runs it for every change to `mongodb` (RCP-50).

## MongoDB application users

`mongodb` creates one user, `root`, whose role `root` reaches every
database and every administrative command. A parent that connects as
`root` gives all of that to its application and to anyone who reads the
connection string in the parent's Secret. A user per application with
rights on its own database only limits both. The option `users`, which a
target or a parent includes as `recipes.mongodb.users`, creates such users
from parameters.

DEC-330: `applications.mongodb.users` maps the name of each user to an
entry whose `value` is the user's password, set by the target as a ref.
The option creates each user in the database of its name, which is also
the database the user authenticates in, with `readWrite` on that database
as its only role. `readWrite` covers what an application does in its
database: reads, writes, indexes, transactions and change streams on its
collections. The map goes unchanged into the `string_data` of the Secret
`mongodb-users`, so an entry has the shape of a Secret entry of the
`kubernetes` generator, `value` included. A target that includes
`recipes.mongodb` without the option compiles the same objects as before.

| Alternative | Why it was not taken |
|---|---|
| A list of users, each with `database`, `roles` and `password` | The generator writes each Secret value as one string, so a list reaches the pod only as the YAML text of the resolver `yaml`. The image has no YAML parser: no Python, jq, awk or sed, and mongosh 2.6.0 cannot `require` one. No recipe needs more than `readWrite` on its own database ([Rocket.Chat](rocketchat.md)). |
| Users created when the data directory is initialized, as the entrypoint creates `root` | A user added later, or a parent added to a `mongodb` that has data, would never be created. |

DEC-331: An additional container `users` in the pod of `mongodb` creates
the users in its postStart hook. The option `replica-set` sets the
postStart hook of the container `mongodb` (DEC-323), and a second option
cannot add a step to it. Both would write the list
`lifecycle.postStart.exec.command`, and the omegaconf backend merges the
two lists into one (RCP-43), which makes the second script an argument of
the first. With a container of its own each option works without the
other, and `replica-set` renders as before.

The container runs the image of `mongodb`. Its process only waits, and it
exits on `SIGTERM`, so it does not hold up the deletion of the pod for the
grace period. It mounts the Secret `mongodb-users` and reads the password
of `root` from the Secret `mongodb`. The hook runs mongosh as `root`
against `localhost` every 2 seconds, up to 90 times, until the server is a
writable primary, which a server without a replica set is once it answers.
It then creates each user that does not exist and sets password and role
of each user that does. Kubernetes does not mark a container as running
before its postStart hook returns, so the pod becomes ready, and the
Service `mongodb` sends clients to it, only once every user exists. After
90 failed tries the hook prints mongosh's last output, which the kubelet
reports in the pod's events, and the kubelet starts the container again.

mongosh with the hook's script used at most 154 MiB, the cgroup's
`memory.peak` of a container that ran only mongosh against the pinned
image under Docker. The container's memory limit is 256Mi.

| Alternative | Why it was not taken |
|---|---|
| The postStart hook of the container `mongodb` | The option `replica-set` sets it, and the two command lists would merge into one. |
| A Job | As for the replica set (DEC-323): it would have to wait for the pod, and a Job's pod template cannot change. |
| An init container with `restartPolicy: Always` | Kubernetes starts it before the container `mongodb` and waits for its postStart hook, which would wait for a server that has not started. |

DEC-332: The hook applies the map on every start of the pod and at no
other time. A changed password takes effect once the pod restarts, for
example after `kubectl rollout restart statefulset/mongodb`, because the
pod template does not change with the Secret. A client reads its password
when it starts, so MongoDB refuses it until it restarts as well. A role
that an admin granted by hand is gone after the next start. A user removed
from the map stays in MongoDB until an admin drops it with `dropUser`.

The Secret `mongodb-users` is not `versioned`, which would restart the pod
on a change. Its name would then carry a hash of the passwords, and
`check` assigns an object to an included recipe by kind and name
(RCP-49), so the compile of a parent with other passwords would no longer
match.

`tests/target.yml` of `mongodb` includes the option with the user `app`.
Otherwise the Secret `mongodb-users` would count as an object of
`rocketchat` and fail its comparison with the chart (RCP-49). `check
mongodb` therefore proves the option on a server without a replica set,
and `check rocketchat` on a replica set.

- RCP-404: With the option `users`, `mongodb` MUST create each user of
  `applications.mongodb.users` in the database of its name, with the
  password of its `value` and with `readWrite` on that database as its
  only role. For a user that exists, it MUST set that password and role.
  Without the option, `mongodb` MUST render the same objects as before
  #131.

  - Test: `mongodb/tests/smoke`: the user `app` writes and reads its
    database, and after a new password in the Secret and a restart of the
    pod, the new password logs in, the old one is refused and the role is
    unchanged; manual: a compile of `mongodb/tests/target.yml` of the
    parent commit, alone and with `recipes.mongodb.replica-set`, gives the
    same files before and after #131
  - Since: #131

## Implementation inventory

| Value | Setting |
|---|---|
| mongodb option `replica-set` | `recipes.mongodb.replica-set`, replica set `rs0` of one member `localhost:27017` (DEC-321), key file generated by the init container `key` (DEC-322), initiated by a postStart hook (DEC-323) (RCP-400, RCP-401) |
| mongodb option `users` | `recipes.mongodb.users`, users from `applications.mongodb.users` with `readWrite` on the database of their name (DEC-330), created by the postStart hook of the container `users` (DEC-331) on every start of the pod (DEC-332) (RCP-404) |
