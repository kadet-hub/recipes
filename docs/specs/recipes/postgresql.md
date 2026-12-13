# PostgreSQL

Covers: the recipes `cnpg` and `postgresql`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [included-recipes.md](../included-recipes.md): DEC-12
- [proof.md](../proof.md): RCP-9, RCP-25
- [security.md](../security.md): RCP-17, RCP-18
- [sources.md](../sources.md): DEC-10, RCP-23, RCP-41

The operator's recipe is named `cnpg`, after the release name it renders
the chart with (RCP-23). Then every object starts with `cnpg`: the
Deployment, ServiceAccount and ClusterRoles `cnpg-cloudnative-pg`, and the
webhook Service, the two ConfigMaps and the two webhook configurations,
which the chart names `cnpg-*` whatever the release. A recipe named
`cloudnative-pg` could not write keys for those objects (RCP-18). The
operator finds its own Deployment by the label
`app.kubernetes.io/name: cloudnative-pg` to own its webhook certificates,
so the recipe sets that label, which RCP-9 leaves out of the comparison.
The chart passes the operator image by tag in `OPERATOR_IMAGE_NAME`, which
the operator gives to the instance pods, and the recipe keeps the tag.

`postgresql` replaces the kadet-hub/examples recipe of the same name
(RCP-41). That recipe rendered the Cluster `app-db` with 10Gi per
instance and the Pooler `app-db-pooler-rw` in the namespace `databases`,
and installed the operator from its chart through a `helm` compile entry,
which RCP-17 rules out here. The operator becomes the recipe `cnpg`, and
the Cluster comes from CloudNativePG's own `cluster` chart (DEC-10),
rendered by the `cloudnative-pg` generator 1.1.2, whose `spec` key passes
the fields it has no flat key for. With the release name `postgresql` the
chart names the Cluster `postgresql-cluster`. The operator then writes
the Secret `<cluster>-app` with the keys `username`, `password`, `host` and
`dbname` (`pkg/specs/secrets.go` of CloudNativePG v1.30.1), and the
read-write Service is `<cluster>-rw`. The operator generates the database
password, so no target sets one. The chart's Helm test Job
`postgresql-cluster-ping-test` is left out (RCP-25). The recipe runs
PostgreSQL 18, which Nextcloud 35's system requirements recommend, as
`ghcr.io/cloudnative-pg/postgresql:18.6-system-trixie`.

- RCP-60: `postgresql` MUST take the Cluster's name, the database, its
  owner, the storage size and the number of instances from
  `applications.postgresql.cluster`, `.database`, `.owner`, `.storage`
  and `.instances`.

  The defaults are what the chart renders for the release name
  `postgresql`: `postgresql-cluster`, `app`, `app`, 8Gi and 3.
  CloudNativePG names the claims `<cluster>-<n>` and the Secret
  `<cluster>-app` after the Cluster, so a Cluster keeps its data only under
  its old name. A target moving from kadet-hub/examples sets
  `cluster: app-db` and `storage: 10Gi` and keeps the claims and the Secret
  `app-db-app`. The chart renders no Pooler by default, so a target that
  keeps `app-db-pooler-rw` sets it as an entry of its own. The generator
  entry keeps the key `postgresql` (RCP-18) and passes the name as `name`,
  which the `cloudnative-pg` generator reads since 1.1.0, as `kafka` keeps
  `events`. A parent reads these keys for the Service, the Secret and the
  database and sets none of them (DEC-12).

  - Test: `check postgresql`; manual: compile of the README's `Replaces`
    snippet
  - Since: #35

## PostgreSQL with pgvector

pgvector adds the column type `vector` and nearest-neighbour indexes to
PostgreSQL. Immich stores the embeddings of its smart search and face
recognition in such columns and, as of v3.3.5, takes pgvector 0.5 or later
below 1.0 when VectorChord is not available (`VECTOR_VERSION_RANGE` in
`server/src/constants.ts` of immich-app/immich). `postgresql` has the option
`pgvector`, which a target or a parent includes as
`recipes.postgresql.pgvector`.

The image needs no change. `postgresql` pins
`ghcr.io/cloudnative-pg/postgresql:18.6-system-trixie`. CloudNativePG
builds its `system` images on the `standard` ones, which ship pgvector
(`README.md` of cloudnative-pg/postgres-containers). The pinned digest
carries the package `postgresql-18-pgvector` 0.8.7. pgvector's control file
does not mark the extension as trusted, so only a superuser can create it.
The owner `app` that CloudNativePG creates is no superuser.

DEC-46: The option creates the extension through the Cluster's
`bootstrap.initdb.postInitApplicationSQL`, which CloudNativePG runs as
superuser in the application database once, right after it has created
the Cluster. The chart renders the same statement from
`cluster.initdb.postInitApplicationSQL`. On a Cluster that exists already
the option has no effect, and a superuser runs the statement by hand, as
the README says. A `Database` object with `extensions` was considered.
The operator would reconcile it on a running Cluster as well, and both the
`cloudnative-pg` generator 1.1.2 and the chart's `databases` value render
it. Its `spec.template` is the name of a database template, a string,
and `check` reads every `spec.template` as a pod template. `lint_output`
in `check/lint.py` and `pod_templates` in `check/compare.py` stop on it
with `AttributeError`, so the object needs a `check` change first.

`tests/target.yml` of `postgresql` includes the option, so
`check postgresql` proves the Cluster with the statement. A parent that includes
`recipes.postgresql` alone compiles the same Cluster without it.

