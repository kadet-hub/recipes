# GitLab

Covers: the recipe `gitlab`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [included-recipes.md](../included-recipes.md): DEC-12
- [recipe-format.md](../recipe-format.md): RCP-40, RCP-262
- [renovate.md](../renovate.md): RCP-16
- [security.md](../security.md): RCP-19
- [sources.md](../sources.md): DEC-11, DEC-20
- [gotify.md](gotify.md): DEC-344
- [jitsi-meet.md](jitsi-meet.md): DEC-306
- [linkding.md](linkding.md): DEC-341
- [open-webui.md](open-webui.md): DEC-78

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
the owner `app` may create databases ([PostgreSQL with pgvector](postgresql.md#postgresql-with-pgvector)). The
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

- RCP-619: The fixtures below `gitlab/tests` MUST pass the secret scan of the
  registry gate, `gitleaks dir` with kadet-hub/registry's
  `policy/gitleaks.toml`, without an ignore rule or allowlist there.

  The gate takes no exceptions for a recipe. The root password of
  `tests/target.yml`, which `tests/smoke` repeats, is built from repeated
  words, so its entropy stays below the 3.5 of the rule `generic-api-key`.
  GitLab refuses a root password that contains `gitlab`, `devops` or a
  part of the user's name, username or email
  (`lib/security/weak_passwords.rb`).

  - Test: manual: `gitleaks dir` over `gitlab/` with the gate's
    `policy/gitleaks.toml`; CI `check` job, report line `smoke`, for the login
    with the password
  - Since: this change

- AC-521 (RCP-523 to RCP-527): `check gitlab --level deploys` passes in CI
  on each Kubernetes minor, and its smoke test clones `root/smoke` after
  the restart. `tests/target.yml` without one of the parameters of
  `recipe.yaml` stops the compile with `Interpolation key` and that key.

Not proven: Git over SSH, mail through SMTP and IMAP, OAuth and LDAP, the
backups and their schedule, an upgrade from an older image, a route or
Ingress in front of the Service with `GITLAB_HTTPS`, the container
registry, Pages, CI with a runner, and a move of an existing
installation's data.

## Implementation inventory

| Value | Setting |
|---|---|
| gitlab | `docker-compose.yml` of sameersbn/docker-gitlab 19.5.5 at `d03fbce`, a third party's packaging (DEC-443), `docker.io/sameersbn/gitlab` 19.5.5 for linux/amd64, root under `baseline`, includes postgresql and valkey, claim `data` at `/home/git/data`, Service `gitlab` on port 80 without SSH (DEC-444), Valkey's password through a template of `resque.yml` (DEC-445), probes on `/users/sign_in` with an hour's startup probe (DEC-446), the six `GITLAB_SECRETS_*` required, `GITLAB_ROOT_PASSWORD` optional (DEC-447), `kubernetes` generator 1.18.0, level `deploys` (RCP-523 to RCP-527) |
