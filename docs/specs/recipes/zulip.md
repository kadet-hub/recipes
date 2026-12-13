# Zulip

Covers: the recipe `zulip`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [sources.md](../sources.md): DEC-10, DEC-20
- [memcached.md](memcached.md): DEC-153
- [stirling-pdf.md](stirling-pdf.md): DEC-165

Zulip is a team chat whose messages are organized by channel and topic.
One container of `ghcr.io/zulip/zulip-server` runs nginx, the Django
application, the Tornado event server and the queue workers under
supervisord. It keeps its data in PostgreSQL, queues events in RabbitMQ,
caches in memcached and counts rate limits in Redis, and stores uploads
and generated secrets on its claim at `/data`. Zulip and its chart are
Apache-2.0.

DEC-313: `zulip` is a chart recipe on the chart `zulip` 2.3.0 of
zulip/docker-zulip, tag `helm-2.3.0`, which Zulip publishes at
`oci://ghcr.io/zulip/helm-charts/zulip`. It runs
`ghcr.io/zulip/zulip-server:12.3-0`, the chart's `appVersion`, pinned to
its index for amd64 and arm64. On 2026-11-05 2.3.0 was the newest chart
and 12.3-0 the newest image tag. The repository's `compose.yaml` was
considered as the source. DEC-10 puts the chart first, and Zulip's
documentation for Kubernetes starts from the chart.

DEC-314: The chart's Bitnami subcharts give way to the included recipes
`postgresql`, `rabbitmq`, `memcached` and `valkey` (DEC-20).
`tests/values.yaml` switches the four subcharts off and points
`externalPostgresql`, `externalRabbitmq`, `externalMemcached` and
`externalRedis` at their Services, with each password as a `valueFrom` of
the included recipe's Secret, which the chart takes for these values. The
subcharts run images of `bitnamilegacy`, and the PostgreSQL subchart runs
`zulip/zulip-postgresql` 14. Keeping them was considered. They would run a
second PostgreSQL, RabbitMQ and Redis next to the recipes that this
repository proves, and the legacy images get no updates.

Zulip's own PostgreSQL image adds hunspell dictionaries and a stop word
list for its full-text search. The first migration of 12.3
(`zerver/migrations/0001_squashed_0569.py`) falls back to PostgreSQL's
`pg_catalog.english` when the server lacks them and `REMOTE_POSTGRES_HOST`
is set, and logs a warning, as it did on kind. The CloudNativePG image
lacks them, so search on `zulip` stems words less well than on Zulip's
image. Zulip's documentation names the same trade-off for managed
databases. The
migration creates the schema `zulip` and sets the owner's `search_path`,
which the owner of the database `app` may do.

The RabbitMQ Cluster Operator generates the default user's name as well as
its password, in the Secret `rabbitmq-default-user`. The chart's
`externalRabbitmq.user` takes only a string, so `tests/values.yaml` leaves
it empty and sets `SETTING_RABBITMQ_USERNAME` in `zulip.environment` from
the Secret's key `username`. The user reaches the vhost `/`, Zulip's
default.

The included recipe `memcached` has no authentication (DEC-153). The
chart's schema requires a memcached password, so `tests/values.yaml` sets
`externalMemcached.password` to the empty string. Zulip then sets
`MEMCACHED_USERNAME`, but the python-binary-memcached client authenticates
only when a password is set as well. On kind memcached reported
`auth_cmds 0` and items written by Zulip.

DEC-315: `zulip` creates the organization and its owner on the first start
from the required parameters `applications.zulip.administrator` and
`applications.zulip.owner_password`. The chart runs every script of
`postSetup.scripts` on each start, after the migrations, from the ConfigMap
`zulip-post-setup-scripts`. The script `create-organization.sh` of
`tests/values.yaml` runs `manage.py create_realm` when `manage.py
list_realms` shows no organization at the root domain, and passes the
password through `--password-file`, so it does not appear in a process
list. The file belongs to the user `zulip`, because the command runs as
that user and could not open `/dev/stdin` of the root shell. The owner's
login is the server administrator's address, which Zulip requires as
`SETTING_ZULIP_ADMINISTRATOR`. A second address parameter was considered.
One organization on its own server has one person who answers both.

