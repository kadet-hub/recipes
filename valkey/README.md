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

The update replaces the pod. As in 1.0.3, the Deployment starts the new
pod before it stops the old one, and both servers use the same claim. The
old server keeps accepting writes until the new pod is Ready. In 1.0.3 the
new pod could count as Ready while it was still loading the append-only
file. Now it has to finish loading first, so a large file makes the overlap
longer. If startup keeps failing, the overlap lasts until you fix the cause
or roll back.

The new server reads the append-only file when it starts. Items written to
the old server after that can be lost. To avoid this, stop the clients that
write to Valkey before the update and start them again once the old pod has
stopped.

Keep the claim, because the new server loads its data from there. If you
rotate the password, restart the pod so the init script and probes read
the new key.

This also applies to the 13 recipes that include Valkey. A published
version of Immich or another parent keeps its pinned Valkey digest.
After the Valkey release, the maintainer tags a new parent release that
includes it. Update the parent pin to pick up the fix.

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

`tests/values.yaml` sets the chart's custom probes and password file
mount. `tests/smoke` runs both commands from the Deployment. It checks for
PONG and exit zero with the mounted key, a nonzero exit without the
password file variable, and `WRONGPASS` with a nonzero exit for a wrong
password. It also checks the liveness port and writes and reads a value.

## Replacing a Helm release

Not tested.

1. Delete the Deployment `valkey` with `--cascade=orphan`, because its
   selector changes.
2. Delete the release's Helm secrets `sh.helm.release.v1.valkey.*`.
3. Apply the recipe with `kubectl apply --server-side --force-conflicts`.
4. Once the recipe's pod is ready, delete the orphaned ReplicaSet.
