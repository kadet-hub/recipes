# ClickHouse

Covers: the recipe `clickhouse`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [recipe-format.md](../recipe-format.md): RCP-40, RCP-42, RCP-262
- [security.md](../security.md): RCP-18, RCP-19
- [sources.md](../sources.md): DEC-11, RCP-23

ClickHouse is a column-oriented SQL database server. Clients send queries over an HTTP port (8123) or its native protocol (9000). ClickHouse/ClickHouse is Apache-2.0 and builds the image `docker.io/clickhouse/clickhouse-server`. The tag `26.9.6.6` is an index for amd64 and arm64, `sha256:eb4870e7ca7ed70c259eebfcfbee6cf797017f6b5436c2926bbbfe3d4d28486e`. It is the version that BerriAI/lens qualified Lens 0.5.0 against, in its compose file and in its Helm chart. The 26.9 line had the patch release v26.9.44.6 on 2026-12-02, so the pin is not the newest patch, and Renovate moves it.

DEC-469: `clickhouse` is a designed recipe on `docker.io/clickhouse/clickhouse-server:26.9.6.6` ([Designed recipes](../sources.md#designed-recipes)). The repository ClickHouse/ClickHouse holds Dockerfiles for the image below `docker/` and no deployment artifact of the server. Its root and `docker/` list none, and a code search for `Chart.yaml`, `kustomization.yaml`, `compose.yaml` and `docker-compose.yml` found none on 2026-12-03. The compose file of BerriAI/lens, `deploy/lens/compose.yaml` at v0.5.0, runs ClickHouse as a service of Lens, and its other services stop Compose sources: `credentials` has `network_mode: none` and bind-mounts the directory `.`. The Helm chart of BerriAI/lens renders a ClickHouse for Lens, which is Lens's artifact and not ClickHouse's (DEC-11). The recipe takes its settings from that compose file, from the chart's `_clickhouse.tpl` and from the entrypoint of the pinned image.

The StatefulSet `clickhouse` runs the image's entrypoint with one replica and the claim `data`, `ReadWriteOnce` with `1Gi`, at `/var/lib/clickhouse`. The Service `clickhouse` has the ports `http` 8123 and `native` 9000. The image also declares 9009, the port that replicas of a table use among themselves. The recipe runs no replicas, so that port has no Service port. The readiness probe runs `clickhouse-client --user "$CLICKHOUSE_USER" --password "$CLICKHOUSE_PASSWORD" --query 'SELECT 1'`, the healthcheck of BerriAI/lens's compose file, every 5 seconds with a timeout of 5 seconds and 30 failures, so it proves the login too. The image has no `HEALTHCHECK`, and there is no liveness probe, as for a compose `healthcheck`.

DEC-470: `clickhouse` mounts the ConfigMap `clickhouse` as the directory `/etc/clickhouse-server/config.d`. A target adds a file with `components.clickhouse.config_maps.config.data.<file>.value`, and the recipe needs no list of file names. The mount hides `docker_related_config.xml` of the image, which sets `listen_host` to `::` and `0.0.0.0` so that other pods reach the server. The recipe's file `listen.xml` sets the same, with `listen_try`. Without it the server listens on the loopback address only. Mounting each file with a `sub_path` was considered. It keeps the image's file, but the recipe would have to know every file name, and the generator has no loop over a mapping. An init container that copies the image's files and the ConfigMap's into an `emptyDir` was considered too. It adds a container and a volume for one file of three lines.

The option `keeper` adds `keeper.xml`, the file `lens-keeper.xml` of the chart of BerriAI/lens 0.5.0: one ClickHouse Keeper in the server on port 9181 with its log and snapshots below `/var/lib/clickhouse/coordination`, the `zookeeper` connection to `127.0.0.1:9181` and `keeper_map_path_prefix` `/lens/keeper-map`. Lens keeps its state in KeeperMap tables, which ClickHouse creates only with a Keeper. The compose file of BerriAI/lens mounts the same content. The file is MIT, so the class file carries its license (RCP-42). The prefix keeps the name of the sources, so a ClickHouse volume of a Compose installation of Lens works with the recipe. It is an option and not part of the base recipe, because a recipe that wants no KeeperMap tables needs no Keeper. `lens` includes it, because only the recipe `lens` knows that it needs it (RCP-18). A `logging` option for `lens-logging.xml` was considered. That file only shortens the system logs, and a target sets it the way it sets any other file.

DEC-471: `clickhouse` requires `applications.clickhouse.user`, `applications.clickhouse.database` and `applications.clickhouse.password`. It sets them as `CLICKHOUSE_USER`, `CLICKHOUSE_DB` and, through the Secret `clickhouse`, `CLICKHOUSE_PASSWORD`. `CLICKHOUSE_DEFAULT_ACCESS_MANAGEMENT` is `1`, as in both sources. The Secret also holds the key `url`, `http://<user>:<password>@clickhouse:8123`, as the `-app` Secret of the cnpg Cluster holds `uri` for `postgresql`. A client that takes one connection string, such as the chart of `lens`, reads it there. The password is part of a URL, so the recipe cannot encode a password with reserved characters, and the README says so, because omegaconf has no encoding resolver and a recipe may not register resolvers of its own. A default user `default` without a password was considered. The image's entrypoint then restricts the user to the loopback address. Defaults for the user and the database were considered. Neither source has a name that fits every consumer, and Lens's own name `lens` belongs to `lens`.

DEC-472: `clickhouse` runs as UID, GID and `fsGroup` 101 under `security_profile: restricted`. 101 is the user `clickhouse` of the image. The entrypoint starts as root by default and switches to that user with `clickhouse su`. Started as another user, it skips its `chown` of the data directory and switches to the user it already is (`entrypoint.sh`, `id -u` not 0). The pod then writes only below `/var/lib/clickhouse`, which `fsGroup` opens, and to `/var/log/clickhouse-server`, `/etc/clickhouse-server/users.d` and `/tmp`, which the image makes writable for everyone. The entrypoint writes `users.d/default-user.xml` there from `CLICKHOUSE_USER`. A `readOnlyRootFilesystem` is therefore not set. A target changes the three IDs with `components.clickhouse.workload_security_context`.

- RCP-554: `clickhouse` MUST run the image of its `Source` line as the StatefulSet `clickhouse` with one replica, as UID, GID and `fsGroup` 101 under `security_profile: restricted` (DEC-472), with the claim `data` at `/var/lib/clickhouse`, the Service `clickhouse` with the ports 8123 and 9000, and the readiness probe of DEC-469.

  - Test: `check lint` (RCP-23); RCP-557
  - Since: #211

- RCP-555: `clickhouse` MUST set `CLICKHOUSE_USER` and `CLICKHOUSE_DB` from `applications.clickhouse.user` and `applications.clickhouse.database`, `CLICKHOUSE_PASSWORD` from the key `password` of the Secret `clickhouse`, whose value is `applications.clickhouse.password`, and `CLICKHOUSE_DEFAULT_ACCESS_MANAGEMENT` to `1`. It MUST leave the three parameters unset. The key `url` of the Secret MUST be `http://<user>:<password>@clickhouse:8123` (DEC-471).

  The compile stops with `Interpolation key ... not found` until the target sets each parameter, the password as a ref (RCP-19, RCP-40).

  - Test: `check lint` (RCP-262); RCP-557
  - Since: #211

- RCP-556: `clickhouse` MUST mount the ConfigMap `clickhouse` at `/etc/clickhouse-server/config.d` with the file `listen.xml`, and a file that a target adds to `components.clickhouse.config_maps.config.data` MUST be a file there (DEC-470). The option `keeper` MUST add `keeper.xml` with the Keeper of DEC-470.

  - Test: RCP-557
  - Since: #211

- RCP-557: The `tests/smoke` of `clickhouse` MUST require no Pod Security warning from a server-side dry run of the label `pod-security.kubernetes.io/enforce: restricted` on its namespace. From a pod of the ClickHouse image under that profile and through the Service `clickhouse`, it MUST get `/ping` and `SELECT 1` over port 8123 as the user of `tests/target.yml` and get a refusal for a wrong password. Over port 9000 as that user, it MUST find the database of `tests/target.yml` as the user's default database and store 2 rows in a MergeTree table and one row in a KeeperMap table. Once the pod `clickhouse-0` was deleted and its successor is ready, it MUST read the 2 rows and the KeeperMap row again.

  `tests/target.yml` includes the option `keeper`. The MergeTree rows come back after the restart only from the claim `data`, and so do the Keeper's log and snapshots that hold the KeeperMap row.

  - Test: CI `check` job, report line `smoke`
  - Since: #211

- AC-531 (RCP-554 to RCP-557): `check clickhouse --level deploys` passes in CI on each Kubernetes minor, and its smoke test reads the rows after the restart. `tests/target.yml` without `applications.clickhouse.user`, `applications.clickhouse.database` or `applications.clickhouse.password` stops the compile with `Interpolation key` and that key.

Not proven: replication, more than one replica, TLS on 8443 and 9440, an external Keeper, a client other than `clickhouse-client` and `wget`, a password with URL-reserved characters in the key `url`, and a UID other than 101.

## Implementation inventory

| Value | Setting |
|---|---|
| clickhouse | `docker.io/clickhouse/clickhouse-server` 26.9.6.6, designed on the image (DEC-469), `config.d` as the ConfigMap `clickhouse` and the option `keeper` (DEC-470), `user`, `database` and `password` required, the Secret `clickhouse` with the key `url` (DEC-471), UID 101 under `restricted` (DEC-472), claim `data` 1Gi, `kubernetes` generator 1.18.0, level `deploys` (RCP-554 to RCP-557) |
