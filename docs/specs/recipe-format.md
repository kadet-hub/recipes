# Recipe format

Covers: the files of a recipe directory, how classes, README and `recipe.yaml` are written, and what `check lint` requires of them.

Named here, defined in other files:

- [distribution.md](distribution.md): RCP-31
- [included-recipes.md](included-recipes.md): RCP-49
- [proof.md](proof.md): RCP-34
- [renovate.md](renovate.md): RCP-16
- [security.md](security.md): RCP-19, RCP-36

## Decisions

DEC-2: A recipe is a class directory, split by component. The RBAC entries
of a component live in that component's file, because they bind its
ServiceAccount; splitting by resource kind would separate a workload from
the roles it needs. Optional parts of the chart, such as CRDs behind
`crds.enabled`, are separate classes that a target includes.

DEC-3: Recipes are written for the omegaconf inventory backend and use its
built-in resolvers to derive values instead of repeating them. Custom
resolvers are not used, because a consumer would have to install them.

DEC-16: A recipe that rebuilds what a copyleft chart renders, without
copying its text, is not a derivative of the chart and is published under
this repository's Apache-2.0 ([Nextcloud](recipes/nextcloud.md)). The recipe takes from the chart
what the image and the Kubernetes API dictate: field names, ports, paths,
probe values. It carries no template, file or values text of the chart,
and neither the recipe nor the registry ships the chart; `check` fetches
it in CI only to compare. AGPL-3.0 section 13 concerns a modified program
run as a network service, and the chart is neither run nor modified. This
is the maintainer's reading, not legal advice. The remaining risk is that
the selection and arrangement of those values counts as expression; it is
accepted. Text that is copied falls under RCP-42.

## Layout

```text
<name>/
  init.yml          # generator pins, applications.<name>, classes of the components
  <component>.yml   # one per component, with its RBAC
  <option>.yml      # optional class, such as crds.yml
  recipe.yaml       # required parameters and backends (RCP-260)
  vendor/           # vendored files, each with <file>.LICENSE (RCP-35)
  README.md
  tests/
    values.yaml     # chart source: the values the proof renders the chart with
    target.yml      # the target the proof compiles the recipe with
    smoke           # deploys level: proves the application works
check/              # the comparison script and its tests
```

In a consumer's project, a recipe lives at
`inventory/classes/recipes/<name>/`, so `recipes.<name>` includes it and
`recipes.<name>.<option>` adds an option. The omegaconf backend resolves a
class directory through its `init.yml` and resolves relative includes such
as `.controller` (Kapitan 0.36.3, `inventory/backends/omegaconf`).

- RCP-1: Every recipe MUST be a directory `<name>/` with an `init.yml`, one
  file per component, a `README.md` and `tests/target.yml`, from a chart
  source also `tests/values.yaml`, and above level `renders` also
  `tests/smoke`.

  `init.yml` sets no `components`, so each component lives in its own
  file. Vendored files, such as the CRDs, live below the recipe directory,
  so the class directory carries them.

  - Test: `check lint`; `check/tests/test_lint.py`
  - Since: #2, #8

- RCP-2: A recipe MUST NOT set `generators.manifest.default_config`. Settings
  shared by its components go into `applications.<name>.component_defaults`,
  and each component sets `application: <name>`.

  `default_config` is merged into every component of a target, so a
  recipe's defaults would change other applications compiled in the same
  target. The first cert-manager test run put `POD_NAMESPACE`, a
  `prometheus.io/port` annotation and `security_profile: restricted` there.
  The `kubernetes` generator merges application defaults only into the
  components that name the application.

  - Test: `check lint`; `check/tests/test_lint.py`
  - Since: #2

- RCP-3: Every object name a recipe renders MUST start with the recipe's
  name or, from a chart or a release manifest, a name the source uses.

  `check lint` compiles `tests/target.yml` and renders the chart with
  `tests/values.yaml`, or reads the release manifest, to compare the names.
  A compose file or an image names no Kubernetes objects, so there every
  name starts with the recipe's.

  Recipes share the `components` and `generators.kubernetes.rbac`
  namespaces of the inventory, so two recipes in one target must not
  collide.

  - Test: `check lint`; `check/tests/test_lint.py`
  - Since: #2, #8, #14

## Writing a recipe

