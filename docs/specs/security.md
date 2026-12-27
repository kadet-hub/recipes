# Security

Covers: what a recipe may contain, how `check lint` enforces it, what a reviewer sees of an update, how to report a vulnerability, and the licences of check's dependencies and of the software the recipes deploy.

Named here, defined in other files:

- [ci.md](ci.md): RCP-20, RCP-70, RCP-601
- [distribution.md](distribution.md): OQ-2
- [proof.md](proof.md): RCP-11, RCP-27, RCP-34
- [recipe-format.md](recipe-format.md): RCP-3, RCP-6, RCP-33, RCP-35, RCP-42, RCP-260
- [renovate.md](renovate.md): RCP-21a

A recipe reaches users' machines and clusters through a pinned artifact,
so it is supply chain. The threats below were worked through against
Kapitan 0.36.3, and each requirement names the paths it closes.

An inventory class is not just data. It can add `kapitan.compile` entries:
`external` runs any binary through `subprocess`, `jinja2` renders in a
plain `jinja2.Environment` without sandbox, and `kadet` runs Python it
brings along. The omegaconf resolver `from_file` reads any path the
compiling user can read, and its value can land in compiled output or in a
dependency's source URL, which the consumer workflow fetches outside its
sandbox. Classes merge into shared parameters, so a recipe can change
another application's component, such as its image, without any output
rule noticing. The consumer workflow's sandbox contains much of this, but
the `to-recipe` skill and most users compile locally.

Besides `from_file`, the built-in resolvers of Kapitan 0.36.3 and omegaconf
2.4.0.dev4 were checked for what they read from the compiling host.
`oc.env` returns an environment variable, such as a token that the CI job
or the user's shell holds. `filename`, `parent_filename`, `path` and
`parent_path` return a node flag meant to carry the class file's name and
path on the host. Neither 0.36.3 nor kapicorp/kapitan `master` sets that
flag, so they resolve to `null` today, which also leaves a recipe no use
for them. No built-in resolver reads the clock. `oc.decode` only parses
its argument, and `${oc.decode:${oc.env:X}}` is caught through `oc.env`.
The remaining ones read only the inventory: `oc.create`, `oc.select`,
`oc.deprecated`, `oc.dict.keys`, `oc.dict.values` and Kapitan's key,
merge, conversion and boolean resolvers. Kapitan's `escape` returns its
argument as a literal `${...}` and reads nothing.

- RCP-17: A recipe MUST contain only parameters, `kadet` compile entries
  whose input is a kadet-hub generator pinned by digest in the same
  recipe, `copy` entries of vendored files with a SHA-256 comment, and
  `oci` dependencies on `ghcr.io/kadet-hub/` pinned by digest. It MUST NOT
  use the resolvers `from_file`, `write`, `oc.env`, `filename`,
  `parent_filename`, `path` or `parent_path`.

  This makes a recipe data: with it, a recipe can neither run code nor
  read files, environment variables or its own location on the host at
  compile time. `write` is listed because it writes to keys outside the
  recipe (RCP-18).

  - Test: `check lint`; `check/tests/test_lint.py`
  - Since: #2, #3

- RCP-18: A recipe MUST write parameters only below keys of its own name:
  `components.<name>*`, `applications.<name>`,
  `generators.<generator>.<section>.<name>*`, plus its own entries in
  `kapitan.dependencies` and `kapitan.compile`.

  RCP-3 keeps rendered object names apart. This keeps the inventory apart,
  so a recipe cannot reach into another application's components or bind
  its ServiceAccount through an RBAC entry named after something else.

  - Test: `check lint`; `check/tests/test_lint.py`
  - Since: #2

- RCP-19: A recipe MUST NOT name a ref backend. A value the chart generates,
  such as a password, is a ref whose full tag the target sets, and
  `check lint` MUST reject `?{` in a recipe file.

  The examples' recipes use the `base64` backend so they run anywhere. In a
  user's repository that is a plaintext secret in git.

  - Test: `check lint`; `check/tests/test_lint.py`
  - Since: #2

- RCP-36: `check lint` MUST apply its class file rules, RCP-17 to RCP-19
  among them, to every file of a recipe that can act as a class: each
  `*.yml` and `*.yaml` below the recipe directory, except `tests/`,
  `recipe.yaml` (RCP-260) and the files a `copy` entry of the recipe names
  as input. Every `classes` entry
  of a linted file MUST resolve to a linted file.

  The omegaconf backend loads any YAML file below the classes path that a
  class names, such as `vendor/x.yml` through `.vendor.x`, so a check of
  the root's `*.yml` files alone leaves nested files unchecked. `tests/`
  holds the proof's chart values and target. A `copy` input is vendored
  data, which `check lint` checks for its license (RCP-35) but not as a
  class. Neither is linted as a class, so a recipe must not include them. `check lint` resolves an entry as Kapitan
  0.36.3's omegaconf backend does: a relative entry against the including
  file's directory, an absolute `recipes.<name>.` entry against the
  repository root, `init` before the file of the same name and `.yml`
  before `.yaml`. An entry fails when the backend could try a path
  outside the repository before the linted file, because that path may
  exist in a consumer's inventory. Root files are always linted, even if
  a `copy` entry names them.

  - Test: `check lint`; `check/tests/test_lint.py`
  - Since: #7

