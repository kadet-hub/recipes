# Rocket.Chat

Covers: the recipe `rocketchat`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [renovate.md](../renovate.md): RCP-16
- [sources.md](../sources.md): DEC-10
- [mongodb.md](mongodb.md): RCP-400, RCP-404
- [stirling-pdf.md](stirling-pdf.md): DEC-165

Rocket.Chat is a team chat. Its server, a Meteor application on Node.js,
serves the web client, the REST API and the realtime API on port 3000 and
keeps its data in MongoDB, uploaded files included. Rocket.Chat is MIT
outside its `ee/` directories, whose code is under Rocket.Chat's
Enterprise license and ships in the same image. The repository of its
chart has no license file. The recipe carries no template, file or values
text of the chart.

DEC-324: `rocketchat` is a chart recipe on the chart `rocketchat` 7.1.0 of
RocketChat/helm-charts, tag `rocketchat-7.1.0`, which Rocket.Chat
publishes in the HTTP repository `https://rocketchat.github.io/helm-charts`.
On 2026-11-06 it was the newest release of the chart. The compose files of
RocketChat/rocketchat-compose were considered as the source. DEC-10 puts
the chart first, and their MongoDB runs without authentication.

DEC-325: `rocketchat` runs Rocket.Chat 8.9.1 as
`docker.io/rocketchat/rocket.chat:8.9.1`, pinned to its index for amd64
and arm64. The chart's `appVersion` is 8.6.1, and the notes of the patch
releases 8.6.2 and 8.6.4 list security hotfixes. 8.9.1 was the newest
release on 2026-11-06. The chart's default registry,
`registry.rocket.chat`, fronts the Docker Hub repository that the chart's
`values.yaml` links. On 2026-11-06 it answered manifest requests with 429
and Docker Hub's rate-limit headers, its own anonymous quota used up. The
index's annotations name Rocket.Chat's build run on GitHub Actions.
`tests/values.yaml` sets `image.repository` and `image.tag`, and Renovate
moves the tag there with the class line (RCP-16). Docker Hub listed 9088
tags of the repository on 2026-11-06 and gives no release timestamps for
it, so its updates need none.

DEC-326: Rocket.Chat keeps its data on the included recipe `mongodb` with
the option `replica-set`, on MongoDB 9.0, and `tests/values.yaml` switches
the chart's Bitnami MongoDB subchart off. Rocket.Chat does not name
MongoDB 9.0. The release notes of 8.9.1 name MongoDB 8.0 as the engine
version. The system requirements on docs.rocket.chat, updated on
2026-10-07, ask for MongoDB 8.0 or later. The notes of 8.0.0 drop 5.x and
6.x, deprecate 7.x and ask for 8.2 before the upgrade.
`apps/meteor/server/startup/serverRunning.ts` of 8.9.1 stops the server
below 7.0 and warns below 8.0. MongoDB 9.0 is the release line of
`mongodb` and was chosen for this recipe. `tests/smoke` proves it on
9.0.4, and on kind Rocket.Chat printed `MongoDB Version: 9.0.4` in its
startup banner without a warning.

Against `mongodb` without the option, on kind, Rocket.Chat logged
`Error in InstanceStatus change stream` with `The $changeStream stage is
only supported on replica sets or mongos`. Its admin could still create a
member, and both exchanged messages through the REST API. The replica set
keeps the change stream and the transactions working. The chart's own
subchart runs MongoDB as a replica set of one member as well.