A recipe follows the authoring guide: each value is written once, values
the generator derives are left out, values equal to the generator's
default are left out, and a line that does not change the output does not
belong in the recipe.

- RCP-35: Every vendored file `vendor/<file>` MUST have the upstream license
  as `vendor/<file>.LICENSE`, and the upstream NOTICE as
  `vendor/<file>.NOTICE` when the upstream source has one. `check lint`
  MUST fail on a file a `copy` entry names without its `.LICENSE`.

  The registry publishes the recipe directory, so it redistributes the
  vendored files. Apache-2.0, the license of cert-manager's CRDs, requires
  the license and the NOTICE with each copy (section 4). The registry gate
  checks the same (REC-15). cert-manager's upstream source v1.21.2 has
  no NOTICE.

  - Test: `check lint`; `check/tests/test_lint.py`
  - Since: #7

- RCP-40: A recipe's README MUST have a section "Required parameters"
  directly after "Include", and `check lint` MUST fail when it is missing
  or empty. The section names every parameter the target must set, or
  says "No parameter has to be set."

  A value the recipe leaves unset, such as a ref of RCP-19, stops the
  compile until the target sets it. The include snippet alone does not
  say which values those are. The registry shows the section on the
  recipe's page next to the snippet (CAT-37c there).

  - Test: `check lint`; `check/tests/test_lint.py`
  - Since: #9

- RCP-423: A README section heading that an upstream answer links MUST
  end in a fixed anchor, `## Left out {#bitnami-mongodb}`, and the anchor
  MUST NOT change once a comment links it.

  A comment on an upstream issue links the section that answers it
  (kadet-hub/outreach OUT-9), and the link has to outlive a reworded
  heading. The registry gives the section on the recipe's page that
  anchor and shows the heading without it (CAT-37j there). GitHub's own
  anchor for the README heading takes the text with it, so the link goes
  to the recipe's page. `check lint` reads the sections "Include" and
  "Required parameters" by name, which carry no anchor. The first is
  `rocketchat`'s "Left out", linked from RocketChat/helm-charts#190.

  - Test: manual: the recipe's page on kadet-hub.org has the section
    under the anchor, registry `test_recipe_fixed_anchor`
  - Since: #204

- RCP-4: YAML in a recipe MUST use block style. Flow style is allowed only
  for a mapping or list that fits on one line of at most 80 characters,
  such as `{fieldPath: metadata.namespace}`.

  The cert-manager test runs wrote RBAC rules as long flow lines, which
  are hard to review in a diff.

  - Test: `check lint`; `check/tests/test_lint.py`
  - Since: #2

- RCP-4a: YAML in a recipe MUST NOT use anchors (`&name`), aliases
  (`*name`) or merge keys (`<<`). Repeated values are written out. The
  rule covers the class files of RCP-36 and the files below `tests/`.

  A reader of an alias has to find its anchor to know the value, and a
  change to the anchor changes every place that uses it without showing
  up there in the diff. kadet-hub writes no anchors in any of its
  repositories.

  - Test: `check lint`; `check/tests/test_lint.py::test_anchor_and_alias`
  - Since: #65

- RCP-43: A recipe on the `kubernetes` generator 1.7.0 or later MUST
  write `args` as a mapping, in a component and in its
  `additional_containers` and `init_containers`. `check lint` MUST warn
  on an `args` list and MUST NOT fail on it.

  The keys name the arguments and do not render. A list value gives
  several arguments, such as `[--leader-election-namespace, kube-system]`,
  and `~` drops one. The values render in the mapping's order (K8S-4 of the
  generator's spec). A target changes or drops one argument the recipe
  sets by its key, as in `components.cert-manager.args.verbosity: --v=4`.
  With a list it cannot, because both backends merge a target's list into
  the class's: reclass appends, and the omegaconf backend of Kapitan 0.36.3
  extends with `EXTEND_UNIQUE`. Changing one argument then took a class
  that resets the list, included before the target. cert-manager switched
  to the mapping in #4.

  A list is still valid input for the generator and renders the same
  objects (K8S-3), so a recipe with a list compiles and is proven like any
  other. The warning asks for the mapping without stopping a proof.

  - Test: `check lint`; `check/tests/test_lint.py`
  - Since: #12

- RCP-5: A value that is derivable from another inventory value MUST be
  written as an interpolation or with a built-in resolver, such as
  `${namespace}`, `${parentkey:}` or `${merge:...}`.

  - Test: manual: review
  - Since: #2

