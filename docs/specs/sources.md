# Sources

Covers: what a recipe is derived from: a chart, a compose file, a release manifest or an image. The `Source` line, the mapping of compose services, designed recipes, recipes that replace one of kadet-hub/examples, and `valkey`, the first of those.

Named here, defined in other files:

- [ci.md](ci.md): RCP-13, RCP-20
- [included-recipes.md](included-recipes.md): DEC-12, DEC-13, RCP-47, RCP-54
- [proof.md](proof.md): RCP-8, RCP-12, RCP-24, RCP-25, RCP-26, RCP-34
- [recipe-format.md](recipe-format.md): RCP-1, RCP-3, RCP-7, RCP-42, RCP-43
- [renovate.md](renovate.md): RCP-16
- [security.md](security.md): RCP-17, RCP-19
- [ejabberd.md](recipes/ejabberd.md): DEC-301
- [gitlab.md](recipes/gitlab.md): DEC-444, DEC-446
- [jitsi-meet.md](recipes/jitsi-meet.md): DEC-306, DEC-307, DEC-308, DEC-309
- [miniflux.md](recipes/miniflux.md): DEC-334
- [navidrome.md](recipes/navidrome.md): DEC-215
- [speaches.md](recipes/speaches.md): DEC-473, DEC-475
- [umami.md](recipes/umami.md): DEC-120, DEC-121

## Decisions

DEC-8: A Docker Compose file is a source, and a recipe derived from one is
proven at `deploys` only (Compose sources). `renders` compares Kubernetes
objects, and a compose file has none. kompose would render some, but its
output is a heuristic translation itself, so agreeing with it proves
nothing about the compose file. `migrates` replaces a Helm release in the
cluster, and a compose stack runs outside it. The proof is therefore
behaviour: the recipe deploys and its smoke test exercises what the
compose file sets up.

DEC-9: The source type follows from the form of the README's `Source` line
(RCP-23): `oci://` is a chart, a GitHub file URL a compose file, a GitHub
release download URL a release manifest, another `https://` URL that ends
in `<chart>:<version>` a chart from an HTTP repository, and an image
reference without a scheme the image of a designed recipe. A separate
`Source-Type:` line was considered. It would repeat what the line already
says, and the two could contradict each other. Revised in #23: the HTTP
repository was added.

DEC-10: A recipe of kadet-hub/examples moves here with the project's own
Helm chart or Kustomize base as its source where the project ships one
(Recipes from kadet-hub/examples). It is then proven like any chart recipe,
and the examples recipe's behaviour becomes `tests/values.yaml` and its
check `tests/smoke`. Moving the examples recipe as it is was considered. It
has no upstream artifact to compare with, and users of the project's chart
could not move to it with a proof. A recipe designed in kadet-hub for a
project that ships no chart, base or compose file has the project's image
as its source (DEC-11).

DEC-11: A project that ships no chart, Kustomize base or compose file gets
a recipe designed in kadet-hub, with the project's container image as its
source, proven at `deploys` only (Designed recipes). The image is the one
artifact such a project maintains, so the recipe pins it and Renovate
follows it. With no objects to compare with, the proof is behaviour, as
for a compose source (DEC-8). A chart maintained by a third party was
rejected as a source. A proof against it would carry that party's choices
into the recipe and tie the recipe to a chart the project does not
maintain.

DEC-14: A project that runs its application through its own operator, and
ships a chart for the operator but none for the application, gets two
recipes ([Keycloak](recipes/keycloak.md)). The operator is a chart recipe and a prerequisite
(DEC-13). The application is a designed recipe that renders the operator's
custom resource with the project's image as its source (DEC-11, RCP-58).
Deploying the image with the `kubernetes` generator was considered. It
would replace the operator, whose upgrade and configuration logic the
project maintains, with a workload that nobody upstream maintains, and the
project's deployment guides for Kubernetes use the operator.
mongodb did not take this path because no kadet-hub generator renders
MongoDB's resources (Designed recipes).

DEC-15: A manifest that a project attaches to a GitHub release is a source
like a chart, pinned by the release's tag and the file's SHA-256 (Release
manifests). The file holds the objects as the project installs them, so
`renders` compares the recipe with them as with a rendered chart, and helm
does not run. The project's Kustomize base was considered as the source.
kustomize would be one more tool in `check` and in the registry gate, and
the RabbitMQ Cluster Operator's base does not name the operator image,
which its release build sets. A Kapitan `https` dependency that brings the
file into the target is ruled out by RCP-17, and it fetches without a
checksum. An application on such an operator follows DEC-14, as `rabbitmq`
does on the RabbitMQ Cluster Operator.

