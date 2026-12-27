# Distribution and releases

Covers: how a consumer fetches a recipe, how recipes and `check` are released, and how both reach the registry.

Named here, defined in other files:

- [ci.md](ci.md): RCP-13, RCP-65, RCP-618
- [included-recipes.md](included-recipes.md): DEC-4, RCP-53
- [proof.md](proof.md): RCP-12
- [recipe-format.md](recipe-format.md): RCP-6

## Decisions

DEC-6: Recipes are fetched before the inventory is loaded, through a
separate fetch inventory (Distribution). Kapitan 0.36.3 cannot fetch a
class that the same inventory uses. A Kapitan feature that reloads the
inventory after the fetch (OQ-2) would let the pins live where they are
used and reduce this to one command.

DEC-7: No Open Component Model (OCM) packaging for now (OQ-1).

DEC-497: The workflow `release` proves the recipes it is about to tag, on
the commit it tags (RCP-607). Proving the recipes a push changed was
considered. The hourly run has no push. It would prove every recipe each
hour, or tag without a proof what a failed run on a push left behind.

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

A recipe version is released by a tag in this repository, which the workflow
`release` creates after the merge (RCP-603), and registered in
kadet-hub/registry as `recipes/<name>.yaml`, which pins the tag and its
commit. The first version is a maintainer pull request there; Renovate
proposes every later tag with the same prefix (REG-7) and merges it once
its checks passed (REV-5 there). The registry gate
then checks the recipe itself, with a pinned `check` release, its own
sandbox and level `renders` (REC-4 to REC-10), and the release workflow
publishes the class directory without `tests/` (REC-11). What the gate
checks, formerly OQ-3, is decided there. Owners per recipe, formerly OQ-4,
are the `owners` of the registry entry, set by the maintainer (REC-3).

From the tag to a consumer, a release goes through these steps:

```mermaid
sequenceDiagram
    accTitle: The release of a recipe
    accDescr: The release workflow proves and tags the recipe, a pull request registers the tag, the registry's gate checks the recipe, the workflow waits until the index lists the version, and the published artifact is fetched by digest. A failed proof or gate, after which nothing is published, is left out.
    actor maintainer as Maintainer
    participant renovate as Renovate
    participant recipes as kadet-hub/recipes, workflow release
    participant registry as kadet-hub/registry
    participant ghcr as ghcr.io
    actor consumer as Consumer
    recipes->>recipes: ci for the recipes to tag
    recipes->>recipes: tag main
    alt First version
        maintainer->>registry: pull request with tag and commit
    else Later version
        renovate->>registry: pull request with the new tag
    end
    registry->>registry: gate runs check at renders
    registry->>ghcr: publish the directory without tests/
    recipes->>registry: wait for the index, verify the attestation
    consumer->>ghcr: fetch by digest, verify against the index
```

- RCP-31: A recipe version MUST be a tag `<name>-vX.Y.Z` on a commit of
  `main`. Only the admin role and the GitHub App `kadet-hub-bot` MAY create
  such tags, and no one MAY move or delete them.

  CI ran `check` at the README's level on the pull request of every change
  to the recipe, and on every recipe that includes or requires a changed one,
  since `main` requires the job `ci` (RCP-65). Two pull requests that each
  passed can meet on `main` for the first time, so the workflow `release`
  proves a recipe again on the commit it tags (RCP-607). The registry gate
  then proves the tagged commit at `renders`.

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

  Two tag rulesets enforce who creates, moves and deletes tags.
  `tag creation` restricts creating any tag, with the admin role and the App
  as its only bypasses. `release tags` forbids deleting, updating and
  force-pushing `refs/tags/*-v*`, without bypass, which also covers
  `check-vX.Y.Z` (RCP-22).

  - Test: manual: `gh api repos/kadet-hub/recipes/rulesets`
  - Since: #41, the clause on removed permissions and stored objects #292;
    the rulesets exist since the repository was set up; the App: this change

- RCP-603: The workflow `release` MUST tag every recipe that has no version
  tag, or whose directory, or that of a recipe it includes, differs on `main`
  from its newest tag. It MUST wait with a recipe until the registry has
  published every recipe it includes or requires as it is on `main`.

  Tags were set by hand until 2026-12-23, and 42 recipes on `main` were never
  released or behind. `tests/` does not count, since it is not published.

  A parent tagged too early fails the registry's gate (RCP-53, REC-17
  there). The workflow finds out from the registry's index, which records the
  tree of each published version. It runs on every push to `main` and once an
  hour, because the registry publishes without telling this repository. A run
  only creates the tags that are missing, so a failed one needs no repair.
  A run on an older commit skips every recipe whose newest tag is on a later
  one.

  A recipe's first version still needs a pull request in kadet-hub/registry
  by a maintainer.

  - Test: `check/tests/test_release.py` (`Release`); manual: AC-544
  - Since: this change

- RCP-604: The workflow `release` MUST give a recipe's first tag the version
  1.0.0. It MUST raise the major version when a commit since the newest tag
  that touches the recipe or a recipe it includes is marked as breaking, the
  minor version when one is a `feat` or the version in the README's `Source:`
  line changed, and the patch version otherwise.

  A commit is marked as breaking by `!` before the colon of its subject. A
  pull request that needs a major version (RCP-31, RCP-53) carries it in its
  title. A pull request with a single commit carries it in that commit's
  subject too, because GitHub's squash merge then proposes that subject.

  - Test: `check/tests/test_release.py` (`Release`)
  - Since: this change

