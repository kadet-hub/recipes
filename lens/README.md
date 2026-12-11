# lens

Lens 0.5.0, a service that records AI agent traces and the calls of a LiteLLM gateway and investigates them, with its storage in ClickHouse, rendered by the kadet-hub `kubernetes` generator 1.16.0 from Lens's own Helm chart.

Source: `oci://ghcr.io/berriai/charts/lens:0.5.0@sha256:cf74775db2fe7d9bb5c3e6f1ebc7789bbee101b140dfe02c9f870debd57bf33d`

Level: `deploys`

The chart lives in [BerriAI/lens](https://github.com/BerriAI/lens) below `helm/lens`, and BerriAI publishes it with every release at `oci://ghcr.io/berriai/charts/lens`, versioned like the release. The recipe runs `ghcr.io/berriai/lens:0.5.0`, the chart's `appVersion`, pinned to its index for amd64 and arm64. Lens and the chart are MIT, except the directory `enterprise/` of the repository. The chart bundles a ClickHouse. The recipe leaves it out and includes the recipe `clickhouse` instead (DEC-481 and DEC-482 in [docs/specs/recipes.md](../docs/specs/recipes.md)).

The recipe renders the Deployment `lens` with one replica, the Service `lens` on port 4318 (OTLP, the API and the UI) and the Secrets `lens-admin`, `lens-gateway` and `lens-service`. The pod runs as UID and GID 65532 with a read-only root filesystem and passes Pod Security `restricted`. The included recipe renders the StatefulSet, the Service `clickhouse`, the ConfigMap, the Secret `clickhouse` and the claim `data`.

## Include

```yaml
classes:
  - recipes.lens
parameters:
  namespace: lens
  kapitan:
    vars:
      target: lens
  applications:
    lens:
      public_url: https://lens.example.com
      admin_token: <ref>
      gateway_secret: <ref>
      service_token: <ref>
    clickhouse:
      user: lens
      database: lens
      password: <ref>
```

Pin only this recipe in the fetch inventory. The consumer workflow adds `clickhouse` at the digest this version's index record lists under `includes`. Kapitan's `--fetch` reads no index, so for a local compile pull it by digest as the recipe's page on kadet-hub.org shows.

## Required parameters

`applications.lens.public_url` is the address that browsers and agents reach Lens at, with its scheme and without a path. Lens takes it as `LENS_PUBLIC_URL`, rejects a sign-in and saves from any other origin, and uses it to build the address it shows to agents. The chart's default, `http://localhost:4318`, reaches nothing from a browser outside the pod.

`applications.lens.admin_token` is the token of the administrator who signs in to the UI and of authorized API clients. `applications.lens.gateway_secret` signs the identities that a gateway delegates, and `applications.lens.service_token` authenticates the gateway's data requests. A LiteLLM gateway needs the same values as `LENS_GATEWAY_SECRET` and `LITELLM_LENS_SERVICE_TOKEN`. Each of the three must have at least 32 characters. Lens stopped at its start with a shorter admin token. Set them as refs with the backend of your choice, and generate each independently, such as with `openssl rand -hex 32`. A Lens without a gateway needs two values as well (DEC-483).

`applications.clickhouse.user`, `applications.clickhouse.database` and `applications.clickhouse.password` are the parameters of the included recipe `clickhouse`. Lens creates its tables in that database as that user. The password is part of a connection URL, so it must not contain URL-reserved characters. The README of `clickhouse` has the details.

Without one of them the compile stops with `Interpolation key '<key>' not found`.

## Settings

| Chart value | Inventory |
|---|---|
| `image.digest`, `image.tag` | `components.lens.image`, tag and digest |
| `publicUrl` | `applications.lens.public_url` |
| `ingestionUrl` | `components.lens.env.LITELLM_LENS_PUBLIC_URL` |
| `retentionDays` | `applications.lens.retention_days`, 14 |
| `clickhouseDatabase` | `applications.clickhouse.database` |
| `adminTokenSecret`, `gateway.secretName`, `serviceTokenSecret` | `applications.lens.admin_token`, `gateway_secret` and `service_token` |
| `extraEnv` | `components.lens.env.<variable>`, credentials as `secretKeyRef` of a Secret of the target |
| `replicaCount` | `components.lens.replicas` |
| `resources` | `components.lens.resources` |
| `tmpSizeLimit` | `components.lens.volumes.tmp.emptyDir.sizeLimit` |
| `service.type` | `components.lens.service.type` |
| `imagePullSecrets` | `components.lens.image_pull_secrets` |
| `nodeSelector`, `tolerations`, `affinity` | `components.lens.node_selector`, `components.lens.tolerations`, `components.lens.affinity` |
| `clickhouse.storage`, `clickhouse.resources` | `components.clickhouse.volume_claims.data.spec.resources.requests.storage`, `components.clickhouse.resources` |

Any list set in the target is appended to the recipe's list. To replace one, set the key to `~` in a class included after the recipe and the new list in the target.

### UID, command and the rest of the pod

UID, GID and `fsGroup` are `components.lens.workload_security_context.runAsUser`, `runAsGroup` and `fsGroup`, 65532 as in the chart. An extra volume is an entry of `components.lens.volumes` with an entry of the same key in `components.lens.volume_mounts`. The recipe sets no `command` and no `args`, so the image's entrypoint runs. A target replaces it, such as to wait for a gateway before Lens starts, and adds variables the chart does not set:

```yaml
parameters:
  components:
    lens:
      command:
        - /bin/sh
        - -c
      args:
        wait: |
          until curl -fsS -m 5 -o /dev/null http://litellm:4000/health/readiness; do sleep 2; done
          exec /usr/local/bin/node /app/agent-chat/dist/supervisor.js
      env:
        LENS_SIGN_IN_LINK: "false"
        LENS_GATEWAY_URL: http://litellm:4000
```

Lens has no init container that waits for ClickHouse. For an external ClickHouse, the README of the chart says Lens restarts until it can connect. The readiness, liveness and startup probes of the chart check `/health/ready` and `/health/live` on port `otlp`. The image's `curl` and `sh` are there for a script like the one above.

## Left out

The chart's own ClickHouse, which renders for `clickhouse.enabled: true` without `clickhouseSecret.name`: the StatefulSet, Service, ConfigMap, Secret and NetworkPolicy `lens-clickhouse` and the init container `wait-for-clickhouse`. The recipe `clickhouse` takes their place, and it renders no NetworkPolicy. The chart's Ingress, which renders for `ingress.enabled`. A target routes to the Service `lens` with its own route.

## Proof

`check lens --level deploys` with `tests/values.yaml` and `tests/target.yml`, on kind for each Kubernetes minor CI tests. `tests/values.yaml` points the chart at the Secret `clickhouse` of the included recipe through `clickhouseSecret`, turns on the gateway and clears `image.digest`, so that the chart renders `ghcr.io/berriai/lens:0.5.0`, the tag of the recipe's pin without its digest. The objects of the recipe `clickhouse` are left out of the comparison. The five objects outside it differ in one class `check` accepts: the Deployment and the Service select on `name`, the chart on `app.kubernetes.io/component` and `instance`, and both select the same pods. The chart binds no role. The three Secrets have the keys of the chart.

`tests/smoke` checks that the pod passes Pod Security `restricted` and starts a pod of the Lens image under the same profile. From there, through the Service `lens`, it

- gets `/health/ready` and `/ui/`
- gets 401 from `/lens` without the admin token and an empty list of lenses with it
- creates a tracing key, sends a trace to `/v1/traces` with it and lists the trace with the admin token
- deletes the pod `clickhouse-0`, restarts the Deployment `lens` and, once both are ready, lists the trace again.

## Replacing a Helm release

Not tested.

1. Delete the Deployment `lens` with `--cascade=orphan`, because its selector changes.
2. Delete the release's Helm secrets `sh.helm.release.v1.lens.*`.
3. Apply the recipe with `kubectl apply --server-side --force-conflicts`.
4. Once the recipe's pod is ready, delete the orphaned ReplicaSet.

The chart's Secrets `lens-admin`, `lens-gateway` and `lens-service` keep their values only if the target sets the same ones. A release with the bundled ClickHouse keeps its data in the claim of `lens-clickhouse`, which the recipe's StatefulSet `clickhouse` does not use. Moving the data is not part of the recipe.

## Not proven

The connection of a LiteLLM gateway to Lens and the sign-in with LiteLLM, investigations with an analysis model, signals, the calculation sandbox, a route or Ingress in front of the Service, an external ClickHouse, and a Lens without a gateway.
