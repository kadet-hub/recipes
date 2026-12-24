# Nextcloud

Covers: the recipe `nextcloud`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [included-recipes.md](../included-recipes.md): DEC-13, RCP-48, RCP-51
- [recipe-format.md](../recipe-format.md): DEC-16, RCP-40, RCP-42
- [security.md](../security.md): RCP-19
- [sources.md](../sources.md): RCP-23

Nextcloud is the first parent. The stack is four recipes, written in this
order:

| Recipe | Source | Role |
|---|---|---|
| `cnpg` | `oci://ghcr.io/cloudnative-pg/charts/cloudnative-pg:0.29.1@sha256:3245fa051bb21d0dd9246272f57a2760b4234817a164a3167d2a1e7fb9f63fd9`, CloudNativePG 1.30.1, Apache-2.0 | prerequisite of `postgresql`: the operator, its webhooks and, as option `crds`, its CRDs |
| `postgresql` | `oci://ghcr.io/cloudnative-pg/charts/cluster:0.9.0@sha256:c8130c6573ab59e7629390ee5c468e5bc3d8536e6ec4ca8deea1aee792c4a9e5`, Apache-2.0 | included by `nextcloud`: one CloudNativePG Cluster |
| `valkey` | `oci://ghcr.io/valkey-io/valkey-helm/valkey:0.12.0`, on `main` since #10 | included by `nextcloud`: distributed cache and transactional file locking |
| `nextcloud` | `oci://ghcr.io/nextcloud/helm/nextcloud:9.4.7@sha256:e685e17c83e5a561b67cc2bda6a0200ba8d3ca224509f34aa62a9905f85ca737`, AGPL-3.0 | the parent: Nextcloud 35.0.4, its route and its background jobs |

The three new charts are published on ghcr.io by the projects' own GitHub
organizations, as RCP-23 requires. The nextcloud organization describes
its chart as community maintained. The OCI package of chart 9.4.7 has the
SHA-256 `34c05b2c90aaeb11c450a30ac501b1fe575a33ea9bf0a8c736aaa248d8cf265f`.
The GitHub release asset `nextcloud-9.4.7.tgz` has
`b95ff8595a0d90509ab9fe3512961a145bddda18985d24536919f4ca6961dc61` and
differs from it in the chart's `README.md` alone. For 9.4.1 the two were
the same file. Nextcloud 35.0.4, released on 2026-12-10, is the chart's
`appVersion` and was the newest stable release on 2026-12-24.

Against 9.4.1, the chart 9.4.7 changes no template. It moves `appVersion`
from 35.0.2 to 35.0.4, the default tag of the metrics exporter from 0.9.1
to 0.9.2 and the subchart `collabora-online` from 1.1.60 to 1.3.9. The
recipe renders neither of the last two.

Nextcloud's admin manual for version 35 lists Valkey as a Redis-compatible
backend for the distributed cache and for transactional file locking
(`caching_configuration.rst` of nextcloud/documentation `stable35`). Formal
tests run against Redis with the `redis` PHP extension and against Valkey
with Nextcloud's own `KeyValueCache`, added in 34.0.2. For that cache the
manual supports Valkey 9 except numbered databases in cluster mode. The
image configures the `redis` extension from `REDIS_HOST`, so Valkey 9.1.2
of `valkey` in standalone mode runs on a combination that the manual
expects to work but does not test. Nextcloud server uses no RabbitMQ. The
manual names it only for the Euro-Office document server.

The chart runs `docker.io/library/nextcloud:35.0.4-apache`, the Docker
official image built from nextcloud/docker, which the recipe pins as
`35.0.4-apache@sha256:5595ae2387a168ecb18f68deb26bd6d18da38e10da689a1b229cc74a231a40cc`.
Apache starts as root and serves as `www-data`, UID 33, so the target's
namespace needs the Pod Security level `baseline`. With an external
database the chart renders no init container that waits for it. The
image's entrypoint retries `occ maintenance:install` up to ten times
(`docker-entrypoint.sh` of nextcloud/docker), which has to outlast the
Cluster's start on kind. That is not measured yet.

The entrypoint installs only on the first start. It copies `version.php`
onto the claim before the install, and a later start that finds the file
skips the install, so a container restarted during the install never
installs. The chart's liveness probe restarts a container that has not
answered on `/status.php` after about 30 seconds. The recipe therefore
enables the chart's `startupProbe`, which holds the liveness probe back
for up to 330 seconds.

## Exposure

