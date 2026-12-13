# Mattermost

Covers: the recipe `mattermost`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [included-recipes.md](../included-recipes.md): DEC-4, DEC-12
- [proof.md](../proof.md): RCP-9, RCP-25, RCP-243
- [recipe-format.md](../recipe-format.md): RCP-7, RCP-42, RCP-66, RCP-262
- [renovate.md](../renovate.md): RCP-16
- [sources.md](../sources.md): DEC-10, RCP-23
- [matrix-synapse.md](matrix-synapse.md): DEC-283
- [postgresql.md](postgresql.md): RCP-60

Mattermost is a team chat server with channels, direct messages, file
sharing and a REST API. Its free edition is Team Edition, which Mattermost
builds from the open source part of mattermost/mattermost and publishes as
the image `docker.io/mattermost/mattermost-team-edition`. Team Edition has
no OpenID Connect. Mattermost's documentation offers OpenID Connect only on
its commercial plans, and the open source part carries GitLab as its only
SSO provider (`server/channels/app/oauthproviders/` of v12.0.2). The recipe
therefore has no OIDC parameters.

DEC-290: `mattermost` is a chart recipe on the chart
`mattermost-team-edition` 6.6.111 of mattermost/mattermost-helm,
Apache-2.0, from the HTTP repository `https://helm.mattermost.com`. The
chart's README marks it as no longer supported and points new deployments
to the Mattermost Operator. Mattermost's release automation still
publishes a chart version with every server release. 6.6.111 of
2026-11-05 moved its `appVersion` to 12.0.2, as the commits before it did
for each release since 11.9.0. The repository publishes no OCI artifact,
so the `Source` line takes the HTTP form of RCP-23.

| Alternative | Why it was not taken |
|---|---|
| The Mattermost Operator, chart `mattermost-operator` 1.0.5 | It runs Mattermost from the custom resource `Mattermost` of `installation.mattermost.com/v1beta1`. No kadet-hub generator renders that kind, so the application recipe would stop on a gap (RCP-7) until one exists. |
| The chart `mattermost` 2.8.1 of the same repository, without the operator | It runs Enterprise Edition, follows the ESR releases (11.7) and renders no claim for files, which it expects in S3. |
| The image as a designed recipe | DEC-10 puts the project's chart first. |

DEC-291: `mattermost` runs Mattermost 12.0.2, the chart's `appVersion`.
The chart writes the image as `mattermost/mattermost-team-edition` with
the tag `12.0.2@sha256:<digest>`. `check` drops the digest only on the
recipe's side (RCP-9), and a class file names the registry (RCP-66), so
`tests/values.yaml` sets `image.repository` to
`docker.io/mattermost/mattermost-team-edition` and `image.tag` to `12.0.2`.
The recipe pins the digest the chart pins, an index with an image for
amd64 only. 12.1.0 was a pre-release on 2026-11-05. Renovate moves the
image and the tag in `tests/values.yaml` with Mattermost's releases
(RCP-16), as for semaphore, because the chart only follows the image.

DEC-292: The database is the included recipe `postgresql` (DEC-4,
DEC-12). The chart passes Mattermost the connection string in `MM_CONFIG`
from its Secret `<fullname>-mattermost-dbsecret`, which it builds from
`externalDB.externalConnectionString`. CloudNativePG generates the
password and keeps it only in the Secret `postgresql-cluster-app`. The
connection string in `tests/values.yaml` leaves the password out,
`app@postgresql-cluster-rw:5432/app?sslmode=require&connect_timeout=10`,
and `extraEnvVars` sets `PGPASSWORD` from that Secret. lib/pq 1.12.3,
Mattermost's PostgreSQL driver (`server/go.mod` of v12.0.2), reads the
variable for a password the string does not name. `sslmode=require`
encrypts the connection without verifying the server's certificate,
because CloudNativePG signs it with its own CA. The recipe reads the
names from `applications.postgresql` (RCP-60). The key `uri` of
`postgresql-cluster-app` as `MM_CONFIG` was considered. The chart reads
`MM_CONFIG` only from its own Secret.

With a connection string in `MM_CONFIG`, Mattermost keeps its
configuration in the database. The chart's Secret `<fullname>-config`
adds `MM_<SECTION>_<SETTING>` variables, which override that configuration
and lock the setting in the System Console.