What a project ships decides the source of its recipe:

```mermaid
flowchart TD
    accTitle: The source of a recipe
    accDescr: What a project ships decides whether the recipe is derived from a chart, a release manifest or a compose file or is designed on the project's image, and with it the levels it can be proven at. A Kustomize base, which check cannot read as a source, and an operator whose resources no generator renders are left out.
    ship{"What does the project ship?"}
    chart["Recipe from the chart"]
    manifest["Recipe from the manifest"]
    compose["Recipe from the compose file"]
    image["Designed recipe on the project's image"]
    operator["Recipe of the operator, a prerequisite"]
    all["renders, deploys or migrates"]
    two["renders or deploys"]
    deploys["deploys only"]
    ship -->|"Helm chart"| chart
    ship -->|"YAML file attached to a GitHub release"| manifest
    ship -->|"Docker Compose file without a gap"| compose
    ship -->|"container image, and none of the files fits"| image
    ship -->|"operator, but no chart for the application"| operator
    operator -->|"application as a second recipe"| image
    chart --> all
    manifest --> two
    compose --> deploys
    image --> deploys
```

DEC-20: A compose service that runs a project this repository has a recipe
for becomes that included recipe (Compose sources). paperless-ngx's `db`
runs PostgreSQL and its `broker` Valkey, which `postgresql` and `valkey`
prove already. The database then runs on CloudNativePG with the operator's
generated password, and Valkey with the ACL password of `valkey`, where the
compose broker has none. A component per service, as miniflux keeps its
database, was considered. It would run PostgreSQL a third way next to
`postgresql` and miniflux, without the failover and the backup path that
`nextcloud` documents.

DEC-21: A relative bind mount of a directory that the pinned repository
does not contain becomes a volume claim, as a named volume does (Compose
sources). Docker creates such a source as an empty directory, so the
container starts with an empty directory either way. What the claim does
not give is access from the host, which in a cluster the storage behind
the claim takes over, without a hostPath. Directories the repository
contains carry content, and absolute paths and the Docker socket carry
host state, so they stay gaps. Leaving such a mount out was considered.
Kubernetes ignores the image's `VOLUME`, so paperless-ngx's `export`
directory, where its exporter writes backups, would be lost with the pod.

DEC-23: A relative bind mount of a directory that the pinned repository
does not contain becomes a ConfigMap when the documentation has the user
write a settings file there and the image's entrypoint otherwise creates
it from a template the image carries (Compose sources). The ConfigMap holds
the template's settings. A secret that the entrypoint generates into the
file becomes a parameter the target sets. SearXNG's `./core-config/` is the
first such directory. A volume claim, as DEC-21 renders other such
directories, was considered. The settings would then live on the claim,
changed only from a shell in the pod, and a new claim would start with a
new random key.

DEC-29: A compose recipe renders nothing for a `cap_add` whose
capabilities the project's documentation names as optional or as needed
only for a feature the recipe does not set up (Compose sources). Pi-hole's
compose example adds `NET_ADMIN`, `SYS_TIME` and `SYS_NICE`. `NET_ADMIN`
serves only DHCP and IPv6 router advertisements, and DHCP needs Pi-hole on
the LAN ([Pi-hole](recipes/pihole.md)). `SYS_TIME` lets FTL's NTP client set the clock, which in
a pod is the node's clock. `SYS_NICE` only raises FTL's priority. Without
them FTL logs one warning per capability and answers DNS. Rendering them
was considered. Pod Security `baseline` allows none of the three, so the
namespace would need `privileged`, and the pod could set the node's clock.
Stopping on the gap, as RCP-37 did before, would leave Pi-hole without a
recipe over capabilities that its DNS blocking does not use.

## The Source line

