# ejabberd

Covers: the recipe `ejabberd`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [recipe-format.md](../recipe-format.md): DEC-16, RCP-40
- [security.md](../security.md): RCP-19
- [sources.md](../sources.md): DEC-10, DEC-21, RCP-23, RCP-37
- [pihole.md](pihole.md): DEC-28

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
byte for byte at the mount target, renders nothing ([Compose sources](../sources.md#compose-sources)). The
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

## Implementation inventory

| Value | Setting |
|---|---|
| ejabberd | compose example "Customized Example" in `CONTAINER.md` of ejabberd 26.09 at `5ef8f25` (DEC-300), image `26.09.1`, `./conf/ejabberd.yml` not rendered (DEC-301), `restricted` with `NET_BIND_SERVICE` (DEC-302), admin password required, registration from loopback only (DEC-303), preStop `ejabberdctl stop` (DEC-304), `ERLANG_COOKIE` required (DEC-305), Mnesia on the claim `database`, `kubernetes` generator 1.18.0, level `deploys` (RCP-380 to RCP-384) |