- RCP-6: Images MUST be pinned as `tag@sha256:digest`, also where an image
  is passed in a container argument or an environment variable.

  `check lint` reads the compiled output: every container image, every
  argument of the form `--<...>image<...>=<ref>` and every environment
  variable whose name contains `IMAGE`.

  Two images are exempt in environment variables. Strimzi's chart appends
  the Kafka version to the tag of the Kafka images. CloudNativePG compares
  `OPERATOR_IMAGE_NAME` as text with the image of each instance's bootstrap
  container, so a digest added within one operator version restarts every
  PostgreSQL cluster. The exemption names version 1.30.1, so lint fails on
  the next version without a digest.

  - Test: `check lint`; `check/tests/test_lint.py` (partial: a variable
    without `IMAGE` in its name, such as `STRIMZI_DEFAULT_MAVEN_BUILDER`)
  - Since: #2; environment variables: this change

- RCP-66: A class file MUST write each image reference as one literal
  `<registry>/<repository>:<tag>@sha256:<digest>`, or `<repository>:<tag>`
  where the source pins no digest. Its tag MUST NOT come from an
  interpolation such as `${applications.<name>.version}`.

  Until this change the recipes kept the tag in
  `applications.<name>.version` and the digest in the image line. A reader
  found the version in `init.yml` and the digest in another file, and
  Renovate could read neither. A target that raised the version without
  the digest got the new tag in its manifests, while the kubelet pulled
  the old image by digest.

  `check lint` fails on a string of a class file that holds `@sha256:` and
  `${`. A reference without a digest, such as Strimzi's
  `kafka_image`, is not recognized as one, so the rule
  covers it only by review.

  - Test: `check lint`; `check/tests/test_lint.py` (`Lint.test_image_tag_from_interpolation`) (partial: references without a digest)
  - Since: #50

- RCP-7: A recipe MUST NOT copy a whole object through a pass-through
  section, such as the `kubernetes` generator's `manifests`.

  An object that only fits there is a gap in the generators. It is
  reported to kadet-hub/registry as a generator request instead.

  - Test: `check lint`; `check/tests/test_lint.py`
  - Since: #2

- RCP-42: A class file that carries text a chart renders from its
  templates, such as a script in a ConfigMap, MUST name the chart file and
  version in a comment above it and have the upstream license next to it
  as `<file>.LICENSE`. Each `${` of that text MUST be written as
  `${escape:...}`.

  The registry publishes the class file, so it redistributes the text as
  RCP-35 describes for vendored files. The generator renders ConfigMaps, so
  the text stays in the class instead of a `copy` of the whole object
  (RCP-7). Kapitan 0.36.3 resolves the omegaconf inventory twice, so `\${`
  is resolved on the second pass. `${escape:...}` comes out as `${...}`. A
  value the chart computes from its templates, such as a `checksum/*` pod
  annotation, is written as the chart renders it with `tests/values.yaml`,
  and the README says that it does not follow a change of the recipe.
  `check lint` cannot tell copied text from written text. For a chart
  under a copyleft license the review compares the recipe's lines with the
  chart's templates, `files/` and `values.yaml` verbatim, as for nextcloud
  (DEC-16).

  - Test: manual: review; CI `check` job
  - Since: #10

- RCP-596: A recipe's Deployment that mounts a ReadWriteOnce claim MUST NOT
  start a new pod next to the old one. It uses the strategy `Recreate`, or
  a rolling update with `maxSurge: 0`.

  Only one node can mount such a claim. With a surge, a new pod on another
  node waits for the claim, while the Deployment keeps the old pod until
  the new one is ready, so the update hangs. On the same node both pods run
  on the same files. For `jellyfin` that includes its database. The price is a
  short outage during each update. The charts of `gitea`, `immich`,
  `jellyfin`, `librechat`, `mattermost` and `netbox` default to a rolling
  update, so their `tests/values.yaml` set `Recreate` and their READMEs
  name the difference.

  - Test: CI `check` job, which compares the strategy with the chart's;
    manual: AC-541
  - Since: this change

## Required parameters and backends

A program that writes a target for a recipe, such as the quickstart, a
Backstage template or the Helm converter, needs two facts that the README
states only in prose: the parameters the target must set, and the
inventory backends the recipe resolves on. A Backstage prototype wrote a
target for immich without `applications.valkey.password`, and the target
did not compile until someone read the README.

