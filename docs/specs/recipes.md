# Recipes

This spec moves to one file per topic and one per recipe, in several pull requests.
What is below the table has not moved yet. [README.md](README.md) is the index, and
`grep -rn 'RCP-23' docs/specs` finds an ID.

| Section | File |
|---|---|
| Problem | [overview.md](overview.md) |
| Layout | [recipe-format.md](recipe-format.md) |
| Writing a recipe | [recipe-format.md](recipe-format.md) |
| Required parameters and backends | [recipe-format.md](recipe-format.md) |
| Proof | [proof.md](proof.md), [sources.md](sources.md), [renovate.md](renovate.md), [ci.md](ci.md) |
| Compose sources | [sources.md](sources.md) |
| Release manifests | [sources.md](sources.md), [rabbitmq.md](recipes/rabbitmq.md) |
| Designed recipes | [sources.md](sources.md), [mysql.md](recipes/mysql.md), [mongodb.md](recipes/mongodb.md), [powerdns.md](recipes/powerdns.md) |
| Recipes from kadet-hub/examples | [sources.md](sources.md), [powerdns.md](recipes/powerdns.md) |
| Included recipes | [included-recipes.md](included-recipes.md), [ci.md](ci.md) |
| A recipe without a section below | `recipes/<recipe>.md`, exceptions in [README.md](README.md) |
| Migration | [migration.md](migration.md) |
| Recipe requests | [overview.md](overview.md) |
| Contributing | [overview.md](overview.md) |
| Distribution | [distribution.md](distribution.md), [renovate.md](renovate.md), [recipe-format.md](recipe-format.md), [proof.md](proof.md) |
| Security | [security.md](security.md), [ci.md](ci.md), [renovate.md](renovate.md), [overview.md](overview.md), [distribution.md](distribution.md) |

## Miniflux

`miniflux` is the first compose recipe (Compose sources). It maps
`contrib/docker-compose/basic.yml` of miniflux/v2 at
`238c5614e584ebc87894e7d9f10bc91373a0b2c2`, the commit of the tag 2.3.4.
The file's health check of the service `miniflux` is commented out, so
version 1.0.0 rendered no probe for miniflux. Its pod was ready as soon as
the container ran.

At a start, miniflux pings PostgreSQL, runs its migrations with
`RUN_MIGRATIONS=1`, creates the admin account with `CREATE_ADMIN=1`, and
only then listens on port 8080. While the database does not answer, it
exits with status 1 and the kubelet restarts it (`internal/cli/cli.go`).
`rollout status` therefore returned while miniflux did not listen. In the
compose example of kadet-hub/examples#147 and in the job
`check miniflux --level deploys on 1.37` of #101, `kubectl port-forward`
in `tests/smoke` reached the pod in that state, got `connection refused`
and ended.

`/healthcheck` answers `OK` with status 200 once miniflux reaches its
database, and 503 while it does not (`internal/http/server/healthcheck.go`).
The commented check of the compose file, `miniflux -healthcheck auto`,
requests that path on the first address of `LISTEN_ADDR`, below the path
of `BASE_URL`, and fails after 3 seconds without an answer
(`internal/cli/health_check.go`). The Docker page of the Miniflux
documentation offers the same check for a compose file.

DEC-200: `miniflux` has one probe, a readiness probe that runs
`/usr/bin/miniflux -healthcheck auto` in the container, every 30 seconds
with a timeout of 30 seconds and 3 failures. It is the check that the
compose file comments out, mapped as Compose sources map a
`healthcheck`, with the compose defaults for interval, timeout and
retries, since the check sets none. The pod becomes ready once miniflux
has migrated its database and answers, so `rollout status` waits for both.
The check follows `LISTEN_ADDR` and `BASE_URL` of the container. An HTTP
probe on `/healthcheck` was considered. It would make the same request from
the kubelet without a second process, but a target that sets `BASE_URL`
with a path would have to move the probe as well. The compose component of
kadet-hub/examples#147, which turns the recipe's probes back into compose
health checks, takes only command probes. `/readiness` answers like
`/healthcheck` at the root regardless of `BASE_URL`, and the API
documentation names it for Kubernetes, but no compose file uses it. A
liveness probe on the check would restart miniflux whenever PostgreSQL
does not answer, and compose never restarts an unhealthy container.

DEC-201: `miniflux` keeps `RUN_MIGRATIONS=1` and `CREATE_ADMIN=1` on its
container. The README tells a target with more than one replica to start
with one, on an empty database and for an upgrade with new migrations.
miniflux 2.3.4 takes no lock for either. It reads the
schema version outside the transactions of its migrations
(`internal/database/database.go`), and it creates the admin account after
checking that it does not exist (`internal/cli/create_admin.go`). Several
pods that start on an empty database therefore run the same migrations or
create the same account. All but one fail, exit and restart, as the
multi-environment example of kadet-hub/examples#150 saw once or twice per
run. On kind 1.37, with the database ready before miniflux started, three
replicas started at once restarted in 5 of 5 runs. Two of the three pods
restarted each time, 12 restarts in all, each after a migration failed
with `duplicate key value` or `already exists`, and all three pods became
ready. One replica that was scaled to three once its pod was ready
restarted in none of 5 runs. The Miniflux documentation names `miniflux
-migrate` or `RUN_MIGRATIONS=1` as the step before the start
(`content/docs/upgrade.md` of miniflux/website), and nothing for several
instances. A Job that runs `miniflux -migrate` was considered. Pods
without `RUN_MIGRATIONS` exit while the schema is behind
(`IsSchemaUpToDate`), so they would restart until the Job finished, and
the admin account would still race. Pods cannot wait for the Job without
access to the API, which a compose recipe does not get (RCP-38). A
StatefulSet, whose pods start one after another, was considered too. The
Deployment of every installed version would keep running next to it, and
miniflux keeps no state of its own.

- RCP-280: `miniflux` MUST have the readiness probe of DEC-200 on the
  container `miniflux`, and no liveness or startup probe.

  - Test: RCP-281; CI `check` job, which waits for the rollout before
    `tests/smoke`
  - Since: #107

