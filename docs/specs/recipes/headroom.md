# Headroom

Covers: the recipe `headroom`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [recipe-format.md](../recipe-format.md): RCP-40, RCP-262
- [security.md](../security.md): RCP-19
- [sources.md](../sources.md): RCP-23

Headroom is a proxy that compresses the tool outputs, logs and files of an
LLM request before they reach the model. A client sends its OpenAI or
Anthropic request to Headroom, which forwards it compressed. A caller that
only wants the compression posts a message list to `/v1/compress` and gets
the shorter list back. headroomlabs-ai/headroom is Apache-2.0 and builds
the image `ghcr.io/headroomlabs-ai/headroom`. Release v0.43.1 of
2026-11-05 was not the newest on 2026-12-03: v0.44.0 followed on
2026-11-10 and v0.45.0 on 2026-11-22. The recipe starts on v0.43.1, the
release its first user runs. Its tag `0.43.1-nonroot` is an index for
linux/amd64 and linux/arm64,
`sha256:fba3d548b636511891265f0c5e5d1d901b82bdd07c913c571bcbc6f2245776b2`.
The image's label `org.opencontainers.image.revision` is
`2d3ee51846435ef5b320eea4806af14e602b0d8c`, the commit of the tag
`v0.43.1`.

DEC-477: `headroom` is a designed recipe on
`ghcr.io/headroomlabs-ai/headroom:0.43.1-nonroot` ([Designed recipes](../sources.md#designed-recipes)). The
project ships no chart and no Kustomize base. Its `docker-compose.yml`
builds the proxy from the repository's Dockerfile without a published
`image` and adds Qdrant and Neo4j for the memory feature. Its
`docker/docker-compose.native.yml` bind-mounts `~/.headroom`, `~/.claude`,
`~/.codex` and `~/.gemini` of the host. Compose sources stop on both. The
recipe takes its workload from the Dockerfile and `wiki/proxy.md` of
v0.43.1: the entrypoint `headroom proxy`, port 8787, the `HEALTHCHECK` on
`/readyz` and the user `nonroot` with UID 1000 of the `-nonroot` tag.

The Deployment `headroom` runs the proxy with `--host 0.0.0.0 --port 8787`
in one replica, behind the ClusterIP Service `headroom` on port 8787. The
strategy is `Recreate`, because the claim is `ReadWriteOnce` and a second
pod on another node could not mount it while the first one runs. The
readiness probe gets `/readyz`, the path of the image's `HEALTHCHECK`.
`/readyz` and `/health` need no token (`headroom/proxy/server.py`), so the
kubelet's probe passes. The recipe renders no liveness probe. The pod runs as UID,
GID and `fsGroup` 1000 under `security_profile: restricted`. The image
names its user, so `runAsUser` supplies the numeric UID that
`runAsNonRoot` needs. `fsGroup` lets another UID write to the claim, which
the target sets with `components.headroom.workload_security_context`.

The image declares `/home/nonroot/.headroom` as a volume, where Headroom
keeps its savings history, statistics and logs. The recipe mounts a
`medium: Memory` `emptyDir` there, so nothing derived from a prompt
reaches a disk and the state is gone with the pod.

DEC-478: `headroom` requires `applications.headroom.proxy_token` and sets
it as `HEADROOM_PROXY_TOKEN` through the Secret `headroom`. With
`--host 0.0.0.0` and no token, Headroom refuses to start unless
`HEADROOM_ALLOW_UNAUTHENTICATED_BIND=1` acknowledges that the runtime
restricts who reaches the port (`headroom/proxy/bind_policy.py`). In a
cluster every pod that can reach the Service would be such a caller, so
the recipe asks for the token and leaves it unset. A caller presents it as
the header `x-headroom-proxy-token`. The acknowledgement variable was
considered. It would leave the proxy open to every pod in the cluster
unless a NetworkPolicy closed it.

DEC-479: `headroom` leaves model fetching out. It renders no Job and no
option class, and the recipe has no equivalent of the compose profile
`headroom-fetch`. Headroom downloads its models itself when it starts. The
Kompress model comes from Hugging Face in the background after the start,
into `HF_HOME`, and the tokenizer from tiktoken's mirror at the first
request, into `TIKTOKEN_CACHE_DIR`. The recipe sets both below `/data` and
mounts the claim `headroom-models`, `ReadWriteOnce` with `1Gi`, there. On
2026-12-03 with docker as UID 1000 and an empty volume, `/data/hf` held
264 MB 30 seconds after the start, while `/readyz` already answered 200.
`/data/tiktoken` held 3.5 MB after the first `/v1/compress` request and
did not exist before it. A deployment without network access runs the
recipe once with network access, which fills the claim, and then sets the
offline variables and mounts the claim read-only (README). The same
volume mounted read-only on a container without a network started, answered
`/readyz` with 200 and compressed a request. A Job that fills the claim was
considered, as in the compose file's `headroom-fetch`. It would need the
claim read-write while the Deployment mounts it, which `ReadWriteOnce`
allows on one node only, and it would run the same download the proxy
already does. Copying the files into the claim from outside is possible
too and needs nothing from the recipe.

DEC-480: `headroom` sets none of Headroom's offline variables, so its
defaults are upstream's. The image's startup log of 2026-12-03 reports the
anonymous upload beacon and the subscription tracking as enabled and local
telemetry as off. `/readyz` probes `https://api.anthropic.com` with a HEAD
request, at most every 30 seconds (`headroom/proxy/server.py`). A container
without network access answered it with 503 and `upstream` unhealthy, also
with `HEADROOM_OFFLINE=1`, until `HEADROOM_SKIP_UPSTREAM_CHECK=1` skipped the
probe. `HEADROOM_OFFLINE` also turned the beacon off, but the log still
reported the subscription tracking as enabled, so an offline deployment
sets `HEADROOM_NO_SUBSCRIPTION_TRACKING` too. The README lists the set.
Offline defaults were considered. A first start could then not fetch its
models (DEC-479), and a reader who knows the project's documentation would
find other defaults than its own. The recipe also leaves
`HEADROOM_COMPRESS_ALLOW_REMOTE` unset. Without it `/v1/compress` answers
404 to every caller outside the pod (`wiki/proxy.md`), so a caller in
another pod needs the variable, which the README names.

- RCP-563: `headroom` MUST run the image of its `Source` line with the
  arguments `--host 0.0.0.0 --port 8787` as the Deployment `headroom` with
  one replica and the strategy `Recreate`, as UID, GID and `fsGroup` 1000
  under `security_profile: restricted` (DEC-477), with the ClusterIP
  Service `headroom` on port 8787 and the readiness probe on `/readyz`.

  - Test: `check lint` (RCP-23); RCP-566
  - Since: #213

- RCP-564: `headroom` MUST set `HEADROOM_PROXY_TOKEN` from the Secret
  `headroom`, whose value is `applications.headroom.proxy_token`, and
  MUST leave the parameter unset (DEC-478).

  The compile stops with `Interpolation key ... not found` until the target
  sets it, as a ref (RCP-19, RCP-40).

  - Test: `check lint` (RCP-262); RCP-566
  - Since: #213

- RCP-565: `headroom` MUST mount the claim `headroom-models` at `/data`
  with `HF_HOME` at `/data/hf` and `TIKTOKEN_CACHE_DIR` at `/data/tiktoken`,
  and a `medium: Memory` `emptyDir` at `/home/nonroot/.headroom`. It MUST
  set none of the variables `HEADROOM_OFFLINE`, `HEADROOM_TELEMETRY`,
  `HEADROOM_UPDATE_CHECK`, `HEADROOM_SKIP_UPSTREAM_CHECK`,
  `HEADROOM_NO_SUBSCRIPTION_TRACKING` and `HEADROOM_COMPRESS_ALLOW_REMOTE`
  (DEC-479, DEC-480).

  - Test: `check lint` (RCP-23); RCP-566
  - Since: #213

- RCP-566: The `tests/smoke` of `headroom` MUST require no Pod Security
  warning from a server-side dry run of the label
  `pod-security.kubernetes.io/enforce: restricted` on its namespace. From a
  pod of the headroom image and through the cluster IP of the Service
  `headroom` on port 8787, it MUST get `/readyz` with `ready` true, get 401
  from `/v1/compress` without the token and with a wrong one, and compress
  a request with the token of `tests/target.yml`. It MUST find the Kompress
  model below `/data/hf` and the tokenizer below `/data/tiktoken` on the
  claim, and `/home/nonroot/.headroom` on a `tmpfs`. Once the pod was
  replaced and its successor is ready, it MUST find the tokenizer again
  before it sent a request, and compress a request again.

  `tests/target.yml` sets `HEADROOM_COMPRESS_ALLOW_REMOTE`, because the
  test pod is outside the proxy's pod. The image carries `curl`, so the test
  needs no other image. Headroom writes the tokenizer at its first request
  only (DEC-479), so the file after the replacement comes from the claim
  and not from a fresh download.

  - Test: CI `check` job, report line `smoke`
  - Since: #213

- RCP-567: The README of `headroom` MUST name the settings an offline
  deployment adds (DEC-480), how a target sets the UID and `fsGroup`, how it
  mounts the claim read-only, and how the claim is filled before the proxy
  runs offline (DEC-479).

  - Test: manual: review
  - Since: #213

- AC-533 (RCP-563 to RCP-567): `check headroom --level deploys` passes in
  CI on each Kubernetes minor, and its smoke test finds the tokenizer after
  the pod was replaced. `tests/target.yml` without
  `applications.headroom.proxy_token` stops the compile with
  `Interpolation key` and that key.

Not proven in CI: the offline start, which I ran with docker only, a client
that sends a request through the proxy to a model provider, the other
`headroom proxy` backends and the memory feature with Qdrant and Neo4j, and
a Service reached from another namespace.

## Implementation inventory

| Value | Setting |
|---|---|
| headroom | `ghcr.io/headroomlabs-ai/headroom` 0.43.1-nonroot, designed on the image (DEC-477), UID 1000 under `restricted`, token from `applications.headroom.proxy_token` (DEC-478), models fetched by Headroom itself into the claim `headroom-models`, no Job (DEC-479), upstream's defaults, offline settings in the README (DEC-480), state in a memory `emptyDir`, `kubernetes` generator 1.18.0, level `deploys` (RCP-563 to RCP-567) |