DEC-190: Each recipe declares both facts in `<name>/recipe.yaml`, and
`check lint` proves the file against the README and against Kapitan. The
registry copies the two keys into the recipe's index record (REC-18
there), where a program reads them from the signed index.

```yaml
# immich/recipe.yaml
backends:
  - omegaconf
required:
  - path: applications.valkey.password
    description: Password of Valkey's user default, with which Immich connects to its job queue.
    secret: true
```

DEC-191: Every recipe declares `backends: [omegaconf]`, and its relative
class includes stay.

With the backends `reclass` and `reclass-rs`, `kapitan inventory` of
`tests/target.yml` stops for postgresql and for every recipe that
includes it with `Class recipes.cluster not found`. Both backends resolve
`.cluster` in `postgresql/init.yml` against the class name
`recipes.postgresql` and look for `recipes.cluster`. The omegaconf backend
resolves it against the file's directory (Layout). By the same rule,
`.valkey` in `valkey/init.yml` names `recipes.valkey` itself, and reclass
stops with a `RecursionError` while reclass-rs dies of a segmentation
fault.

Replacing every relative include of the 36 recipes with
`recipes.<name>.<class>` fixes the class lookup on both backends. 28
recipes then stop at their first interpolation. reclass separates the
keys of a reference with `:`, so it looks up
`${applications.postgresql.cluster}` as one key, and it has no `escape`
resolver. These interpolations are what DEC-3, RCP-5 and RCP-42 ask for.
omegaconf in turn reads `${applications:postgresql:cluster}` as a call of
a resolver named `applications` and fails with
`Unsupported interpolation type applications`.

The other eight recipes resolve. blackbox-exporter, cnpg, jellyfin,
memcached, ollama, rabbitmq and uptime-kuma resolve on both backends to
the same parameters as on omegaconf, rabbitmq-cluster-operator on
reclass-rs only. None of them derives a value from another yet. The
probes ran on 2026-11-05 with Kapitan 0.36.3, kapicorp-reclass 2.0.0 and
reclass-rs 0.10.1 from check's lock, on the recipes at `a723bd2`.

| Alternative | Why it was not taken |
|---|---|
| Lines in the README next to `Source:`, `Level:` and `Requires:` | Those lines hold one value each. A list of paths with a description and two flags would need a parser for prose. |
| Absolute includes, and all three backends for the seven recipes that resolve on them | The first value one of them derives (RCP-5) drops reclass and reclass-rs again, and a consumer on those backends breaks with that recipe's next version. The proof compiles on omegaconf only. |
| Interpolations in reclass syntax | omegaconf cannot read them, and `escape`, `merge` and `parentkey` have no reclass counterpart. |

- RCP-260: Every recipe MUST have a file `recipe.yaml` with the keys
  `backends` and `required` and no other. `backends` MUST list
  `omegaconf` and MAY list `reclass` and `reclass-rs`, each once.
  `required` MUST list each parameter a target must set, as a mapping
  with `path`, `description`, `secret` and, for a parameter that only an
  option needs, `option`.

  `path` is the dotted parameter path, such as
  `applications.valkey.password`. `description` is one line of at most
  300 characters, the limit of RCP-32. `secret` is `true` for a value the
  target sets as a ref (RCP-19). `option` names the option
  `recipes.<name>.<option>` that needs the parameter, such as `route` for
  the Gateway keycloak's route attaches to. A recipe that needs no
  parameter has `required: []`.

  The file is no class, and `check lint` does not lint it as one
  (RCP-36). RCP-4 and RCP-4a apply to it as to a class file.

  - Test: `check lint`; `check/tests/test_lint.py` (`Meta`)
  - Since: #101

- RCP-261: `check lint` MUST fail unless `recipe.yaml` matches the README.
  Each path MUST appear in backticks in the section "Required parameters"
  (RCP-40), and each backticked path there below `applications.`,
  `components.` or `generators.` MUST be a path of the file. The section
  MUST say "No parameter has to be set." exactly when `required` is
  empty. The Include snippet MUST set each path, to `<ref>` exactly when
  `secret` is `true`, and MUST include `recipes.<name>.<option>` for each
  `option`.

  The README is what a reader reads and the file what a program reads.
  The rule keeps the two from drifting apart, so the section names each
  path in full. authentik, netbox, semaphore and wordpress abbreviated
  paths such as `.email` until this change.

  - Test: `check lint`; `check/tests/test_lint.py` (`Meta`)
  - Since: #101

