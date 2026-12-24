# Memcached

Covers: the recipe `memcached`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [included-recipes.md](../included-recipes.md): DEC-13
- [renovate.md](../renovate.md): RCP-16
- [sources.md](../sources.md): DEC-10, DEC-11
- [umami.md](umami.md): DEC-122
- [wordpress.md](wordpress.md): DEC-110

memcached is an in-memory key-value cache. Clients store and read values
over TCP port 11211 in its text or binary protocol, and a value lives only
as long as the server's memory holds it. Bitnami's `memcached` chart was a
common way to run it on Kubernetes.

Bitnami's chart 8.8.7, the newest in
`oci://registry-1.docker.io/bitnamicharts/memcached` on 2026-11-05, runs
memcached 1.6.45 in Bitnami's image `bitnami/memcached:latest`. `helm
pull` printed the chart's digest
`sha256:a5b77e13f77f5aefba1e3a18951a55ec3fda68f8f70676edd26cf4a83d7a6be8`.
With its defaults, `architecture: standalone`, it renders five objects. The
Deployment `memcached` runs one replica as UID 1001 with a read-only root
filesystem. Its readiness probe connects to port 11211 every 5 seconds,
and its liveness probe runs `pgrep memcached` every 10 seconds. Its
resources are the preset `nano`: requests of 100m CPU, 128Mi memory and
50Mi ephemeral storage, and limits of 150m CPU, 192Mi memory and 2Gi
ephemeral storage. The Service `memcached` of type `ClusterIP` exposes
the port `memcache`, 11211, with `publishNotReadyAddresses: true`. The
ServiceAccount `memcached` mounts no token. The NetworkPolicy `memcached`
admits port 11211 from every source and allows all egress. The
PodDisruptionBudget `memcached` sets `maxUnavailable: 1`. Authentication,
TLS, persistence and the metrics exporter are off. The architecture
`high-availability` renders a StatefulSet in place of the Deployment.

The memcached project publishes no chart, no Kustomize base and no image.
memcached/memcached, BSD-3-Clause, carries `docker-compose.yml`. Its five
services build test images from the Dockerfiles in `devtools/`, one per
Linux distribution, which run `make test`. Docker Hub's namespace
`memcached` held no repository on 2026-11-05. The Docker Official Image
`memcached` downloads each release from memcached.org, checks the SHA-1
that its Dockerfile pins, and runs the test suite during the build.
docker-library/memcached, BSD-3-Clause, holds the Dockerfiles, and
`library/memcached` in docker-library/official-images names Tianon Gravi
and Joseph Ferguson of docker-library as maintainers, as for `wordpress`
([WordPress](wordpress.md)).

DEC-150: `memcached` is a designed recipe on `docker.io/library/memcached`
(DEC-11). DEC-11 names the project's image, and memcached publishes none,
so the Docker Official Image takes its place, as for `wordpress`
(DEC-110). The compose file was considered as the source (DEC-10). Its
services run the test suite and no server, and Compose sources stop on a
`build` without a published `image`. Bitnami's chart is a third-party
chart, which DEC-11 rules out.

memcached 1.6.45, tagged on 2026-07-10, was the newest release of
memcached/memcached on 2026-11-05. On 2026-11-13 Docker Hub's tag
`1.6.45`, also `1.6`, `1` and `latest`, was the index
`sha256:a395a1bcf5e0e2b0fa4a0142e12b4e24a2320ba4b7c6ffa8655a1a86e8f29dee`
for amd64, arm/v5, arm/v7, arm64/v8, 386, ppc64le, riscv64 and s390x,
built on 2026-11-05 from docker-library/memcached at
`53ac0ecb0bf88b471a0110f8996ce791baf1a667` on Debian 13. The recipe runs
this default variant. The variant `1.6.45-alpine` builds the same release
on Alpine Linux, and the recipe has no reason to leave the default.
Docker Hub listed 306 tags of `library/memcached` on 2026-11-05, so
Renovate gets release timestamps for the image, and RCP-16 applies
without a package rule.

DEC-151: `memcached` renders the chart's default architecture as two
objects, the Deployment `memcached` with one replica and the Service
`memcached` of type `ClusterIP` with the port `memcache`, 11211. The
chart's other three objects change nothing about how memcached is
reached, so the recipe leaves them out. The NetworkPolicy admits from
every source the only port memcached listens on. The PodDisruptionBudget
allows every eviction, since `maxUnavailable: 1` of one replica is the
whole Deployment. The ServiceAccount is bound to no role. The generator
sets `automountServiceAccountToken: false` on the pod, so the pod runs as
`default` without a token, as the chart's pod runs without one. The
Deployment also leaves out the chart's preferred pod anti-affinity, which
has no second replica to spread. The Service leaves out
`publishNotReadyAddresses`, so the readiness probe of DEC-152 decides when
clients reach the pod. Rendering the three objects was considered. A
target that restricts its clients with a NetworkPolicy has to name them,
which the chart's policy does not. The architecture `high-availability` is
not the chart's default.

The recipe takes the requests and the memory limit of the preset `nano`.
memcached keeps at most 64 megabytes of items by default
(`--memory-limit`). On kind, 300 values of 500 kB filled that cache with
174 evictions, and memcached's resident memory was 70 MiB, below the
limit of 192Mi. The CPU limit is left out, as `mariadb` and `valkey` set
none. The ephemeral-storage request and limit are left out, because
memcached writes no file.

The image's `USER` is the name `memcache`, UID and GID 11211 in its
`/etc/passwd`. The kubelet verifies `runAsNonRoot` only for a numeric
user, so the recipe names the numbers under `security_profile:
restricted`, as `umami` does (DEC-122). `read_only_root_filesystem: true`
keeps the chart's read-only root filesystem. memcached writes no file
without extstore or a PID file, and on kind a write to `/` in the pod
failed with `Read-only file system` while memcached served.

DEC-152: `memcached` has one probe, a TCP readiness probe on the port
`memcache` at the generator's period of 10 seconds, timeout of 5 seconds
and 3 failures. The image has no `HEALTHCHECK`, and its documentation
names no check. A connection to port 11211 succeeds once memcached
listens, which is what the chart's readiness probe tests as well. The
chart's liveness probe cannot run in the pinned image, which has no
`pgrep`. The entrypoint `exec`s memcached, so memcached is the
container's PID 1, and the kubelet restarts the container when memcached
exits, without a probe. A TCP
liveness probe was considered. Every restart empties the cache, and a
probe that times out under load would restart a memcached that still
serves.

DEC-153: `memcached` configures no authentication and no TLS, the chart's
defaults. Every client that reaches the Service reads and writes every
key, and the Service is `ClusterIP`. Clients of a release of the chart
with its defaults connect the same way. SASL, which the image is built
with, was considered. memcached 1.6.45 refuses the text protocol with
`-S` (`ERROR: You cannot allow the ASCII protocol while using SASL.`),
so clients of the text protocol would stop working, and SASL needs a
password database in the pod. `memcached -h` marks the authentication of
the text protocol, `--auth-file`, as experimental. TLS (`--enable-ssl`)
was considered too. It needs a certificate, which would add cert-manager
as a prerequisite (DEC-13).

- RCP-230: `memcached` MUST run `docker.io/library/memcached` pinned to
  its index as the Deployment `memcached` with one replica, as UID and GID
  11211 under `security_profile: restricted` with a read-only root
  filesystem, behind the Service `memcached` of type `ClusterIP` with the
  port `memcache`, 11211. It MUST render no other object.

  - Test: `check lint`; CI `check` job, report lines `image` and `smoke`;
    manual: the compile of `tests/target.yml` writes
    `memcached-deploy.yml` and `memcached-svc.yml` only
  - Since: #94

- RCP-231: `memcached` MUST have the readiness probe of DEC-152 and no
  liveness or startup probe.

  - Test: manual: review; CI `check` job, which waits for the rollout
  - Since: #94

- RCP-232: The `tests/smoke` of `memcached` MUST, through the Service
  `memcached` on port 11211 in the text protocol, store a value on one
  connection and read it on a second, and require that `stats` reports the
  version of the image tag as `STAT version`. It MUST require no Pod
  Security warning from a server-side dry run of the label
  `pod-security.kubernetes.io/enforce: restricted` on its namespace.

  The image has no `nc`, so bash's `/dev/tcp` in the memcached pod is the
  client, as `mariadb` connects from its own pod. `quit` makes memcached
  close the connection. The value read on the second connection comes
  from the server. The tag is read from the Deployment, so the test
  follows a new image. On kind the test failed with the Service's
  selector on no pod, with the tag `1.6.44` on the digest of `1.6.45`, and
  with a pod running as root in the namespace.

  - Test: CI `check` job, report line `smoke`
  - Since: #94

- AC-140 (RCP-230 to RCP-232): `check memcached --level deploys` passes in
  CI on each Kubernetes minor, and its smoke test reads the value on a
  second connection through the Service.

## Implementation inventory

| Value | Setting |
|---|---|
| memcached | `docker.io/library/memcached` 1.6.45 on Debian 13 (DEC-150), Bitnami's default architecture without its NetworkPolicy, PodDisruptionBudget and ServiceAccount (DEC-151), TCP readiness without liveness (DEC-152), no authentication and no TLS (DEC-153), UID 11211 under `restricted` with a read-only root filesystem, `kubernetes` generator 1.18.0, level `deploys` (RCP-230 to RCP-232) |
