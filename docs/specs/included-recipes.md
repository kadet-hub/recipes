# Included recipes and prerequisites

Covers: recipes that include another recipe, and prerequisites installed once per cluster.

Named here, defined in other files:

- [ci.md](ci.md): RCP-20, RCP-28, RCP-50
- [distribution.md](distribution.md): RCP-15, RCP-604
- [proof.md](proof.md): RCP-26, RCP-27
- [recipe-format.md](recipe-format.md): RCP-3, RCP-40
- [security.md](security.md): RCP-18, RCP-36
- [postgresql.md](recipes/postgresql.md): RCP-60

## Decisions

DEC-4: A chart's subchart becomes a recipe of its own, and the parent recipe
includes it through `classes:` (Included recipes). A subchart that several
charts share is then written once. Where the parent's chart can use an
external service in place of its subchart, as Nextcloud's chart uses an
external PostgreSQL, the parent includes the recipe for that service.
Revised in this change: the first version let the parent override the
included recipe's values, which RCP-18 rules out (DEC-12).

DEC-12: The parent leaves an included recipe as it is. It writes nothing
below the included recipe's keys, which RCP-18 already enforces, and
depends only on names the included recipe renders, such as its Service and
the Secret with its credentials. What the included recipe requires, the
target sets, and the parent's README names it. A parent and its included
recipes come from one commit of this repository, so the commit fixes the
combination `check` proved, and the registry resolves it to published
versions (DEC-28 there). An included recipe includes no recipe itself,
which keeps the fetch inventory and the registry record flat. No recipe
needs a deeper chain yet.

Letting the parent override the included recipe's values was considered.
RCP-18 would then have to let one recipe write into another's keys, and the
included recipe's own proof would no longer cover what the parent compiles.
Copying the included recipe into the parent's directory was considered too.
A target that also included it through another recipe would get the same
keys twice. A range of versions per included recipe would let a fix in the
included recipe reach users without a parent release, but it would publish
combinations that no CI run compiled together.

DEC-13: What a recipe needs once per cluster, such as an operator with its
CRDs or a Gateway API implementation, is a prerequisite and not an included
recipe. The README names it on a `Requires:` line, the user installs it in
a target of its own, and `check` installs it on the kind cluster before the
proof (Included recipes). An operator included like a database would be
rendered by every target that uses it, and two operators would reconcile
the same objects.

## Included recipes

A parent recipe includes another recipe of this repository with a
`classes` entry `recipes.<other>`, or `recipes.<other>.<option>` for one of
its options. `check lint` already resolves such an entry to the files of
`<other>/` (RCP-36). The included recipe renders its objects in the
target's namespace under its own names, and the parent connects to them by
those names. Nextcloud reaches its database through the Service
`postgresql-cluster-rw` and the Secret `postgresql-cluster-app`, and its
cache through the Service `valkey` and the Secret `valkey-auth`. These
names are literals in the parent, except the Cluster's name, which the
parent reads from `applications.postgresql.cluster` (RCP-60). A rename in
the included recipe breaks the parent, which CI shows (RCP-50) and which
raises the included recipe's major version (RCP-53).

Each recipe pins its own generators, so a parent and its included recipes
can pin the same generator twice. Kapitan merges the `kapitan.dependencies`
and `kapitan.compile` lists of all classes. Two equal pins fetch the same
artifact into `lib/<generator>` and write the same files. Two pins of
different versions conflict. The later fetch wins `lib/<generator>`, and
both compile entries run that version.

A consumer project fetches the generators into one `lib/` for all of its
targets, so recipes in separate targets conflict too. The consumer workflow
fails on two dependencies with the same `output_path` and different sources
(CON-1 in kadet-hub/registry). cert-manager 1.0.0 pins the `kubernetes`
generator 1.7.0 and cnpg 1.0.0 pins 1.9.0, so no project can use both.

- RCP-47: A recipe MAY include another recipe of this repository as
  `recipes.<other>` or `recipes.<other>.<option>`. `check lint` MUST fail
  when the included recipe includes a recipe itself.

  - Test: `check lint`; `check/tests/test_lint.py`
  - Since: #15; implemented: #31

- RCP-48: Every recipe of this repository MUST pin a generator it shares
  with another recipe of this repository at the same source. `check lint`
  MUST fail on two `kapitan.dependencies` entries of the recipe and its
  included recipes with the same `output_path` and different sources. It
  MUST also fail when another recipe pins the `output_path` of one of these
  entries at a different source.

  The other recipes are the directories next to the recipe that hold an
  `init.yml`, which leaves out `check/` and `docs/`. A recipe checked
  without such directories next to it has nothing to compare. The registry
  gate writes every recipe directory of the recipe's commit next to it
  (REC-4 there), so from `check` 0.12.0 on its REC-5 compares the same pins
  as this repository's CI.

  - Test: `check lint`; `check/tests/test_lint.py`
  - Since: #15; implemented: #31; every recipe: #48

