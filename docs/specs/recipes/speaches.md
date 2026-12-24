# speaches

Covers: the recipe `speaches`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [renovate.md](../renovate.md): RCP-16
- [sources.md](../sources.md): DEC-11, RCP-38

speaches is a server for speech models with an OpenAI-compatible API: text to speech with Piper or Kokoro voices, speech to text with Whisper models, and voice activity detection. It loads a model from the Hugging Face cache when a request needs it and unloads an idle one after `tts_model_ttl` or `stt_model_ttl`, 300 seconds each by default. speaches-ai/speaches is MIT and builds the image `ghcr.io/speaches-ai/speaches`, one tag per release and variant. Its `-cpu` tags are indexes for amd64 and arm64.

DEC-473: `speaches` takes `compose.cpu.yaml` of speaches-ai/speaches at commit `24f209c90218187747a9205f0b84bc06b42ce775`, the tag `v0.9.0-rc.3`, SHA-256 `3f8dbfaf8835d5216901cc891c9ce3b8200fa353f6394eb1eada60d03aa974f9`. The project publishes no chart and no Kustomize base, but it ships compose files that name a published image, so DEC-11 rules out a recipe designed on the image. The installation page has the user download `compose.yaml` and `compose.cpu.yaml` and set `COMPOSE_FILE` to the second. `compose.cpu.yaml` extends the service `speaches` of `compose.yaml`, SHA-256 `70781677b18771fe8a232e05c49608047c968a814e0ad96d5b38c6037f2120fa`, in the same repository. `check` verifies the first file only, so the README names the second and the review compares it. `compose.cuda.yaml` and `compose.cuda-cdi.yaml` reserve an NVIDIA GPU through `deploy.resources.reservations.devices`, which the table does not map and kind cannot prove. `compose.observability.yaml`, which the CPU file includes only as a comment, starts an OpenTelemetry collector that the recipe does not take.

Three keys of the file are not in the table of Compose sources. `develop.watch` configures `docker compose watch`, which rebuilds the image or copies `src` into a development container, so a pod that runs the published image has nothing to take from it. `extends` of a service in another file of the pinned repository is resolved first, as an `extends` within the file is. `build` is not a gap where the service names a published `image`, because the recipe pins that image. The three rows are added to the table.

DEC-474: `speaches` runs `ghcr.io/speaches-ai/speaches:0.9.0-rc.3-cpu`, pinned to its index `sha256:2163775b6df5e451a71200e8f675fed68dbd8ab184fc604453d549e486f22fd2`. The file names `latest-cpu`, which on 2026-12-03 had the digest of `0.8.3-cpu`, the index of v0.8.3 of 2025-09-19, the newest release without `rc` in its name. The table pins `latest` to the most specific tag with the same digest, which would be 0.8.3. That image is built from older source than the compose file at the pinned commit: `compose.cpu.yaml` builds the checkout with `BASE_IMAGE: ubuntu:24.04`, and the project's CI publishes that build as `0.9.0-rc.3-cpu` and `sha-24f209c-cpu`, the commit's short hash, both with the digest above. The recipe runs the image that the pinned file builds. v0.9.0-rc.3 of 2025-12-27 is the newest tag. GitHub lists it as a release without the pre-release flag and returns it as the latest release, while the name says release candidate. The project had published no v0.9.0 on 2026-12-03, and the repository lists no security advisory. The digest of the amd64 image is `sha256:c26e287cbfbd77d7035f80a297f3695f8d33c797c894e4555cc258f5a4a5dd07`, of the arm64 image `sha256:55c97ba83377155737d574397108b2c11c22ac122145c8e3c8ef8cfb453b3f93`. v0.8.3 was considered and rejected because the recipe would then run the older code that its Source line does not describe. Renovate moves the Source line and the image together (RCP-16) and offers v0.9.0 once the project tags it. Its default versionings see no update from `v0.9.0-rc.3` to `v0.9.0` and none between two `-cpu` tags, so `renovate.json` sets `semver` for the tag and a regex for the image.

DEC-475: `speaches` renders a Deployment with the strategy `Recreate` and the claim `speaches-models` as a standalone `PersistentVolumeClaim`, where the table maps a named volume to a StatefulSet with a claim template. The compose file's volume `hf-hub-cache` holds the downloaded models. A cluster whose pods have no route to Hugging Face needs them copied into the claim before the first start, and a claim of its own name exists before the workload and under a name the copy can address. A claim template would exist only with the pod and carry the pod's name (`<template>-<pod>`). One pod owns the claim, so `Recreate` stops the old pod before the new one starts. The claim is `ReadWriteOnce` with `1Gi`, which the README offers as a setting. A row of the table covers this.

The claim is mounted at `/home/ubuntu/.cache/huggingface`, the directory `HF_HOME` points to by default, and not at its `hub` directory as the compose file does. In a probe with the pinned image under Docker, a voice download wrote `hub/` and also `xet/` next to it, 121 MB together for the 63 MB model `speaches-ai/piper-en_US-amy-low`. Mounted at `hub`, `xet/` would sit in the container's file system and go with the pod. The claim hides the empty `hub` that the image creates in `HF_HOME`, and `GET /v1/models` then answers 500 with `CacheNotFound: Cache directory not found: /home/ubuntu/.cache/huggingface/hub`, as the first `deploys` run of the recipe showed. An init container `hub` runs `mkdir -p` on that directory with the same image and the same user. It changes nothing on a claim that holds models already.