The chart renders an HTTPRoute that attaches to a Gateway the cluster
already runs (`httpRoute.parentRefs`). It has the host names, two
`RequestRedirect` rules from `/.well-known/carddav` and
`/.well-known/caldav` to `/remote.php/dav`, and one rule to the Service
`nextcloud` on port 8080. The recipe keeps that route. TLS, the certificate
and the listener belong to the Gateway, and the listener must admit routes
from the target's namespace. The target names the Gateway, optionally its
listener, and the host.

Behind the Gateway Nextcloud receives plain HTTP. The chart's
`phpClientHttpsFix` sets `OVERWRITEPROTOCOL=https`, so Nextcloud builds
`https://` links, and `nextcloud.host` and `trustedDomains` take the host.
The image writes `NEXTCLOUD_TRUSTED_DOMAINS` into `config.php` when it
installs Nextcloud (nextcloud/docker README), so a later change of the host
needs `occ config:system:set trusted_domains`. `TRUSTED_PROXIES` depends on
the addresses of the Gateway implementation's proxies and has no default.
Without it Nextcloud takes the proxy's address for the client's.

Gateway API's standard channel has no request body limit. A limit is a
policy of the Gateway implementation and is set on the Gateway's side. The
image caps PHP uploads at `PHP_UPLOAD_LIMIT`, 512M by default, which a
target raises in `components.nextcloud.env`. The route sets no timeouts,
as the chart's default values set none.