- RCP-23: A recipe's README MUST contain the line ``Level: `<level>` `` and
  one `Source` line. For a chart it is
  ``Source: `oci://<chart>:<version>@sha256:<digest>` ``, and `check`
  pulls the chart by that digest and fails unless the chart's version is
  `<version>`. For a chart from an HTTP repository it is
  ``Source: `https://<repository>/<chart>:<version>@sha256:<digest>` ``,
  where `https://<repository>` is the URL `helm repo add` takes and
  `<digest>` the SHA-256 of the chart's archive. `check` reads the
  repository's `index.yaml`, downloads the archive its entry for `<chart>`
  and `<version>` names, and fails unless the archive's SHA-256 is
  `<digest>` and its `Chart.yaml` names `<chart>` and `<version>`. For a
  compose file it is
  ``Source: `https://github.com/<owner>/<repo>/blob/<commit>/<path>@sha256:<digest>` ``
  with the full commit SHA, and `check` fetches the file at that commit
  and fails unless its SHA-256 is `<digest>`. For a release manifest it is
  ``Source: `https://github.com/<owner>/<repo>/releases/download/<tag>/<file>@sha256:<digest>` ``,
  and `check` downloads the release asset and fails unless its SHA-256 is
  `<digest>`. For a designed recipe it is
  ``Source: `<registry>/<repository>:<tag>@sha256:<digest>` ``, the
  project's image with its registry host, and `check lint` fails unless a
  container of the compiled recipe runs exactly that image. The release
  name is the recipe's name, and the namespace is `parameters.namespace`
  of `tests/target.yml`.

  `tests/target.yml` is the recipe's side of `tests/values.yaml`: it
  includes the recipe and the options those values switch on. Compose
  files outside GitHub are not supported yet.

  An HTTP repository has no digest that a client checks. Its `index.yaml`
  maps a version to an archive URL, and the repository's owner can change
  both. helm 4.3.1 keys its download cache by the entry's `digest` but
  does not compare it with the archive (`pkg/downloader/chart_downloader.go`).
  It checks only a provenance file, with `--verify`, and external-dns
  publishes none. Kapitan 0.36.3's `helm` dependency takes `source`,
  `chart_name` and `version`, runs `helm pull --untar --repo`, keeps no
  archive and checks no digest (`dependency_manager/base.py`). `check`
  therefore downloads the archive itself and compares its SHA-256, which
  is also the `digest` that helm writes into the index entry. A recipe has
  no `helm` dependency (RCP-17), so neither a consumer's fetch inventory
  nor its compile fetches the chart. Only `check` and the registry gate
  (REC-7 there) do.

  - Test: `check lint`; `check/tests/test_lint.py`; release manifest
    download and HTTP repository: `check/tests/test_check.py`
  - Since: #2, #8, #14; release manifest: #22, #25; HTTP repository: #23

- RCP-577: `check` and `kadet-convert` MUST give `helm template` and
  `helm install` the flag `--skip-schema-validation` for a chart with a
  `values.schema.json`, its own or a subchart's, whose `$ref` points
  outside its own file, and MUST NOT give it for any other chart.

  helm 4.3.3 no longer resolves such a reference and ends with
  `external schema $ref resolution is not supported`. immich's chart refers
  to the schema of bjw-s' common library on GitHub. The flag changes nothing
  in the rendered objects. The other charts keep helm's check of
  `tests/values.yaml`.

  - Test: `check/tests/test_check.py`; CI `lint` job of `immich`
  - Since: #194

## Compose sources

A compose recipe maps the services of one compose file, pinned by
repository, commit and SHA-256 (RCP-23), to components of the `kubernetes`
generator 1.7.0 or later. Variables in the file resolve to their defaults,
as `docker compose config` resolves them without an `.env` file, and
`extends` within the same file is resolved first. The main service becomes
the component `<name>`, every other service `<name>-<service>`, so RCP-3
holds. Every reference to a service name or `container_name` in
environment values, commands and configs is rewritten to the new name,
and the README lists the renames.