DEC-293: `mattermost` runs as the image's user `mattermost`, UID, GID and
`fsGroup` 2000 in its `/etc/passwd`, with `allowPrivilegeEscalation: false`
and all capabilities dropped, by `securityContext` and
`containerSecurityContext` in `tests/values.yaml`. That passes Pod
Security `restricted`. The image has no shell. Mattermost writes its logs
and server plugins below `/mattermost` in the container, so the root
filesystem stays writable. The chart's default sets no security context
and was considered. The image would still run as 2000, but the namespace
would need `baseline`.

DEC-294: `tests/values.yaml` sets `MM_TEAMSETTINGS_ENABLEOPENSERVER` to
`"false"` in the chart's `config`. Mattermost's default is the same. The
variable locks the setting, so a System Console change cannot open
sign-up while the target says otherwise. Without open sign-up, accounts
come from the admin or from an invitation.

DEC-295: The Job `mattermost-admin` creates the first admin from
`applications.mattermost.admin.username`, `.admin.email` and
`.admin.password` through `POST /api/v4/users`, once
`/api/v4/system/ping` answers through the Service. Mattermost has no
setting for an initial account. Until the first account exists, it makes
the first account created through sign-up a system admin, also with open
sign-up off (`CreateUserFromSignup` in `server/channels/app/user.go` and
`CreateUser` in `server/channels/app/users/users.go` of v12.0.2). On kind
the first sign-up to the recipe without the Job got 201 with the roles
`system_admin system_user`, and with the Job 403.

Once an account exists, Mattermost answers the Job's request with 403 and
`api.user.create_user.no_open_server`, or with 400 and
`app.user.save.username_exists` when open sign-up is on. The Job then
completes and changes nothing, also when the target's password differs
from the account's. A sign-up between the pod's readiness and the Job's
request would still become the admin, so the README asks to expose the
Service only after the Job completed.

The Job runs `docker.io/curlimages/curl` 8.23.0, the image of the curl
project, as its user `curl_user`, UID 100, which passes Pod Security
`restricted`. curl writes each parameter into the request as a JSON string
through `--variable` and `{{name:json}}`, so quotes and backslashes in a
password reach Mattermost unchanged. The password comes from the Secret
`mattermost-admin`, which only the recipe renders (Referenced Secret,
RCP-243). `tests/values.yaml` adds the same Job through the chart's
`extraDeploy`, as a user would next to the chart, and `check` compares it
without the labels the API server generates for a Job (RCP-9). The Job
goes 600 seconds after it finished, as `matrix-synapse-admin` does
(DEC-283).

| Alternative | Why it was not taken |
|---|---|
| `mmctl --local` by hand after the first rollout, as the README said up to #122 | Until someone runs it, the first sign-up becomes the admin. |
| An init container through `extraInitContainers` that runs `mattermost import bulk` with the admin as a user line of a Secret | On an empty database the import first runs Mattermost's app migrations, and the first of them saves the configuration. The import opens the configuration store read-only (`InitDBCommandContextCobra` in `server/cmd/mattermost/commands/init.go`), so it stopped on kind with `configuration store is read-only`, and the pod never started. |
| `mmctl --local` in a container of Mattermost's pod | The image has no shell to wait for the socket of local mode, and the container would restart once the account exists. |
| A login with the target's password when Mattermost refuses the request | It would fail the Job after a password change in Mattermost and with multi-factor authentication. |
| `MM_TEAMSETTINGS_ENABLEUSERCREATION: "false"` against the first sign-up | It also refuses every invitation (`CreateUserWithInviteId`, `CreateUserWithToken`). |

The Job ends well whether or not an account exists:

```mermaid
sequenceDiagram
    accTitle: The first admin of mattermost
    accDescr: The Job waits until Mattermost answers and then asks for the admin's account. Mattermost refuses it once an account exists, and the Job completes without a change. Left out is every other answer, which fails the Job, such as the one to a free name with open sign-up on.
    participant job as Job mattermost-admin
    participant app as Mattermost
    loop Until it answers
        job->>app: /api/v4/system/ping through the Service
    end
    job->>app: POST /api/v4/users with the admin
    alt No account exists
        app-->>job: 201, created as system admin
    else Accounts exist, open sign-up off
        app-->>job: 403, no_open_server
    else Admin name taken, open sign-up on
        app-->>job: 400, username_exists
    end
    Note over job: completes, deleted 600 seconds later
```

