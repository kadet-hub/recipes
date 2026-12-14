# headroom

Headroom 0.43.1, a proxy that compresses the tool outputs, logs and files of an LLM request before they reach the model, with its model cache on a claim, designed in kadet-hub on the project's image and rendered by the kadet-hub `kubernetes` generator 1.18.0.

Source: `ghcr.io/headroomlabs-ai/headroom:0.43.1-nonroot@sha256:fba3d548b636511891265f0c5e5d1d901b82bdd07c913c571bcbc6f2245776b2`

Level: `deploys`

Headroom publishes no Helm chart or Kustomize base. Its compose files build the proxy from the Dockerfile or bind-mount the host's home, which Compose sources stop on, so the recipe is designed on the image (DEC-477 in [docs/specs/recipes/headroom.md](../docs/specs/recipes/headroom.md)). The workload follows the Dockerfile and `wiki/proxy.md` of headroomlabs-ai/headroom at v0.43.1. Headroom is Apache-2.0. The digest is that of the index for linux/amd64 and linux/arm64 of the tag `0.43.1-nonroot`, built from the commit of the tag `v0.43.1`. v0.45.0 of 2026-11-22 was the newest release on 2026-12-03.

The recipe renders the Deployment `headroom` with one replica, the Service `headroom` on port 8787, the Secret `headroom` with the proxy token and the claim `headroom-models`. The pod runs as UID and GID 1000 and passes Pod Security `restricted`.

## Include

```yaml
classes:
  - recipes.headroom
parameters:
  namespace: headroom
  kapitan:
    vars:
      target: headroom
  applications:
    headroom:
      proxy_token: <ref>
```

## Required parameters

`applications.headroom.proxy_token` is `HEADROOM_PROXY_TOKEN`, the token that a caller presents as the header `x-headroom-proxy-token` (DEC-478 in the spec). Headroom refuses to start on `--host 0.0.0.0` without one. Set it as a ref. Without it the compile stops with `Interpolation key` and its name.

## Settings

| Setting | Inventory |
|---|---|
| Headroom version | `components.headroom.image`, tag and digest |
| replicas, 1 | `components.headroom.replicas`. The claim is `ReadWriteOnce` and the strategy `Recreate`, so more than one pod needs a claim of another access mode. |
| UID, GID and `fsGroup`, 1000 | `components.headroom.workload_security_context.runAsUser`, `runAsGroup` and `fsGroup` |
| environment | `components.headroom.env.<variable>`, a string or a `secretKeyRef`. With a `name` in it, `HEADROOM_PROXY_TOKEN` reads another Secret, and the Secret `headroom` stays rendered. |
| arguments, `--host 0.0.0.0 --port 8787` | `components.headroom.args.host` and `args.port` change a value, `args.<key>` with a new key adds an argument, and `~` drops one. `components.headroom.command` replaces the image's entrypoint. |
| port, 8787 | `components.headroom.ports.http.service_port`, which `args.port` follows |
| claim `headroom-models`, `1Gi` | `components.headroom.persistent_volume_claims.headroom-models.storage`, `storage_class` and `access_modes`. The generator renders no annotations on the claim. |
| extra volumes | `components.headroom.volumes.<name>` and `volume_mounts.<name>`, such as a CA bundle |
| resources | `components.headroom.resources` |
| exposure | a route or Ingress of the target to the Service `headroom` on port 8787 |

Lists set in the target are appended to the recipe's, which is why `args` is a mapping with one key per option and value.

The claim `headroom-models` holds Headroom's models, which it downloads itself (DEC-479). The Kompress model takes about 264 MB below `/data/hf` and the tokenizer about 4 MB below `/data/tiktoken`. The pod mounts a `medium: Memory` `emptyDir` at `/home/nonroot/.headroom`, where Headroom keeps its savings history, statistics and logs. That state, and what a prompt leaves in it, stays in memory and is gone with the pod. The memory counts toward the container's memory limit.

The readiness probe gets `/readyz`, the path of the image's `HEALTHCHECK`, every 30 seconds. There is no liveness probe.

## Defaults and offline operation

The recipe sets none of Headroom's offline variables (DEC-480). The pod therefore reaches Hugging Face for its models and `api.anthropic.com` for `/readyz`, and Headroom's anonymous upload beacon and update check are on, as upstream ships them. `/v1/compress` answers only callers inside the pod, so a caller in another pod needs `HEADROOM_COMPRESS_ALLOW_REMOTE`.

A pod without network access takes these in the target. Without `HEADROOM_SKIP_UPSTREAM_CHECK` its `/readyz` stays 503, also with `HEADROOM_OFFLINE`:

```yaml
parameters:
  components:
    headroom:
      env:
        HEADROOM_COMPRESS_ALLOW_REMOTE: "1"
        HEADROOM_OFFLINE: "1"
        HEADROOM_SKIP_UPSTREAM_CHECK: "1"
        HEADROOM_NO_SUBSCRIPTION_TRACKING: "1"
        HEADROOM_TELEMETRY: "off"
        HEADROOM_UPDATE_CHECK: "off"
      volume_mounts:
        models:
          read_only: true
```

`HEADROOM_OFFLINE` stops every connection that Headroom starts, so an empty claim stays empty and Headroom compresses without its model. Fill the claim first. The recipe has no Job for this (DEC-479). Either run the recipe once as it is, wait until `/data/hf/hub` holds the model and send one `/v1/compress` request so that `/data/tiktoken` holds the tokenizer, or copy both directories into the claim from a host that has them. Then add the settings above.

## The user

The image's user `nonroot` has UID 1000. A target that runs another UID sets `runAsUser`, `runAsGroup` and `fsGroup` of `workload_security_context` together, so that `fsGroup` makes the claim writable for it. The memory `emptyDir` is group-writable. The pod passes Pod Security `restricted`: `runAsNonRoot`, no privilege escalation, no capabilities and the seccomp profile `RuntimeDefault`. The pod mounts no ServiceAccount token.

## Proof

`check headroom --level deploys` with `tests/target.yml`, on kind for each Kubernetes minor CI tests. The image has no Kubernetes objects to compare with, so the recipe is proven by deploying it (RCP-44). The target sets `HEADROOM_COMPRESS_ALLOW_REMOTE`, because the test pod is outside the proxy's pod, and `HEADROOM_SKIP_UPSTREAM_CHECK`, so that the readiness does not depend on `api.anthropic.com`. The models come from Hugging Face, so the test needs network access.

`tests/smoke` checks that the pod passes Pod Security `restricted` and starts a pod of Headroom's image, which carries `curl`. From there, through the cluster IP of the Service `headroom` on port 8787, it

- gets `/readyz` with `ready` true
- gets 401 from `/v1/compress` without the token and with a wrong one, and compresses a request with the token of `tests/target.yml`
- finds the Kompress model below `/data/hf` and the tokenizer below `/data/tiktoken` on the claim, and `/home/nonroot/.headroom` on a `tmpfs`
- replaces the pod and, once its successor is ready, finds the tokenizer again before any request reached it, then compresses a request again.

## Not proven

The offline settings above in CI. I ran the image under docker with the claim read-only, no network and these settings, where `/readyz` answered 200 and `/v1/compress` compressed a request. A request through the proxy to a model provider, the other backends of `headroom proxy`, the memory feature with Qdrant and Neo4j, and a route or Ingress in front of the Service.