DEC-327: Rocket.Chat connects as the user `rocketchat`, which the option
`users` of `mongodb` creates with `readWrite` on the database `rocketchat`
([MongoDB application users](mongodb.md#mongodb-application-users)). The URL
`mongodb://rocketchat:<password>@mongodb:27017/rocketchat?directConnection=true`
is in the Secret `rocketchat-rocketchat`, which the chart renders from
`externalMongodbUrl`. Without `authSource` the user authenticates in the
URL's database, `rocketchat`. The password is
`applications.mongodb.users.rocketchat.value` and stands in the URL
unencoded, so the README asks for letters and digits, as for open-webui.
Until #131 Rocket.Chat connected as `root`, the only user `mongodb`
created then.

Rocket.Chat 8.9.1 needs no more than `readWrite` on its database. Its one
change stream watches the collection `instances`
(`watchActiveInstances` in `packages/models/src/models/InstanceStatus.ts`).
The package `rocketchat-mongo-config` turns Meteor's oplog tailing off,
so nothing reads `local.oplog.rs`. Besides queries, transactions and
`ping`, Rocket.Chat sends `serverStatus` and `buildinfo`.
`getMongoInfo` in `apps/meteor/server/lib/utils/functions/getMongoInfo.ts`
falls back to `buildinfo` when `serverStatus` fails, which needs
`clusterMonitor`, and then reports the storage engine as `unknown`. The
recipe does not grant `clusterMonitor` for a value in the startup banner
and the statistics.

DEC-328: Rocket.Chat runs as one process, without microservices and NATS.
The chart's default `microservices.enabled: true` runs it as several
services, which its `values.yaml` marks as available to Enterprise users
only, and the chart's own `tests/monolith-values.yaml` turns it off. With
`microservices.enabled: false` alone, helm 4.3.1 still rendered the NATS
subchart, whose condition is `nats.enabled, microservices.enabled`, so
`tests/values.yaml` sets `nats.enabled: false` as well.

DEC-329: Rocket.Chat creates its first admin from the required parameters
and starts with registration closed (DEC-165). The recipe sets `ADMIN_EMAIL`
and `ADMIN_PASS` from `applications.rocketchat.admin_email` and
`applications.rocketchat.admin_password`, the latter through the Secret
`rocketchat`, which the chart's container reads through `extraEnv`.
Rocket.Chat creates the user `admin` from them when no user has the role
`admin` (`insertAdminUserFromEnv` in
`apps/meteor/server/startup/initialData.ts`). `Accounts_RegistrationForm`
is `Disabled`, where Rocket.Chat's default is `Public`. A variable named
after a setting gives the setting its first value only (`overrideSetting`
in `apps/meteor/server/settings/SettingsRegistry.ts`), so an admin can
open registration later. `OVERWRITE_SETTING_Accounts_RegistrationForm` was
considered. It would reset that choice on every start. The setup wizard
stays `in_progress` for the admin's first login. The chart skips it with
`OVERWRITE_SETTING_Show_Setup_Wizard=completed` only together with a
license, and the REST API works without it.

`applications.rocketchat.host` is required and sets `ROOT_URL` to
`https://<host>`, as the chart's `host` does. The image's default
`http://localhost:3000` is no address users reach. Rocket.Chat serves
plain HTTP on port 80 of its Service, and the recipe renders no Ingress or
route, as the chart's `ingress.enabled` defaults to false.

The chart renders no hook and no Role. Its PodMonitor needs the API
`monitoring.coreos.com/v1`, which `check` does not install, so the chart
side renders none. The ServiceAccount keeps the API default
`automountServiceAccountToken: true`, as on the chart side. Uploads go to
GridFS, Rocket.Chat's default `FileUpload_Storage_Type`, and
`/app/uploads` is an `emptyDir`, as the chart's `persistence.enabled`
defaults to false. The recipe is at level `deploys`.

- RCP-402: `rocketchat` MUST render the chart's Deployment, Service,
  ServiceAccount and Secret `rocketchat-rocketchat` with the values of
  DEC-325 to DEC-329, and the Secret `rocketchat` with the key
  `admin-password`.

  - Test: `check rocketchat`; CI `check` job
  - Since: #129

- RCP-403: The `tests/smoke` of `rocketchat` MUST reach Rocket.Chat
  through the Service `rocketchat-rocketchat`, log in as `admin` with the
  role `admin`, create a member, and have the admin and the member each
  read the other's message in the channel `general` through the REST API.
  It MUST require that Rocket.Chat reports MongoDB 9.0, that the replica
  set `rs0` has its member as primary, that Rocket.Chat logged no error
  for its change stream, that a change stream on Rocket.Chat's messages
  delivers the admin's message, and that registration is refused. After
  it deletes the MongoDB and the Rocket.Chat pod, it MUST require the
  member as primary and both messages again.

  - Test: CI `check` job, report line `smoke`
  - Since: #129

- AC-400 (RCP-400 to RCP-403): `check rocketchat --level deploys` passes
  in CI on each Kubernetes minor. On kind, with `rocketchat` compiled
  without the option `replica-set`, `tests/smoke` fails.

- RCP-405: `rocketchat` MUST connect to MongoDB as the user `rocketchat`
  of the option `users` (DEC-327). Its `tests/smoke` MUST require that
  every authenticated connection from Rocket.Chat's pod is one of that
  user, that a change stream as that user delivers the admin's message,
  that `listDatabases` names only `rocketchat` to it, and that it gets
  `Unauthorized` for a read in the database `local`, a write in `admin`,
  `serverStatus` and `createUser`. It MUST require that Rocket.Chat's
  statistics report the storage engine `unknown`, the sign that its own
  `serverStatus` failed. After it deletes the MongoDB pod, it
  MUST require the user with `readWrite` on `rocketchat` as its only role.

  - Test: CI `check` job of `rocketchat`, report line `smoke`
  - Since: #131

- AC-401 (RCP-404, RCP-405): `check mongodb --level deploys` and
  `check rocketchat --level deploys` pass in CI on each Kubernetes minor.
  A compile of `mongodb/tests/target.yml` of the parent commit, alone and
  with `recipes.mongodb.replica-set`, gives the same files with #131 as
  without it.

## Implementation inventory

| Value | Setting |
|---|---|
| rocketchat | chart `rocketchat` 7.1.0 of RocketChat/helm-charts from its HTTP repository (DEC-324), Rocket.Chat 8.9.1 from Docker Hub (DEC-325), includes mongodb with `replica-set` on MongoDB 9.0 (DEC-326) and `users`, as its user `rocketchat` (DEC-327), one process without NATS (DEC-328), first admin from parameters and registration closed (DEC-329), `kubernetes` generator 1.18.0, level `deploys` (RCP-402, RCP-403, RCP-405) |