Every recipe moved from the `kubernetes` generator 1.9.0 to 1.14.0 in one
change. 1.14.0 is the first version with the container keys `tty` and
`stdin` (K8S-16 in kadet-hub/generators), which `open-webui` needs for the
chart's `tty: true`. The changelogs from 1.9.1 to 1.14.0 state unchanged
output for inventories without their new keys, and no recipe sets one. A
compile of every recipe's `tests/target.yml` with Kapitan 0.36.3 gave the
same bytes with both versions.

- RCP-49: `check` MUST build the project from the parent and each recipe it
  includes, at the same commit, and verify the generators of each as RCP-27
  describes. An object belongs to an included recipe when the compile of
  that recipe's own `tests/target.yml` renders an object of the same kind
  and name, and to the parent otherwise. RCP-3 applies to the objects of
  each recipe. At `renders`, `check` MUST leave the objects of included recipes
  out of the comparison and list each as
  `` included <recipe>: `<Kind>/<name>` ``. At `deploys` it MUST apply them
  together with the parent's.

  The parent's `tests/values.yaml` switches the chart's subcharts off and
  points the chart at the included recipes' Services and Secrets, so the
  chart side renders the parent's objects only. Each included recipe is
  proven by its own `check`. At `deploys` the parent's `tests/smoke`
  exercises the whole stack. Ownership by name prefix was the first
  version of this rule. It fails for an included recipe that keeps a name
  its chart renders, such as a Cluster that keeps the name of the
  kadet-hub/examples recipe it replaces.

  - Test: `check/tests/test_check.py`; CI `check` job
  - Since: #15; implemented: #31; designed parents: #38

- RCP-51: The section "Required parameters" of a parent MUST name the
  parameters its included recipes require as well.

  The include snippet of a parent names only the parent. A target that
  misses `applications.valkey.password` stops with the interpolation error
  of RCP-40, which names the key but not the recipe it belongs to.

  - Test: manual: review
  - Since: #15; implemented: #39

- RCP-52: A consumer MUST fetch each included recipe of a parent as RCP-15
  fetches the parent: before publication at the parent's commit SHA,
  afterwards by the digest that the parent's index record lists, which the
  registry's consumer workflow adds itself (CON-7 in kadet-hub/registry).

  - Test: manual: the README's "Using a recipe" steps for nextcloud on a
    fresh clone
  - Since: commit SHA: not implemented; digest: registry #536, the
    Include sections: #95

- RCP-53: A parent version MUST be tagged on a commit where the directory
  of each included recipe, without `tests/`, equals a tagged version of
  that recipe. An included recipe's major version MUST also rise when a
  name or Secret key that a parent reads changes.

  The registry finds the included version by that tree (REC-16 there), so a
  parent tagged before the release of a changed included recipe fails its
  gate. The consumer gets a new version of an included recipe only with a
  parent release that includes it, because CON-4 pins exactly the versions
  of the parent's record. A fix in `valkey` therefore means a `valkey`
  release followed by a `nextcloud` release.

  - Test: the registry gate (REC-16); manual: pull request review for the
    major-version clause, since no one reviews the tag (RCP-604)
  - Since: the registry gate, kadet-hub/registry#390

### Prerequisites

A prerequisite is named on the README's `Requires:` line (DEC-13). A parent
names its own prerequisites, and those of its included recipes apply too,
so `nextcloud` names `gateway-api` and gets `cnpg` through
`postgresql`.

A prerequisite's own prerequisites apply as well. `rabbitmq` names
`rabbitmq-cluster-operator`, whose README names `cert-manager`, so a target
that installs the operator needs cert-manager installed first. Each
`Requires:` line names only what its own recipe needs, so a change to the
operator's prerequisites changes one README.