| Compose | Recipe | Decision |
|---|---|---|
| `services.<service>` | a component: a Deployment, or a StatefulSet if it mounts a named volume | DEC-475: a named volume that the operator fills before the first start has its own row below. |
| `image` | `image` as `tag@sha256:<digest>` | `latest` or a missing tag is pinned to the most specific version tag with the same digest at migration, which the README names. |
| `entrypoint`, `command` | `command`, `args` | Compose overrides ENTRYPOINT and CMD the same way. A string is split as `docker compose` splits it. `args` is a mapping (RCP-43). |
| `environment`, `env_file` | `env` | A credential, or a value that contains one such as a database URL, becomes a key of the component's `secrets`, referenced with `secretKeyRef`. Its value is a parameter under `applications.<name>` that the recipe leaves unset, so the compile fails until the target sets it (RCP-19). |
| `ports` | a port with `container_port` and `service_port`, `service.type: ClusterIP` | The published port becomes the Service port. A host IP is dropped, and exposing the Service outside the cluster is left to the target. |
| `expose`, and ports other services connect to | a port with `service_port` | Services on a compose network reach every port, so a port the others use is declared even without `expose`. |
| `healthcheck` | `healthcheck.readiness` of `type: command`, `CMD` as the command list, `CMD-SHELL` as `sh -c` | `interval`, `timeout` and `retries` become period, timeout and failure threshold. The compose defaults 30s, 30s and 3 are written where the generator's differ. Compose never restarts an unhealthy container, so there is no liveness probe. `start_period` and `start_interval` only delay failures and are dropped. `disable: true` renders no probe. A `pg_isready` without `-h` gets `-h 127.0.0.1` (DEC-334). |
| `depends_on` | nothing | The dependency's readiness probe keeps its Service without endpoints until it is ready, and the dependent restarts until it connects. An init container that waits was rejected, because it adds an image the compose file does not have. |
| `deploy.replicas` | `replicas` | |
| `deploy.resources` | `resources`: `limits` from `limits`, `requests` from `reservations` | `cpus` is in CPU units. Compose memory units are binary, so `512M` is `512Mi`. |
| named `volumes` of one service | `volume_claims` with `volume_mounts` | Compose sizes nothing. The claim is `ReadWriteOnce` with `1Gi`, which the README offers as a setting. |
| `configs`, `secrets` | `config_maps`, `secrets` with `mount` at the compose target | The default targets are `/<config>` and `/run/secrets/<secret>`. A config's content is written inline, with its source file and SHA-256 in the README. A secret's value is a parameter the target sets. |
| bind mount of a file in the pinned repository | as `configs`, read-only | It is the same file a config would name. |
| `restart` | nothing | Every policy becomes `restartPolicy: Always`. A service that exits by design becomes a Job, which the user confirms. |
| `user` | `security_context.runAsUser` and `runAsGroup` | The API takes numbers only, so a user name is resolved from the image's `/etc/passwd`. |
| `labels` | `pod_annotations` | Values such as Traefik rules are not valid Kubernetes label values. |
| `container_name`, `networks` that every service shares | nothing | Pods are named by their workload, and one namespace already reaches every Service. |
| a service that runs a project this repository has a recipe for | the included recipe (RCP-47) | The parent connects through the Service and Secret that recipe renders (DEC-12, DEC-20). |
| relative bind mount of a directory the pinned repository does not contain | `volume_claims` with `volume_mounts`, as a named volume | Docker creates the directory empty (DEC-21). |
| the image's `HEALTHCHECK`, where the service sets no `healthcheck` | as `healthcheck` | Compose runs the image's check unless the service overrides it. |
| `name` at the top level | nothing | It names the compose project, whose name compose puts before its networks and volumes. RCP-3 names the objects. |
| `env_file` of a file that the pinned repository does not contain | `env` from the example file that the documentation copies to it | `docker compose config` fails without the file. |
| the SELinux option `z` or `Z` of a bind mount | nothing | It relabels the host directory for the container. On an SELinux node the container runtime labels a pod's volumes. |
| relative bind mount of a settings directory that the pinned repository does not contain and the image's entrypoint fills from its own template | `config_maps` with the template's settings, `mount` at the target | DEC-23. The README names the template with its SHA-256. |
| `cap_add` of capabilities that the documentation names as optional or as needed only for a feature the recipe does not set up | nothing | DEC-29. The README names each capability and what it would add. |
| `init: true` where the image's start script runs the server as PID 1 and the server ends on `SIGTERM` | nothing | DEC-120 |
| `depends_on` with `condition: service_healthy` on a service that becomes an included recipe, where the dependent exits while that service does not answer | an init container of the dependent's image that waits until the included recipe's Service accepts connections | DEC-121. It adds no image. |
| a variable without a default that the documentation sets in `.env`, which it copies from an example file of the pinned repository | the example file's value. A credential becomes a parameter, and one that only a service of another compose file uses is left out. | DEC-306 |
| bind mount of a directory below such a variable's directory, which the documentation has the user create empty | `volume_claims` with `volume_mounts` where the container writes data it keeps, nothing where it only reads | DEC-307 |
| `aliases` on a network that every service shares | nothing. A reference to the alias, also through an image's default, is rewritten to the component's Service. | DEC-308 |
| `read_only: true` | `read_only_root_filesystem: true` | DEC-309 |
| `tmpfs` | `volumes` with an `emptyDir` of `medium: Memory` and the entry's `size` as `sizeLimit`, `volume_mounts` at its path | DEC-309. `mode` and `noexec` are dropped. |
| bind mount of a file that the pinned repository does not contain, which the documentation copies from a file the image carries byte for byte at the mount target | nothing | DEC-301. The README names the file and its SHA-256. |
| `read_only: true` without a `tmpfs` at `/tmp`, where the service writes temporary files there | an `emptyDir` at `/tmp` | DEC-215. Docker leaves `/tmp` of a read-only container read-only, and the `emptyDir` stands in for the `tmpfs` that the compose file lacks. |
| `develop` | nothing | DEC-473. It configures `docker compose watch`, which rebuilds the image or copies source into a development container. |
| `extends` of a service in another file of the pinned repository | the service, resolved first as an `extends` within the file is | DEC-473. The README names the other file's SHA-256. |
| `build` of a service that names a published `image` | nothing, the recipe pins the image | DEC-473. |
| a named volume of one service that holds data the operator copies in before the first start | a standalone claim in `persistent_volume_claims` and a Deployment with the strategy `Recreate`, in place of the StatefulSet's claim template | DEC-475. |