## Reporting a vulnerability

- RCP-69: `SECURITY.md` MUST say how to report a vulnerability privately,
  which versions get fixes and how a fix is published, and the README MUST
  link it.

  Reports go through GitHub private vulnerability reporting, which the
  organisation's code security configuration turns on for every public
  repository, or by mail. The newest release of each recipe and of `check`
  gets fixes, and a recipe without a release is fixed on `main`. A fix is
  published as a GitHub security advisory with the affected versions and a
  CVSS score.

  Handling is best effort, without a service level or a response time.
  kadet-hub is run by a private person and nothing is monetised, so the
  maintainer reads the EU Cyber Resilience Act as not applying (recital
  18).

  - Test: manual: `gh api repos/kadet-hub/recipes/private-vulnerability-reporting`
    returns `"enabled": true`
  - Since: #54

## Changes against the base

- RCP-21: A pull request that moves a recipe to a new chart version MUST
  show, apart from the object diff, every image that changed, the `can-i`
  diff of each subject between the old and the new recipe, and any added
  webhook, hostPath volume, privileged container, host namespace, Linux
  capability or host port.

  `renders` compares the recipe with the chart. A compromised chart
  release passes it. This diff is what a reviewer can still catch.

  On a pull request the `check` job passes the base, the first parent of
  the merge commit, as a checkout with `--base`. `check` compiles the
  base's recipe with the base's `tests/target.yml` and generator pins,
  which it verifies as RCP-27 describes, and compares the two compiled
  outputs without a cluster. The report lists each difference on a line
  that starts with `base:` (DEC-345):

  - `image: <old> -> <new>`, for each repository whose references
    differ, `none` on the side without one;
  - `permissions: <subject> in <namespace>: only old: <rule>` or
    `only new: <rule>`, with `cluster-wide` in place of `in <namespace>`
    for a ClusterRoleBinding (DEC-346);
  - `added webhook`, `added hostPath volume`, `added privileged
    container`, `added host namespace` (`hostNetwork`, `hostPID`,
    `hostIPC`), `added capability` (`securityContext.capabilities.add`)
    and `added host port` (`hostPort`), each with its object.

  An image is any reference pinned by digest anywhere in the objects:
  containers, image arguments, environment variables and custom resources.
  RCP-6 pins every container image, so an unpinned image can only sit in a
  field such as a custom resource's or in an environment variable that
  `check lint` lets pass, and is not listed. A hostPath volume is one of a
  pod or a PersistentVolume.

  Without a difference the report says `base: same images, permissions,
  webhooks and host access`. A recipe the base does not have, a base that
  lacks a recipe it includes, a base that does not compile and a compiled
  output given with `--compiled`
  (RCP-34) each get one line that says so. None of these lines decides
  the check, a reviewer does (RCP-21a).

  - Test: `check/tests/test_compare.py` (`Changes`),
    `check/tests/test_check.py` (`BaseChanges`, `GivenOutputs`); CI
    `check` job, report lines `base:` (AC-6)
  - Since: #174; capabilities and host ports: this change

DEC-345: The changes against the base are lines of the `check` report,
which the `check` job writes to its job summary with the rest of the
report. A comment on the pull request was considered. CI runs pull
requests with `permissions: {}` and no secrets (RCP-20), and a fork's
token is read-only, so a comment would need a second workflow on
`workflow_run` that posts with a write token what a fork's run produced.
Every leg of RCP-70 prints the same lines, because they come from the
compiled outputs alone. A local run with `--base` prints them too.

DEC-346: `check` computes the permission diff from the RBAC objects of
both compiled outputs, in the lines of `kubectl auth can-i --list` that
RCP-11 diffs, without asking a cluster. A subject gets the rules of each
Role or ClusterRole a binding gives it, and a ClusterRole with an
`aggregationRule` also those of the ClusterRoles it selects. The rules of
ClusterRoles that aggregate into `view`, `edit` and `admin` go to the
subject `users bound to <role>`, as to the test users of RCP-11. A
binding to a role the output does not render, such as `cluster-admin` or
a role of a prerequisite, is one line with the role's name, so a new
binding to it shows without the rules behind it. Asking `kubectl auth
can-i` would need a third kind cluster per leg with the base applied. It
would add the rules the cluster itself grants, such as those of the
built-in roles and of discovery, which are the same for the old and the
new recipe.

## Kapitan's own limits

Kapitan trusts its inventory: a class may run any binary through an
`external` entry. Recipes change that model, because their classes come
from a third party. RCP-17 and RCP-18 restore it for recipe content. What
Kapitan itself would need once it fetches classes (OQ-2), such as limits
on where a fetched class's dependencies may write, is part of that
feature's design (OQ-6).

## Licences of check's dependencies

