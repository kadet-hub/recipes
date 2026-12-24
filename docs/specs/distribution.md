# Distribution and releases

Covers: how a consumer fetches a recipe, how recipes and `check` are released, and how both reach the registry.

Named here, defined in other files:

- [included-recipes.md](included-recipes.md): DEC-4
- [proof.md](proof.md): RCP-12
- [recipe-format.md](recipe-format.md): RCP-6

## Decisions

DEC-6: Recipes are fetched before the inventory is loaded, through a
separate fetch inventory (Distribution). Kapitan 0.36.3 cannot fetch a
class that the same inventory uses. A Kapitan feature that reloads the
inventory after the fetch (OQ-2) would let the pins live where they are
used and reduce this to one command.

DEC-7: No Open Component Model (OCM) packaging for now (OQ-1).

## Distribution

A recipe is published as `ghcr.io/kadet-hub/recipes/<name>`, one OCI
artifact per release, versioned with its own SemVer and tagged
`<name>-vX.Y.Z` in this repository. The chart version it was derived from
is metadata of the artifact and is shown in the README.

Kapitan resolves the inventory before it fetches dependencies, and it does
not reload it after the fetch. Probes on Kapitan 0.36.3 with both backends,
with the recipe's dependency in the same inventory:

| Case | Command | Result |
|---|---|---|
| Fresh clone, recipe missing | `kapitan compile --fetch` | stops with `Class recipes.demo not found`, nothing fetched |
| Recipe present, pin raised | `kapitan compile --fetch` | does not fetch, the file exists, compiles the old recipe |
| Recipe present, pin raised | `kapitan compile --force-fetch` | fetches the new recipe, compiles the old one |
| After that | `kapitan compile` | compiles the new recipe |

A fetch inventory that holds only the recipe dependencies works:

```sh
kapitan compile --inventory-path fetch --fetch --output-path .
kapitan compile --fetch
```

The first command exits with status 1 and
`No such file or directory: .../compiled`, because the fetch target
compiles nothing. The recipe is fetched all the same. After a pin is
raised, `--fetch` keeps the existing directory, and `--force-fetch` copies
the new recipe over it, so files the new version removed stay. The
consumer therefore deletes `inventory/classes/recipes/<name>` before the
first command.

- RCP-15: Consumers MUST fetch recipes with a separate fetch inventory,
  pinned by digest once the recipe is published and by commit SHA before,
  and verify them as the consumers guide describes, until Kapitan fetches
  such classes itself (OQ-2).

  Until a recipe's first release (Releasing), the fetch inventory pins this
  repository by commit SHA as a `git` dependency, and the consumer verifies
  the generators the recipe pins. The README's "Using a recipe" shows the
  digest path and names the commit path.

  Once it is published, the fetch inventory pins
  `ghcr.io/kadet-hub/recipes/<name>` by digest instead. The registry's
  consumer workflow handles that when its policy names the fetch inventory
  (CON-4 there). It verifies the recipe against the `recipes` section of
  the index (CON-5), and then the generators the recipe pins as
  dependencies of the main inventory, like any generator. It adds the
  recipes a pinned recipe includes from that recipe's record (CON-7), so
  the fetch inventory pins only the recipes the consumer's targets
  include. Kapitan's own fetch reads no index, so a local compile pulls
  the included recipes by digest. The Include sections of the recipes with
  included recipes say both.

  - Test: manual: the README's "Using a recipe" steps on a fresh clone;
    the digest path: the registry's `consumer/test_consumer.py`
    (`FetchInventory`, `Includes`) and kadet-hub/examples
    `open-webui-searxng/check` (EX-17 there), which verifies and pulls four
    published recipes by digest and deploys them on kind
  - Since: #5 (commit SHA); digest: registry #397, README on the digest
    path: #89; the Include sections of the recipes
    with included recipes: #90; included recipes from the index: registry
    #536, the Include sections: #95; forgejo: #102

### Releasing