Four generator changes came first, in the `kubernetes` generator 1.8.0
(kadet-hub/generators#107) and 1.9.0 (#109):

- The `kubernetes` generator 1.7.0 renders a route only below a Gateway it
  renders itself (`gateways.<gateway>.routes`), and a redirect only with
  scheme, port and status code. The chart's route needs `parentRefs` to a
  Gateway outside the inventory and a redirect `path` of type
  `ReplaceFullPath`.
- The same generator fails the compile on a webhook with
  `failurePolicy: Fail` and no CA (`webhooks.py`). The CloudNativePG
  operator writes the CA into its webhook configurations itself, so its
  chart renders none, and `cnpg` does not compile until the inventory
  can declare that.
- The operator writes that CA only into the webhook configurations
  `cnpg-mutating-webhook-configuration` and
  `cnpg-validating-webhook-configuration` (`internal/configuration` of
  CloudNativePG 1.30.1), and the generator named both
  `<namespace>-<component>`. The operator crash-looped on kind until the
  names could be set.
- A container mounts each volume once, because `volume_mounts` is keyed by
  volume name. Nextcloud's chart mounts its claim `nextcloud-main` at six
  paths.

RCP-48 then moves `valkey` and `postgresql` to the `kubernetes` version
that `nextcloud` pins.

## First version

The first version is one Nextcloud replica with what it needs to hold real
files. The rest waits for later recipes or options (OQ-12):

| Part | First version | Why |
|---|---|---|
| Database | `postgresql` | Nextcloud's chart supports an external PostgreSQL with credentials from a Secret (`externalDatabase.existingSecret`) |
| Cache, file locking | `valkey` | `externalRedis.existingSecret` reads the password from `valkey-auth` |
| Background jobs | chart `cronjob`, `type: sidecar` | `/cron.sh` runs next to Apache in the same pod. The `cronjob` type runs a Kubernetes CronJob that needs the same ReadWriteOnce claim on the same node, which the chart leaves to a pod affinity the user writes. |
| Storage | chart `persistence` and `nextcloudData` | one claim for `/var/www/html`, one for the data directory, so the data can use another storage class and be backed up on its own; 8Gi each and the storage class are settings |
| Admin account | Secret `nextcloud`, as the chart renders it | the password is a ref the target sets (RCP-19) |
| Host and proxy | `phpClientHttpsFix`, `nextcloud.host`, `trustedDomains` | Exposure; `TRUSTED_PROXIES` is a setting |
| Upload size | on the Gateway's side | Exposure |
| SMTP | option `mail` | the chart's `nextcloud.mail` (DEC-347) |
| notify_push | not rendered | the chart has no support; the Client Push app needs its own daemon (nextcloud/notify_push) behind a path of the route |
| Office | not rendered | Collabora publishes `oci://ghcr.io/collaboraonline/charts/collabora-online`; ONLYOFFICE-based servers such as Euro-Office also need RabbitMQ |
| imaginary | option `imaginary` | the chart's `imaginary.enabled` (DEC-485); previews work without it |
| Metrics | not rendered | the chart's `metrics.enabled` can become an option |
| Backups | not rendered | the object store, the snapshot class and the backup tool belong to the cluster; the README says how (DEC-18, RCP-64) |
| More replicas | not rendered | the chart's `Recreate` strategy and ReadWriteOnce claims allow one pod |

The target sets `applications.nextcloud.host`,
`applications.nextcloud.gateway.name` and
`applications.nextcloud.gateway.namespace`, and as refs
`applications.nextcloud.admin.password` and `applications.valkey.password`
(RCP-51). `applications.nextcloud.gateway.section`, the listener's
`sectionName`, is optional.

## The option `mail`

The option `mail`, which a target includes as `recipes.nextcloud.mail`,
renders what the chart renders with `nextcloud.mail.enabled`. The Secret
`nextcloud` gets the keys `smtp-host`, `smtp-username` and
`smtp-password`. The containers `nextcloud` and `nextcloud-cron` get
`MAIL_FROM_ADDRESS`, `MAIL_DOMAIN`, `SMTP_SECURE`, `SMTP_PORT` and
`SMTP_AUTHTYPE` as values and `SMTP_HOST`, `SMTP_NAME` and
`SMTP_PASSWORD` from that Secret. The cron sidecar takes its env from
`components.nextcloud.env`, so the option sets the variables once.

DEC-347: `nextcloud` configures outgoing mail through the image's
variables, in the option `mail`. The image's `config/smtp.config.php`
sets the mail server from them on every request, once `SMTP_HOST`,
`MAIL_FROM_ADDRESS` and `MAIL_DOMAIN` are set (`.config/smtp.config.php`
of nextcloud/docker). Nextcloud reads `config.php` first and every
`*.config.php` after it, and a later file overrides a key (`readData` in
`lib/private/Config.php` of nextcloud/server `stable35`). With the
option, the admin settings no longer change the mail server. The target
sets `applications.nextcloud.mail.from_address`, `.domain`,
`.smtp.host`, `.smtp.name` and, as a ref, `.smtp.password` (RCP-19). The
chart's defaults for them, such as `domain.com` and `pass`, are
placeholders. `.smtp.secure`, `.smtp.port` and `.smtp.authtype` default
to the chart's `ssl`, 465 and `LOGIN`. Leaving the mail server to the
admin settings, as the first version did, was considered. It would live
only in `config.php` on the claim, where no target can declare it.

- RCP-421: With the option `mail`, `nextcloud` MUST render the Secret
  keys and the eight variables that the chart renders with
  `nextcloud.mail.enabled`, from `applications.nextcloud.mail`. Without
  the option, it MUST compile to the same files as before the option
  existed.

  `tests/target.yml` includes the option, and `tests/values.yaml` enables
  `nextcloud.mail` with the same values. The smoke test sends no mail, so
  the SMTP server of both is a placeholder.

  - Test: `check nextcloud`; manual: compile of `tests/target.yml`
    without the option, compared with its compile at #173
  - Since: #177

## The option `imaginary`

The option `imaginary`, which a target includes as
`recipes.nextcloud.imaginary`, renders what the chart renders with
`imaginary.enabled`: the Deployment and the Service `nextcloud-imaginary`.
The container runs `docker.io/h2non/imaginary:1.2.4`, the chart's default,
pinned by digest, on port 9000 as user 1000 and with the chart's `/health`
probes. The Service listens on port 80, as the chart's does.

DEC-485: The option renders the chart's objects and does not configure
Nextcloud. The chart's `imaginary.enabled` sets no `preview_imaginary_url`
and no preview provider, and the image has no variable for the provider
list. `enabledPreviewProviders` is an array in `config.php`, and the
`NC_` variables that Nextcloud reads take only strings (`Config.php` of
nextcloud/server `stable35`). A target therefore sets
`NC_preview_imaginary_url` in `components.nextcloud.env` and lists
`OC\Preview\Imaginary` in `enabledPreviewProviders`, as the README says.
Rendering a ConfigMap with that list was considered. It would write a
`*.config.php` that overrides the admin's settings, as the option `mail`
does for the mail server, for a setting that the chart leaves alone.

- RCP-573: With the option `imaginary`, `nextcloud` MUST render the
  Deployment and the Service `nextcloud-imaginary` that the chart renders
  with `imaginary.enabled`. Without the option, it MUST compile to the
  same files as before the option existed.

  `tests/target.yml` includes the option, and `tests/values.yaml` sets
  `imaginary.enabled`. The smoke test waits for the Deployment to be
  available and does not request a preview.

  - Test: `check nextcloud`; manual: compile of `tests/target.yml`
    without the option, compared with its compile at #177
  - Since: #210

## Backups

The recipe renders no backup (DEC-18). The admin manual's backup guide for
version 35 lists what to retain: the config, custom apps, theme and data
folders and the database (`admin_manual/maintenance/backup.rst` of
nextcloud/documentation `stable35`). In this recipe the config, custom apps
and themes are sub paths of the claim `nextcloud-nextcloud`, and the data
directory is the claim `nextcloud-nextcloud-data`.

The guide puts the instance into maintenance mode first, so that the
database and the files describe the same state. The Barman Cloud Plugin
archives WAL continuously, so the Cluster can be restored to a time inside
the maintenance window.

The `cloudnative-pg` generator 1.1.2 renders the database backup. A target
adds `object_stores`, `scheduled_backups` and
`clusters.postgresql.backup.object_store` to `generators.cloudnative-pg`.
The plugin and the Secret with the object store credentials are the
target's. The README's snippet compiles with `tests/target.yml` and renders
the ObjectStore, the ScheduledBackup and the plugin entry in the Cluster's
`plugins`.

Valkey needs no backup. The image configures it from `REDIS_HOST` as
`memcache.distributed` and `memcache.locking` and as the PHP session store
(`redis.config.php` and `entrypoint.sh` of nextcloud/docker `35/apache`).
Losing it empties the cache, drops the file locks and logs users out. The
recipe's claim and `appendonly yes` only carry that state across a restart.

- RCP-64: The README of `nextcloud` MUST have a section "Backups" that
  names what a target backs up and how: the database through the Barman
  Cloud Plugin, the two claims, and maintenance mode around the backup. It
  MUST say that Valkey needs no backup.

  The recipe renders none of it (DEC-18), so the README is the only place
  that tells a target which objects hold state.

  - Test: manual: review; compile of the README's snippet with
    `tests/target.yml`
  - Since: #43

## Proof

All four are at level `deploys`. `nextcloud`'s `tests/values.yaml` switches
off the chart's internal SQLite database and its subcharts. It sets
`externalDatabase` to type `postgresql` with the Secret
`postgresql-cluster-app` and `externalRedis` to the Service `valkey` with
the Secret `valkey-auth`, and enables `httpRoute` towards the Gateway of
`check`, `persistence`, `nextcloudData`, `cronjob`, `phpClientHttpsFix` and
`startupProbe`.
`tests/target.yml` sets the matching recipe values and the Valkey
password.

`tests/smoke` waits for the Cluster to be ready. Through the Gateway, with
the route's host name, `status.php` reports `"installed":true` and a file
written over WebDAV as the admin reads back, which needs the database, the
file locking and the data claim. In the pod,
`occ config:system:get memcache.locking` names the Redis backend. The two
well-known redirects are proven at `renders` only. cloud-provider-kind
0.12.0 translates a `RequestRedirect` with its host name and status code
and drops its `path` (`pkg/gateway/httproute.go`), so on kind the redirect
would keep the path.

The chart is AGPL-3.0. The first version copies no text from its
templates, so RCP-42 does not apply to it, and DEC-16 publishes it under
Apache-2.0. Of the 59 lines of 30 characters or more in the recipe's four
class files, options included, one occurs verbatim in the chart 9.4.7
(templates, `files/`, `values.yaml`): the label
`app.kubernetes.io/monitor: enabled`.

## Decisions

DEC-18: `nextcloud` renders no backup, formerly OQ-11. Its README says in
a section "Backups" what a target backs up and how (RCP-64). Every part of
a backup needs something the cluster provides. The database needs an object
store with credentials and the Barman Cloud Plugin, which no recipe
installs. The claims need a CSI driver with a VolumeSnapshotClass or a
file-level tool such as Velero. `check` has none of these, so a backup the
recipe rendered could not be proven at `deploys`. Rendering the database
backup as an option of `postgresql` was considered. It would add the plugin
as a prerequisite (DEC-13) and the object store as Required parameters
(RCP-40) for a part that no check exercises.

## Open questions

- OQ-12: Do notify_push and an office server become recipes that
  `nextcloud` includes, options of `nextcloud`, or recipes of their own
  that the target combines with it?

## Implementation inventory

| Value | Setting |
|---|---|
| First parent | nextcloud, chart `nextcloud` 9.4.7, Nextcloud 35.0.4, includes postgresql and valkey, requires `gateway-api`, level `deploys` |
| nextcloud option `mail` | `recipes.nextcloud.mail`, the chart's `nextcloud.mail` from `applications.nextcloud.mail` (RCP-421, DEC-347) |
