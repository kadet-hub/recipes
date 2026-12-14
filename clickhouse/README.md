# clickhouse

ClickHouse 26.9.6.6, a column-oriented SQL database server, as one StatefulSet with a claim, designed on the project's image and rendered by the kadet-hub `kubernetes` generator 1.18.0.

Source: `docker.io/clickhouse/clickhouse-server:26.9.6.6@sha256:eb4870e7ca7ed70c259eebfcfbee6cf797017f6b5436c2926bbbfe3d4d28486e`

Level: `deploys`

ClickHouse publishes no chart, Kustomize base or compose file for the server. At v26.9.6.6, its repository root and `docker/` hold Dockerfiles and sources, and a code search found no `Chart.yaml`, `kustomization.yaml`, `compose.yaml` or `docker-compose.yml`. The recipe is therefore designed on the image (DEC-469 in [docs/specs/recipes/clickhouse.md](../docs/specs/recipes/clickhouse.md)). The image is ClickHouse's own, Apache-2.0. The digest is the index for linux/amd64 and linux/arm64. The settings follow the `clickhouse` services of BerriAI/lens `deploy/lens/compose.yaml` at v0.5.0 and of its Helm chart, without Lens's credentials container.

The recipe renders the StatefulSet `clickhouse` with one replica, the Service `clickhouse` on 8123 (HTTP) and 9000 (native), the ConfigMap `clickhouse` for `config.d`, the Secret `clickhouse` and the claim `data`. The pod runs as UID and GID 101 and passes Pod Security `restricted`.

## Include

```yaml
classes:
  - recipes.clickhouse
parameters:
  namespace: clickhouse
  kapitan:
    vars:
      target: clickhouse
  applications:
    clickhouse:
      user: app
      database: app
      password: <ref>
```

Add `recipes.clickhouse.keeper` below `recipes.clickhouse` for a ClickHouse with its own Keeper, which KeeperMap tables need (DEC-470).

## Required parameters

`applications.clickhouse.user` and `applications.clickhouse.database` name the user and the database that the image's entrypoint creates on the first start (`CLICKHOUSE_USER`, `CLICKHOUSE_DB`). The user gets access management, so it may grant rights on its own.

`applications.clickhouse.password` is the user's password (`CLICKHOUSE_PASSWORD`). Set it as a ref. The recipe puts it into the Secret `clickhouse`, key `password`. The key `url` of that Secret holds `http://<user>:<password>@clickhouse:8123` for clients that take one connection string (DEC-471). The password is part of a URL there, so it must not contain characters that a URL reserves, such as `@`, `:`, `/`, `?` or `#`. A hex or alphanumeric password is safe.

Without one of them the compile stops with `Interpolation key '<key>' not found`.

The entrypoint creates the user and the database only while `/var/lib/clickhouse/data` does not exist. A changed parameter does not change an existing claim.

## Settings

| Setting | Inventory |
|---|---|
| ClickHouse version | `components.clickhouse.image`, tag and digest |
| UID, GID and `fsGroup`, 101 | `components.clickhouse.workload_security_context.runAsUser`, `runAsGroup` and `fsGroup` |
| size of the claim `data`, `1Gi` | `components.clickhouse.volume_claims.data.spec.resources.requests.storage` |
| storage class | `components.clickhouse.volume_claims.data.spec.storageClassName` |
| resources, none | `components.clickhouse.resources` |
| environment, such as `CLICKHOUSE_DEFAULT_ACCESS_MANAGEMENT` | `components.clickhouse.env.<variable>`, credentials through `components.clickhouse.secrets` with a ref |
| a file in `config.d` | `components.clickhouse.config_maps.config.data.<file>.value` |
| extra volumes and mounts | `components.clickhouse.volumes` and `components.clickhouse.volume_mounts` |
| `CLICKHOUSE_USER`, `CLICKHOUSE_DB` | `applications.clickhouse.user`, `applications.clickhouse.database` |

Lists set in the target are appended to the recipe's lists. A `volumes` or `volume_mounts` entry is a mapping, so a target adds one by its key.

The recipe runs one server. Without replication, a second replica of the StatefulSet would be a second, empty database, so `components.clickhouse.replicas` stays 1. Port 9009, the interserver port of replicated tables, has no Service port.

### Pod Security

The image's entrypoint starts as root by default and switches to the user `clickhouse`. The recipe starts it as UID 101 under `security_profile: restricted`, which sets a numeric non-root user, no privilege escalation, all capabilities dropped and the seccomp profile `RuntimeDefault`. Started as a user other than root, the entrypoint skips its `chown` and runs the server as the user it already is (DEC-472). It writes to `/var/lib/clickhouse`, which `fsGroup` opens on the claim, and to `/var/log/clickhouse-server`, `/etc/clickhouse-server/users.d` and `/tmp`, which the image makes writable for everyone. The root filesystem stays writable for that reason.

### The directory config.d

The recipe mounts the ConfigMap `clickhouse` as the directory `/etc/clickhouse-server/config.d`, so a file that a target adds to `components.clickhouse.config_maps.config.data` becomes a file there. ClickHouse merges the files in alphabetical order, and a later file overrides an earlier one. The mount hides the image's `docker_related_config.xml`, whose `listen_host` entries the recipe's `listen.xml` repeats (DEC-470). An example, for system log tables that expire after 7 days:

```yaml
parameters:
  components:
    clickhouse:
      config_maps:
        config:
          data:
            system-log-ttl.xml:
              value: |
                <clickhouse>
                    <query_log><ttl>event_date + INTERVAL 7 DAY DELETE</ttl></query_log>
                    <trace_log><ttl>event_date + INTERVAL 7 DAY DELETE</ttl></trace_log>
                </clickhouse>
```

The recipe sets no checksum annotation, so a changed file does not restart the pod. `kubectl rollout restart statefulset/clickhouse` applies it.

### The option keeper

`recipes.clickhouse.keeper` adds the file `keeper.xml`: one ClickHouse Keeper inside the server on port 9181, the `zookeeper` connection to it, and `keeper_map_path_prefix` `/lens/keeper-map`. Its log and snapshots are below `/var/lib/clickhouse/coordination`, on the claim. It is the single-server example that BerriAI/lens ships for Lens, which creates KeeperMap tables. Port 9181 and the Raft port 9234 have no Service port. A target replaces the file with its own `keeper.xml` value.

## Proof

`check clickhouse --level deploys` with `tests/target.yml`, which includes the option `keeper`, on kind for each Kubernetes minor CI tests. The image has no Kubernetes objects to compare with, so the recipe is proven by deploying it (RCP-44).

`tests/smoke` checks that the pod passes Pod Security `restricted` and starts a pod of the ClickHouse image, which carries `clickhouse-client` and `wget`, under the same profile. From there, through the Service `clickhouse`, it

- gets `/ping` and `SELECT 1` over port 8123 as the user of `tests/target.yml` and gets a refusal for a wrong password
- connects over port 9000 as that user, requires that the user's default database is the one the recipe created, and stores 2 rows in a MergeTree table and one row in a KeeperMap table
- deletes the pod `clickhouse-0` and, once its successor is ready, reads the 2 rows and the KeeperMap row again.

## Not proven

Replication, more than one replica, TLS on 8443 and 9440, an external Keeper, the interserver port and the native protocol from a client other than `clickhouse-client`. A password with URL-reserved characters in the key `url`. Starting as a UID other than 101.