A recipe version is released by a tag in this repository and registered in
kadet-hub/registry as `recipes/<name>.yaml`, which pins the tag and its
commit. The first version is a maintainer pull request there; Renovate
proposes every later tag with the same prefix (REG-7). The registry gate
then checks the recipe itself, with a pinned `check` release, its own
sandbox and level `renders` (REC-4 to REC-10), and the release workflow
publishes the class directory without `tests/` (REC-11). What the gate
checks, formerly OQ-3, is decided there. Owners per recipe, formerly OQ-4,
are the `owners` of the registry entry, set by the maintainer (REC-3).

From the tag to a consumer, a release goes through these steps:

```mermaid
sequenceDiagram
    accTitle: The release of a recipe
    accDescr: A maintainer tags the recipe, a pull request registers the tag, the registry's gate checks the recipe, and the published artifact is fetched by digest. A failed gate, after which nothing is published, is left out.
    actor maintainer as Maintainer
    participant renovate as Renovate
    participant recipes as kadet-hub/recipes
    participant registry as kadet-hub/registry
    participant ghcr as ghcr.io
    actor consumer as Consumer
    maintainer->>recipes: tag a checked commit of main
    alt First version
        maintainer->>registry: pull request with tag and commit
    else Later version
        renovate->>registry: pull request with the new tag
    end
    registry->>registry: gate runs check at renders
    registry->>ghcr: publish the directory without tests/
    consumer->>ghcr: fetch by digest, verify against the index
```

- RCP-31: A recipe version MUST be a tag `<name>-vX.Y.Z` on a commit of
  `main` where CI ran `check` at the README's level for that recipe and
  passed. Only the admin role MAY create such tags, and no one MAY move or
  delete them.

  The version is the recipe's own SemVer. The major version rises when a
  target that included the previous version needs a change to compile the
  same application, for example a renamed key or a removed option. A new
  chart version is a minor version unless it also does that. The major
  version also rises when a target compiles unchanged but the release
  removes permissions from a role aggregated into `view`, `edit` or
  `admin`, or needs stored objects migrated before the API server accepts
  its CRDs. Users and clusters then fail after an apply that compiled, as a
  target fails on a renamed key. The registry's SEC-16 opens an issue when
  a registered tag moves.

  Two tag rulesets, the same as kadet-hub/generators has, enforce who
  creates, moves and deletes tags. `tag creation` restricts creating any
  tag, with the admin role as its only bypass. `release tags` forbids
  deleting, updating and force-pushing `refs/tags/*-v*`, without bypass,
  which also covers `check-vX.Y.Z` (RCP-22).

  - Test: manual: `gh api repos/kadet-hub/recipes/rulesets`
  - Since: #41, the clause on removed permissions and stored objects #292;
    the rulesets exist since the repository was set up

- RCP-597: The workflow `published` MUST run once a day and fail while a
  recipe on `main` differs from its newest published version, has no
  published version, or its newest version includes an older version of
  another recipe than the newest one.

  Nothing else shows a fix that is merged and not released. On 2026-12-22
  valkey 1.0.5 was published, but 11 of the 12 published recipes that
  include valkey still installed an older version whose update can lose
  writes. A recipe can be unchanged on `main` and still be outdated, since
  a published version pins the recipes it includes by digest.

  The workflow reads `index.json` of the registry's newest release. It
  compares each recipe's directory with the commit its newest version was
  published from, without `tests/`, which is not published. A yanked
  version does not count. The run's summary lists what is behind. The run
  stays red until the release, so it is no required check.

  - Test: `check/tests/test_workflows.py` (`Published`)
  - Since: this change

## Releases of check

- RCP-22: `check` MUST be released with its own version tag
  `check-vX.Y.Z`, and the `to-recipe` skill MUST run a pinned version
  instead of writing its own normalization.

  An agent reads chart templates, `NOTES.txt` and `values.yaml`, which the
  chart author controls. A comparison the agent writes itself can be
  steered by text in them. A diff against a pinned script cannot, and an
  injected extra object then shows up as a difference outside RCP-12. The
  registry gate pins a `check` release in the same way (REC-5, REC-9).

  The release is a tag on a commit of `main`, and `X.Y.Z` is `VERSION` in
  that commit's `check/check.py`. Nothing else is published. The gate pins
  the tag's commit SHA and runs `check` from that commit.

  - Test: manual: the `to-recipe` skill names a `check-vX.Y.Z` tag
  - Since: tags `check-v0.9.0` and `check-v0.10.0`; the skill pins
    `check-v0.10.0` since kapitan-recipes 0.3.0, Moep90/agent-skills#9