`gateway-api` is the one entry that is not a recipe. `check` provides it
with cloud-provider-kind, the kind project's cloud provider, pinned like
the other tools (RCP-28). Version 0.12.0 installs the CRDs of the Gateway
API 1.6.1 standard channel, creates the GatewayClass `cloud-provider-kind`
and implements Gateway and HTTPRoute with one Envoy container per Gateway
on the runner's Docker (`pkg/gateway` of kubernetes-sigs/cloud-provider-kind).
At `deploys` `check` adds the Gateway `gateway` in the namespace `gateway`,
with a listener `http` on port 80 that admits routes from every namespace,
and the recipe's `tests/target.yml` attaches its route to it.
cloud-provider-kind runs outside kind with the runner's Docker socket. A
Gateway or LoadBalancer Service that a pull request applies at `deploys`
therefore starts containers on the runner, which the approval for forks of
RCP-20 covers. It also manages every other kind cluster on the same
Docker host, including clusters that have nothing to do with `check`, so a
proof that requires `gateway-api` runs only where no other kind cluster
runs, as on a CI runner. It does not advertise `HTTPRoutePathRedirect`, so a redirect
that changes the path is proven at `renders` only. Envoy Gateway supports
that feature and was considered, but it would add a chart install to every
proof that requires `gateway-api`.

- RCP-54: A recipe that needs something once per cluster MUST name it on
  one README line ``Requires: `<entry>`[, `<entry>`]``. An entry is a
  recipe of this repository or `gateway-api`. `check lint` MUST fail on any
  other entry and on a recipe that both includes and requires the same
  recipe. It MUST also fail on a recipe that requires itself, directly or
  through the `Requires:` lines of its prerequisites.

  - Test: `check lint`; `check/tests/test_lint.py`
  - Since: #15; implemented: #31

- RCP-55: Before the proof, `check` MUST install the prerequisites of the
  recipe, of its included recipes and, in turn, of those prerequisites on
  every kind cluster it creates. Each is installed once, after the
  prerequisites it requires. A prerequisite recipe is compiled from its
  own `tests/target.yml`. At `renders` only its Namespaces, CRDs,
  ServiceAccounts and RBAC objects are applied, as RCP-26 applies the
  recipe's. At `deploys` all of it is applied and its rollouts are waited
  for, and an apply the API server rejects is repeated for up to a minute,
  as is the recipe's own apply after them.

  The chart side needs the prerequisites too: a dry run of a CloudNativePG
  Cluster or an HTTPRoute fails without its CRD. The RabbitMQ operator's
  Certificates need cert-manager's CRDs at `renders` and its webhook at
  `deploys`. That webhook refused them for a few seconds after its rollout
  had reported done in kadet-hub/examples CI (EX-6 there), which the
  repeated apply covers.

  `check` waits for every CRD it applies to be Established before the next
  apply, for up to a minute. `kubectl wait --for condition=Established`
  fails instead of waiting while a new CRD's `status.conditions` is still
  null, which failed `check rabbitmq-cluster-operator --level deploys` once
  on `main`, so `check` reads the conditions itself.

  - Test: CI `check` job, report lines `requires`; `check/tests/test_check.py`
    (`Established`)
  - Since: #15; implemented: #31; CRD wait: #49

- RCP-56: The `tests/smoke` of a recipe that renders a route MUST reach the
  application through that route.

  - Test: manual: review; CI `check` job
  - Since: #15; implemented: #39

## Verification

- AC-14 (RCP-47, RCP-48, RCP-54): `check lint` fails on a parent whose
  included recipe includes a recipe, on a parent and an included recipe
  that pin `lib/kubernetes` at different sources, on a recipe next to one
  that pins `lib/kubernetes` at another source, on a `Requires:` entry
  that is neither a recipe nor `gateway-api`, and on a recipe that includes
  and requires the same recipe. It passes on nextcloud, and on a recipe
  alone or next to one with the same `lib/kubernetes` pin.

- AC-15 (RCP-49, RCP-55, RCP-56): `check nextcloud --level deploys` passes
  in CI, its report lists the objects of `postgresql` and `valkey` as
  included and `cnpg` and `gateway-api` as installed, and its
  smoke test reads `status.php` through the Gateway. `check postgresql
  --level deploys` passes with `cnpg` installed.

- AC-17 (RCP-51, RCP-52, RCP-53): nextcloud's README names
  `applications.valkey.password` under "Required parameters", a fresh
  consumer clone compiles nextcloud with the fetch inventory pinning
  nextcloud, postgresql and valkey at one commit, and the first nextcloud
  tag follows tags of postgresql and valkey whose trees it contains.

- AC-20 (RCP-54, RCP-55): `check lint` fails on a recipe that requires
  itself and on two recipes that require each other. The report of
  `check rabbitmq --level deploys` lists `cert-manager` as installed before
  `rabbitmq-cluster-operator`.

## Implementation inventory

| Value | Setting |
|---|---|
| `gateway-api` | cloud-provider-kind 0.12.0, Gateway API 1.6.1 standard CRDs, Gateway `gateway/gateway`, listener `http` |