- RCP-605: Only the job `tag` of the workflow `release` MAY read the key of
  the App. It MUST run in the environment `release`, which admits `main`
  only, and MUST NOT run code of this repository.

  The App may create any tag here, so whoever has its key can release a
  recipe. The job `plan` reads the recipes and the registry's index without
  the key and hands over the names of the tags. The job `tag` limits its
  token to this repository and to `contents: write`.

  - Test: `check/tests/test_workflows.py` (`test_only_tag_reads_the_app_key`);
    manual: `gh api repos/kadet-hub/recipes/environments/release/deployment-branch-policies`
    lists `main` only
  - Since: this change

- RCP-607: The workflow `release` MUST create a tag only after `ci` passed
  for the tagged recipe on the commit of the run.

  The job `ci` of `release` calls the workflow `ci` with the tags that
  `plan` found. `select` then keeps the recipes of those tags, and fails
  when it finds fewer recipes than tags, so that no tag passes unproven. Each is
  linted once and checked at its README's level on every Kubernetes minor
  (RCP-70), next to the unit tests and the job `deps`. The job `tag` needs
  `ci`. A run that has nothing to tag proves nothing, and a recipe that waits
  for an included one (RCP-603) is proven by the run that tags it.

  A failed proof leaves every tag of the run uncreated. The next hourly run
  finds the same tags missing and proves them again, so a failure that does
  not repeat needs no one to rerun it.

  - Test: `check/tests/test_workflows.py` (`Release`); manual: AC-544
  - Since: #280

- RCP-617: The job `tag` MUST count a tag that already points to the run's
  commit as created, and MUST fail on a tag that points to another commit.

  Creating a ref that exists returns HTTP 422. A rerun of `tag` after it
  created some of its tags would fail on the first of them, although `ci`
  had passed for the same commit. The job therefore reads the existing ref
  when the creation fails and compares its commit with the run's.

  The failing `tag` jobs since 2026-12-24 have another cause. Of the 15
  failed runs of `release` from 2026-12-24 to 2026-12-26, 13 failed in
  `tag` at `actions/create-github-app-token`, because the environment
  `release` lacked a secret of the App. Four runs before 2026-12-25 08:21
  UTC lacked `APP_CLIENT_ID`. Nine runs since then passed `ci` and lacked
  `APP_PRIVATE_KEY`, with the error "The 'private-key' input must be set
  to a non-empty string". One run failed in `ci`, and the jobs of one
  could not be read (HTTP 502). The key is created outside this
  repository, and until it exists every run with tags fails there. None of
  these runs reached the step that creates tags.

  - Test: `check/tests/test_workflows.py`
    (`test_tag_creates_missing_tags_and_accepts_its_own`,
    `test_tag_on_another_commit_fails`); manual:
    `gh api repos/kadet-hub/recipes/environments/release/secrets` lists
    `APP_CLIENT_ID` and `APP_PRIVATE_KEY`
  - Since: this change

- RCP-608: A run of `release` that created tags MUST fail unless, within 180
  minutes, the registry's index lists each of them at the run's commit and
  the attestation of each published artifact verifies.

  A tag alone publishes nothing. Renovate's pull request, the registry's gate
  and its release run follow, and each of them can fail while the run on
  `main` is green. `published` (RCP-597) shows that a day later at the
  earliest.

  The job `published` downloads `index.json` of the registry's newest
  release every five minutes. It waits until the index lists the version
  with the run's commit as `source.sha` and not yanked. Then it runs
  `gh attestation verify` on `ghcr.io/kadet-hub/recipes/<name>` at the
  digest the index names, for the identity of the registry's release
  workflow.

  The 180 minutes are an assumption. The registry's release workflow took 14
  to 44 minutes in the 10 successful of its last 12 runs on 2026-12-24. How
  long Renovate takes from the tag to its pull request is not measured. A
  recipe's first version waits for a maintainer (RCP-603), so its run fails
  when that pull request is not merged in time.

  Runs of `release` do not overlap, so a run that waits holds back the tags
  of later pushes until it ends. The job looks at the tags of its own run
  only. A version that a failed run left unpublished shows up in `published`.

  - Test: `check/tests/test_workflows.py` (`Release`); manual: AC-544
  - Since: #280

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
  that commit's `check/check.py`. Its GitHub release carries only the
  SBOM of RCP-618. The gate pins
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
  `check/` needs one. Renovate raises `VERSION` in its own pull requests
  (RCP-609).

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

- AC-544 (RCP-603, RCP-607, RCP-608, RCP-617): After a merge that changes a recipe,
  the next run of `release` runs `lint` and `check` for that recipe and
  creates its tag on that commit. Renovate opens and merges the pull request
  in kadet-hub/registry, the registry's index lists the version, and the run
  ends green.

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
| Tag | `<name>-vX.Y.Z`, created by the workflow `release` as the App `kadet-hub-bot` |
| App key | secrets `APP_CLIENT_ID` and `APP_PRIVATE_KEY` of the environment `release` |
| Wait for the publication (RCP-608) | 180 minutes, the index every 5 minutes |
| Registry entry | kadet-hub/registry `recipes/<name>.yaml` |
| Inventory backend | omegaconf, Kapitan 0.36.3 |
| Consumer path | `inventory/classes/recipes/<name>/` |