DEC-499: The licence rule depends on whether software leaves our hands,
as the owner decided on 2026-12-26. What we only run unmodified and hand
to no third party, such as CI tools, may carry any OSI-approved licence.
What we publish or hand to others, such as this public repository and the
recipes the registry releases, must be permissive (MIT, Apache-2.0, BSD,
ISC, Zlib and similar). An unmodified MPL-2.0 or LGPL file is allowed
there when its licence notice ships with it. Nothing modified under a
copyleft licence goes out.

These entries of `check/uv.lock` are not permissive, by the installed
package metadata on 2026-12-26. All other entries were.

DEC-498: `check` keeps them as unshipped build and CI tooling. `uv`
downloads each from PyPI to the machine that runs `check` or CI, where it
runs unmodified. No recipe and no release bundles or distributes them, so
they cost no fee and put no copyleft obligation on the recipes.

| Package | Licence | Why `check` needs it | Why it creates no obligation |
|---|---|---|---|
| yamllint | GPL-3.0-or-later | `kapitan.cli` imports it at start (`kapitan lint`) | GPL duties attach to conveying the program. `check` runs it unmodified and conveys nothing |
| jinja2-ansible-filters | GPL-3.0 | dependency of copier, which `kapitan.cli` imports at start (`kapitan init`) | the same as yamllint. Kapitan imports it, `check` never calls it |
| certifi | MPL-2.0 | required by Kapitan and requests | MPL duties attach to distributing its files. They stay unmodified in the environment `uv` builds |
| pathspec | MPL-2.0 | dependency of copier and yamllint | the same as certifi |
| kapicorp-reclass | Artistic-2.0 | `kapitan.targets` imports it at start | Artistic-2.0 duties attach to distributing a modified version. It runs unmodified and is not distributed |
| the ShellCheck binary in shellcheck-py (the wrapper is MIT) | GPL-3.0 | only the CI lint of the smoke tests runs it (RCP-601). No permissive shell linter replaces it | it runs on the CI runner, and only its findings leave the job |

Removing one of the first five takes a change in Kapitan.

## Licences of the deployed software

A recipe ships its class files and the upstream text it vendors (RCP-35,
RCP-42), each vendored file with its upstream licence next to it. Of the
87 such licence files on 2026-12-26, 79 are Apache-2.0, 4 MIT, 3
BSD-3-Clause and 1 MPL-2.0. The MPL-2.0 file is the CRD
`rabbitmq-cluster-operator/vendor/rabbitmq.com_rabbitmqclusters.yaml`,
vendored unmodified from cluster-operator v2.23.1 with its licence in
`rabbitmq.com_rabbitmqclusters.yaml.LICENSE`, which DEC-499 allows. A
fetch at compile time was considered. Kapitan 0.36.3's `https`
dependency takes no checksum, and RCP-17 admits only `oci` dependencies
on `ghcr.io/kadet-hub/`.

The software a recipe deploys is not shipped. The cluster pulls each image
from its registry, and the chart or compose file a recipe follows stays
upstream. The table records the upstream terms of that software, read on
2026-12-26 from each project's licence file on its default branch, through
GitHub's licence API or the file itself, and for the open-webui chart from
its `Chart.yaml`. kadet-hub grants no licence for any of it. A user receives
each under the upstream terms.

Running AGPL-3.0 software unmodified, internal users included, carries no
duty to offer its source. Modifying it and letting others use it over a
network would (AGPL-3.0 section 13). MongoDB's SSPL-1.0 extends that duty
to the source of a whole service that offers MongoDB to third parties
(section 13). n8n's Sustainable Use License allows internal business,
non-commercial and personal use only. Clause 4 of the Open WebUI License
forbids changing its branding. Where a licence excepts directories, such
as `enterprise/`, those parts are under a commercial licence and stay off
without a licence key.