- RCP-281: Before its first request, the `tests/smoke` of `miniflux` MUST
  fail when the Deployment `miniflux` has no readiness probe that runs
  `/usr/bin/miniflux -healthcheck auto`.

  Without the probe the rest of the test passes whenever miniflux listens
  by the time it connects, so the race shows only in some runs. On kind
  1.37 with both images pulled, ten fresh namespaces per variant went
  through what `check` does after the apply: `rollout status` of
  `miniflux-db` and `miniflux`, then `tests/smoke` of version 1.0.0.
  Without the probe, `miniflux -healthcheck auto` in the pod failed right
  after the rollouts in 10 of 10 runs, and the smoke test failed in 1 with
  `connection refused`. With the probe the check passed in 10 of 10 runs,
  and so did the smoke test. The rollouts took 45 to 73 seconds with the
  probe and 15 to 43 seconds without it, because the probe runs every 30
  seconds.

  - Test: manual (#107): `tests/smoke` against miniflux 1.0.0 on kind fails at
    the probe; CI `check` job
  - Since: #107

The compose file checks the service `db` with `pg_isready -U miniflux`,
which asks over the Unix socket. On its first start the postgres image's
entrypoint initialises the data directory with a temporary server that
listens on the socket alone (`listen_addresses=''` in
`docker_temp_server_start` of `docker-entrypoint.sh`), stops it, and then
starts the server that listens on port 5432. A pod of the image the
recipe pins, `postgres:18.6`, on kind 1.37 ran both checks every 50
milliseconds from the container's start. The socket check answered 0,
accepting connections, for about 0.27 seconds while the temporary server
ran, then 1 and 2 until the server listened on TCP, and 0 again from
there. `pg_isready -h 127.0.0.1` answered 2, no response, until the server
listened on TCP. `docker run` of the same image gave the same sequence.

DEC-334: The readiness probe of `miniflux-db` runs `pg_isready -h
127.0.0.1 -U <user>`. A probe that lands in the temporary server's window
marks the pod ready, the Service `miniflux-db` gets an endpoint, and
miniflux, which connects over TCP, can reach the port before the server
listens, exit and restart. Over TCP the probe passes only once miniflux
can connect. With the compose period of 10 seconds a probe lands in a
window of about 0.27 seconds rarely. The single replica of the target
`dev` restarted in none of the 34 passing runs of the job `multi-env` in
kadet-hub/examples on 2026-11-07, but nothing bounds the window. Keeping the compose file's check as it is
was considered, as the table maps it. The host is one argument and changes
nothing once the server runs.

- RCP-408: The readiness probe of `miniflux-db` MUST run `pg_isready -h
  127.0.0.1 -U <database user>`, and `tests/smoke` MUST fail before its
  first request when the StatefulSet's probe runs another command.

  - Test: `tests/smoke` in the CI `check` job; manual: the probe loop on
    kind above
  - Since: #141

## Gitea

Gitea is a self-hosted Git service with a web UI and an API. `gitea`
deploys it from the chart `gitea` 12.7.0 of gitea/helm-gitea, MIT, which
the project publishes in the HTTP repository `https://dl.gitea.com/charts/`
and at `oci://docker.gitea.com/charts/gitea`. Both serve the same archive,
and the `Source` line takes the OCI form, as for semaphore. 12.7.0 was the
newest release on 2026-11-03. The chart's `main` has moved on with breaking
changes, such as CloudNativePG in place of its PostgreSQL HA subchart, that
no release carries yet.

The chart's `appVersion` is Gitea 1.27.0. `tests/values.yaml` sets the
image tag `28.3.0`, so the chart renders
`docker.gitea.com/gitea:28.3.0-rootless`, built for amd64, arm64 and
riscv64 (DEC-37). The image does not follow the chart's version, so
Renovate moves it on its own (RCP-16), together with the chart's label
`version: "28.3.0"`. That label is not one of the identifying labels of
RCP-9, so the recipe renders it on every object the chart puts it on, from
`applications.gitea.labels`. On the pod template it becomes part of the
Services' selectors, which select the same pods as the chart's (RCP-10).

The chart's subcharts are Bitnami's PostgreSQL, PostgreSQL HA, Valkey and
Valkey Cluster. `tests/values.yaml` switches PostgreSQL HA and Valkey
Cluster off, the two on by default. The database is the included recipe
`postgresql` (DEC-4, DEC-12). `gitea.config.database` points Gitea at
`postgresql-cluster-rw`, the database `app` and `SSL_MODE=require`, which
encrypts the connection without verifying the server's certificate.
`gitea.additionalConfigFromEnvs` takes the user and the password from the
Secret `postgresql-cluster-app`, as the chart's README shows for a database
password. The recipe reads these names from
`applications.postgresql` (RCP-60). Cache, sessions and queues are the
included recipe `valkey` (DEC-36).

The chart configures Gitea in the init container `init-app-ini`. It writes
`app.ini` on the claim `gitea-shared-storage` on every start, from the
Secret `gitea-inline-config`, which holds `gitea.config` one section per
key, and then from the `GITEA__<SECTION>__<KEY>` variables of its
environment, which win. The init container `configure-gitea` then migrates
the database and creates the admin account. The scripts both run come from
the Secrets `gitea` and `gitea-init`, which the recipe renders with the
chart's text (RCP-42). The pod template carries the chart's
`checksum/config` of these Secrets, written as `tests/values.yaml` renders
it.

The chart writes `SECRET_KEY` and `INTERNAL_TOKEN` from
`gitea.config.security` into `gitea-inline-config`. Without them
`init-app-ini` generates both, as it generates `JWT_SECRET` of `[oauth2]`
and `LFS_JWT_SECRET` of `[server]`. It keeps whatever an existing `app.ini`
holds for these four. The recipe takes the first two from parameters
(RCP-90). The admin account comes from the Secret
`gitea-admin` that `gitea.admin.existingSecret` names (DEC-38).

The chart renders the Services `gitea-http` on port 3000 and `gitea-ssh` on
port 22, both headless and of type `ClusterIP`. The recipe keeps both.
Gitea's built-in SSH server listens on 2222 in the rootless image. The
chart's `ROOT_URL` is `http://git.example.com`, from the default host of
its Ingress, also with the Ingress off. A target sets the address users
reach Gitea at as `GITEA__SERVER__ROOT_URL` and its neighbours in the
environment of `init-app-ini`.

The `kubernetes` generator renders a `securityContext` on every container,
`{}` where the inventory sets none, which `check` does not accept on init
containers (RCP-12). `tests/values.yaml` sets the chart's
`containerSecurityContext` to `runAsNonRoot: true`, which the chart puts on
all four containers, as semaphore does with its `podSecurityContext`. The
image runs as UID 1000.

The chart 12.7.0 renders no Actions runner. act_runner, which needs Docker
in Docker, has moved to the chart gitea/helm-actions, and the recipe
renders none. The chart's Ingress, Gateway API routes, OpenShift Route,
LDAP and OAuth sources, GPG signing and metrics are off by default and not
part of the recipe. Its Helm test `gitea-test-connection` is left out
(RCP-25).

DEC-36: `gitea` puts Gitea's cache, sessions and queues on the included
recipe `valkey`. The chart has no value for an external Redis. It sets
`[cache]`, `[session]` and `[queue]` to Redis only for its own Valkey
subcharts, and otherwise to Gitea's defaults: memory for cache and
sessions and a LevelDB queue on the claim. Its README advises against
these defaults in production, because the one pod holds cache and
sessions in its memory. `tests/values.yaml` sets the adapters to `redis`
in `gitea.config`, and `gitea.additionalConfigFromEnvs` gives each its URL
`redis://:$(VALKEY_PASSWORD)@valkey:6379/0` with the chart's pool options.
The kubelet puts in the password from `valkey-auth`, the Secret the
included recipe renders, as `nextcloud` builds its `REDIS_URL`. The URL
carries the password unencoded, so the README asks for a password of
letters and digits. The defaults were considered. They need no second
service, but sessions end with every restart of the pod, and `valkey` is
proven already.

DEC-37: `gitea` runs Gitea 28.3.0 instead of the chart's 1.27.0. Gitea
publishes security fixes only for its most recent major release
(`SECURITY.md` of go-gitea/gitea v28.3.0), and 1.27.3 of 2026-08-29 is the
last 1.27 release. Advisories rated high that affect 1.27, such as
GHSA-9v6p-xpcp-7488 and GHSA-8hhh-mqpg-jpxc, are fixed in 28.3.0 and 28.1.0
only. 28.3.0, released on 2026-11-01, was the newest release on
2026-11-03. The chart's `main` moved to 28.0.0 by its `appVersion` alone,
without a change to its templates. 1.27.3, the newest release of the line
the chart was released for, was considered. It stays without the fixes of
28.

DEC-38: `gitea` renders the admin account's Secret `gitea-admin` from
`applications.gitea.admin`, and `tests/values.yaml` sets
`gitea.admin.existingSecret` to it. The chart has two ways to set the
account: `gitea.admin.username` and `.password`, which it writes as plain
values into the environment of `configure-gitea`, or a Secret the user
creates. With the first, a ref of the target would end up in the
Deployment. The chart renders no Secret for `existingSecret`, so
`tests/values.yaml` creates the same Secret through the chart's
`extraDeploy`, as a user would next to the chart. `check` then compares it
like the chart's own objects.

- RCP-90: `gitea` MUST take the admin account's login and password,
  `SECRET_KEY` and `INTERNAL_TOKEN` from
  `applications.gitea.admin.username`, `.admin.password`, `.secret_key` and
  `.internal_token`, and MUST leave them unset.

  The compile then stops with `Interpolation key ... not found` until the
  target sets each of them, as refs for all but the login (RCP-19). The
  parent's README names `applications.valkey.password` as well (RCP-51).
  `configure-gitea` sets the admin password on every start, the chart's
  default `gitea.admin.passwordMode: keepUpdated`. `init-app-ini` writes
  the key and the token only into a new `app.ini`, so a later change in
  the target does not reach Gitea. Gitea encrypts stored secrets, such as
  two-factor keys, with `SECRET_KEY`.

  - Test: CI `lint` job; manual: a compile of `tests/target.yml` without
    each of the four parameters stops with `Interpolation key` and its name
  - Since: #70

### Proof

`gitea` is at level `deploys`. `tests/target.yml` runs one PostgreSQL
instance and sets the values `tests/values.yaml` gives the chart.

- RCP-91: The `tests/smoke` of `gitea` MUST require that `/api/healthz`
  reports `pass` for `database:ping` and `cache:ping` through the endpoints
  of the Service `gitea-http` and that `/api/v1/version` reports the
  version of the image tag the Deployment runs. As the admin account it
  MUST create a repository through
  `POST /api/v1/user/repos`, clone it over HTTP through `gitea-http` from a
  pod of its own, push one commit, and read the commit and the file back
  through the API. Valkey MUST then hold keys.

  Gitea runs the two checks only with `INSTALL_LOCK` set, and the overall
  `pass` alone would also hold without them. The push runs Gitea's
  hooks, which call its internal API with `INTERNAL_TOKEN`. The test pod
  runs Gitea's image, which carries `git`. Nothing but Gitea writes into
  the test's Valkey, so a key there shows that Gitea uses it. On kind with
  1.36.4 the keys were two cache entries `git-last-commit:...` of the
  pushed commit and the hash `MacaronCache` next to them.

  - Test: CI `check` job, report line `smoke`
  - Since: #70

- AC-40 (RCP-90, RCP-91): `check gitea --level deploys` passes in CI on
  each Kubernetes minor, its report lists the objects of `postgresql` and
  `valkey` as included and `cnpg` as installed, and its smoke test reads
  back the commit it pushed. `tests/target.yml` without
  `applications.gitea.secret_key` stops the compile with
  `Interpolation key 'applications.gitea.secret_key' not found`.

## Navidrome

Navidrome is a music server. It scans the audio files in its music folder
into a SQLite database and streams them to its web UI and to clients of
the Subsonic API. Navidrome is GPL-3.0. Release v0.64.2 of 2026-09-24 was
the newest of navidrome/navidrome on 2026-11-05.

The project publishes no chart. navidrome/navidrome carries
`contrib/docker-compose/docker-compose.yml`, with Caddy and Traefik
variants next to it, and `contrib/k8s/manifest.yml`, a plain manifest
with a `hostPath` volume for the music and an Ingress for Traefik that is
no source type of DEC-9. `navidrome` takes the compose file at commit
`101145742f4762164202cb4858c9126258bdc463`, the tag v0.64.2, SHA-256
`ef8a611ca3cf06af8879253809632b7005ff47cb892018006bb3e290022f8958`. The
file runs `deluan/navidrome:latest`, which on 2026-11-05 was the same
index as `0.64.2`,
`sha256:38dc2727bfcfd5ede290f8ada114fc90368146f265ae4701ddddbcbe2a44ee52`,
for amd64, arm64, arm/v7, arm/v6, 386 and riscv64. The project pushes the
same index as `docker.io/navidrome/navidrome` and
`ghcr.io/navidrome/navidrome`, and the recipe keeps the name the compose
file uses.

The file's one service becomes the StatefulSet `navidrome`. The named
volume `navidrome_data` becomes the claim `data` at `/data`, where
Navidrome keeps its database, its cache and its settings. The published
port `4533:4533` becomes port 4533 of the Service `navidrome`. The service
sets no `healthcheck`, and the image has no `HEALTHCHECK`, so the recipe
renders no probe. `version: '3.6'`, which `docker compose config` drops as
obsolete, `container_name` and `restart` render nothing. The music mount
and `user: 1000:1000` are comments in the file.

DEC-215: `read_only: true` becomes `read_only_root_filesystem: true` of the
container and an `emptyDir` at `/tmp` (Compose sources). With the compose
file as it is, Navidrome 0.64.2 exits at its first start. SQLite needs a
temporary file for the migration
`20241024125533_fix_sort_tags_collation_and_index.sql`, and Docker leaves
`/tmp` of a read-only container read-only too. `docker run --read-only` of
the pinned image on an empty volume stopped with
`Failed to apply new migrations` and `disk I/O error: permission denied`,
as root and as UID 1000. With `--tmpfs /tmp` it started. On kind the recipe without the
`emptyDir` restarted on the same error, and with it the pod became ready. The `emptyDir` takes the place of the `tmpfs` that a
compose file would add. Dropping `read_only` was considered. The compose
file asks for a read-only root filesystem, and on kind the server ran with
writes to `/data` and `/tmp` alone. `SQLITE_TMPDIR=/data` was considered
too. It started, but it puts scratch files on the claim and sets a variable
that the project's files do not set.

DEC-216: `navidrome` mounts the claim `music` at `/music`, read-only, which
the compose file has only as the comment `#- "/mnt/music:/music:ro"`. The
image sets `ND_MUSICFOLDER=/music`. Without a volume at `/music`, nothing
could put files into the music folder under the read-only root filesystem.
A bind mount of a host path is a gap of Compose sources. The claim is
`ReadWriteOnce` with `1Gi`, as the claim `data`, and the README offers the
size as a setting. Navidrome's documentation asks for read access to the
music folder, so the mount is read-only, as in the comment. Files reach the
claim from a pod of the target's own that mounts it, as `tests/smoke`
writes its file. Leaving the music volume to the target was considered.
Every target would have to add one before Navidrome had anything to serve,
and the recipe could not be proven with a file to scan.

DEC-217: `navidrome` runs as UID and GID 1000 with `fsGroup` 1000 under
`security_profile: restricted`. The compose file has `user: 1000:1000` as a
comment, and the compose example of Navidrome's Docker documentation sets
it. The image has no `USER` and runs as root without it. Root was
considered. Pod Security `restricted` refuses it, and the server needs no
privilege: it listens on port 4533, and on kind it wrote only to its
volumes. On kind the pod passed the level `restricted`.

DEC-218: `navidrome` renders no admin account. The first visitor of the web
UI creates it, as with the compose file. Navidrome's
`POST /auth/createAdmin` creates the first user as an admin without a
login while no user exists, and answers 403 afterwards (`server/auth.go`
of v0.64.2).
Its other route below `/auth` is `login` (`server/server.go`), so Navidrome
has no self-registration. The setting `ND_DEVAUTOCREATEADMINPASSWORD`
creates the user `admin` with a given password when the database is new. It
was considered and rejected. Navidrome documents it only for its
development environment, and at its start it logs the password in plain
text with the warning `This should only be used for development purposes!!`
(`server/initial_setup.go`). The Service is `ClusterIP`, so until the
target exposes it only the cluster reaches the web UI, and the README asks
for the account before the exposure.

- RCP-295: The `Source` line of `navidrome` MUST name
  `contrib/docker-compose/docker-compose.yml` of navidrome/navidrome at
  the commit of the release tag that the image's tag names, with the
  file's SHA-256, and `navidrome` MUST run `docker.io/deluan/navidrome`
  with that tag, pinned to its index.

  - Test: `check lint`; CI `check` job, report line `compose`
  - Since: #115

- RCP-296: `navidrome` MUST run the StatefulSet `navidrome` with UID, GID
  and `fsGroup` 1000 and `security_profile: restricted` (DEC-217), a
  read-only root filesystem with an `emptyDir` at `/tmp` (DEC-215), the
  claim `data` at `/data` and the claim `music` read-only at `/music`
  (DEC-216).

  - Test: `check lint`; CI `check` job, report line `smoke`
  - Since: #115

- RCP-297: The `tests/smoke` of `navidrome` MUST require no Pod Security
  warning from a server-side dry run of the label
  `pod-security.kubernetes.io/enforce: restricted` on its namespace. From
  a pod of the Navidrome image that mounts the claim `music-navidrome-0`,
  it MUST write a FLAC file of three seconds of silence with tags that
  `ffmpeg` of the image generates. Through the Service `navidrome` on port
  4533 it MUST get `/ping`, get Subsonic error 40 from `/rest/ping` before
  any user exists, create the admin through `/auth/createAdmin` and get
  403 for a second one. As that admin it MUST get `ok` from `/rest/ping`,
  error 40 for a wrong password, start a scan with `/rest/startScan`, find
  the track by its title with `/rest/search3` with a duration of 3
  seconds, and download it byte for byte with `/rest/download`. Once the
  pod `navidrome-0` was deleted and its successor is ready, it MUST log in
  to the Subsonic API again and find the track.

  The image carries `curl` and `ffmpeg` with the filter `anullsrc` and the
  FLAC encoder, so the test needs no other image. The claim is
  `ReadWriteOnce`, and kind's one node lets both pods mount it. The user
  and the track after the restart come from the database on the claim
  `data`.

  - Test: CI `check` job, report line `smoke`
  - Since: #115

- RCP-298: Renovate MUST move the `Source` line and the image of
  `navidrome` in one pull request and MUST NOT need a release timestamp
  for the image.

  Docker Hub listed 3328 tags of `deluan/navidrome` on 2026-11-05, so
  Renovate gets no release timestamps for it, as for `wordpress`
  (RCP-184).

  - Test: manual: Renovate dry run
  - Since: #115

- AC-295 (RCP-295 to RCP-297): `check navidrome --level deploys` passes in
  CI on each Kubernetes minor, and its smoke test finds the track after the
  restart.

Not proven: a music library of real size and its scan time, transcoding
and streaming to a client, the web UI in a browser, an existing volume of
music mounted in place of the claim, and a route or Ingress in front of
the Service.

## Umami

Umami is web analytics without cookies. A tracker script on each website
sends page views and events to Umami's public endpoint `/api/send`, and
Umami keeps them in PostgreSQL, from where its web UI and API report
visitors and page views per website. The project publishes no chart.
umami-software/umami, MIT, carries `docker-compose.yml` with Umami and
PostgreSQL at the root of the repository and builds the image
`ghcr.io/umami-software/umami`. `umami` takes the file at commit
`559e3c607c23d2c72d9bd4f6481bda428255323c`, the tag of release v3.4.1 of
2026-10-23, the newest on 2026-11-05, SHA-256
`fb542a641c14fc2b1ff0d59558a197ed4f607b6608bf812afd20dad662ae0e8c`. The
file runs `ghcr.io/umami-software/umami:latest`, which on 2026-11-05 was
the same index as `3.4.1`, for amd64 and arm64. The image carries no
`org.opencontainers.image.revision` label. Its SLSA provenance names the
commit as `vcs:revision`.

umami-software/umami lists two advisories on 2026-11-05.
GHSA-8www-cffh-4q98 is fixed in 2.3.1. GHSA-3xx8-742v-m4mq, rated high,
names no fixed release: `/api/send` returned a token that the share
check accepted, which gave read access to a website's analytics. Commit
`8bc49a2` of 2026-06-02, before v3.2.0, made `parseShareToken` accept only
tokens of the type `share`, and v3.4.1 has that check (`src/lib/auth.ts`).

| Service | Recipe |
|---|---|
| `umami` | Deployment `umami`, Service `umami` on port 3000, Secret `umami` |
| `db`, `postgres:15-alpine` with the volume `umami-db-data` | the included recipe `postgresql` (DEC-20) |

The compose service `umami` mounts no volume, so it becomes a Deployment.
Its healthcheck runs `curl http://localhost:3000/api/heartbeat` in shell
form every 5 seconds with a timeout of 5 seconds and 5 retries, and
becomes the readiness probe with these values. Without `-f`, curl fails
only when nothing answers. Umami reaches the database through
`DATABASE_URL`, which the compose file sets to
`postgresql://umami:umami@db:5432/umami`. The recipe takes the key `uri`
of the Secret `<cluster>-app`, which the operator writes with the user,
the generated password, the read-write Service and the database of
`postgresql` (`pkg/specs/secrets.go` of CloudNativePG v1.30.1). The
database and its owner are `app`, the defaults of `postgresql`.

At every start the image runs `scripts/start-docker.sh`. It checks the
connection and the server version, applies the Prisma migrations, and
then replaces itself with `node server.js`. The first migration creates
the user `admin` with the password `umami`.

DEC-120: `umami` renders nothing for the compose key `init: true`
(Umami). The key makes Docker start an init process as PID 1 that passes
signals on and reaps orphaned processes. umami-software/umami added it in
2024 against zombie processes of the start script of the time, which ran
`npm-run-all` (commit `995458d`). Since commit `d13085f` of 2026-06-20 the
script ends with `exec node server.js`, so the server is PID 1 without the
key. On kind the pod ran one process, `next-server` as PID 1, and its
deletion took 2 seconds, so the server ends on `SIGTERM` before the grace
period of 30 seconds. `shareProcessNamespace`, which makes the pod's pause
process PID 1, was considered. The `kubernetes` generator had no key for
it before 1.15.0, so it would have been a gap of Compose sources and no
recipe.

DEC-121: `umami` has the init container `wait-for-database`, which runs
the umami image and waits until the Service `<cluster>-rw` of
`postgresql` accepts connections on port 5432 (Umami). The compose file
starts Umami once `db` is healthy (`depends_on` with
`condition: service_healthy`). CloudNativePG puts the primary into the
Service's endpoints once it is ready, and until then a connection is
refused. The start script exits with status 1 when the database does not
answer. On kind without the init container, Umami exited four times while
the Cluster bootstrapped, and the kubelet's back-off held the fifth start
until Umami was ready 65 seconds after the Cluster. The back-off doubles up
to five minutes. The image's busybox carries `nc`. Leaving the restarts to the
kubelet, as the `depends_on` row of Compose sources does, was considered.
It would delay Umami by up to five minutes after the database is ready,
on every start that finds the database down. A startup probe was
considered too. It cannot hold a container that exits on its own. An
image of its own for the wait, which that row rejects, is not needed.

DEC-122: `umami` runs as the image's user `nextjs`, UID 1001 and GID 65533
in its `/etc/passwd`, under `security_profile: restricted` (Umami). The
compose file sets no `user`, and the image's `USER` is the name `nextjs`.
The kubelet verifies `runAsNonRoot` only for a numeric user, so the recipe
names the numbers. `tests/smoke` checks that the pods pass the level
`restricted`.
`baseline` was considered. It would leave the capabilities and privilege
escalation that the server does not use.

DEC-123: `umami` requires `TWO_FACTOR_ENCRYPTION_KEY` as a parameter, like
`APP_SECRET` (Umami). The compose file sets both to placeholders. Umami
takes the key only as 64 hexadecimal digits and offers no two-factor
authentication without a valid one (`src/lib/two-factor/crypto.ts`), so
the placeholder leaves it off. The `environment` row of Compose sources
makes a credential a parameter that the recipe leaves unset. The key
encrypts each user's TOTP secret, so it has to stay the same once a user
enabled two-factor authentication. Leaving the key out was considered.
Two-factor authentication would then be unavailable until a target added
the variable itself.

DEC-124: `umami` renders no admin account and does not change the default
password (Umami). The first migration creates `admin` with the password
`umami`, as with the compose file, and the README asks the target to
change it before exposing the Service, in the web UI's profile or through
`POST /api/me/password`. A Job that changes the password from a parameter
was considered. It would need the old password, so it works only once,
and it adds a workload that the compose file does not have. The Service
is `ClusterIP`, so until the target exposes it only the cluster reaches
the login.

DEC-125: Umami connects to PostgreSQL without TLS, as the compose file's
URL does (Umami). The key `uri` sets no `sslmode`. CloudNativePG serves
TLS and accepts a connection without it, and on kind the server's
connections showed `ssl` false in `pg_stat_ssl`. `sslmode=require` was
considered. pg-connection-string 2.14, which node-postgres reads the URL
with in the image, treats `require` as `verify-full` unless the URL also
sets `uselibpqcompat=true`, and verifying needs the Cluster's CA from the
Secret `<cluster>-ca` in the pod.

- RCP-190: The `Source` line of `umami` MUST name `docker-compose.yml` of
  umami-software/umami at the commit of the release tag that the image's
  tag names, with the file's SHA-256.

  `check` fetches the file at that commit and fails on another SHA-256
  (RCP-23). The commit is the image's `vcs:revision`. Renovate moves the
  tag, the commit and the image in one pull request (RCP-16).

  - Test: `check lint`; CI `check` job, report line `compose`; manual:
    `gh api repos/umami-software/umami/git/ref/tags/<tag>`
  - Since: #91

- RCP-191: `umami` MUST include `recipes.postgresql` and set
  `DATABASE_URL` from the key `uri` of the Secret `<cluster>-app`. It MUST
  set `APP_SECRET` and `TWO_FACTOR_ENCRYPTION_KEY` from the Secret
  `umami`, whose values are `applications.umami.app_secret` and
  `.two_factor_encryption_key`, and MUST leave both parameters unset.

  The compile then stops with `Interpolation key ... not found` until the
  target sets each of them (RCP-19, RCP-40). `APP_SECRET` signs the login
  sessions and the tokens of `/api/send`. Without it Umami derives the
  secret from `DATABASE_URL` (`secret` in `src/lib/crypto.ts`).

  - Test: CI `check` job, report line `smoke`; manual: a compile of
    `tests/target.yml` without each of the two parameters stops with
    `Interpolation key` and its name
  - Since: #91

- RCP-192: `umami` MUST run as UID 1001 and GID 65533 under
  `security_profile: restricted` (DEC-122), with the init container of
  DEC-121, the readiness probe of the compose healthcheck and no liveness
  or startup probe.

  - Test: `check lint`; CI `check` job, report line `smoke`
  - Since: #91

- RCP-193: The `tests/smoke` of `umami` MUST require no Pod Security
  warning from a server-side dry run of the label
  `pod-security.kubernetes.io/enforce: restricted` on its namespace and
  no restart of the umami container. From a pod of the umami image and
  through the Service `umami` on port 3000 it MUST get `/api/heartbeat`,
  get 401 for a wrong password, log in as `admin` with `umami`, require
  `isConfigured` from `/api/2fa/status`, and create a website. It MUST
  send a page view to `/api/send` as the tracker script does, with a
  browser's `User-Agent`, and require one page view from
  `/api/websites/<id>/stats`. It MUST change the password through
  `/api/me/password` and log in with the new one. Once the umami pod was
  deleted and its successor is ready, it MUST read the page view again
  with the session of that login and get 401 for `umami`.

  Umami drops a request whose `User-Agent` the package `isbot` matches,
  such as curl's, and answers it with `{"beep":"boop"}`
  (`src/app/api/send/route.ts`). The page view comes back from
  PostgreSQL. The session is a token signed with `APP_SECRET`, so the new
  pod accepts it only when the secret comes from the Secret. A password
  change ends the sessions signed before it, so the test logs in again
  before the restart. The old pod is gone before its successor is ready,
  so no request after the restart reaches it. With
  `kubectl rollout restart`, which starts the successor first, a request
  right after the old pod was gone waited 133 seconds for a connection to
  the Service, on kind with 1.35 and in CI with 1.36. On kind with 1.37,
  ten requests after each of five deletions passed. With rollout
  restarts, the first request after the third one hung.

  - Test: CI `check` job, report line `smoke`
  - Since: #91

- AC-120 (RCP-190 to RCP-193): `check umami --level deploys` passes in CI
  on each Kubernetes minor, its report lists the objects of `postgresql`
  as included and `cnpg` as installed, and its smoke test reads the page
  view after the restart.

## Jitsi Meet

Jitsi Meet runs video meetings in the browser. Four services make it up:
web serves the web app with nginx and proxies BOSH and the XMPP WebSocket
to prosody, the XMPP server that carries the signalling. jicofo manages
each meeting and allocates it on jvb, the video bridge, which forwards the
participants' audio and video over UDP. jitsi/docker-jitsi-meet,
Apache-2.0, builds the images `ghcr.io/jitsi/web`, `prosody`, `jicofo` and
`jvb` under one tag per release and ships `docker-compose.yml` for the four.
The only Helm chart, jitsi-contrib/jitsi-helm, comes from an organization
that describes itself as community supported third-party packages, which
DEC-11 rejects as a source, so DEC-10 makes the compose file the source.
`jitsi-meet` takes it at commit `fca3e3a578a1bdd527c20b9d86a31cfc362d5426`,
the tag `stable-11248-3` of 2026-11-02, the newest release on 2026-11-05,
SHA-256 `e50de1a563bfeb005e7afd9b2defbeb298f21c8ea76ba0080724398191366a6e`.

web becomes the StatefulSet `jitsi-meet`, prosody the StatefulSet
`jitsi-meet-prosody`, jicofo and jvb the Deployments `jitsi-meet-jicofo`
and `jitsi-meet-jvb`, each with a Service of its name. The images of this
release run as the user `s6`, UID 1000, on a read-only root filesystem and
render their configuration into `/run` at each start, so the pods pass Pod
Security `baseline`. The compose file needs four mappings that RCP-37 did
not have.

DEC-306: The variables that `docker-compose.yml` uses without a default
take the values of `env.example`, the file the handbook copies to `.env`
before the first start. Without `.env`, `docker compose config` resolves
`CONFIG`, `HTTP_PORT` and `HTTPS_PORT` to empty strings, so web publishes
no host port and every volume source lies at the root of the host, and
prosody exits with `FATAL ERROR: Jicofo auth password must be set`.
`env.example` sets `TZ` to `UTC`, the ports to 8000 and 8443, and six empty
passwords that `gen-passwords.sh` fills with random values.
`JICOFO_AUTH_PASSWORD` and `JVB_AUTH_PASSWORD` become required parameters.
The other four serve jigasi and jibri, which `jigasi.yml` and `jibri.yml`
add, and prosody creates an account for each one that is set, so the recipe
leaves them out. Resolving without `.env`, as the section's first paragraph
does for other compose files, was considered. It gives no stack that
starts. Rendering all six passwords was considered too. It would create
four accounts that no running service uses.

DEC-307: A bind mount below `${CONFIG}`, `~/.jitsi-meet-cfg` in
`env.example`, becomes a claim where the container writes data it keeps,
and renders nothing where the container only reads. The handbook has the
user create these directories empty, and Docker creates a missing one empty
as well, so each mount starts empty, as DEC-21 says of a relative bind
mount of a directory the repository does not contain. The images copy
`/config` into `/run` at start and read the custom CA certificates, the
custom prosody plugins and the transcripts. They write web's `/storage`,
which holds the self-signed TLS key, and prosody's `/var/lib/prosody`,
which holds the accounts. These two are the claims `storage`. The images
carry empty directories at the paths they only read, except
`/usr/share/jitsi-meet/load-test`, which web serves only with
`ENABLE_LOAD_TEST_CLIENT`. A claim per mount, as DEC-21 renders each, was
considered. Eleven of the thirteen claims would stay empty, with no way to
fill them but a shell in the pod, where a ConfigMap is how a target adds
such files.

DEC-308: The network alias `${XMPP_SERVER:-xmpp.meet.jitsi}` of prosody is
rewritten like a service name, to the Service `jitsi-meet-prosody`. jicofo
and jvb connect to the alias through the default of `XMPP_SERVER`, and web
proxies BOSH and the WebSocket to it through the default of
`XMPP_BOSH_URL_BASE`, `http://xmpp.meet.jitsi:5280`. The images set these
defaults, so the recipe sets both variables, which the compose file leaves
to `.env`. web's nginx resolves the upstream at request time with the
nameservers of `/etc/resolv.conf` but without its search domains, and the
short name answered 502 on kind. web therefore names the Service's full
name, `jitsi-meet-prosody.<namespace>.svc.<cluster domain>`, with the
cluster domain in `applications.jitsi-meet.cluster_domain`,
`cluster.local`. An alias on a network that separates services stays a
gap.

DEC-309: `read_only: true` becomes the container's
`readOnlyRootFilesystem: true`, and a `tmpfs` entry an `emptyDir` of
`medium: Memory` at its path, with its `size` as `sizeLimit`. The kubelet
mounts such an emptyDir as a tmpfs of that size, on kind 1.37 as well. It
sets the directory's mode itself and mounts without `noexec`, so the
entry's options `mode` and `noexec` are lost. The images keep
s6-overlay's state, their rendered configuration and nginx's temporary
files there, and the containers run as one user. Leaving the root
filesystem writable was considered. It would drop the one hardening the
compose file sets.

### Accounts

The compose file's defaults let anyone who reaches web open a meeting under
any name. The user's defaults for applications with accounts (DEC-165)
rule out open access.

DEC-310: `jitsi-meet` runs Jitsi's secure domain with guests:
`ENABLE_AUTH=1` on web, prosody and jicofo, and `ENABLE_GUESTS=1` on web
and prosody, which `env.example` offers commented out. A user of
`meet.jitsi` logs in to open a meeting, and guests join an open meeting
anonymously on `guest.meet.jitsi`. `AUTH_TYPE` stays at the images'
default `internal`, accounts in prosody's storage. prosody keeps in-band
registration off. The secure domain without guests was considered. Every
participant would then need an account that an operator creates.

DEC-311: A postStart hook of prosody's container creates the first
moderator, `moderator@meet.jitsi`, with the password of
`applications.jitsi-meet.moderator_password`, and sets that password when
the account exists. The images create only the accounts of jicofo and jvb
from their passwords (`register-setup` of the prosody image). The hook
waits for prosody's `/health` as that script does, then runs `prosodyctl
shell user create` or `user password`. A hook that fails stops the
container, so the rollout shows it. Leaving the first account to a
`kubectl exec` that the README describes was considered. No meeting could
start until an operator ran it, while the user's defaults ask for the first
admin from required parameters. Replacing the image's `register-setup` was
considered too. The recipe would carry a copy of the script that drifts
from the image with each release.

- RCP-386: The `Source` line of `jitsi-meet` MUST name `docker-compose.yml`
  of jitsi/docker-jitsi-meet at the commit of a release tag, with its
  SHA-256, and each component MUST run the image of its service under that
  tag.

  - Test: `check lint`; CI `check` job, report line `compose`; manual:
    review of the four image tags
  - Since: #117

- RCP-387: `jitsi-meet` MUST take `JICOFO_AUTH_PASSWORD`,
  `JVB_AUTH_PASSWORD` and the first moderator's password from the Secret
  `jitsi-meet`, whose values are `applications.jitsi-meet.jicofo_auth_password`,
  `.jvb_auth_password` and `.moderator_password`, which the recipe leaves
  unset.

  - Test: `check lint` (RCP-262)
  - Since: #117

- RCP-388: `jitsi-meet` MUST set `ENABLE_AUTH=1` on web, prosody and
  jicofo and `ENABLE_GUESTS=1` on web and prosody.

  - Test: `jitsi-meet/tests/smoke`; manual: on kind with `ENABLE_AUTH=0`
    on jicofo the smoke test fails with `jicofo opened a meeting for a
    guest`
  - Since: #117

- RCP-389: The postStart hook of `jitsi-meet-prosody` MUST create
  `moderator@meet.jitsi` with the password of the Secret `jitsi-meet`, and
  MUST set that password when the account exists.

  - Test: `jitsi-meet/tests/smoke` logs in before and after deleting
    prosody's pod; manual: prosody's log on kind shows `Account password
    changed` for the existing account after the restart
  - Since: #117

### Media

DEC-312: `jitsi-meet` exposes no media port and advertises no address.
jvb sends and receives media on UDP port 10000 at the addresses it puts
into its ICE candidates: its pod IP and the address that a STUN server of
jitsi.net reports. The Service `jitsi-meet-jvb` carries 10000/UDP as a
`ClusterIP`. A client outside the cluster needs that port exposed, such as
by a `LoadBalancer` Service that carries UDP, and `JVB_ADVERTISE_IPS` set
to the address it reaches. Clients behind a firewall that drops UDP need a
TURN server as well, which docker-jitsi-meet does not run. Which of these
fits depends on the cluster's network, as for Pi-hole's DNS port (DEC-30),
so the target decides. kind proves none of them. A STUN binding request to
jvb needs the ICE credentials of a session, and nothing on the runner sends
media.

### Proof

`jitsi-meet` is at level `deploys`. `tests/target.yml` sets low-entropy
test passwords. Some Service ports answer only with other settings, as
with the compose file: jicofo binds its REST API on 8888 to its loopback
address unless `JICOFO_ENABLE_REST` is set, and prosody listens on 5269
only with `PROSODY_ENABLE_S2S` and on 5347 only for an external component.

- RCP-390: The `tests/smoke` of `jitsi-meet` MUST, from a pod of its own
  and through the Services, get answers from web on 8000 and 8443, from jvb
  on 8080 and XMPP stream features from prosody on 5222. Over BOSH through
  web it MUST require that `meet.jitsi` offers no anonymous login, refuses
  in-band registration and a wrong password, and that jicofo refuses a
  guest a new meeting. It MUST have the moderator open a meeting and a
  guest join it, require jicofo's Jingle offer with a UDP candidate on port
  10000 at jvb's pod IP, and require that a message of each reaches the
  other. It MUST store data as the moderator, delete prosody's pod, and
  read the data back once the moderator logs in again and jicofo grants a
  meeting.

  The test pod runs prosody's image, which carries bash and curl, and the
  test speaks BOSH with curl. The Jingle offer shows that jicofo allocated
  the meeting on jvb. jicofo grants a meeting also while no bridge has
  joined it and then never offers a session, so the test first waits
  until jicofo's REST API on its loopback address reports an operational
  bridge. jicofo counts a member as joined only once the member answers
  its disco#info query or the query times out after 15 seconds, and it
  stops a new meeting that has no member after 15 seconds. CI runs
  42134748555 and 42136796950 failed when the second timeout came first,
  so the test's client answers disco#info with jicofo's default features,
  as a Jitsi client answers it. The moderator's account is no proof of the claim,
  because the hook of RCP-389 creates it again, so the test reads back
  private XML data (XEP-0049), which only the claim keeps.

  When a step before prosody's restart fails, the test MUST print to
  stderr what jvb and jicofo logged in the last 10 minutes about the
  meeting and jicofo's bridge counters, each of the three also when
  another one matches nothing.

  The test runs with `pipefail`, and jvb logs no conference line before
  jicofo allocates a meeting on it. Before #134 a grep without a match
  ended the diagnostics, and a step that failed before the meeting printed
  nothing.

  - Test: CI `check` job, report line `smoke`; manual: with the check of
    in-band registration changed to fail, on kind more than 10 minutes
    after the last meeting, stderr shows jicofo's
    `operational_bridge_count`
  - Since: #117, #134

## ejabberd

ejabberd is an XMPP server. Clients log in to accounts of its domain, chat
directly and in group rooms, and the server archives their messages. It
also federates with other XMPP servers. ProcessOne publishes no chart.
processone/ejabberd, GPL-2.0, builds the image `ghcr.io/processone/ejabberd`
for amd64 and arm64 and documents it in `CONTAINER.md`, which carries three
compose examples as code blocks. `ejabberd` takes `CONTAINER.md` at commit
`5ef8f25445204ebc0633242aecc1ba0473e3901d`, the tag of release 26.09 of
2026-09-30, the newest on 2026-11-05, SHA-256
`c13e76ebc376b36cd088ed91facd15ec3fe1d253cc5620bc93e4f7f023ce29f4`. The
image `26.09.1`, which `latest` pointed to on 2026-11-05, is ProcessOne's
rebuild of that tag of 2026-10-23, and its
`org.opencontainers.image.revision` is `26.09`. The image
`docker.io/ejabberd/ecs` comes from processone/docker-ejabberd, for amd64
only, and does not read `REGISTER_ADMIN_PASSWORD` ("Images Comparison" in
`CONTAINER.md`).

DEC-300: `ejabberd` maps the compose example under "Customized Example" in
`CONTAINER.md` (ejabberd), as `pihole` takes the code block of its README
(DEC-28). It is the one example that registers an admin account from a
variable, `REGISTER_ADMIN_PASSWORD`, and keeps the Mnesia database in a
directory outside the container. "Minimal Example" stores nothing outside
the container and registers no account, so nobody could log in and a new
pod would start empty. "Clustering Example" runs two nodes without storage
and with a fixed Erlang cookie. The repository's own compose file,
`test/docker/docker-compose.yml`, runs the databases of ejabberd's test
suite and no ejabberd. A designed recipe on the image was considered.
DEC-10 puts the project's compose example first.

The example's service `main` becomes the StatefulSet `ejabberd`. Its
relative bind mount `./database`, which the repository does not contain,
becomes the claim `database` at `/opt/ejabberd/database` (DEC-21). The
published ports 5222 for clients, 5269 for other servers, 5280 for the web
admin and 5443 for TLS become the Service `ejabberd`. On 5443 ejabberd
serves BOSH, WebSocket, its HTTP API, the web admin and HTTP upload. The
image's `HEALTHCHECK` runs `ejabberdctl status` every minute with a timeout
of 5 seconds and 10 retries, which becomes the readiness probe. The image
sets the Erlang node name to `ejabberd@localhost`, so Mnesia finds its
tables on the claim in every new pod.

DEC-301: A bind mount of a file that the pinned repository does not
contain, which the documentation copies from a file that the image carries
byte for byte at the mount target, renders nothing (Compose sources). The
example mounts `./conf/ejabberd.yml` at `/opt/ejabberd/conf/ejabberd.yml`,
and `CONTAINER.md` has the user copy it from `ejabberd.yml.example`. The
image's build moves `.github/container/ejabberd.yml.example` into the
release (`.github/container/Dockerfile`), and the image's file at the
mount target has its SHA-256,
`12e320cde9dcb0b8f73cab84a33a3abe90a8aaf4e9295f087346d354385ad8fa`. That
file defines the macros `HOST` and `ADMIN` that the example's
`EJABBERD_MACRO_HOST` and `EJABBERD_MACRO_ADMIN` set. The repository's root
`ejabberd.yml.example` defines neither, so with it the two variables would
change nothing. A ConfigMap with the file's text was considered. It would
copy 289 lines of GPL-2.0 text into the recipe, which DEC-16 avoids, and
mount the same bytes the container already has.

DEC-302: `ejabberd` runs under the Pod Security level `restricted` and adds
the capability `NET_BIND_SERVICE` to its container (ejabberd). The image
gives `beam.smp` the file capability `cap_net_bind_service+ep`
(`setcap` in `.github/container/Dockerfile`). With every capability
dropped, the kernel refuses to execute a file whose capabilities it cannot
grant, and the container exits with
`erlexec: Error 1 executing '.../beam.smp'`. `restricted` allows adding
`NET_BIND_SERVICE` and no other capability. The capability stays out of the
running process, because `allowPrivilegeEscalation: false` keeps
`beam.smp` from gaining it, and ejabberd binds only ports above 1024.
Docker's default capabilities include `NET_BIND_SERVICE`, so the compose
container has it too. The level `baseline` with the runtime's default
capabilities was considered. It would keep a dozen more capabilities that
ejabberd does not use.

DEC-303: `ejabberd` requires the admin password as a parameter and keeps
the registration rules of the image's `ejabberd.yml` (ejabberd). The
example sets `REGISTER_ADMIN_PASSWORD=somePassw0rd`, a placeholder in
documentation. The image registers `admin@<host>` with it when the
database is empty, and the macro `ADMIN` makes that account the only one
in the ACL `admin`. `mod_register` accepts in-band registration only from
the access rule `trusted_network`, which allows the loopback network, and
the HTTP API admits only the admin on the loopback network. A client that
reaches the Service therefore cannot create an account, and the admin
creates accounts in the pod or in the web admin. The example's password as
the recipe's default was considered. Every target that kept it would run
an admin account with a password published in `CONTAINER.md`.

DEC-304: `ejabberd` stops ejabberd in a preStop hook with
`ejabberdctl stop && ejabberdctl stopped`, which the compose example does
not have (ejabberd). The image's entrypoint is `tini -- ejabberdctl
foreground`, and `ejabberdctl` starts the Erlang VM as its child without
`exec`. tini hands SIGTERM to that shell, which exits, and tini then exits
too, which kills the VM before Mnesia writes its log to the claim. In CI on
Kubernetes 1.36 the account registered last was missing after the pod was
deleted (run 42110904623), and `docker stop` of the image lost every account
registered since the start. With the hook the node stops in 2 to 3 seconds
and the accounts are there after the restart. Keeping the image's stop was
considered. Every rollout, eviction and node drain would lose recent
accounts and messages.

DEC-305: `ejabberd` requires the Erlang cookie as a parameter and sets it
as `ERLANG_COOKIE`, which the compose example does not set (ejabberd).
`ejabberdctl` writes the variable to `~/.erlang.cookie` before it starts
an Erlang node. Without it, the server node and the node of `ejabberdctl
started`, which the image forks at every start, both start without a
cookie file. ejabberd names the provisional file of its ctl socket after a
hash of the cookie (`get_provisional_udsocket_path` in
`src/ejabberd_listener.erl`). In 2 of 15 fresh starts of the image on
Docker the listener then failed with `enoent` and the container exited, and
on kind it restarted. The image runs `CTL_ON_CREATE` only while
`database/schema.DAT` is missing, and the failed start had already written
it, so the admin account was never registered. With the variable set, 25
of 25 fresh starts registered the admin. The node accepts Erlang
distribution on the pod's address, and the cookie is its only
authentication, so it is a ref like the password. Retrying the
registration at every start was considered. It would put the password into
`CTL_ON_START`, which the container logs, and would not keep ejabberd from
exiting on its first start.

- RCP-380: The `Source` line of `ejabberd` MUST name `CONTAINER.md` of
  processone/ejabberd at the commit of the release tag that the image's
  `org.opencontainers.image.revision` names, with the file's SHA-256.

  `check` fetches the file at that commit and fails on another SHA-256
  (RCP-23).

  - Test: `check lint`; CI `check` job, report line `compose`; manual:
    the image's label
  - Since: #118

- RCP-381: `ejabberd` MUST set `REGISTER_ADMIN_PASSWORD` from the Secret
  `ejabberd`, whose value is `applications.ejabberd.admin_password`, which
  the recipe leaves unset, and `ERLANG_COOKIE` from the same Secret, whose
  value is `applications.ejabberd.erlang_cookie`, which the recipe leaves
  unset too. It MUST set `EJABBERD_MACRO_HOST` to
  `applications.ejabberd.host` and `EJABBERD_MACRO_ADMIN` to
  `admin@<host>`.

  Without either parameter the compile stops with `Interpolation key` and
  its name (RCP-19, RCP-40). The host defaults to the example's
  `example.com`.

  - Test: CI `check` job; manual: a compile of `tests/target.yml` without
    the parameter stops with `Interpolation key` and its name
  - Since: #118

- RCP-382: The container of `ejabberd` MUST run as UID and GID 9000 under
  `restricted` and MUST add no capability other than `NET_BIND_SERVICE`.

  - Test: CI `check` job, the rollout of `ejabberd`; manual: review
  - Since: #118

- RCP-383: The `tests/smoke` of `ejabberd` MUST, from a pod of its own and
  through the Service `ejabberd`, get stream features on 5222 that require
  STARTTLS and on 5269, get 401 from `/admin/` on 5280, and get `forbidden`
  for an in-band registration in a BOSH session on 5443. As the admin
  through the API in the pod it MUST create two accounts and a persistent
  room with its archive. Over BOSH the two accounts MUST exchange a room
  message and a direct message, which the admin MUST read through the
  room's history. Once the pod `ejabberd-0` was deleted and its successor
  is ready, the API MUST list both accounts, and the second account MUST
  find both messages in its archives.

  The test pod runs the ejabberd image, which carries `curl` and `nc`. It
  connects from outside the loopback network, from which `ejabberd.yml`
  would accept a registration. A room's history lives in memory and
  starts empty in the new pod, so after the restart the archives prove that
  the messages are on the claim.

  - Test: CI `check` job, report line `smoke`
  - Since: #118

- RCP-384: `ejabberd` MUST stop ejabberd in a preStop hook and wait until
  the node has stopped.

  - Test: `tests/smoke`, which requires every account after the pod's
    deletion; CI `check` job
  - Since: #118

- AC-380 (RCP-37, RCP-380 to RCP-384): `check ejabberd --level deploys`
  passes in CI on each Kubernetes minor, and its smoke test finds both
  messages in the archives after the restart. `tests/target.yml` without
  `applications.ejabberd.admin_password` or `erlang_cookie` stops the
  compile with `Interpolation key` and that key.

## GitLab

GitLab is a Git server with issues, merge requests and CI. GitLab Inc.
ships GitLab CE as the Omnibus image `gitlab/gitlab-ce`, which runs it
with its own PostgreSQL and Redis in one container, and as the chart
`gitlab` of `https://charts.gitlab.io/`. sameersbn/docker-gitlab, MIT,
builds GitLab CE from source into the image `docker.io/sameersbn/gitlab`.
It runs nginx, Puma, Sidekiq, Workhorse, Gitaly, gitlab-shell, sshd and
cron under supervisord in one container, with PostgreSQL and Redis
outside it. Its tag `19.5.5`, commit
`d03fbcedffc0c3eb76e5a13120ad772e6c110383` of 2026-11-12, was the newest
with an image on 2026-11-18. The tag `19.5.6` of that morning had no image
on Docker Hub yet. The image tag `19.5.5` is one manifest for linux/amd64,
`sha256:65b58defc2d1bf864b32532a28a848f88e6459ab7dcee43ba046c19ff1e9db04`,
1.87 GiB compressed and 7.08 GB unpacked, without `HEALTHCHECK` and
`USER`. Its label `org.label-schema.vcs-ref` is `19.5.5`. Docker Hub
listed 980 tags of `sameersbn/gitlab` on 2026-11-18, fewer than the 1000
past which Renovate gets no release timestamps, so the image needs no
package rule yet.

DEC-443: `gitlab` takes `docker-compose.yml` at the root of
sameersbn/docker-gitlab at the tag `19.5.5`, SHA-256
`bbffbaf5513e923529fbb157dd0186b7e2874503e7048d8535c9effa8eacf31a`, which
runs `sameersbn/gitlab:19.5.5`. That is a third party's packaging of
GitLab, and the reason DEC-11 gives against a third party's chart applies
to it: the recipe carries sameersbn's choices, such as one container for
every GitLab process, and follows releases that GitLab does not make. The
recipe is for installations that run this image already. It keeps the
image's data directory `/home/git/data`, its variables and its keys, so
such an installation moves to a cluster with its data directory and its
database as they are. A designed recipe on GitLab's Omnibus image was
considered. It would follow GitLab's own releases, but the image keeps its
data in `/etc/gitlab`, `/var/opt/gitlab` and `/var/log/gitlab` and takes
its settings as Ruby in `GITLAB_OMNIBUS_CONFIG`, so the data of this image
reaches it only through a backup and restore. GitLab's chart was
considered too. Chart 10.5.7 for GitLab 19.5.6 lists 14 dependencies,
among them cert-manager, Prometheus, GitLab Runner, an NGINX ingress
controller, Traefik, HAProxy and Envoy Gateway, and every enabled one
would be a recipe of its own (DEC-12). The recipe takes the name
`gitlab`, so a recipe on GitLab's own image or chart would need another.

The service `gitlab` becomes the StatefulSet `gitlab` with the claim
template `data` at `/home/git/data`, the compose file's named volume
`gitlab-data`, so its claim is `data-gitlab-0`. The services `postgresql`
and `redis` become the included recipes `postgresql`, with its option
`createdb` (DEC-448), and `valkey` (DEC-20). GitLab reads the database's
host, name, user and password from the Secret `<cluster>-app` of
`postgresql`, where the compose file sets `postgresql`,
`gitlabhq_production`, `gitlab` and `password`. GitLab 19.5.5 needs
PostgreSQL 17 or later (`MINIMUM_POSTGRES_VERSION` in
`lib/gitlab/database.rb`), and the image has tested up to 17.11
(`POSTGRESQL_SERVER_TESTED_VERSION_MAXIMUM` in its `Dockerfile`).
`postgresql` runs 18.6, for which the image logs a warning and starts.
GitLab's `db/structure.sql` creates the extensions `btree_gist` and
`pg_trgm`, which the compose file's `DB_EXTENSION` names. PostgreSQL trusts
both, so the database's owner creates them. The compose file's
`PG_PARAM_MAX_LOCKS_PER_TRANSACTION=128` is a setting of its PostgreSQL
image, which `postgresql` does not take (DEC-12). PostgreSQL's default is
64, and a target sets 128 in the Cluster's `postgresql.parameters`.

`gitlab` sets each variable of the service's `environment` with its value,
as `linkding` does with `.env.sample`, except where a Secret or the
cluster gives another. The compose file's example values stay, such as
`TZ=Asia/Kolkata`, `GITLAB_BACKUP_SCHEDULE=daily` and the SMTP and IMAP
servers of Gmail. `SMTP_PASS`, `IMAP_PASS`, the OAuth providers' secrets
and `GITLAB_ROOT_PASSWORD` are credentials that the image reads only with
SMTP, IMAP and OAuth on, or that the compose file leaves empty, so the
recipe leaves them out, as DEC-306 leaves out a credential that no service
uses. The image starts as root, configures the container and drops to the
user `git` for GitLab, while nginx, sshd and cron stay root, so the
target's namespace needs the Pod Security level `baseline`.

`gitlab` requires the six `GITLAB_SECRETS_*` of the compose file as
parameters. The image stops without `GITLAB_SECRETS_DB_KEY_BASE`,
`GITLAB_SECRETS_SECRET_KEY_BASE` and `GITLAB_SECRETS_OTP_KEY_BASE`
(`gitlab_configure_secrets` in `assets/runtime/functions`). It writes all
six into `config/secrets.yml` at every start, which is not on the claim.
Without the three `GITLAB_SECRETS_ACTIVE_RECORD_ENCRYPTION_*`, GitLab
generates new keys at each start, and its README warns that the data
encrypted with the old ones becomes unreadable.

DEC-444: `gitlab` renders nginx's port 80 as the port `http` and the
Service `gitlab` on port 80, and no port for SSH. The compose file
publishes port 80 as 10080 and sshd's port 22 as 10022, and sets
`GITLAB_PORT` and `GITLAB_SSH_PORT` to those host ports for the URLs that
GitLab generates. The recipe sets both variables empty, so the image
derives 80, or 443 with `GITLAB_HTTPS`, and 22 (`env-defaults`), the
ports of a route or Ingress in front of the Service. Git over SSH needs a
TCP route or a LoadBalancer for port 22, which only the target can choose,
and Git over HTTP covers clone and push. sshd still runs in the pod, and
the Service does not reach it. The Service port 10080 was considered. It
is the compose file's host port, which says nothing in a cluster. An
option `ssh` was considered too. It would add the port that a target sets
as `components.gitlab.ports.ssh` as well.

DEC-445: GitLab authenticates to Valkey with the password of `valkey`,
which it reads from `REDIS_PASSWORD` through a template of `resque.yml`
that the ConfigMap `gitlab` mounts over the image's. The image has no
setting for a Redis password. Its template
`assets/runtime/config/gitlabhq/resque.yml`, SHA-256
`685f143b6435c93d6e80970b425635db3d7489d569b9c39e7c0863064fafd357`, holds
`redis://{{REDIS_HOST}}:{{REDIS_PORT}}/{{REDIS_DB_NUMBER}}`, and its start
waits for `redis-cli ping` without a password, which `redis-cli` 7.0.15 of
the image ends with status 0 also on `NOAUTH`, so that wait needs no
password. Every Redis client of
GitLab 19.5.5 takes its URL from `config/resque.yml` unless
`config/redis.yml` or `config/redis.<store>.yml` exist, which the image
does not write, and evaluates the file with ERB (`read_yaml` in
`lib/gitlab/redis/wrapper.rb`). ActionCable connects through the same
class (`config/initializers/action_cable.rb`). The recipe's template
writes the password into the URL with
`<%= ERB::Util.url_encode(ENV["REDIS_PASSWORD"]) %>`, and `REDIS_PASSWORD`
comes from the Secret `valkey-auth`. The password therefore stays out of
the ConfigMap and may contain any character. At every start the image
copies the template to `config/resque.yml` and fills in the placeholders
(`install_template` and `update_template` in `assets/runtime/functions`).
Valkey without a password, as the compose file runs Redis, was
considered. `valkey` requires one, and a parent does not change an
included recipe (DEC-12). A Secret with the whole `resque.yml` and the
password interpolated was considered too. The URL would carry the
password unencoded, so it would have to consist of letters and digits, as
for `open-webui` (DEC-78). The image's own directory for templates,
`/home/git/data/config`, was considered as well. It is on the claim, which
a moved installation brings along. Without the template, on kind,
`/users/sign_in` answered 500 with `NOAUTH Authentication required`, and
the pod did not become ready.

DEC-446: `gitlab` gets `/users/sign_in` on port `http` as its readiness
probe, with the compose file's interval of 5 minutes, timeout of 10
seconds and 3 retries, and as its startup probe every 10 seconds with up
to 360 failures, an hour. The compose file's `healthcheck` runs
`/usr/local/sbin/healthcheck`, which the image writes at start: `curl` on
`/-/liveness` of `127.0.0.1`, over HTTPS when `GITLAB_HTTPS` is `true` and
`SSL_SELF_SIGNED` is `false` (`generate_healthcheck_script` in
`assets/runtime/functions`). Behind a load balancer that terminates TLS,
the image's README sets `GITLAB_HTTPS` to `true` with no certificate in
the container, and nginx then listens on port 80 only, so that check fails
on a working GitLab. In the pod of the proof, `curl` on
`https://127.0.0.1/-/liveness` failed with `Connection refused`. As a probe
it would keep the pod out of the Service behind such a route or Ingress.
`/users/sign_in` answers 200 without a login once nginx, Workhorse, Puma
and the database answer, with either setting. `/-/liveness` and
`/-/readiness` answer only GitLab's monitoring IP whitelist,
`127.0.0.0/8` by default, which the kubelet is not in.

The first start sets up the database with `gitlab:setup`. On kind with
the image pulled, `/users/sign_in` first answered 200 four minutes and 11
seconds after the container started. Without the startup probe the
readiness probe would run every 5 minutes from the container's start, and
the pod would become ready up to 5 minutes after GitLab. The kubelet runs
the readiness probe as soon as the startup probe has passed: nginx logged
both requests in the same second, and the pod was ready then. The image
runs `gitlab:setup` only on a database without tables, so a container
ended while it runs leaves a database that the next start does not set up.
The hour leaves room for slower nodes and for the migrations of an
upgrade on a large database. There is no liveness probe, as for a compose
`healthcheck`.

DEC-447: `gitlab` leaves `GITLAB_ROOT_PASSWORD` unset and requires no
parameter for it. The compose file sets it empty, and GitLab then gives
`root` a random password that it does not print
(`db/fixtures/production/003_admin.rb`). GitLab reads the variable only in
`gitlab:setup`, which the image runs on a database without tables, so for
an installation that brings its database it does nothing. A target sets it
before the first start, or sets root's password in the pod with the rake
task `gitlab:password:reset`. A required parameter, as `linkding` and
`gotify` have for their first user (DEC-341, DEC-344), was considered. It
would be a credential that every moved installation sets without effect.

DEC-448: `gitlab` includes `postgresql` with its option `createdb`, so
the owner `app` may create databases (PostgreSQL with pgvector). The
image's `gitlab:setup` runs Rails' `db:create`, which stopped the first
start on kind without the attribute, although the database existed. The
superuser of `postgresql`'s Secret `<cluster>-superuser` was considered.
GitLab would own its tables as superuser. A target-level
`postInitApplicationSQL` was considered too. Every new installation would
have to know it, while the option is one class line in the recipe.

- RCP-523: The `Source` line of `gitlab` MUST name `docker-compose.yml` of
  sameersbn/docker-gitlab at the commit of the tag `<version>`, with the
  file's SHA-256, and `gitlab` MUST run `docker.io/sameersbn/gitlab` with
  that tag, pinned to the digest of its linux/amd64 image.

  Renovate moves tag and commit of the `Source` line and the image in one
  pull request (RCP-16), and the SHA-256 by hand.

  - Test: `check lint`; CI `check` job, report line `compose`
  - Since: #198

- RCP-524: `gitlab` MUST run the StatefulSet `gitlab` with one claim
  template, `data`, at `/home/git/data`, the container port 80 named
  `http`, the Service `gitlab` of type `ClusterIP` on port 80 and no port
  22 (DEC-444), and the probes of DEC-446.

  A target that moves an installation prepares the claim `data-gitlab-0`
  and routes to the Service by these names.

  - Test: `check lint`; RCP-527
  - Since: #198

- RCP-525: `gitlab` MUST include `postgresql` with its option `createdb`
  (DEC-448). It MUST set each variable of the compose service
  `gitlab`'s `environment` with its value, except `SMTP_PASS`, `IMAP_PASS`,
  `GITLAB_ROOT_PASSWORD` and the OAuth providers' secrets. `DB_HOST`,
  `DB_NAME`, `DB_USER` and `DB_PASS` MUST come from the Secret
  `<cluster>-app` of `postgresql`, `REDIS_HOST` MUST be `valkey`,
  `GITLAB_HOST` MUST be `applications.gitlab.host`, and `GITLAB_PORT` and
  `GITLAB_SSH_PORT` MUST be empty.

  - Test: manual: review against the compose file; RCP-527
  - Since: #198

- RCP-526: `gitlab` MUST set the six `GITLAB_SECRETS_*` from the Secret
  `gitlab`, whose values are `applications.gitlab.db_key_base`,
  `.secret_key_base`, `.otp_key_base`,
  `.active_record_encryption_primary_key`,
  `.active_record_encryption_deterministic_key` and
  `.active_record_encryption_key_derivation_salt`, and MUST leave these
  parameters and `applications.gitlab.host` unset. It MUST set
  `REDIS_PASSWORD` from the Secret `valkey-auth` and mount the template of
  DEC-445 over the image's `resque.yml`.

  The compile stops with `Interpolation key ... not found` until the target
  sets each parameter, the six keys as refs (RCP-19, RCP-40).

  - Test: `check lint` (RCP-262); RCP-527
  - Since: #198

- RCP-527: The `tests/smoke` of `gitlab` MUST require no Pod Security
  warning from a server-side dry run of the label
  `pod-security.kubernetes.io/enforce: baseline` on its namespace. From a
  pod of the gitlab image and through the cluster IP of the Service
  `gitlab` on port 80, it MUST get `/users/sign_in`, get 401 from
  `/api/v4/user` without a session, log in as `root` through the sign-in
  form and get `root` from `/api/v4/user` in that session. It
  MUST create the project `root/smoke` with a push over HTTP and clone it.
  Once the pod `gitlab-0` was deleted and its successor is ready, it MUST
  clone `root/smoke` again.

  GitLab keeps its sessions in Valkey, so the login needs the password of
  DEC-445. `tests/target.yml` sets a Valkey password with `:`, `@` and `/`,
  which the URL carries only encoded. The push needs Workhorse, Gitaly and
  the database. After the restart the repository comes from
  `/home/git/data/repositories` on the claim `data`.

  - Test: CI `check` job, report line `smoke`
  - Since: #198

- AC-521 (RCP-523 to RCP-527): `check gitlab --level deploys` passes in CI
  on each Kubernetes minor, and its smoke test clones `root/smoke` after
  the restart. `tests/target.yml` without one of the parameters of
  `recipe.yaml` stops the compile with `Interpolation key` and that key.

Not proven: Git over SSH, mail through SMTP and IMAP, OAuth and LDAP, the
backups and their schedule, an upgrade from an older image, a route or
Ingress in front of the Service with `GITLAB_HTTPS`, the container
registry, Pages, CI with a runner, and a move of an existing
installation's data.

## Velero

Velero backs up the resources of a cluster, and the data of its volumes,
into object storage and restores them from there. The server runs in one
namespace and reconciles Backup, Schedule, Restore and
BackupStorageLocation resources there. It reaches a store through a plugin
that an init container copies into its pod. vmware-tanzu publishes the
chart `velero` in the HTTP repository
`https://vmware-tanzu.github.io/helm-charts`, built from
vmware-tanzu/helm-charts. Velero, its AWS plugin and the chart are
Apache-2.0. Chart 12.2.5 of 2026-11-12, with `appVersion` 1.18.2, was the
newest on 2026-11-17. Velero v1.18.4 of 2026-09-28 was the newest stable
release, next to the prerelease v1.19.0-rc.1, and velero-plugin-for-aws
v1.14.4 of the same day the newest stable plugin. The plugin's README
pairs v1.14.x with Velero v1.18.x. `docker.io/velero/velero:v1.18.4` is an
index for linux/amd64, linux/arm64 and windows/amd64,
`docker.io/velero/velero-plugin-for-aws:v1.14.4` one for linux/amd64,
linux/arm64 and linux/arm.

DEC-450: `velero` renders the chart's server with the AWS plugin as the
init container `velero-plugin-for-aws`, and no BackupStorageLocation,
VolumeSnapshotLocation, Schedule or Backup. The kadet-hub `velero`
generator renders those resources, and its README points the install at
the `helm` or `kubernetes` generator, so a consumer writes them there.
`tests/values.yaml` sets `configuration.backupStorageLocation` and
`configuration.volumeSnapshotLocation` to empty lists. The chart's default
lists render a location and a snapshot location `default` without a
provider, which the CRDs reject. The AWS plugin serves every S3-compatible
store through `s3Url`, which is the store the recipe is written for. A
target drops it with `components.velero.init_containers.velero-plugin-for-aws: ~`
and adds another plugin under its own key.

The server keeps the chart's permissions: the ClusterRoleBinding
`velero-server` to `cluster-admin`, the chart's default
`rbac.clusterAdministrator`, and the Role `velero-server` with every verb
on every resource of its namespace. Both bindings carry the name
`velero-server`, and an `rbac` entry names its role and binding after
itself, so the binding to `cluster-admin` is a second entry with
`name: velero-server`. The chart's hook `upgrade-crds` runs
`velero install --crds-only` inside `helm install` and `helm upgrade`.
`check` leaves it out (RCP-25), and the recipe copies the chart's CRDs
from its `crds/` directory at the tag `velero-12.2.5` instead. The
`kubernetes` generator renders `securityContext: {}` on the init container
as on every container, and the class Explicit default of RCP-12 accepts
it in `containers` but not in `initContainers`, so `tests/values.yaml`
gives the chart's init container the same empty `securityContext`.

DEC-451: `velero` takes the store's keys from the required parameters
`applications.velero.s3.access_key_id` and
`applications.velero.s3.secret_access_key`. The recipe writes them as the
AWS profile `default` into the key `cloud` of the Secret `velero`, which
the server mounts at `/credentials` and reads through
`AWS_SHARED_CREDENTIALS_FILE`. A location without `credential` uses that
file. `tests/values.yaml` names the Secret as `credentials.existingSecret`,
so `check` accepts it as a Referenced Secret (DEC-166). With
`credentials.secretContents` the chart would render the Secret itself and
put its hash into the pod annotation `checksum/secret`, a value of the
test keys that no target's keys would match.

DEC-452: `velero` runs Velero 1.18.4, ahead of the chart's 1.18.2, with the
chart's CRDs of 1.18.2. `tests/values.yaml` sets `image.tag`, so the chart
side runs the same image. 1.18.3 fixes the loss of PodVolumeBackup
metadata on an fs-backup timeout, which left every fs-backup volume of the
backup unrestorable, and a wildcard namespace that bypassed resource
filter policies. 1.18.4 fixes a backup queue that stayed stuck. Of the
CRDs in `config/crd` of vmware-tanzu/velero, only `restores` differs
between v1.18.2 and v1.18.4: 1.18.3 added `spec.resourcePolicy` to
Restore. `check` compares the CRDs with the chart's, so the recipe cannot
carry the newer one. Without it the API server rejects that field, or
drops it for a client that does not ask for strict field validation, and a
restore with a resource policy restores without its filters. The README
says so. The image line moves only by digest (RCP-16), so a later Velero
release reaches the recipe with a chart release or by hand.

| Alternative | Why it was not taken |
|---|---|
| Velero 1.18.2, the chart's `appVersion` | Every fix of 1.18.3 and 1.18.4 would wait for a chart release. Chart releases 12.2.1 to 12.2.5, all after 2026-09-21, kept 1.18.2. |
| The CRDs of 1.18.4 | `check` compares the CRDs, and `restores` would differ from the chart's, a difference of no class of RCP-12. |
| The node agent as the option `node-agent` | DEC-453. |

DEC-453: `velero` renders no node agent, so file system backups with
Kopia, the chart's `deployNodeAgent`, are not available. Velero finds the
agent's DaemonSet by the fixed name `node-agent` and its pods by the label
`role=node-agent` (`pkg/nodeagent/node_agent.go` at v1.18.4). The
`kubernetes` generator names a workload after its component, and RCP-18
keeps a recipe's components below its own name, so the recipe could only
render a DaemonSet `velero-node-agent`, which Velero does not find. The
DaemonSet's other fields, the host paths `/var/lib/kubelet/pods` and
`/var/lib/kubelet/plugins` with `mountPropagation: HostToContainer` and
UID 0, are keys of the generator. A component key for the workload's
name, as `webhook_configuration_name` is one for a webhook configuration,
is a generator request to kadet-hub/registry. An exception of RCP-18 for
a workload name the chart renders was considered. It would change
`check lint`, and so the registry gate, for one recipe. Velero removed
fs-backup with restic in 1.17, so Kopia through the node agent is the only
uploader once it is rendered.

- RCP-532: `velero` MUST run the image `docker.io/velero/velero:v1.18.4`
  as the Deployment `velero` with the ServiceAccount `velero-server`, the
  init container `velero-plugin-for-aws` with
  `docker.io/velero/velero-plugin-for-aws:v1.14.4`, the chart's RBAC and
  the chart's CRDs. It MUST NOT render a BackupStorageLocation,
  VolumeSnapshotLocation, Schedule or Backup (DEC-450, DEC-452).

  - Test: `check velero --level renders` (RCP-12); RCP-534
  - Since: #197

- RCP-533: `velero` MUST render the Secret `velero` whose key `cloud` is
  the AWS profile `default` with `applications.velero.s3.access_key_id`
  and `applications.velero.s3.secret_access_key`, and MUST leave both
  parameters unset (DEC-451).

  The compile stops with `Interpolation key ... not found` until the
  target sets them, as refs (RCP-19, RCP-40).

  - Test: `check lint` (RCP-262); RCP-534
  - Since: #197

- RCP-534: The `tests/smoke` of `velero` MUST run SeaweedFS with an S3
  identity of the keys of `tests/target.yml` and create a bucket there. A
  BackupStorageLocation of provider `aws` on that bucket, without
  `credential`, MUST become `Available`. A Backup of a namespace with a
  ConfigMap MUST complete and its archive MUST be in the bucket. Once the
  namespace is deleted, a Restore of the Backup MUST complete and bring
  the ConfigMap back with its value.

  SeaweedFS runs the image of langfuse's option `s3` (DEC-245), so CI
  pulls no further image. The location reaches the store only through the
  plugin and the Secret `velero`, and the restored value can come only
  from the archive in the bucket. With a wrong secret key in the Secret
  `velero`, the location did not become `Available` and the smoke test
  failed.

  - Test: CI `check` job, report line `smoke`
  - Since: #197

- AC-524 (RCP-532 to RCP-534): `check velero --level deploys` passes in CI
  on each Kubernetes minor. `check lint velero` passes, so the Include
  snippet without either parameter stops with `Interpolation key` and that
  key (RCP-262).

Not proven: the node agent and file system backups (DEC-453), volume
snapshots, a store other than SeaweedFS, AWS among them, Schedules, the
metrics on port 8085, the repository maintenance Jobs and the replacement
of a Helm release.

## Loki

Loki stores log lines as streams, each named by a set of labels, and
answers LogQL queries over them. Clients push to `/loki/api/v1/push` or
over OTLP to `/otlp`, and Grafana queries it, all on port 3100. `loki`
deploys it from the chart `loki` of grafana-community/helm-charts, which
the project publishes as an OCI artifact at
`ghcr.io/grafana-community/helm-charts/loki`. The chart is Apache-2.0 and
Loki is AGPL-3.0.

The chart renders Loki in three modes. Monolithic, its default, runs every
Loki target in one process. Simple scalable and distributed split the
targets into Deployments and StatefulSets and need object storage. Next to
Loki the chart renders by default a gateway nginx, two memcached caches, a
canary DaemonSet, a sidecar that loads rules from ConfigMaps with a
ClusterRole on ConfigMaps and Secrets, and a Helm test.

DEC-458: `loki` is a chart recipe on the chart `loki` 21.6.5, the newest
release on 2026-12-04, in Monolithic mode with filesystem storage. It runs
Loki 3.7.11, the chart's `appVersion` and the newest 3.x tag of
`docker.io/grafana/loki` that day. `tests/values.yaml` sets
`deploymentMode: Monolithic`, one replica of `singleBinary`, zero
replicas of `write`, `read` and `backend`, `loki.storage.type:
filesystem` and the chart's example schema `v13` on `tsdb` from
2024-04-01. Chunks, index, WAL and compactor state live on the claim
template `storage`, 10Gi with ReadWriteOnce. The deployment this recipe
was written for runs one Loki with filesystem storage and no object store.

DEC-459: `tests/values.yaml` turns off the gateway, both caches,
memcached, the canary, the rules sidecar and the test. The gateway only
routes paths of one Loki process in Monolithic mode, and the caches and
the canary are separate workloads a small installation does without.
Without the sidecar the chart still renders the ClusterRole
`loki-clusterrole` with no rules and its binding to the ServiceAccount
`loki`. They grant nothing, so the recipe leaves them out, and `check`
compares RBAC by what it grants (RCP-11).

DEC-460: The recipe renders the StatefulSet with the generator's
`statefulset_service_name: loki-headless` and
`pod_management_policy: Parallel` (K8S-17 and K8S-23 in
kadet-hub/generators), and `loki`, `loki-headless` and
`loki-memberlist` as standalone Services. The chart's headless Service has
a port `grpclb` on 9096 that targets the container port `grpc` and the
labels `prometheus.io/service-monitor: "false"` and `variant: headless`,
which a component's own Service cannot carry. `pod_management_policy`
needs the `kubernetes` generator 1.16.0 or later, and every recipe pins
1.18.0 (RCP-48). The pod carries the chart's four labels as `pod_labels`, so
the Services and the chart's required anti-affinity select it unchanged.

DEC-461: The Loki configuration is the chart's `config.yaml` for
`tests/values.yaml`, as text in the ConfigMap `loki`, with
`${namespace}` in the two addresses that name the namespace. It keeps the
chart's `auth_enabled: true`, so each client sends its tenant in the
header `X-Scope-OrgID`, and sets no retention. A target that changes a
setting sets the whole file. Kapitan's resolver `yaml`, which `litellm` and
`grafana` use, could write the file from a mapping, so that a target sets
only the keys it changes. `check` compares the text of a ConfigMap
literally, and `renders` would fail on it. For any values the chart starts
the file with an empty line and writes empty strings and the schema's date
in double quotes. The resolver writes single quotes and no empty line.
The pod annotation `checksum/config` is the chart's hash for
`tests/values.yaml` in the namespace of `tests/target.yml` and does not
follow a change of the ConfigMap.

- RCP-540: `loki` MUST render the chart's StatefulSet `loki` with
  `docker.io/grafana/loki:3.7.11` pinned to its index, one replica,
  `podManagementPolicy: Parallel`, the governing Service `loki-headless`
  and the claim template `storage` of 10Gi, the Services `loki`,
  `loki-headless` and `loki-memberlist`, the ConfigMaps `loki` and
  `loki-runtime` and the ServiceAccount `loki` (DEC-458, DEC-460).

  - Test: `check loki --level renders`; CI `check` job
  - Since: #216

- RCP-541: `loki` MUST NOT render the gateway, the caches, the canary,
  the rules sidecar or a role (DEC-459).

  - Test: `check loki --level renders`, report lines
    `objects outside RBAC` and `permissions`
  - Since: #216

- RCP-542: `loki` MUST interpolate `${namespace}` into
  `common.compactor_grpc_address` and `memberlist.join_members` of its
  `config.yaml` (DEC-461).

  Loki stops at start when it cannot join the memberlist it names.
  `tests/target.yml` sets the namespace `logging`, so the checks catch
  addresses with the literal namespace `loki`. Addresses with the literal
  `logging` still pass, because `check` renders the chart in that namespace.
  A chart bump, which copies the rendered `config.yaml`, needs the review.

  - Test: `check loki --level renders`; CI `check` job, report line
    `smoke`; manual: review of the two addresses on a chart bump
  - Since: #216

- RCP-543: The `tests/smoke` of `loki` MUST push a line for the tenant
  `smoke` through the Service `loki` and get it back from a query of that
  tenant, get nothing for another tenant, and require the image tag's
  version from `/loki/api/v1/status/buildinfo`. Once the pod `loki-0` was
  deleted and its successor is ready, it MUST get the line again. It MUST
  require no Pod Security warning from a server-side dry run of the label
  `pod-security.kubernetes.io/enforce: restricted` on its namespace.

  The successor reads the line from the claim of the deleted pod, either
  from the chunks flushed on shutdown or from the WAL, so the line after the
  restart shows that the claim keeps the data.

  - Test: CI `check` job, report line `smoke`
  - Since: #216

- AC-527 (RCP-540 to RCP-543): `check loki --level deploys` passes in CI
  on each Kubernetes minor, with differences of the classes Selector
  scheme and Derived name only.

Not proven: retention, the OTLP endpoint, more than one replica, object
storage and the modes other than Monolithic.

## DefectDojo

DefectDojo is a vulnerability management platform. Scanners' reports are
imported through its REST API or web UI, and it deduplicates their findings
per product, so a reimport of the same scan closes the findings that are
gone. A Django application served by uWSGI behind nginx keeps the data in
PostgreSQL, and Celery runs background tasks through a Redis-compatible
broker.

DEC-491: `defectdojo` is a chart recipe on DefectDojo's chart
`defectdojo` 1.9.74, BSD-3-Clause, from the HTTP repository
`https://raw.githubusercontent.com/DefectDojo/django-DefectDojo/helm-charts`,
which publishes no OCI artifact (RCP-23). It runs DefectDojo 3.5.400, the
chart's `appVersion`, from `docker.io/defectdojo/defectdojo-django` and
`docker.io/defectdojo/defectdojo-nginx`, pinned to their indexes for amd64
and arm64. The chart writes the images without a registry, so
`tests/values.yaml` sets `images.django.image.registry` and
`images.nginx.image.registry` to `docker.io` (RCP-66).

Every container of the chart but nginx loads the Secret
`<release>-extrasecrets` through `envFrom` with `optional: true`, so the
pods start without it. The `kubernetes` generator renders `optional` on
an `env_from` item from 1.18.0 on (K8S-29 in kadet-hub/generators), and the
recipe pins that version.

DEC-492: PostgreSQL is the included recipe `postgresql`, and the Celery
broker the included recipe `valkey` (DEC-4, DEC-12). The chart's
subcharts would run Bitnami PostgreSQL 16.7.27 and CloudPirates' Valkey
0.25.13. `tests/values.yaml` turns them off and points the chart at
`postgresql-cluster-rw` with the password from `postgresql-cluster-app`
and at `valkey` with the password from `valkey-auth`. The recipe reads
the names from `applications.postgresql` (RCP-60). Django connects with
libpq's default `sslmode=prefer`, which encrypts with CloudNativePG's
certificate without verifying it.

DEC-493: `tests/values.yaml` sets `createSecret`, so the chart renders the
Secret `defectdojo` with the admin password, `DD_SECRET_KEY`,
`DD_CREDENTIAL_AES_256_KEY` and the metrics password, which it generates
at random on every render. The recipe takes them from required parameters
under `applications.defectdojo`, and `check` compares the Secret by its
keys. The host name has no meaningful default, so
`applications.defectdojo.host` is required too. It is `DD_ALLOWED_HOSTS`
and the `Host` header of the probes, and the site URL defaults to
`https://<host>`. The chart gives `DD_CREDENTIAL_AES_256_KEY` to uWSGI and
the initializer only, but the Celery worker needs it to read stored tool
credentials, so the recipe and `celery.worker.extraEnv` in
`tests/values.yaml` set it there too.

The recipe trusts the origin of the site URL in `DD_CSRF_TRUSTED_ORIGINS`,
which the chart leaves unset, and `tests/values.yaml` sets it in
`extraConfigs`. TLS ends at the Ingress or Gateway. Unless that proxy sends
`X-Forwarded-Proto: https`, Django takes the request for plain HTTP and
rejects the login form with its `https` origin.

DEC-494: `tests/values.yaml` sets `disableHooks` and
`initializer.staticName`, so the initializer is the plain Job
`defectdojo-initializer`. It waits for PostgreSQL, runs the migrations and
creates the admin on the first start, and is idempotent. As a hook it would
run only inside `helm install`, which a recipe has no equivalent of
(RCP-25). It keeps the chart's `ttlSecondsAfterFinished: 60`. The
Deployments wait in their init container `db-migration-checker` until the
migrations are done, as in the chart. The commands of both init
containers are the chart's text, so `init.yml` and `initializer.yml` have
the chart's license next to them (RCP-42).

DEC-495: `tests/values.yaml` sets uWSGI's `maxFd` to 102400 and its
memory to 640Mi requested with a 1Gi limit, where the chart leaves
`maxFd` unset and limits uWSGI to 512Mi. Without `maxFd` uWSGI sizes its
file descriptor table by the container's open-files limit, 2^31 under
containerd, and runs out of memory at start. With 512Mi its four workers
were killed on the first API request on kind. Both were measured on kind
with the same workloads before this recipe.

The chart's Ingress is off in `tests/values.yaml`. The target exposes the
Service `defectdojo-django` on port 80 and sends the host of
`applications.defectdojo.host`. Uploaded files stay on the chart's
default `emptyDir`. The Helm test `Pod/defectdojo-unit-tests` is left out
(RCP-25).

- RCP-581: `defectdojo` MUST render the chart's ServiceAccount, ConfigMap,
  Secret, Service, the Deployments `defectdojo-django`,
  `defectdojo-celery-beat` and `defectdojo-celery-worker` and the Job
  `defectdojo-initializer` with the values of DEC-491 to DEC-495, and the
  images of DEC-491 pinned to their indexes.

  - Test: `check defectdojo`; CI `check` job
  - Since: #241

- RCP-582: Every container of `defectdojo` but nginx MUST load the Secret
  `defectdojo-extrasecrets` through `envFrom` with `optional: true`.

  - Test: `check defectdojo`, the comparison with the chart
  - Since: #241

- RCP-583: `defectdojo` MUST take the host name, the admin password,
  `DD_SECRET_KEY`, `DD_CREDENTIAL_AES_256_KEY` and the metrics password
  from `applications.defectdojo` and MUST leave them unset.

  - Test: `check lint` (RCP-262)
  - Since: #241

- RCP-584: The `tests/smoke` of `defectdojo` MUST require the login page
  through the Service with the host of `DD_ALLOWED_HOSTS`, an API token for
  the admin and none for a wrong password. The login form, sent over plain
  HTTP with the `Origin` of `DD_SITE_URL`, MUST open a session that reads
  the profile page. With the token it MUST import a scan with one finding
  into a new product type, product and engagement and read the finding
  back. The Celery worker MUST answer a ping through Valkey. After the pod
  of `defectdojo-django` is replaced, the finding MUST still be there.

  - Test: CI `check` job, report line `smoke`
  - Since: #241

- AC-537 (RCP-581 to RCP-584): `check defectdojo --level deploys` passes
  in CI on each Kubernetes minor, with differences of the classes Selector
  scheme, Explicit default and Derived name only.

Not proven: an Ingress or Gateway in front of the Service, files attached
to findings, which live on an `emptyDir`, and Celery's scheduled tasks.

## Migration

This section is in [migration.md](migration.md).

## Implementation inventory

| Value | Setting |
|---|---|
| First compose recipe | miniflux, `contrib/docker-compose/basic.yml` of miniflux 2.3.4, readiness probe `miniflux -healthcheck auto` (DEC-200, RCP-280), migrations without a lock (DEC-201), level `deploys` |
| gitea | chart `gitea` 12.7.0 of gitea/helm-gitea, Gitea 28.3.0 by `image.tag`, includes postgresql and valkey, `kubernetes` generator 1.18.0, level `deploys` (RCP-90, RCP-91) |
| navidrome | `contrib/docker-compose/docker-compose.yml` of Navidrome v0.64.2 at `1011457`, `read_only` with an `emptyDir` at `/tmp` (DEC-215), SQLite on the claim `data`, claim `music` read-only at `/music` (DEC-216), UID 1000 under `restricted` (DEC-217), admin account from the web UI (DEC-218), `kubernetes` generator 1.18.0, level `deploys` (RCP-295 to RCP-298) |
| umami | `docker-compose.yml` of Umami v3.4.1 at `559e3c6`, includes postgresql, `init: true` not rendered (DEC-120), init container `wait-for-database` (DEC-121), UID 1001 under `restricted` (DEC-122), `APP_SECRET` and, by DEC-123, `TWO_FACTOR_ENCRYPTION_KEY` required, default admin from the first migration (DEC-124), no TLS to PostgreSQL (DEC-125), `kubernetes` generator 1.18.0, level `deploys` (RCP-190 to RCP-193) |
| jitsi-meet | `docker-compose.yml` of docker-jitsi-meet stable-11248-3 at `fca3e3a`, web, prosody, jicofo and jvb, `env.example` as `.env` (DEC-306), claims only where a service writes (DEC-307), secure domain with guests (DEC-310), first moderator from `applications.jitsi-meet.moderator_password` by a postStart hook (DEC-311), media port 10000/UDP not exposed (DEC-312), `kubernetes` generator 1.18.0, level `deploys` (RCP-386 to RCP-390) |
| ejabberd | compose example "Customized Example" in `CONTAINER.md` of ejabberd 26.09 at `5ef8f25` (DEC-300), image `26.09.1`, `./conf/ejabberd.yml` not rendered (DEC-301), `restricted` with `NET_BIND_SERVICE` (DEC-302), admin password required, registration from loopback only (DEC-303), preStop `ejabberdctl stop` (DEC-304), `ERLANG_COOKIE` required (DEC-305), Mnesia on the claim `database`, `kubernetes` generator 1.18.0, level `deploys` (RCP-380 to RCP-384) |
| gitlab | `docker-compose.yml` of sameersbn/docker-gitlab 19.5.5 at `d03fbce`, a third party's packaging (DEC-443), `docker.io/sameersbn/gitlab` 19.5.5 for linux/amd64, root under `baseline`, includes postgresql and valkey, claim `data` at `/home/git/data`, Service `gitlab` on port 80 without SSH (DEC-444), Valkey's password through a template of `resque.yml` (DEC-445), probes on `/users/sign_in` with an hour's startup probe (DEC-446), the six `GITLAB_SECRETS_*` required, `GITLAB_ROOT_PASSWORD` optional (DEC-447), `kubernetes` generator 1.18.0, level `deploys` (RCP-523 to RCP-527) |
| velero | chart `velero` 12.2.5 of vmware-tanzu/helm-charts, Velero 1.18.4 ahead of the chart's 1.18.2 with the chart's CRDs (DEC-452), the AWS plugin 1.14.4, no locations, schedules or backups (DEC-450), S3 keys required through the Secret `velero` (DEC-451), no node agent (DEC-453), `kubernetes` generator 1.18.0, level `deploys` (RCP-532 to RCP-534) |
| loki | chart `loki` 21.6.5 of grafana-community/helm-charts, Loki 3.7.11 in Monolithic mode on filesystem storage (DEC-458), no gateway, caches, canary or rules sidecar (DEC-459), governing Service `loki-headless` by `statefulset_service_name` (DEC-460), the chart's `config.yaml` with `auth_enabled: true` (DEC-461), `kubernetes` generator 1.18.0, level `deploys` (RCP-540 to RCP-543) |
| defectdojo | chart `defectdojo` 1.9.74 of DefectDojo/django-DefectDojo from its HTTP repository, DefectDojo 3.5.400 (DEC-491), includes postgresql and valkey (DEC-492), host and keys required (DEC-493), the initializer as a plain Job (DEC-494), uWSGI with `maxFd` and 1Gi (DEC-495), `kubernetes` generator 1.18.0, level `deploys` (RCP-581 to RCP-584) |