What the table does not map is a gap, and so is each of these:

| Compose | Why it stops |
|---|---|
| `build` without a published `image` | There is no image to pin |
| `network_mode` | `host` puts the pod on the node's network, `service:` and `container:` share a network namespace, which only containers of one pod can |
| bind mounts of directories the pinned repository contains, of absolute paths or of paths outside the repository other than above, the Docker socket among them | They carry content or host state that a recipe cannot, and a hostPath reaches the node (RCP-20) |
| `privileged`, `cap_add` other than above, `devices`, `pid: host`, `ipc: host` | They widen what a container may do on the node and need a review a migration cannot replace |
| `networks` that separate services, `aliases` other than above, fixed addresses, external networks | Services in one namespace reproduce only the DNS names. Nothing would prove the isolation. |
| `extends` or `include` of a file outside the pinned repository | The content is not pinned |
| a named volume of several services | `ReadWriteOnce` cannot be shared across nodes, and kind has no `ReadWriteMany` storage to prove it on |
| `working_dir` | The table above has no mapping for it. The `kubernetes` generator has the key since 1.15.0. |

- RCP-37: A compose recipe MUST map every key of its compose file as the
  table above says. A key the table does not map, or one of the gaps,
  MUST stop the migration with a report, and no recipe is written.

  A gap is reported to kadet-hub/registry like a missing generator
  (RCP-7). A mapping is added to the table only with the migration that
  needs it. Revised in #63: the included recipe, the bind mount
  of a directory the repository does not contain, which was a gap, and
  the image's `HEALTHCHECK`, all for paperless-ngx. Revised in #66: the
  project `name`, an `env_file` the repository does not contain, the
  SELinux option and the settings directory, all for searxng.
  Revised in #68: `cap_add` of optional capabilities, which was a gap,
  for pihole (DEC-29). Revised in #91: `init`, which was a gap,
  and the wait for an included recipe's database, both for umami
  (DEC-120, DEC-121). Revised in #118: the bind mount of a file
  the image carries, for ejabberd (DEC-301). Revised in #117: `.env`
  from an example file, which was resolved without one, the bind mounts
  below its configuration directory and `aliases`, which were gaps,
  `read_only` and `tmpfs`, all for jitsi-meet (DEC-306 to DEC-309).
  Revised in #115: an `emptyDir` at `/tmp` of a read-only service that
  writes there, for navidrome (DEC-215). Revised in #141: `-h 127.0.0.1`
  for a `pg_isready` health check, for miniflux (DEC-334).
  Revised in #198: `gitlab` keeps nginx's port 80 as its
  Service port and renders no SSH port (DEC-444), and probes
  `/users/sign_in` in place of its `healthcheck` (DEC-446), exceptions
  for one recipe. Revised in #212: `develop`, `extends` of another file
  of the repository, `build` with an image and a named volume as a
  standalone claim, for speaches (DEC-473, DEC-475).

  - Test: manual: review against the compose file
  - Since: #8; included recipe, directory bind mount, `HEALTHCHECK`: #63;
    `name`, missing `env_file`, SELinux option, settings directory: #66;
    `cap_add`: #68; `init`, wait for the database: #91; file the image
    carries: #118; `.env`, configuration directory, `aliases`,
    `read_only`, `tmpfs`: #117; `/tmp` of a read-only service: #115;
    `pg_isready` over TCP: #141; gitlab's ports and probes: #198;
    `develop`, `extends`, `build`, standalone claim: #212