`create_realm` commits the organization in a durable transaction before
`do_create_user` sets the owner's password (`zerver/actions/create_realm.py`
of 12.3), and Zulip rejects a password that is shorter than 8 characters
or that zxcvbn guesses in fewer than 10000 attempts
(`check_password_strength` in `zproject/backends.py`). On kind a password
of twelve `a` left the organization `Zulip` without an owner, and the
script skipped it on every later start. The script therefore runs Zulip's
strength check first and stops before `create_realm` on a weak password,
so the next start tries again. Wrapping both steps in one transaction was
considered. The durable transaction of `do_create_realm` cannot be nested.

After that commit and before the owner, `do_create_realm` creates the
organization's channels, and each channel's event goes to Tornado through
RabbitMQ (`ensure_stream` in `zerver/lib/streams.py`,
`send_event_rollback_unsafe` in `zerver/tornado/django_api.py` of 12.3).
The image waits for PostgreSQL before the migrations and the scripts, but
not for RabbitMQ (`entrypoint.sh` of `12.3-0`). A RabbitMQ that still
refuses connections makes `create_realm` fail with `AMQPConnectionError`
and leaves the organization without an owner. The image ignores the
script's status and starts the server, and every later start skips the
organization. The CI runs 42189666104 on Kubernetes 1.36 and 42478224375,
attempt 2 on 1.35 and attempt 3 on 1.37, failed this way: the smoke
test's first login as the owner got 401 from `fetch_api_key`, and the
smoke test exited 4. The script therefore waits before `create_realm`
until Zulip's own RabbitMQ check, `check_rabbitmq` in
`zerver/views/health.py`, passes. It tries 30 times, 5 seconds apart, and
stops before `create_realm` if RabbitMQ never answers, so the next start
tries again. On kind the 30 tries took 281 seconds. The startup probe ends
a container whose `/health` never passed 300 seconds after its start, after
a delay of 10 seconds and 30 failures 10 seconds apart. A container it ends
during the wait has created nothing, and its next start tries again.
Changed in #146.

On every start, `create-organization.sh` takes this way:

```mermaid
flowchart TD
    accTitle: The first organization of zulip
    accDescr: The script creates the organization only when none exists, the password is strong enough and RabbitMQ answers. With a weak password or without RabbitMQ it creates nothing and the next start tries again. A startup probe that ends the container during the wait is left out.
    exists{"Organization at the root domain?"}
    strong{"Password passes Zulip's strength check?"}
    rabbitmq{"RabbitMQ answers within 30 tries?"}
    create["create_realm creates organization and owner"]
    keep["Nothing changes"]
    stop["Script stops, the next start tries again"]
    server["Zulip's server starts"]
    exists -->|"yes"| keep
    exists -->|"no"| strong
    strong -->|"no"| stop
    strong -->|"yes"| rabbitmq
    rabbitmq -->|"no"| stop
    rabbitmq -->|"yes"| create
    keep --> server
    stop --> server
    create --> server
```

A new organization requires an invitation to join (`invite_required`
defaults to true in `zerver/models/realms.py` of 12.3), and
`OPEN_REALM_CREATION` stays at its default, off, so a new organization
needs a link from `manage.py generate_realm_creation_link`. The chart's
documented way, a creation link opened in a browser after the install, was
considered. Until someone opens it the server has no organization and no
admin, and the defaults for applications with accounts ask for the first
admin from parameters (DEC-165).

DEC-316: `applications.zulip.secret_key` is required and sets
`SECRETS_secret_key` from the Secret `zulip`. Zulip's chart documentation
lists it among the settings a values file must set. Without it the image
generates one into `zulip-secrets.conf` on the claim. Leaving it to the
image was considered. A restored or replaced claim would then log every
user out, and the key would not be in the target's refs.