The chart renders the claims `mattermost-mattermost-team-edition` for
files, 10Gi, and `mattermost-mattermost-team-edition-plugins` for the web
app's plugins, 1Gi, with ReadWriteOnce. The recipe keeps the chart's names
for a release named `mattermost`, so a release replaced by the recipe
keeps its claims. The Service is `mattermost-team-edition` on port 8065.
The chart's Ingress, its HTTPRoute and its MySQL subchart are off by
default or by `tests/values.yaml` and not part of the recipe. Its Helm
test `Pod/mattermost-mattermost-team-edition-test` is left out (RCP-25).
The ConfigMap with the test's script is no hook, so the recipe renders it
with the chart's text and `mattermost.yml.LICENSE` (RCP-42).

- RCP-370: `mattermost` MUST render the chart's Deployment, Service,
  Secrets, claims and test ConfigMap with the values of DEC-291 to DEC-294
  and `docker.io/mattermost/mattermost-team-edition:12.0.2` pinned to its
  index, and the Job `mattermost-admin` of DEC-295 that `tests/values.yaml`
  adds through `extraDeploy`.

  - Test: `check mattermost`; CI `check` job
  - Since: #122; the Job: #130

- RCP-371: `mattermost` MUST connect to the Cluster of `postgresql` with a
  connection string without a password and `sslmode=require`, and MUST set
  `PGPASSWORD` from the key `password` of `<cluster>-app`.

  - Test: CI `check` job, report line `smoke`
  - Since: #122

- RCP-372: The `tests/smoke` of `mattermost` MUST require no Pod Security
  warning from a server-side dry run of the label
  `pod-security.kubernetes.io/enforce: restricted` on its namespace, and
  `status: OK` from `/api/v4/system/ping` through the Service. It MUST
  wait for the Job `mattermost-admin` to complete and log in as its admin.
  Through the API it MUST read the image tag as `Version` with
  `BuildEnterpriseReady` `false` from the client configuration, and get
  403 for a sign-up without an invitation. As the admin it MUST create a
  team, a channel and a second user, and post a message with a file. The
  second user MUST read the message and the file, and read both again
  once the pod was deleted and its successor is ready. The Job run again
  MUST complete, leave the number of accounts as it was, and the admin
  MUST still log in.

  The message comes from PostgreSQL and the file from the claim, so the
  read after the restart needs both.

  - Test: CI `check` job, report line `smoke`
  - Since: #122; the Job: #130

- RCP-373: The README of `mattermost` MUST say that the Job
  `mattermost-admin` creates the first admin and leaves existing accounts
  as they are, and that the Service is to be exposed only after the Job
  completed.

  - Test: manual: review
  - Since: #122; the Job: #130

- RCP-374: `mattermost` MUST take the first admin's username, email
  address and password from `applications.mattermost.admin.username`,
  `.admin.email` and `.admin.password`, and MUST leave them unset. The Job
  `mattermost-admin` MUST create the account as a system admin when
  Mattermost has none, and MUST complete without a change when Mattermost
  refuses the request because accounts exist.

  - Test: `check lint` (RCP-262); CI `check` job, report line `smoke`
  - Since: #130

- AC-370 (RCP-370 to RCP-372, RCP-374): `check mattermost --level
  deploys` passes in CI on each Kubernetes minor, with differences of the
  classes Selector scheme, Explicit default, Derived name and Referenced
  Secret only, and its smoke test reads the message and the file after the
  restart and the Job's second run creates no account.

## Implementation inventory

| Value | Setting |
|---|---|
| mattermost | chart `mattermost-team-edition` 6.6.111 of mattermost/mattermost-helm from its HTTP repository, unsupported upstream (DEC-290), Team Edition 12.0.2 (DEC-291), includes postgresql with `PGPASSWORD` (DEC-292), UID 2000 under `restricted` (DEC-293), open sign-up off (DEC-294), first admin from the Job `mattermost-admin` (DEC-295), `kubernetes` generator 1.18.0, level `deploys` (RCP-370 to RCP-374) |