- RCP-38: A compose recipe MUST be at level `deploys`. `check lint` MUST
  fail on an RBAC object in the compiled recipe, on a workload whose
  selector does not select its own pods, and on a Service,
  PodDisruptionBudget or NetworkPolicy whose selector selects no pods.
  `check` MUST then apply the recipe on one fresh kind cluster as RCP-26
  describes for the level it runs at. At `deploys` that is for real, with
  the rollout of every workload and `tests/smoke`. At `renders` it
  compares nothing, as there is no reference.

  These are the parts of `renders` that need no reference. A compose file
  grants no Kubernetes API access, so a Role or binding in its recipe
  would grant something the source never had. The `next` compile
  (RCP-24) runs unchanged.

  `check --level renders` is for the registry gate, which proves every
  recipe at `renders` (REC-9 there). The README's level and the level CI
  runs (RCP-13) stay `deploys`.

  - Test: `check lint`; `check/tests/test_lint.py`; CI `check` job;
    `renders`: `check/tests/test_check.py`
  - Since: #8; `renders`: #45

- RCP-39: The `tests/smoke` of a compose recipe MUST check what the compose
  file sets up: every published port answers through its Service, every
  service with a `healthcheck` is ready, and one functional request needs
  the services together, such as a write through the application that
  its database stores.

  - Test: manual: review; CI `check` job
  - Since: #8

## Release manifests

A release manifest is a file of Kubernetes objects attached to a GitHub
release, the file a project's install guide applies with
`kubectl apply -f <url>`. The recipe rebuilds those objects with kadet-hub
generators, and its `Source` line pins the file by the release's tag and
SHA-256 (RCP-23). At `renders` the file's objects take the place of the
rendered chart. The file has no values and no release name, and its
objects name their own namespaces. The recipe therefore has no
`tests/values.yaml`, and `tests/target.yml` compiles it as the file
installs it.

A release asset can be replaced under its tag unless the release is
immutable, so `check` fails on a file with another SHA-256. GitHub's API
reports each asset's SHA-256 as `digest`.

- RCP-59: At `renders`, `check` MUST compare a recipe from a release
  manifest with the manifest's objects as RCP-8 to RCP-12 compare a chart
  recipe with the rendered chart.

  helm does not render the file, so RCP-25 has no hooks to leave out.

  - Test: CI `check` job
  - Since: #22, #25

## Designed recipes

A designed recipe deploys the project's image with the `kubernetes`
generator 1.7.0 or later, configured as the image's documentation
describes: the environment variables its entrypoint reads, the ports it
opens, the user it runs as and the paths it writes. The image of the
`Source` line is the one the recipe runs (RCP-23). Credentials are
parameters under `applications.<name>` that the recipe leaves unset
(RCP-19), as for a compose source. What a chart would offer as values,
such as the volume size, the README lists under Settings. Once the project
ships a chart, a Kustomize base or a compose file, the recipe moves to that
source (DEC-10).

- RCP-44: A designed recipe MUST be at level `deploys`. `check lint` and
  `check` MUST check it as RCP-38 describes for a compose recipe: no RBAC
  object except roles that only read (RCP-308), every selector selecting
  pods, then one fresh kind cluster, with a deploy and `tests/smoke` at
  `deploys` and the apply of RCP-26 without a comparison at `renders`.

  An image grants no Kubernetes API access, so a Role or binding in its
  recipe would grant something no upstream artifact asks for, and nothing
  would compare it. The `next` compile (RCP-24) runs unchanged. Revised in
  #126: read access that the project's documentation asks for
  (RCP-308).

  - Test: `check lint`; `check/tests/test_lint.py`; CI `check` job;
    `renders`: `check/tests/test_check.py`
  - Since: #14; `renders`: #45; RCP-308: #126