- RCP-100: With the option `pgvector`, `postgresql` MUST render its Cluster
  with `CREATE EXTENSION IF NOT EXISTS vector` in
  `bootstrap.initdb.postInitApplicationSQL`. Without the option it MUST
  NOT render that statement.

  - Test: `check postgresql`; manual: a compile of `tests/target.yml`
    without the option
  - Since: #71; "that statement": #73

- RCP-101: The `tests/smoke` of `postgresql` MUST, as the owner through
  `postgresql-cluster-rw`, require that `pg_extension` of the database
  lists `vector` and compute the distance between two vectors.

  The owner cannot create the extension, so a listed `vector` shows that
  the statement ran as superuser. The distance shows that the owner can use
  the type.

  - Test: CI `check` job, report line `smoke`
  - Since: #71

- AC-50 (RCP-100, RCP-101): `check postgresql --level deploys` passes in
  CI on each Kubernetes minor, and its smoke test reports the version of
  `vector`. On a cluster kept with `--keep`, `tests/smoke` fails after
  `DROP EXTENSION vector` as superuser.

### The option `earthdistance`

earthdistance computes great-circle distances on the surface of the
Earth, built on the type `cube`. Both are contrib modules of PostgreSQL in
the pinned image. Immich v3.3.5 creates both in its first migration
(`@Extensions` in `server/src/schema/index.ts`) and uses earthdistance for
reverse geocoding (`server/src/repositories/map.repository.ts`). `cube`
is a trusted extension, which the owner may create. `earthdistance` is
not, and Immich as `app` stopped on kind with `permission denied to create
extension "earthdistance"`.

The option `earthdistance`, included as `recipes.postgresql.earthdistance`,
adds `CREATE EXTENSION IF NOT EXISTS earthdistance CASCADE` to the
Cluster's `postInitApplicationSQL`, as DEC-46 does for `vector`. CASCADE
creates `cube` with it. The omegaconf backend extends the list with the
statements of each option in the order the target includes the classes.
`tests/target.yml` includes `pgvector` first, and `tests/values.yaml`
lists the two statements in the same order.

- RCP-102: With the option `earthdistance`, `postgresql` MUST render its
  Cluster with `CREATE EXTENSION IF NOT EXISTS earthdistance CASCADE` in
  `bootstrap.initdb.postInitApplicationSQL`, and without it MUST NOT. Its
  `tests/smoke` MUST, as the owner, require that `pg_extension` lists
  `cube` and `earthdistance` and compute a distance with `earth_distance`.

  - Test: `check postgresql`; CI `check` job, report line `smoke`;
    manual: a compile of `tests/target.yml` without the option
  - Since: #73

- AC-52 (RCP-102): `check postgresql --level deploys` passes in CI on each
  Kubernetes minor, and its smoke test reports `earthdistance`. On a
  cluster kept with `--keep`, `tests/smoke` fails after
  `DROP EXTENSION earthdistance` as superuser.

### The option `createdb`

GitLab's setup on an empty database runs Rails' `db:create` before it
loads the schema (`gitlab:setup` in `lib/tasks/gitlab/setup.rake` of
GitLab 19.5.5). PostgreSQL checks the role attribute `CREATEDB` before it
looks for the database, so for `app` the command failed on kind with
`permission denied to create database`, although the database existed,
and the image's start stopped. With the attribute, Rails reported
`Database 'app' already exists` and went on. GitLab's installation from
source creates its database user with `CREATEDB`.

The option `createdb`, included as `recipes.postgresql.createdb`, adds
`ALTER ROLE <owner> CREATEDB` to the Cluster's `postInitApplicationSQL`, as
DEC-46 does for `vector`, with the owner from
`applications.postgresql.owner`. On a Cluster that exists already it does
nothing, and a superuser runs the statement by hand. `tests/target.yml`
includes it after `earthdistance`, and `tests/values.yaml` lists the
statement third.

- RCP-528: With the option `createdb`, `postgresql` MUST render its Cluster
  with `ALTER ROLE <owner> CREATEDB` in
  `bootstrap.initdb.postInitApplicationSQL`, and without it MUST NOT. Its
  `tests/smoke` MUST, as the owner, require `rolcreatedb` in `pg_roles`.

  - Test: `check postgresql`; CI `check` job, report line `smoke`;
    manual: a compile of `tests/target.yml` without the option
  - Since: #198

- AC-522 (RCP-528): `check postgresql --level deploys` passes in CI on each
  Kubernetes minor, and its smoke test reports that `app` may create
  databases.

## Implementation inventory

| Value | Setting |
|---|---|
| postgresql | chart `cluster` 0.9.0 of cloudnative-pg/charts, `cloudnative-pg` generator 1.1.2, `kubernetes` generator 1.18.0, PostgreSQL 18.6, requires `cnpg`, level `deploys` |
| cnpg | chart `cloudnative-pg` 0.29.1, CloudNativePG 1.30.1, `kubernetes` generator 1.18.0, level `deploys` |
| postgresql option `pgvector` | `recipes.postgresql.pgvector`, `CREATE EXTENSION IF NOT EXISTS vector` in `bootstrap.initdb.postInitApplicationSQL`, pgvector 0.8.7 of the pinned image (RCP-100, RCP-101) |
| postgresql option `earthdistance` | `recipes.postgresql.earthdistance`, `CREATE EXTENSION IF NOT EXISTS earthdistance CASCADE` in the same list, with `cube` (RCP-102) |
| postgresql option `createdb` | `recipes.postgresql.createdb`, `ALTER ROLE <owner> CREATEDB` in the same list, for GitLab's `db:create` (RCP-528) |