- RCP-262: `check lint` MUST prove each path of `required`. The Include
  snippet as the recipe's only target MUST resolve with
  `kapitan inventory` on omegaconf, and MUST fail with
  `Interpolation key '<path>` once the path is removed from it. For each
  `option`, the snippet without `recipes.<name>.<option>` and without the
  paths of that option MUST resolve.

  Kapitan resolves interpolations when it loads the inventory, before a
  generator runs, so `kapitan inventory` stops where a compile of the
  snippet would stop. It needs neither the generators nor the network.
  The snippet's placeholders, such as `<ref>`, resolve as strings. The
  included recipes lie next to the recipe as in the proof (RCP-49). An
  error that names a key below the path counts too: keycloak's target
  sets `applications.keycloak.issuer` as a whole mapping. With
  `--compiled`, `check` runs no Kapitan (RCP-34) and skips this rule and
  RCP-263.

  - Test: `check lint`; `check/tests/test_check.py` (`Meta`)
  - Since: #101

- RCP-263: `check lint` MUST run `kapitan inventory` on `tests/target.yml`
  with each backend of `backends`, and MUST fail when one of them does not
  resolve it.

  The proof compiles on omegaconf only. A further backend is checked to
  resolve the test target, not to resolve it to the same values; DEC-191
  compared the values once.

  - Test: `check lint`; `check/tests/test_check.py` (`Meta`)
  - Since: #101

## README paragraph and class files

- RCP-32: The first paragraph of a recipe's README, after the heading, MUST
  describe the recipe in at most 300 characters, without control or
  bidirectional formatting characters, and MUST NOT end with a colon.

  The paragraph is the first non-empty block of lines after the first line
  that starts with `#`, with whitespace collapsed to single spaces. The
  length counts that text. The registry's index takes it as the recipe's
  description (REC-13), and the catalog shows it in lists and in
  `/llms.txt`. A description that ends in a colon announces text the index
  does not carry.

  - Test: `check lint`; `check/tests/test_lint.py`
  - Since: #46

- RCP-33: A recipe's class files MUST be the files RCP-36 lints. No file of
  the recipe MAY end in `.py`.

  The omegaconf backend loads `vendor/x.yml` as `.vendor.x` for any class
  that includes it, so a nested YAML file is a class file unless it is
  vendored data that nothing includes. The registry gate checks the same
  (REC-4). Revised in #7: the first version banned every `.yml` file
  below the root, which RCP-36 replaces by linting those files.

  - Test: `check lint`; `check/tests/test_lint.py`
  - Since: #6, #7

## Verification

- AC-1 (RCP-1 to RCP-7): `check lint` fails on a recipe with
  `default_config`, with a `manifests` pass-through, with an image without
  digest, with a long flow-style line, and passes on cert-manager.

- AC-8 (RCP-31, RCP-32, RCP-34, RCP-35, RCP-40): `check lint` fails on a
  README whose first paragraph exceeds 300 characters or ends with a
  colon, on one without the section "Required parameters" and on a vendored
  file without `.LICENSE`;
  `check cert-manager --level renders` with a compiled output and a chart
  render given reports the same result as without them; a tag pushed by a
  non-admin is rejected.

- AC-12 (RCP-43): `check lint` warns on an `args` list of a component
  and of an `init_containers` entry and still passes, does not warn when
  the recipe pins the generator below 1.7.0, and passes without a warning
  on cert-manager and valkey.

- AC-25 (RCP-16, RCP-66): `check lint` fails on a class file whose image
  takes its tag from `${...}` and passes the literal reference. Every
  recipe compiles to the same files as at #49. A local Renovate dry run
  puts a designed recipe's `Source` line and its `# renovate: Source`
  class line into one branch, as it did for rabbitmq's
  `4.4.0-management`.

- AC-541 (RCP-596): On kind, restart the Deployment of `jellyfin`. The old
  server container has ended before the new one starts, and the claim keeps
  its UID. For each recipe that changes from a rolling update, the new
  Deployment applies over the old one with `kubectl apply --server-side`,
  after the step its README names, if any.