- RCP-308: `check lint` MUST accept an RBAC object in a designed recipe
  only when it reads. Every rule of a Role or ClusterRole MUST grant no
  verb but `get`, `list` and `watch`, MUST name no `*` in `apiGroups` or
  `resources`, MUST name no `secrets` or Secret subresource in
  `resources`, and MUST have no `nonResourceURLs`. A ClusterRole MUST have
  no `aggregationRule`. Every binding MUST bind a Role or ClusterRole that
  the recipe renders itself.

  A project's documentation can ask for read access to the cluster, as
  homepage's Kubernetes installation page does for its service discovery.
  `check` cannot compare such rules with documentation, so the rule limits
  what they can grant. A binding to a role the recipe does not render, such
  as `cluster-admin`, would grant more than the rules show. The review
  compares the rules with the documentation the README names. A compose
  recipe still renders no RBAC object (RCP-38). A ClusterRole is
  cluster-scoped, so a namespace in its metadata does not keep its binding
  from finding it. A Role or RoleBinding without a namespace lands in the
  target namespace, so their namespaces are compared only when both name
  one. A role of an included recipe does not count as the
  recipe's own. Its rules need not only read, as a chart recipe's are
  compared with the chart instead, so a binding to it would let the
  designed recipe grant what this rule forbids.

  - Test: `check lint`; `check/tests/test_lint.py`
    (`LintDesign.test_read_only_rbac`)
  - Since: #126

- RCP-45: The `tests/smoke` of a designed recipe MUST reach every Service
  port through its Service and make one request that needs what the recipe
  sets up, such as a query as the user the recipe creates in its database.

  - Test: manual: review; CI `check` job
  - Since: #14

- RCP-58: A designed recipe whose image the project's operator runs MUST
  set the image of its `Source` line as `spec.image` of the custom resource
  it renders for that operator, or as `spec.<part>.image` where the
  resource names an image per part, and MUST require the operator's recipe
  (RCP-54). `check lint` MUST accept a compiled object's `spec.image` or
  `spec.<part>.image` as the image that RCP-23 asks a container to run.

  The operator creates the workload and its Services from the resource, so
  the compiled recipe has no container to lint. The resource is no RBAC
  object and selects no pods, so RCP-44 holds as it is. `check` waits only
  for the rollouts of compiled workloads, so `tests/smoke` waits for the
  resource to be ready and then reaches the Services the operator created
  (RCP-45).

  A Strimzi Kafka names the image of its brokers and controllers as
  `spec.kafka.image` ([Kafka](recipes/kafka.md)). `spec.<part>.image` is one level below
  `spec`, so the images of deeper parts, such as the Topic Operator's
  `spec.entityOperator.topicOperator.image`, do not count.

  - Test: `check lint`; `check/tests/test_lint.py`; CI `check` job
  - Since: #24; `spec.<part>.image`: #34

## Recipes from kadet-hub/examples

kadet-hub/examples carried recipes as single classes, written in kadet-hub
in place of Bitnami charts (EX-5 there). Each one moves here with its
project's chart as source (DEC-10), and the examples repository then points
to the recipe here. valkey was the first: valkey-io publishes the chart
`valkey` in valkey-io/valkey-helm, BSD-3-Clause, at
`oci://ghcr.io/valkey-io/valkey-helm/valkey`, whose standalone mode renders
a Deployment, a PersistentVolumeClaim and ACL authentication where the
examples recipe had a StatefulSet and `--requirepass`. mysql and mongodb
moved as designed recipes (Designed recipes). kafka moves as a designed
recipe on Strimzi's operator, which becomes the chart recipe `strimzi`
([Kafka](recipes/kafka.md)).

- RCP-41: The README of a recipe that replaces one of kadet-hub/examples
  MUST have a section `Replaces` that names that recipe and lists the
  objects, names and settings that change for a target moving from it.

  A target that included the examples recipe compiles different objects
  from the new one, such as another Secret key, so the move is a change
  its owner makes on purpose.

  - Test: manual: review
  - Since: #10

### Valkey probes and updates

DEC-496: The Valkey chart 0.12.0 checks startup and liveness with
`valkey-cli ping`. With ACL authentication the server replies
`NOAUTH Authentication required.` and the client exits zero. The chart
leaves readiness off. A client that cannot log in can therefore pass both
checks.

The chart accepts literal values in `env`. Its `extraVolumeMounts` can
mount the existing Secret key in the server container. Each probe reads
that file and sets `VALKEYCLI_AUTH` for the client. A TCP liveness probe
keeps a bad password from restarting a running server.

Valkey answers an authenticated PING with an error while it loads the
append-only file, so startup now fails during the load. At the default
period of 10 seconds, 60 failures allow about ten minutes. After that the
kubelet restarts the container and the load begins again.