| Recipe | Chart | Images |
|---|---|---|
| actual | none | actual-server: [MIT][actualbudget/actual] |
| alloy | [Apache-2.0][grafana/helm-charts] | alloy: [Apache-2.0][grafana/alloy]; prometheus-config-reloader: [Apache-2.0][prometheus-operator/prometheus-operator] |
| authentik | [GPL-3.0][goauthentik/helm] | server: [MIT except `authentik/enterprise/`][goauthentik/authentik] |
| blackbox-exporter | [Apache-2.0][prometheus-community/helm-charts] | blackbox-exporter: [Apache-2.0][prometheus/blackbox_exporter] |
| cadvisor | none | cadvisor: [Apache-2.0][google/cadvisor] |
| cert-manager | [Apache-2.0][cert-manager/cert-manager] | controller, cainjector, webhook, acmesolver: [Apache-2.0][cert-manager/cert-manager] |
| clickhouse | none | clickhouse-server: [Apache-2.0][ClickHouse/ClickHouse] |
| cnpg | [Apache-2.0][cloudnative-pg/charts] | cloudnative-pg: [Apache-2.0][cloudnative-pg/cloudnative-pg] |
| defectdojo | [BSD-3-Clause][DefectDojo/django-DefectDojo] | defectdojo-django, defectdojo-nginx: [BSD-3-Clause][DefectDojo/django-DefectDojo] |
| ejabberd | none | ejabberd: [GPL-2.0 with an OpenSSL exception][processone/ejabberd] |
| external-dns-powerdns | [Apache-2.0][kubernetes-sigs/external-dns] | external-dns: [Apache-2.0][kubernetes-sigs/external-dns] |
| external-secrets | [Apache-2.0][external-secrets/external-secrets] | external-secrets: [Apache-2.0][external-secrets/external-secrets] |
| forgejo | [MIT][forgejo-helm/forgejo-helm] | forgejo: [GPL-3.0-or-later][forgejo/forgejo] |
| fritz-exporter | none | fritz_exporter: [Apache-2.0][pdreker/fritz_exporter] |
| ghost | none | ghost: [MIT][TryGhost/Ghost] |
| gitea | [MIT][gitea/helm-gitea] | gitea: [MIT][go-gitea/gitea] |
| gitlab | none | sameersbn/gitlab: [MIT][sameersbn/docker-gitlab] |
| gotify | none | server: [MIT][gotify/server] |
| grafana | [Apache-2.0][grafana-community/helm-charts] | grafana: [AGPL-3.0][grafana/grafana] |
| headroom | none | headroom: [Apache-2.0][headroomlabs-ai/headroom] |
| home-assistant | none | home-assistant: [Apache-2.0][home-assistant/core] |
| homepage | none | homepage: [GPL-3.0][gethomepage/homepage] |
| immich | [AGPL-3.0][immich-app/immich-charts] | immich-server, immich-machine-learning: [AGPL-3.0][immich-app/immich] |
| jellyfin | [GPL-2.0][jellyfin/jellyfin-helm] | jellyfin: [GPL-2.0][jellyfin/jellyfin] |
| jitsi-meet | none | web, prosody, jicofo, jvb: image builds [Apache-2.0][jitsi/docker-jitsi-meet] of Jitsi Meet [Apache-2.0][jitsi/jitsi-meet], Prosody [MIT][prosody], Jicofo [Apache-2.0][jitsi/jicofo] and Jitsi Videobridge [Apache-2.0][jitsi/jitsi-videobridge] |
| kafka | none | kafka: Strimzi's build [Apache-2.0][strimzi/strimzi-kafka-operator] of Apache Kafka [Apache-2.0][apache/kafka] |
| keycloak | none | keycloak: [Apache-2.0][keycloak/keycloak] |
| keycloak-operator | [Apache-2.0][keycloak/keycloak] | keycloak-operator, keycloak: [Apache-2.0][keycloak/keycloak] |
| kube-prometheus-stack | [Apache-2.0][prometheus-community/helm-charts] | prometheus: [Apache-2.0][prometheus/prometheus]; alertmanager: [Apache-2.0][prometheus/alertmanager]; prometheus-operator, prometheus-config-reloader: [Apache-2.0][prometheus-operator/prometheus-operator]; thanos: [Apache-2.0][thanos-io/thanos] |
| kube-prometheus-stack-crds | [Apache-2.0][prometheus-community/helm-charts] | none |
| kube-state-metrics | [Apache-2.0][prometheus-community/helm-charts] | kube-state-metrics: [Apache-2.0][kubernetes/kube-state-metrics] |
| langfuse | [MIT][langfuse/langfuse-k8s] | langfuse, langfuse-worker: [MIT except the `ee/` directories][langfuse/langfuse]; seaweedfs: [Apache-2.0][seaweedfs/seaweedfs]; clickhouse-server: [Apache-2.0][ClickHouse/ClickHouse] |
| lens | [MIT except `enterprise/`][BerriAI/lens] | lens: [MIT except `enterprise/`][BerriAI/lens] |
| librechat | [MIT][LibreChat-AI/LibreChat] | librechat: [MIT][LibreChat-AI/LibreChat] |
| linkding | none | linkding: [MIT][sissbruecker/linkding] |
| litellm | [MIT except `litellm/enterprise/`][BerriAI/litellm] | litellm: [MIT except `litellm/enterprise/`][BerriAI/litellm] |
| loki | [Apache-2.0][grafana-community/helm-charts] | loki: [AGPL-3.0][grafana/loki] |
| mariadb | none | mariadb: [GPL-2.0][MariaDB/server] |
| matrix-synapse | none | synapse: [AGPL-3.0][element-hq/synapse]; element-web: [AGPL-3.0][element-hq/element-web] |
| mattermost | [Apache-2.0][mattermost/mattermost-helm] | mattermost-team-edition: [MIT for Mattermost's own builds][mattermost/mattermost]; curl: [curl license][curl/curl] |
| memcached | none | memcached: [BSD-3-Clause][memcached/memcached] |
| memos | none | memos: [MIT][usememos/memos] |
| miniflux | none | miniflux: [Apache-2.0][miniflux/v2] |
| mlflow | [Apache-2.0][mlflow/mlflow] | mlflow: [Apache-2.0][mlflow/mlflow] |
| mongodb | none | mongodb-community-server: [SSPL-1.0][mongodb/mongo] |
| mysql | none | community-server: [GPL-2.0][mysql/mysql-server] |
| n8n | [MIT][n8n-io/n8n-hosting] | n8n: [Sustainable Use License][n8n-io/n8n] |
| navidrome | none | navidrome: [GPL-3.0][navidrome/navidrome] |
| netbox | [Apache-2.0][netbox-community/netbox-chart] | netbox: [Apache-2.0][netbox-community/netbox]; busybox: [GPL-2.0][busybox]; kubectl: [Apache-2.0][rancher/kubectl] |
| nextcloud | [AGPL-3.0][nextcloud/helm] | nextcloud: [AGPL-3.0][nextcloud/server]; imaginary: [MIT][h2non/imaginary] |
| node-exporter | [Apache-2.0][prometheus-community/helm-charts] | node-exporter: [Apache-2.0][prometheus/node_exporter] |
| ntfy | none | ntfy: [Apache-2.0 and GPL-2.0, dual-licensed][binwiederhier/ntfy] |
| ollama | [MIT][otwld/ollama-helm] | ollama: [MIT][ollama/ollama] |
| open-archiver | none | open-archiver: [AGPL-3.0][LogicLabs-OU/OpenArchiver]; tika: [Apache-2.0][apache/tika]; meilisearch: [MIT except its Enterprise Edition, BUSL-1.1][meilisearch/meilisearch] |
| open-webui | [MIT][open-webui/helm-charts] | open-webui: [Open WebUI License][open-webui/open-webui] |
| opnsense-exporter | none | opnsense-exporter: [Apache-2.0][AthennaMind/opnsense-exporter] |
| paperless-ngx | none | paperless-ngx: [GPL-3.0][paperless-ngx/paperless-ngx]; paperless-ai: [MIT][clusterzx/paperless-ai] |
| pihole | none | pihole: [EUPL-1.2][pi-hole/docker-pi-hole], running Pi-hole [EUPL-1.2][pi-hole/pi-hole] and FTL [EUPL-1.2][pi-hole/FTL] |
| postgresql | [Apache-2.0][cloudnative-pg/charts] | postgresql: image build [Apache-2.0][cloudnative-pg/postgres-containers] of PostgreSQL [PostgreSQL License][postgres/postgres] |
| powerdns | none | pdns-auth-51: [GPL-2.0][PowerDNS/pdns] |
| qdrant | [Apache-2.0][qdrant/qdrant-helm] | qdrant: [Apache-2.0][qdrant/qdrant] |
| rabbitmq | none | rabbitmq: [MPL-2.0][rabbitmq/rabbitmq-server], image build [MIT][docker-library/rabbitmq] |
| rabbitmq-cluster-operator | none, a release manifest [MPL-2.0][rabbitmq/cluster-operator] | cluster-operator: [MPL-2.0][rabbitmq/cluster-operator] |
| rocketchat | RocketChat/helm-charts has no licence file | rocket.chat: [MIT except the `ee/` directories][RocketChat/Rocket.Chat] |
| searxng | none | searxng: [AGPL-3.0][searxng/searxng] |
| semaphore | [Apache-2.0][semaphoreui/charts] | semaphore: [MIT][semaphoreui/semaphore] |
| smartctl-exporter | [Apache-2.0][prometheus-community/helm-charts] | smartctl-exporter: [Apache-2.0][prometheus-community/smartctl_exporter] |
| speaches | none | speaches: [MIT][speaches-ai/speaches] |
| stalwart | none | stalwart, cli: [AGPL-3.0-only or the Stalwart Enterprise License][stalwartlabs/stalwart] |
| stirling-pdf | [MIT][Stirling-Tools/Stirling-PDF-chart] | stirling-pdf: [MIT except `app/proprietary/`][Stirling-Tools/Stirling-PDF] |
| strimzi | [Apache-2.0][strimzi/strimzi-kafka-operator] | operator, maven-builder: [Apache-2.0][strimzi/strimzi-kafka-operator]; kafka-bridge: [Apache-2.0][strimzi/strimzi-kafka-bridge]; buildah: [Apache-2.0][containers/buildah] |
| umami | none | umami: [MIT][umami-software/umami] |
| uptime-kuma | none | uptime-kuma: [MIT][louislam/uptime-kuma] |
| valkey | [BSD-3-Clause][valkey-io/valkey-helm] | valkey: [BSD-3-Clause][valkey-io/valkey] |
| vaultwarden | none | server: [AGPL-3.0][dani-garcia/vaultwarden] |
| velero | [Apache-2.0][vmware-tanzu/helm-charts] | velero: [Apache-2.0][velero-io/velero]; velero-plugin-for-aws: [Apache-2.0][velero-io/velero-plugin-for-aws] |
| wordpress | none | wordpress: [GPL-2.0-or-later][WordPress/WordPress] |
| zulip | [Apache-2.0][zulip/docker-zulip] | zulip-server: [Apache-2.0][zulip/zulip] |

The `mysql` image is Oracle's own build. Read on 2026-12-27 from the digest
that `mysql/mysql.yml` pins, its package `mysql-community-server-minimal`
9.7.4 declares GPLv2, and its
`/usr/share/doc/mysql-community-server-minimal/LICENSE` says the release "is
released under version 2 of the GNU General Public License (GPLv2)" with
additional permissions. The row links the licence of the server source.

[actualbudget/actual]: https://github.com/actualbudget/actual/blob/master/LICENSE.txt
[apache/kafka]: https://github.com/apache/kafka/blob/trunk/LICENSE
[apache/tika]: https://github.com/apache/tika/blob/main/LICENSE.txt
[AthennaMind/opnsense-exporter]: https://github.com/AthennaMind/opnsense-exporter/blob/main/LICENSE
[BerriAI/lens]: https://github.com/BerriAI/lens/blob/main/LICENSE
[BerriAI/litellm]: https://github.com/BerriAI/litellm/blob/main/LICENSE
[binwiederhier/ntfy]: https://github.com/binwiederhier/ntfy/blob/main/LICENSE
[busybox]: https://busybox.net/license.html
[cert-manager/cert-manager]: https://github.com/cert-manager/cert-manager/blob/master/LICENSE
[ClickHouse/ClickHouse]: https://github.com/ClickHouse/ClickHouse/blob/master/LICENSE
[cloudnative-pg/charts]: https://github.com/cloudnative-pg/charts/blob/main/LICENSE
[cloudnative-pg/cloudnative-pg]: https://github.com/cloudnative-pg/cloudnative-pg/blob/main/LICENSE
[cloudnative-pg/postgres-containers]: https://github.com/cloudnative-pg/postgres-containers/blob/main/LICENSE
[clusterzx/paperless-ai]: https://github.com/clusterzx/paperless-ai/blob/main/LICENSE
[containers/buildah]: https://github.com/podman-container-tools/buildah/blob/main/LICENSE
[curl/curl]: https://github.com/curl/curl/blob/master/COPYING
[dani-garcia/vaultwarden]: https://github.com/dani-garcia/vaultwarden/blob/main/LICENSE.txt
[DefectDojo/django-DefectDojo]: https://github.com/DefectDojo/django-DefectDojo/blob/master/LICENSE.md
[docker-library/rabbitmq]: https://github.com/docker-library/rabbitmq/blob/master/LICENSE
[element-hq/element-web]: https://github.com/element-hq/element-web/blob/develop/LICENSE-AGPL-3.0
[element-hq/synapse]: https://github.com/element-hq/synapse/blob/develop/LICENSE-AGPL-3.0
[external-secrets/external-secrets]: https://github.com/external-secrets/external-secrets/blob/main/LICENSE
[forgejo-helm/forgejo-helm]: https://code.forgejo.org/forgejo-helm/forgejo-helm/src/branch/main/LICENSE
[forgejo/forgejo]: https://codeberg.org/forgejo/forgejo/src/branch/forgejo/LICENSE
[gethomepage/homepage]: https://github.com/gethomepage/homepage/blob/dev/LICENSE
[gitea/helm-gitea]: https://gitea.com/gitea/helm-gitea/src/branch/main/LICENSE
[go-gitea/gitea]: https://github.com/go-gitea/gitea/blob/main/LICENSE
[goauthentik/authentik]: https://github.com/goauthentik/authentik/blob/main/LICENSE
[goauthentik/helm]: https://github.com/goauthentik/helm/blob/main/LICENSE
[google/cadvisor]: https://github.com/google/cadvisor/blob/master/LICENSE
[gotify/server]: https://github.com/gotify/server/blob/master/LICENSE
[grafana-community/helm-charts]: https://github.com/grafana-community/helm-charts/blob/main/LICENSE
[grafana/alloy]: https://github.com/grafana/alloy/blob/main/LICENSE
[grafana/grafana]: https://github.com/grafana/grafana/blob/main/LICENSE
[grafana/helm-charts]: https://github.com/grafana/helm-charts/blob/main/LICENSE
[grafana/loki]: https://github.com/grafana/loki/blob/main/LICENSE
[h2non/imaginary]: https://github.com/h2non/imaginary/blob/master/LICENSE
[headroomlabs-ai/headroom]: https://github.com/headroomlabs-ai/headroom/blob/main/LICENSE
[home-assistant/core]: https://github.com/home-assistant/core/blob/dev/LICENSE.md
[immich-app/immich]: https://github.com/immich-app/immich/blob/main/LICENSE
[immich-app/immich-charts]: https://github.com/immich-app/immich-charts/blob/main/LICENSE
[jellyfin/jellyfin]: https://github.com/jellyfin/jellyfin/blob/master/LICENSE
[jellyfin/jellyfin-helm]: https://github.com/jellyfin/jellyfin-helm/blob/master/LICENSE
[jitsi/docker-jitsi-meet]: https://github.com/jitsi/docker-jitsi-meet/blob/master/LICENSE
[jitsi/jicofo]: https://github.com/jitsi/jicofo/blob/master/LICENSE
[jitsi/jitsi-meet]: https://github.com/jitsi/jitsi-meet/blob/master/LICENSE
[jitsi/jitsi-videobridge]: https://github.com/jitsi/jitsi-videobridge/blob/master/LICENSE
[keycloak/keycloak]: https://github.com/keycloak/keycloak/blob/main/LICENSE.txt
[kubernetes-sigs/external-dns]: https://github.com/kubernetes-sigs/external-dns/blob/master/LICENSE.md
[kubernetes/kube-state-metrics]: https://github.com/kubernetes/kube-state-metrics/blob/main/LICENSE
[langfuse/langfuse]: https://github.com/langfuse/langfuse/blob/main/LICENSE
[langfuse/langfuse-k8s]: https://github.com/langfuse/langfuse-k8s/blob/main/LICENSE
[LibreChat-AI/LibreChat]: https://github.com/LibreChat-AI/LibreChat/blob/main/LICENSE
[LogicLabs-OU/OpenArchiver]: https://github.com/LogicLabs-OU/OpenArchiver/blob/main/LICENSE
[louislam/uptime-kuma]: https://github.com/louislam/uptime-kuma/blob/master/LICENSE
[MariaDB/server]: https://github.com/MariaDB/server/blob/main/COPYING
[mattermost/mattermost]: https://github.com/mattermost/mattermost/blob/master/LICENSE.txt
[mattermost/mattermost-helm]: https://github.com/mattermost/mattermost-helm/blob/master/LICENSE.txt
[meilisearch/meilisearch]: https://github.com/meilisearch/meilisearch/blob/main/LICENSE
[memcached/memcached]: https://github.com/memcached/memcached/blob/master/LICENSE
[miniflux/v2]: https://github.com/miniflux/v2/blob/main/LICENSE
[mlflow/mlflow]: https://github.com/mlflow/mlflow/blob/master/LICENSE.txt
[mongodb/mongo]: https://github.com/mongodb/mongo/blob/master/LICENSE-Community.txt
[mysql/mysql-server]: https://github.com/mysql/mysql-server/blob/trunk/LICENSE
[n8n-io/n8n]: https://github.com/n8n-io/n8n/blob/master/LICENSE.md
[n8n-io/n8n-hosting]: https://github.com/n8n-io/n8n-hosting/blob/main/LICENSE.md
[navidrome/navidrome]: https://github.com/navidrome/navidrome/blob/master/LICENSE
[netbox-community/netbox]: https://github.com/netbox-community/netbox/blob/main/LICENSE.txt
[netbox-community/netbox-chart]: https://github.com/netbox-community/netbox-chart/blob/main/LICENSE
[nextcloud/helm]: https://github.com/nextcloud/helm/blob/main/LICENSE
[nextcloud/server]: https://github.com/nextcloud/server/blob/master/COPYING
[ollama/ollama]: https://github.com/ollama/ollama/blob/main/LICENSE
[open-webui/helm-charts]: https://github.com/open-webui/helm-charts/blob/main/charts/open-webui/Chart.yaml
[open-webui/open-webui]: https://github.com/open-webui/open-webui/blob/main/LICENSE
[otwld/ollama-helm]: https://github.com/otwld/ollama-helm/blob/main/LICENSE
[paperless-ngx/paperless-ngx]: https://github.com/paperless-ngx/paperless-ngx/blob/dev/LICENSE
[pdreker/fritz_exporter]: https://github.com/pdreker/fritz_exporter/blob/main/LICENSE.md
[pi-hole/docker-pi-hole]: https://github.com/pi-hole/docker-pi-hole/blob/master/LICENSE
[pi-hole/FTL]: https://github.com/pi-hole/FTL/blob/master/LICENSE
[pi-hole/pi-hole]: https://github.com/pi-hole/pi-hole/blob/master/LICENSE
[postgres/postgres]: https://github.com/postgres/postgres/blob/master/COPYRIGHT
[PowerDNS/pdns]: https://github.com/PowerDNS/pdns/blob/master/COPYING
[processone/ejabberd]: https://github.com/processone/ejabberd/blob/master/COPYING
[prometheus-community/helm-charts]: https://github.com/prometheus-community/helm-charts/blob/main/LICENSE
[prometheus-community/smartctl_exporter]: https://github.com/prometheus-community/smartctl_exporter/blob/master/LICENSE
[prometheus-operator/prometheus-operator]: https://github.com/prometheus-operator/prometheus-operator/blob/main/LICENSE
[prometheus/alertmanager]: https://github.com/prometheus/alertmanager/blob/main/LICENSE
[prometheus/blackbox_exporter]: https://github.com/prometheus/blackbox_exporter/blob/master/LICENSE
[prometheus/node_exporter]: https://github.com/prometheus/node_exporter/blob/master/LICENSE
[prometheus/prometheus]: https://github.com/prometheus/prometheus/blob/main/LICENSE
[prosody]: https://hg.prosody.im/trunk/file/tip/COPYING
[qdrant/qdrant]: https://github.com/qdrant/qdrant/blob/master/LICENSE
[qdrant/qdrant-helm]: https://github.com/qdrant/qdrant-helm/blob/main/LICENSE
[rabbitmq/cluster-operator]: https://github.com/rabbitmq/cluster-operator/blob/main/LICENSE.txt
[rabbitmq/rabbitmq-server]: https://github.com/rabbitmq/rabbitmq-server/blob/main/LICENSE
[rancher/kubectl]: https://github.com/rancher/kubectl/blob/master/LICENSE
[RocketChat/Rocket.Chat]: https://github.com/RocketChat/Rocket.Chat/blob/develop/LICENSE
[sameersbn/docker-gitlab]: https://github.com/sameersbn/docker-gitlab/blob/master/LICENSE
[searxng/searxng]: https://github.com/searxng/searxng/blob/master/LICENSE
[seaweedfs/seaweedfs]: https://github.com/seaweedfs/seaweedfs/blob/master/LICENSE
[semaphoreui/charts]: https://github.com/semaphoreui/charts/blob/main/LICENSE
[semaphoreui/semaphore]: https://github.com/semaphoreui/semaphore/blob/develop/LICENSE
[sissbruecker/linkding]: https://github.com/sissbruecker/linkding/blob/master/LICENSE.txt
[speaches-ai/speaches]: https://github.com/speaches-ai/speaches/blob/master/LICENSE
[stalwartlabs/stalwart]: https://github.com/stalwartlabs/stalwart/tree/main/LICENSES
[Stirling-Tools/Stirling-PDF]: https://github.com/Stirling-Tools/Stirling-PDF/blob/main/LICENSE
[Stirling-Tools/Stirling-PDF-chart]: https://github.com/Stirling-Tools/Stirling-PDF-chart/blob/main/LICENSE
[strimzi/strimzi-kafka-bridge]: https://github.com/strimzi/strimzi-kafka-bridge/blob/main/LICENSE
[strimzi/strimzi-kafka-operator]: https://github.com/strimzi/strimzi-kafka-operator/blob/main/LICENSE
[thanos-io/thanos]: https://github.com/thanos-io/thanos/blob/main/LICENSE
[TryGhost/Ghost]: https://github.com/TryGhost/Ghost/blob/main/LICENSE
[umami-software/umami]: https://github.com/umami-software/umami/blob/master/LICENSE
[usememos/memos]: https://github.com/usememos/memos/blob/main/LICENSE
[valkey-io/valkey]: https://github.com/valkey-io/valkey/blob/unstable/COPYING
[valkey-io/valkey-helm]: https://github.com/valkey-io/valkey-helm/blob/main/LICENSE
[velero-io/velero]: https://github.com/velero-io/velero/blob/main/LICENSE
[velero-io/velero-plugin-for-aws]: https://github.com/velero-io/velero-plugin-for-aws/blob/main/LICENSE
[vmware-tanzu/helm-charts]: https://github.com/vmware-tanzu/helm-charts/blob/main/LICENSE
[WordPress/WordPress]: https://github.com/WordPress/WordPress/blob/master/license.txt
[zulip/docker-zulip]: https://github.com/zulip/docker-zulip/blob/main/LICENSE
[zulip/zulip]: https://github.com/zulip/zulip/blob/main/LICENSE

## Verification

- AC-5 (RCP-17 to RCP-19): `check lint` fails on fixtures with an
  `external` entry, a `jinja2` entry, each resolver RCP-17 forbids, an
  unpinned or foreign dependency, a key under another application's component, and a
  literal `?{base64:` ref.

- AC-9 (RCP-33, RCP-36): `check lint` fails on a nested `vendor/x.yml`
  with an `external` entry and on one with `oc.env`, both included as
  `.vendor.x`, on an include of `tests/target.yml` and on a `.py` file,
  and passes on cert-manager.

- AC-6 (RCP-20, RCP-21): actionlint passes. A fixture pair of an old and a
  new recipe with an added image, an added ClusterRole verb and an added
  hostPath volume makes `check` list all three. A webhook, a privileged
  container, a host namespace, a capability and a host port that the new
  recipe adds are listed too, and an unchanged pair lists nothing. In CI,
  on a pull request that changes no recipe, the report of every recipe
  says `base: same images, permissions, webhooks and host access`.

## Open questions

- OQ-6: Which limits does Kapitan need once classes can come from a third
  party, for example confining `from_file` and the `output_path` of a
  fetched class's dependencies to the project? To be settled with the
  Kapitan maintainers together with OQ-2.

- OQ-7: Not checked yet: how far the consumer workflow's gVisor sandbox
  contains a recipe that breaks RCP-17, and whether `helm template` itself
  can be attacked by a chart while `check` renders it. `template` has no
  cluster access, which limits functions like `lookup`, but that is not
  verified.