DEC-317: Zulip serves plain HTTP on port 80, the chart's default with
`CERTIFICATES` unset, and the recipe renders no Ingress or route, as the
chart's `ingress.enabled` defaults to false. TLS ends at a proxy the target
sets up, whose addresses go into `LOADBALANCER_IPS`. Zulip answers a
request without proxy headers only from the loopback. On kind a request
through the Service from another pod got 500, with or without
`X-Forwarded-For`, and `errors.log` named `ProxyMisconfigurationError`.
`tests/smoke` therefore reaches the Service through `kubectl
port-forward`, as the chart's CI does. A proxy that `LOADBALANCER_IPS`
names is not proven.

The chart renders no hook and no Role. The ServiceAccount `zulip` keeps
the API default `automountServiceAccountToken: true`, as on the chart side.
`tests/target.yml` runs one PostgreSQL instance and one RabbitMQ node, so
the proof fits a CI runner. The recipe is at level `deploys`.

- RCP-393: `zulip` MUST render the chart's StatefulSet, Service,
  ServiceAccount, claim `zulip-data` and ConfigMap
  `zulip-post-setup-scripts` with the values of DEC-314 to DEC-316, and the
  Secret `zulip` with the keys `secret-key` and `owner-password`.

  - Test: `check zulip`; CI `check` job
  - Since: #123

- RCP-394: `create-organization.sh` MUST create the organization at the
  root domain with the owner `applications.zulip.administrator` and the
  password `applications.zulip.owner_password` when none exists, and MUST
  leave an existing organization unchanged. It MUST create nothing when
  Zulip's strength check rejects the password.

  - Test: `zulip/tests/smoke`, the owner's login before and after the pod
    is replaced; manual: on kind, a password of twelve `a` left no
    organization and the log line `ZULIP_OWNER_PASSWORD is too weak for
    Zulip.`, and after the Secret got a strong password the next start
    created the organization with the owner (#123)
  - Since: #123

- RCP-394a: `create-organization.sh` MUST wait before `create_realm` until
  Zulip reaches RabbitMQ, and MUST create nothing when RabbitMQ does not
  answer within the wait.

  - Test: `zulip/tests/smoke`, the owner's first login; manual: on kind
    with Kubernetes 1.37.0, RabbitMQ's application stopped for 60 seconds
    from the script's start left the organization without a user before
    the change, and the smoke test exited 4 with the 401; after it, the
    script created the owner once RabbitMQ answered and the smoke test
    passed. With RabbitMQ stopped for the whole wait, the script exited 1
    before `create_realm`, and a run after RabbitMQ answered created the
    organization with the owner (#146)
  - Since: #146

- RCP-395: The `tests/smoke` of `zulip` MUST reach Zulip through the
  Service `zulip`, log in as the owner, and have a member created with
  `manage.py create_user` and the owner each read the other's message in
  the channel `general`. It MUST require that a signup without an
  invitation and a new organization without a creation link are refused.
  After it deletes the Zulip pod and the PostgreSQL primary, it MUST log
  in as the owner again and read both messages. It MUST also require that
  Zulip's queue workers consume RabbitMQ, that memcached holds items
  without a SASL authentication, and that `manage.py check_redis` passes.

  - Test: CI `check` job, report line `smoke`
  - Since: #123

## Implementation inventory

| Value | Setting |
|---|---|
| zulip | chart `zulip` 2.3.0 of zulip/docker-zulip, Zulip 12.3-0, includes postgresql, rabbitmq, memcached and valkey (DEC-314), first organization and owner from parameters by a post-setup script with Zulip's strength check (DEC-315), `SECRETS_secret_key` required (DEC-316), plain HTTP behind a proxy the target sets up (DEC-317), `kubernetes` generator 1.18.0, level `deploys` (RCP-393 to RCP-395) |