With the rolling update in 1.0.3, both Valkey servers could write to the
same claim. The new server could miss writes that the old server accepted
after the new one had read the append-only file.

With `Recreate`, Kubernetes stops the old pod before it starts the new one.
Clients lose their connections and cannot reconnect through the Service
until the new pod is ready. Loading a large append-only file can prolong
the outage.

`Recreate` does not cover the switch from a Helm release. The recipe's
selector differs from the chart's, so the new Deployment does not own the
chart's pod and would start its own next to it. The steps in
[migration.md](migration.md) keep the chart's pods serving until the
recipe's are ready. For `valkey` that would put two servers on the claim,
so its README stops the chart's pod first and accepts a short outage.

- RCP-589: Startup and readiness of `valkey` MUST run `valkey-cli -e ping`
  as the ACL user `default`. The client MUST receive the password from
  `valkey-auth` through its environment. The password MUST stay out of
  command arguments. Startup MUST allow 60 failures. Liveness MUST check
  the TCP port independently of authentication.

  - Test: `check valkey --level deploys`, `valkey/tests/smoke`
  - Since: https://github.com/kadet-hub/recipes/pull/262

- RCP-590: The `valkey` Deployment MUST use the `Recreate` strategy from
  `components.valkey.update_strategy.type`. Recipes that include `valkey`
  MUST also render its Deployment with `Recreate`.

  - Test: `check valkey --level deploys`, manual: AC-539 and `kapitan compile`
    with each parent recipe's `tests/target.yml`. Check that `Deployment/valkey`
    has `spec.strategy.type: Recreate`.
  - Since: this change

- RCP-591: The steps in `valkey/README.md` that replace a Helm release MUST
  wait until the chart's pod is gone before they apply the recipe. They
  MUST keep the claim.

  - Test: manual: AC-540
  - Since: this change

## Verification

- AC-10 (RCP-1, RCP-23, RCP-37 to RCP-39): `check lint` fails on a compose
  recipe at level `renders`, on a compose `Source` line without a full
  commit SHA, and on a fixture with a RoleBinding or a Service whose
  selector matches no pods; miniflux passes `check miniflux --level
  deploys` in CI.

- AC-11 (RCP-41, RCP-42): valkey passes `check valkey --level deploys` in
  CI, its README names the kadet-hub/examples recipe it replaces, and
  `valkey.yml` names the chart file of its init script and has
  `valkey.yml.LICENSE`.

- AC-538 (RCP-589): For both commands from the Deployment, the smoke test
  gets `PONG` and exit zero with the Secret. Without the password file
  variable it gets a nonzero exit status. With a wrong password it gets
  `WRONGPASS` and a nonzero exit status.

- AC-539 (RCP-590): On kind, queue items in Valkey 1.0.3 and update the
  recipe. Check that the old server container finished before the new one
  started, that the claim UID stayed the same and that the new server
  returns the queued items in order.

- AC-540 (RCP-591): On kind, install the chart with `tests/values.yaml`,
  queue items and follow the README's steps. Check that the chart's pod was
  gone before the recipe's container started, that the claim UID stayed the
  same, that the new server returns the queued items in order and that
  `valkey/tests/smoke` passes.

- AC-21 (RCP-23): `check`'s tests serve a chart repository on localhost.
  `check` takes the archive whose SHA-256 the `Source` line names, and
  fails on an archive with another SHA-256, on a `Chart.yaml` with another
  version and on a version the index does not list. `check lint` reads the
  HTTP form and fails without `tests/values.yaml`.

- AC-13 (RCP-23, RCP-44, RCP-45): `check lint` fails on a designed recipe
  at level `renders` and on one whose `Source` image no container runs,
  and passes on mysql, mongodb and powerdns; each passes `check <name>
  --level deploys` in CI.

- AC-19 (RCP-16, RCP-23, RCP-34, RCP-59): `check`'s tests fail the
  download of a release manifest whose SHA-256 differs from the `Source`
  line and pass it when it matches. `rabbitmq-cluster-operator` passes
  `check` at its README's level in CI, and a local Renovate dry run
  extracts its `Source` line with `github-release-attachments`.

## Implementation inventory

| Value | Setting |
|---|---|
| First recipe from kadet-hub/examples | valkey, chart `valkey` 0.12.0 of valkey-io/valkey-helm, level `deploys` |