- RCP-406: A pull request that changes a file under `check/` outside
  `check/tests/` MUST change `VERSION` in `check/check.py`. The CI job
  `version` fails it otherwise.

  The registry gate and the `to-recipe` skill run a `check` release
  (RCP-22), and a change without a new version reaches neither of them.
  #116 changed `check/compare.py` under 0.18.0, and the gate kept running
  the 0.18.0 release until #132 raised `VERSION` to 0.19.0.

  The job compares `VERSION` in the pull request's merge commit with the
  base. The new version takes effect only after the merge, once the commit
  is tagged `check-vX.Y.Z` and the registry gate pins that tag (REC-5,
  REC-9 there). The job checks neither step.

  The gate does not run check's tests, so a change under `check/tests/`
  alone needs no new version. A change to check's lock or to a pin in
  `check/`, Renovate's included, fails the job and waits for a commit that
  raises `VERSION`.

  - Test: CI `version` job; manual: the job's script fails on a merge
    commit that changes `check/compare.py` or `check/uv.lock` alone,
    passes once the commit also raises `VERSION`, and passes on one that
    changes only `check/tests/`
  - Since: #133; `check/tests/` exempt: #137

- RCP-406a: CI MUST NOT start the jobs that `select` chooses before
  `version` passed.

  A change under `check/` runs every recipe, and all of it is wasted when
  `version` fails. That happened in 100 runs between 2026-11-14 and
  2026-12-22, which used 73,589 of 154,442 job-minutes. `select` therefore
  needs `version`. GitHub skips a job when any job it depends on, directly
  or not, was skipped. On runs without a pull request `version` therefore
  succeeds without a comparison, because a skip would leave out every proof.

  - Test: `check/tests/test_workflows.py`
    (`test_proofs_wait_for_version`)
  - Since: this change

## Verification

- AC-4 (RCP-15): a fresh clone of a consumer project fetches cert-manager
  by commit SHA and compiles it with the two commands above, and once
  cert-manager is published, by digest through the registry's consumer
  workflow.

## Open questions

- OQ-1: Should a recipe release also be an OCM component version that
  references the recipe, its generators, its images and its chart source,
  for transfer into an air-gapped registry? Not before someone needs
  air-gapped installs. Images pinned by digest (RCP-6) and the chart source
  as metadata keep that option open.

- OQ-2: Kapitan feature: `kapitan compile --fetch` loads the inventory
  ignoring missing classes, fetches, reloads, and repeats until no new
  dependency appears, so one command behaves like `helm dependency update`
  followed by `helm template`. The pins stay in the inventory as
  `kapitan.dependencies` of the class or target that uses the recipe, as
  charts are declared today. Repeating is needed because a parent recipe
  declares the dependency on its subchart recipes (DEC-4), which only
  appears after the parent is fetched. A dependency entry then must not
  interpolate values from a class it fetches. kapicorp/kapitan#436
  described remote inventories in 2021. Kapitan 0.36.3 loads the inventory
  with `ignore_class_not_found` during `--fetch` and has an unused
  `reset_inv()`, but neither takes effect.

## Implementation inventory

| Value | Setting |
|---|---|
| Repository | `kadet-hub/recipes`, public, Apache-2.0 |
| Artifact | `ghcr.io/kadet-hub/recipes/<name>` |
| Tag | `<name>-vX.Y.Z`, created by the admin role only |
| Registry entry | kadet-hub/registry `recipes/<name>.yaml` |
| Inventory backend | omegaconf, Kapitan 0.36.3 |
| Consumer path | `inventory/classes/recipes/<name>/` |
