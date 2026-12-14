# speaches

speaches 0.9.0-rc.3, an OpenAI-compatible server for text to speech, speech to text and voice activity detection on the CPU, with its models on a claim, rendered by the kadet-hub `kubernetes` generator 1.18.0 from its Docker Compose file.

<!-- renovate: tag=v0.9.0-rc.3 -->
Source: `https://github.com/speaches-ai/speaches/blob/24f209c90218187747a9205f0b84bc06b42ce775/compose.cpu.yaml@sha256:3f8dbfaf8835d5216901cc891c9ce3b8200fa353f6394eb1eada60d03aa974f9`

Level: `deploys`

speaches publishes no Helm chart. The commit is the tag `v0.9.0-rc.3`, whose `compose.cpu.yaml` extends the service `speaches` of `compose.yaml` at the same commit, SHA-256 `70781677b18771fe8a232e05c49608047c968a814e0ad96d5b38c6037f2120fa`. speaches is MIT. The settings follow the [installation](https://speaches.ai/installation/) and [configuration](https://speaches.ai/configuration/) pages, which are `docs/` of speaches-ai/speaches at that tag.

v0.9.0-rc.3 of 2025-12-27 is the newest tag, and the project had published no v0.9.0 on 2026-12-03. The compose file names `latest-cpu`, which was the digest of `0.8.3-cpu`, the newest release without `rc` in its name. The recipe runs `0.9.0-rc.3-cpu` instead, the image the pinned file builds, which the project's CI publishes (DEC-474 in [docs/specs/recipes/speaches.md](../docs/specs/recipes/speaches.md)). The digest is the index for linux/amd64 and linux/arm64. It contains the amd64 image `sha256:c26e287cbfbd77d7035f80a297f3695f8d33c797c894e4555cc258f5a4a5dd07` and the arm64 image `sha256:55c97ba83377155737d574397108b2c11c22ac122145c8e3c8ef8cfb453b3f93`, so a target may pin either one in `components.speaches.image`.

The recipe renders the Deployment `speaches` with one replica and its init container `hub`, the Service `speaches` on port 8000 and the claim `speaches-models`. The pod runs as UID and GID 1000 and passes Pod Security `restricted`. It renders no Secret, ConfigMap, Role or binding.

## Include

```yaml
classes:
  - recipes.speaches
parameters:
  namespace: speaches
  kapitan:
    vars:
      target: speaches
```

## Required parameters

No parameter has to be set.

## Access

speaches has no authentication unless `API_KEY` is set, so every pod that reaches the Service `speaches` can download models and use them. Set `API_KEY` in `components.speaches.env` through `components.speaches.secrets` with a ref, and restrict the Service with a network policy. The Service is a `ClusterIP`. The web UI answers on the same port.

## Settings

| Setting | Inventory |
|---|---|
| speaches version | `components.speaches.image`, tag and digest |
| UID, GID and `fsGroup`, 1000 | `components.speaches.workload_security_context.runAsUser`, `runAsGroup` and `fsGroup` |
| speaches' options, such as `HF_HUB_OFFLINE`, `ENABLE_UI` or `LOG_LEVEL` | `components.speaches.env.<variable>`, credentials through `components.speaches.secrets` with a ref |
| size and class of the claim `speaches-models`, `1Gi` | `components.speaches.persistent_volume_claims.speaches-models.storage` and `.storage_class` |
| another volume | `components.speaches.volumes.<name>` and `components.speaches.volume_mounts.<name>.mount_path` |
| uvicorn's options | `components.speaches.command` as `[uvicorn]` and `components.speaches.args` as a mapping |
| replicas | `components.speaches.replicas` |
| exposure | a route or Ingress of the target to the Service `speaches` on port 8000 |
| resources | `components.speaches.resources` |

The compose file sets no resources, so the recipe sets none. The pod used 393 MiB with one Piper voice loaded in a probe under Docker.

The claim `speaches-models` is mounted at `/home/ubuntu/.cache/huggingface`, `HF_HOME` of the image. The compose file mounts only its `hub` directory. speaches also writes `xet/` there when it downloads a model (DEC-475 in the spec). The claim hides the empty `hub` directory of the image, and without it `GET /v1/models` fails with `CacheNotFound`, so the init container `hub` creates it with the same image. It changes nothing on a claim that holds models, and a quota that asks for resources of every container takes them from `components.speaches.init_containers.hub.resources`. A claim of that name that exists before the recipe is applied, with the same size and class, is used as it is. It is `ReadWriteOnce`, so a second replica on another node cannot mount it. speaches loads a model that the claim holds, and it downloads one on request unless `HF_HUB_OFFLINE` is `1`.

For a cluster without a route to Hugging Face, copy the models into the claim before the first start, as UID 1000, in the layout of the Hugging Face cache: `hub/models--<owner>--<name>/refs/main` with the commit, and the files, the model card `README.md` among them, in `hub/models--<owner>--<name>/snapshots/<commit>/`. speaches lists a repository only when its cache has the card. Then set the variable:

```yaml
parameters:
  components:
    speaches:
      env:
        HF_HUB_OFFLINE: "1"
```

The image starts as `uvicorn --factory speaches.main:create_app`. A target that changes uvicorn's options has to repeat both words, because `args` replaces the image's command line:

```yaml
parameters:
  components:
    speaches:
      command:
        - uvicorn
      args:
        factory: --factory
        app: speaches.main:create_app
        log: --log-level=warning
```

The user, group and `fsGroup` are numbers because the image's `USER` is the name `ubuntu`. `/home/ubuntu` is `rwxr-x---` of `ubuntu:ubuntu`, so the group has to stay 1000. Only UID 1000 is proven (DEC-476 in the spec).

The readiness probe is the compose `healthcheck`, `curl --fail http://0.0.0.0:8000/health` every 30 seconds with a timeout of 10 seconds and 3 failures. The recipe renders no liveness probe. A pod therefore needs up to 30 seconds to become ready.

## Mapping

The service `speaches` becomes the component `speaches`. Its name stays, so no reference is rewritten.

| Compose | Recipe |
|---|---|
| service `speaches` | Deployment `speaches` with the strategy `Recreate`, Service `speaches` |
| the empty `hub` that the image creates in the volume's path | init container `hub`, `mkdir -p` with the same image (DEC-475) |
| `image: ghcr.io/speaches-ai/speaches:latest-cpu` | `ghcr.io/speaches-ai/speaches:0.9.0-rc.3-cpu@sha256:2163775b6df5e451a71200e8f675fed68dbd8ab184fc604453d549e486f22fd2`, not the 0.8.3 that `latest-cpu` was (DEC-474) |
| `build` with `BASE_IMAGE: ubuntu:24.04` | not rendered, the image is published |
| `extends` of `compose.yaml` | resolved first |
| port `8000:8000` | Service port `http` on 8000, `ClusterIP` |
| volume `hf-hub-cache` at `/home/ubuntu/.cache/huggingface/hub` | claim `speaches-models`, `ReadWriteOnce`, `1Gi`, at `/home/ubuntu/.cache/huggingface` (DEC-475) |
| `env_file: .env` with `required: false` | not rendered, the repository has no example for it |
| `healthcheck` with `curl --fail http://0.0.0.0:8000/health` | readiness probe with the same command, period 30 seconds, timeout 10 seconds, 3 failures |
| `develop.watch` | not rendered, it configures `docker compose watch` |
| `container_name`, `restart: unless-stopped` | not rendered |
| no `user`, the image's `USER ubuntu` | UID, GID and `fsGroup` 1000 under `restricted` (DEC-476) |

## Proof

`check speaches --level deploys` with `tests/target.yml`, on kind for each Kubernetes minor CI tests. A compose file has no Kubernetes objects to compare with, so the recipe is proven by deploying it (RCP-38). The target sets `HF_HUB_OFFLINE` to `1`.

`tests/smoke` checks that the pod passes Pod Security `restricted` and starts a pod of speaches' image, which carries `curl`. From there, through the cluster IP of the Service `speaches` on port 8000, it

- gets `/health` and lists the built-in model `silero_vad_v5`
- copies the files of the voice `speaches-ai/piper-en_US-amy-low` at a pinned revision into the claim, as a cluster without a route to Hugging Face needs it, lists the voice and synthesizes a text with it as WAV
- deletes the pod and, once its successor is ready, lists the voice again and synthesizes again, which only the claim can supply.

The test copies the files because a pod looks up huggingface.co through the search domains of its node first. A wildcard record on one of them made speaches' own download fail with `certificate verify failed: Hostname mismatch` on a workstation.

## Not proven

A voice download through speaches' own API on the cluster, which a probe under Docker did prove. Whisper models and speech to text, Kokoro voices, the realtime API and the web UI in a browser. A UID other than 1000, `API_KEY`, a route or Ingress in front of the Service, and GPUs.