DEC-476: `speaches` runs as UID, GID and `fsGroup` 1000 under `security_profile: restricted`. The compose file sets no `user`, and the image's `USER` is the name `ubuntu`, which `runAsNonRoot` cannot check, so the recipe sets the numbers. In the probe the container started with all capabilities dropped and no new privileges, served `/health`, downloaded the voice into a volume owned by 1000, spoke with it, and after a restart with `HF_HUB_OFFLINE=1` listed the voice and spoke again from the volume. `/home/ubuntu` is `rwxr-x---` of `ubuntu:ubuntu`, so the group has to stay 1000. With UID and GID 12345 the container failed with `uvicorn` not found in `PATH`. With UID 12345 and GID 1000 it served `/health`, but the voice download answered 500, so the recipe proves UID 1000 only.

The recipe sets no environment variable. The compose file's `env_file` `.env` is optional, the repository has no example for it, and speaches reads its defaults from `speaches.config.Config`. A consumer that has no route to Hugging Face sets `HF_HUB_OFFLINE=1` in `env`. The recipe renders no resources, because the compose file sets none.

The readiness probe is the compose `healthcheck`, `curl --fail http://0.0.0.0:8000/health` every 30 seconds with a timeout of 10 seconds and 3 failures. The image carries `curl` and has no `HEALTHCHECK` of its own. `start_period` is dropped, and the recipe renders no liveness probe. The first probe can fail while uvicorn starts, so a pod is ready after at most one period.

- RCP-558: The `Source` line of `speaches` MUST name `compose.cpu.yaml` of speaches-ai/speaches at the commit of the release tag `v<version>` whose version the image's tag names, with the file's SHA-256, and `speaches` MUST run `ghcr.io/speaches-ai/speaches` with the tag `<version>-cpu`, pinned to its index. The README MUST name the SHA-256 of `compose.yaml` at that commit.

  Renovate moves tag and commit of the `Source` line and the image in one pull request (RCP-16), and the SHA-256 of the files by hand.

  - Test: `check lint`; CI `check` job, report line `compose`; `compose.yaml`: manual: review
  - Since: #212

- RCP-559: `speaches` MUST render the Deployment `speaches` with one replica and the strategy `Recreate`, the ClusterIP Service `speaches` on port 8000 and the readiness probe of the compose `healthcheck`, and no Role, binding or Secret.

  - Test: `check lint` (RCP-38); RCP-562
  - Since: #212

- RCP-560: `speaches` MUST run as UID, GID and `fsGroup` 1000 under `security_profile: restricted` (DEC-476), with each of the three set by `components.speaches.workload_security_context`.

  - Test: `check lint`; RCP-562
  - Since: #212

- RCP-561: `speaches` MUST render the claim `speaches-models`, `ReadWriteOnce` with `1Gi`, mount it at `/home/ubuntu/.cache/huggingface` and create `hub` in it with the init container `hub` (DEC-475). It MUST set no environment variable, and it MUST NOT set `HF_HUB_OFFLINE`.

  - Test: `check lint`; RCP-562
  - Since: #212

- RCP-562: The `tests/smoke` of `speaches` MUST require no Pod Security warning from a server-side dry run of the label `pod-security.kubernetes.io/enforce: restricted` on its namespace. From a pod of the speaches image and through the cluster IP of the Service `speaches` on port 8000, it MUST get `/health` and list the built-in model `silero_vad_v5` from `/v1/models`. It MUST copy the files of the voice `speaches-ai/piper-en_US-amy-low` at a pinned revision, checked against their SHA-256, into the claim in the layout of the Hugging Face cache, list the voice, synthesize a text with it as WAV and check the RIFF header and a size. Once the pod was deleted and its successor is ready, it MUST list the voice again and synthesize again. `tests/target.yml` MUST set `HF_HUB_OFFLINE` to `1`.

  The image carries `curl`, so the test needs no other image. The cluster IP needs no name lookup. speaches downloads a voice from huggingface.co in its own process, and the first `deploys` run on a workstation failed there with `certificate verify failed: Hostname mismatch`. A pod looks the name up through the search domains of its node first, and a wildcard record on one of them answered. The test therefore copies the files as a cluster without a route to Hugging Face needs it, which also exercises `HF_HUB_OFFLINE=1`: speaches answers a download request with 500 then. The model card `README.md` belongs to the copy, because speaches lists a repository only when its cache has the card. After the restart the voice comes only from the claim.

  The runner downloads the three files with `curl --fail --retry 6`. curl counts an HTTP 504 among the transient errors it tries again, also with `--fail` (curl(1), `--retry`). In run 51321200196 huggingface.co answered 504 to the first attempt and to the three retries the test had then, within 7 seconds. Six retries wait 63 seconds in total. A local server that answered 504 twice and then 200 got three requests from curl 8.24.0 with these options, and curl exited 0.

  - Test: CI `check` job, report line `smoke`
  - Since: #212

- AC-532 (RCP-558 to RCP-562): `check speaches --level deploys` passes in CI on each Kubernetes minor, and its smoke test synthesizes speech again after the restart.

Not proven: a voice download through speaches' own API on the cluster, which a probe under Docker did prove, Whisper models and speech to text, Kokoro voices, the realtime API, the web UI in a browser, a UID other than 1000, `API_KEY`, a route or Ingress in front of the Service, and GPUs.

## Implementation inventory

| Value | Setting |
|---|---|
| speaches | `compose.cpu.yaml` of speaches v0.9.0-rc.3 at `24f209c` with `compose.yaml` (DEC-473), image `0.9.0-rc.3-cpu` as the file builds it, not `latest-cpu` (DEC-474), Deployment with the claim `speaches-models` at `/home/ubuntu/.cache/huggingface` and the init container `hub` (DEC-475), UID 1000 under `restricted` (DEC-476), no environment variable, `kubernetes` generator 1.18.0, level `deploys` (RCP-558 to RCP-562) |
