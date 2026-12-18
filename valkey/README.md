# valkey

Valkey as a single instance with ACL authentication and a persistent volume,
rendered by the kadet-hub `kubernetes` generator 1.18.0 from the Valkey
project's own Helm chart 0.12.0 in its standalone mode.

Source: `oci://ghcr.io/valkey-io/valkey-helm/valkey:0.12.0@sha256:8d1e895e2cbd8052de6c94155379a8f5cde14ba5867b429e2b290555d5338820`

Level: `deploys`

The chart comes from [valkey-io/valkey-helm](https://github.com/valkey-io/valkey-helm),
tag `valkey-0.12.0`. Its release workflow pushes the same package to
ghcr.io as to the GitHub release, SHA-256
`64d43433d6b80addb012dd7c21a1bf674bf034dc51210b6bf8eae9ddaf83740f`.

## Replaces

This recipe replaces the `valkey` recipe of kadet-hub/examples, which stood
in for Bitnami's `redis` chart with a StatefulSet written in kadet-hub.
Moving from it changes these objects:

| kadet-hub/examples | This recipe |
|---|---|
| StatefulSet `valkey` with the claim template `data`, 8Gi | Deployment `valkey` with the PersistentVolumeClaim `valkey`, 8Gi |
| `--requirepass` from Secret `valkey`, key `password` | ACL user `default` with all permissions, password from Secret `valkey-auth`, key `default-password` |
| `--appendonly yes` as an argument | `appendonly yes` in `applications.valkey.config` |
| UID and GID 999 | UID and GID 1000, as the chart sets them |
| password ref with the `base64` backend in the class | password set by the target, with the ref backend of your choice |
| TCP readiness and liveness probes | Authenticated PING for startup and readiness, TCP for liveness |

The data of the StatefulSet's claim `data-valkey-0` is not moved. Copy it
into the new claim before deleting the old one.

## Include

```yaml
classes:
  - recipes.valkey
parameters:
  namespace: valkey
  kapitan:
    vars:
      target: valkey
  applications:
    valkey:
      password: <ref>
```

## Required parameters

`applications.valkey.password` must be set, as a ref with the backend of
your choice. Without it the compile stops with
`Interpolation key 'applications.valkey.password' not found`.

## Settings

| Chart value | Inventory |
|---|---|
| `deploymentStrategy` | `components.valkey.update_strategy.type` |
| `image.tag` | `components.valkey.image`, tag and digest |
| `auth.aclUsers.default.password` | `applications.valkey.password` |
| `valkeyConfig` | `applications.valkey.config` |
| `valkeyLogLevel` | `components.valkey.env.VALKEY_LOG_LEVEL` |
| `dataStorage.requestedSize` | `components.valkey.persistent_volume_claims.valkey.storage` |
| `dataStorage.className` | `components.valkey.persistent_volume_claims.valkey.storage_class` |
| `resources` | `components.valkey.resources` |
| `service.type` | `components.valkey.service.type` |
| `podAnnotations` | `components.valkey.pod_annotations` |
| `nodeSelector`, `tolerations`, `affinity` | `components.valkey.node_selector`, `components.valkey.tolerations`, `components.valkey.affinity` |

The pod annotations `checksum/initconfig` and `checksum/config` are the
chart's hashes for the values in `tests/values.yaml`. They do not change
with `applications.valkey.config`, so after changing it restart the pod with
`kubectl rollout restart deployment/valkey`.

The init script in the ConfigMap `valkey-init-scripts` is the chart's,
rendered for ACL authentication of the user `default` without TLS and
replicas. Chart values that change it, such as `tls`, `replica` or more
`auth.aclUsers`, are not settings of this recipe. The script is
BSD-3-Clause, and its license is in `valkey.yml.LICENSE`.

Any list set in the target is appended to the recipe's list. To replace
one, set the key to `~` in a class included after the recipe and the new
list in the target.

## Health checks

The upstream Helm chart 0.12.0 runs `valkey-cli ping` for startup and
liveness by default. It leaves readiness off. With authentication enabled,
the command prints `NOAUTH Authentication required.` and exits zero.
Kubernetes counts that as success.

The recipe runs `valkey-cli -e ping` for startup and readiness. Each probe
reads the mounted key `default-password` of Secret `valkey-auth` and passes
it to the client in `VALKEYCLI_AUTH`. The password stays out of the command
line. The client exits nonzero on a server error.

Readiness uses the startup command. If your target overrides
`env.VALKEY_PASSWORD_FILE` or `healthcheck.startup.command` under
`components.valkey`, it also changes how the readiness probe logs in.
Keep the path in sync with the mount for `default-password`. If you
replace either command, make sure it fails when login fails.

The Service sends traffic to the pod only after the default user can log
in and run PING. PING does not test write access or other ACL users.
Liveness checks only that the TCP port accepts connections. A bad password
can keep a running pod out of service without triggering a liveness
restart.

While Valkey loads the append-only file it answers PING with an error, so
startup fails until the data is loaded. The startup probe allows 60
failures at the default period of 10 seconds, about ten minutes. After
that Kubernetes restarts the container and the load begins again. If your
data needs longer, raise
`components.valkey.healthcheck.startup.failure_threshold`.

## Updating from 1.0.3

Plan for a short outage. With the `Recreate` strategy, Kubernetes stops
the old pod before it starts the new one. Clients lose their connections
and cannot reconnect through the Service until the new pod is ready.

Keep the existing claim. The new server loads the append-only file from
that claim. A large file can extend the outage. In 1.0.3, the rolling
update let the old server accept writes after the new server had read
the file. Those writes could be lost.

If you rotate the password, restart the pod so the init script and probes
read the new key.

Recipes that include Valkey, such as Immich, pin it by digest. To pick
up the fix, update your parent recipe pin to a release that includes it.

## Left out

The chart's test pod runs only inside `helm test`. `tests/smoke` checks the
same on the installed recipe. It is not rendered:
`Pod/valkey-test-auth-generated`.

## Proof

`check valkey --level deploys` with `tests/values.yaml` and
`tests/target.yml`, on kind for each Kubernetes minor CI tests. The seven
objects differ only in their selector scheme: the Deployment and the Service
select on `name`, the chart on `app.kubernetes.io/name` and `instance`. Both
select the same pods. The chart binds no role.

`tests/values.yaml` sets the chart's custom probes, password file mount
and the `Recreate` strategy. `tests/smoke` runs both probe commands from
the Deployment. It checks for PONG and exit zero with the mounted key, a
nonzero exit without the password file variable, and `WRONGPASS` with a
nonzero exit for a wrong password. It also checks the liveness port and
writes and reads a value.

## Replacing a Helm release

Plan for a short outage. Clients cannot connect from the moment the chart's
pod stops until the recipe's pod is ready. The general steps in
[docs/specs/migration.md](../docs/specs/migration.md) avoid an outage by
keeping the chart's pod running next to the new one. Here both servers
would write to the same claim, and writes to the old one could be lost.

These steps were run once on kind with Kubernetes 1.37.0, for a release
named `valkey` that helm 4.3.3 installed from chart 0.12.0 with
`tests/values.yaml`, so with `appendonly yes` and a claim of 8Gi. The claim
and the queued items were kept. Other settings were not tested.

Before you stop anything, compare the release with your target:

- `applications.valkey.password` must be the release's password, so clients
  can log in again.
- The data must be on the claim `valkey`, without `dataStorage.subPath`. The
  recipe mounts the root of that claim. Keep the claim during the switch.
- `components.valkey.persistent_volume_claims.valkey.storage` must be the
  size the claim requests. The recipe's default is 8Gi. Kubernetes rejects a
  smaller size, and by then the old Deployment is gone.
- `applications.valkey.config` must have the persistence settings of the
  release's `valkeyConfig`. If the release does not set `appendonly yes`,
  set `appendonly no` explicitly, because the recipe's default is
  `appendonly yes`.

The chart leaves `valkeyConfig` empty by default, so such a release keeps its
data only in the snapshot `dump.rdb`. With `appendonly yes`, Valkey 9.1.2
loads only the append-only file at startup. If there is none, it ignores
`dump.rdb`, starts empty and still becomes ready. A later snapshot can then
overwrite the old `dump.rdb`.

Run the commands in the release's namespace.

1. Stop the chart's pod and wait until it is gone:

   ```sh
   old=$(kubectl get pods -l app.kubernetes.io/instance=valkey -o jsonpath='{.items[0].metadata.name}')
   kubectl scale deployment/valkey --replicas=0
   kubectl wait --for=delete "pod/$old" --timeout=120s
   kubectl get pods -l app.kubernetes.io/instance=valkey
   ```

   Continue only when the last command lists no pods.
2. Delete the Deployment, because its selector changes:
   `kubectl delete deployment/valkey`.
3. Delete the release's Helm secrets `sh.helm.release.v1.valkey.*`:
   `kubectl delete secret -l owner=helm,name=valkey`.
4. Apply the recipe, with its compiled manifests in `<dir>`, and wait for
   its pod:

   ```sh
   kubectl apply --server-side --force-conflicts -Rf <dir>
   kubectl rollout status deployment/valkey
   ```
