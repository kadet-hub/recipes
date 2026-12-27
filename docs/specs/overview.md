# Recipes: overview

Covers: what this repository is for, how to ask for a recipe and contribute, who reviews, and which code implements which requirement.

Named here, defined in other files:

- [ci.md](ci.md): RCP-13, RCP-13a, RCP-20, RCP-28, RCP-50, RCP-50b, RCP-65, RCP-65a, RCP-68, RCP-70, RCP-271, RCP-422, RCP-423, RCP-601, RCP-611, RCP-613, RCP-614, RCP-615, RCP-616, RCP-618
- [distribution.md](distribution.md): RCP-15, RCP-31, RCP-406, RCP-406a, RCP-597, RCP-603, RCP-604, RCP-605, RCP-607, RCP-608, RCP-617
- [included-recipes.md](included-recipes.md): RCP-47, RCP-52, RCP-54, RCP-55, RCP-56
- [migration.md](migration.md): RCP-14, RCP-14b
- [proof.md](proof.md): RCP-9, RCP-12, RCP-34, RCP-243, RCP-594, RCP-598, RCP-600, RCP-610
- [recipe-format.md](recipe-format.md): RCP-1, RCP-7, RCP-32, RCP-33, RCP-35, RCP-40, RCP-43, RCP-66, RCP-260, RCP-263, RCP-423
- [renovate.md](renovate.md): RCP-16, RCP-29, RCP-30
- [security.md](security.md): RCP-17, RCP-19, RCP-21, RCP-36, RCP-69
- [sources.md](sources.md): RCP-23, RCP-38, RCP-44, RCP-58, RCP-59, RCP-308

```text
Status: Draft. check 0.26.12 implements renders and deploys, for charts
        from OCI and HTTP repositories, for release manifests (RCP-59) and
        for compose sources and designed recipes (RCP-38, RCP-44, RCP-58),
        included recipes and prerequisites (RCP-47 to RCP-50, RCP-54,
        RCP-55), renders from given outputs (RCP-34), the changes
        against a pull request's base (RCP-21), migrates for charts
        (RCP-14 to RCP-14b) and the recipes a change reaches (RCP-13a);
        RCP-52 before publication is not implemented;
        RCP-15 only up to publication; RCP-30 not yet for the
        kubernetes-versions.json commit of RCP-70.
Code: <name>/, check/, .github/, renovate.json, README.md, CONTRIBUTING.md
Verified against: #3, cert-manager at deploys; #10, valkey at deploys;
                  #14, mysql at deploys; #17, mongodb at deploys;
                  #19, powerdns at deploys; #29, strimzi at deploys;
                  #26, keycloak-operator at deploys;
                  #33, external-dns-powerdns at deploys;
                  #34, kafka at deploys; #35, postgresql at deploys;
                  #36, rabbitmq-cluster-operator and rabbitmq at deploys;
                  #38 and #42, keycloak at deploys;
                  #39, nextcloud and valkey at deploys;
                  #176, cert-manager at migrates
```

## Problem

A Helm chart or a Kustomize base is how most teams receive third-party
software for Kubernetes. Moving such an application to Kapitan means
rebuilding what the chart renders as inventory for kadet-hub generators,
then proving that nothing was lost. kadet-hub/examples did this by hand for
metrics-server, cert-manager and kube-prometheus-stack (`chart-vs-kapitan`).
Two test runs of the `to-recipe` agent skill on cert-manager v1.21.2 showed
that the migration can be done by an agent, but also that every run writes
its own comparison and that the result is only as good as that comparison.

Many self-hosted applications ship no chart, only a Docker Compose file in
their repository. Migrating one is the same mapping to generators, but the
source has no Kubernetes objects to compare the recipe with.

Some projects publish neither, only a container image. A recipe for such a
project is designed in kadet-hub, with no upstream artifact to derive it
from or to compare it with.

Some operators ship as one YAML file attached to a GitHub release, which
`kubectl apply` installs. The RabbitMQ Cluster Operator is one.

A recipe is that rebuilt application, maintained and proven in one place,
so that users include a recipe the way they would install a chart. This
repository holds the recipes, the one comparison script that proves them,
and the CI that runs it.

Some applications need other applications next to them. Nextcloud needs a
database and a cache in its namespace, which its chart brings as subcharts,
and the database needs an operator that runs once per cluster.

Related: [kadet-hub authoring guide](https://github.com/kadet-hub/registry/blob/main/docs/authors.md),
[consumers guide](https://github.com/kadet-hub/registry/blob/main/docs/consumers.md),
[chart-vs-kapitan](https://github.com/kadet-hub/examples/tree/main/chart-vs-kapitan)

## Decisions

DEC-1: This repository holds the recipe sources, the comparison script
`check` and the CI. Publishing goes through kadet-hub/registry like a
generator: a tagged recipe is registered there, and the release workflow
publishes it as an OCI artifact with an attestation and an entry in the
index. The registry side is its spec
[`docs/specs/recipes.md`](https://github.com/kadet-hub/registry/blob/main/docs/specs/recipes.md)
(`REC-`).

## Recipe requests

A recipe that nobody has written yet is requested with the issue form
`.github/ISSUE_TEMPLATE/recipe-request.yml`. It asks for the application,
the Helm chart or Docker Compose file a recipe would rebuild, and why the
requester needs it, and labels the issue `recipe-request`. kadet-hub.org
lists the open requests on `/wanted/`, most 👍 first (CAT-41 in
kadet-hub/registry), so a second reader adds a 👍 instead of a duplicate.
GitHub applies the label only when it exists in this repository.

## Contributing

`CONTRIBUTING.md` is where someone outside the project starts. It covers
a recipe request, a new or changed recipe, a change to `check` or CI, and
how a pull request is proven, reviewed, merged and released. For the
rules themselves it links the requirements of this spec.

- RCP-417: `CONTRIBUTING.md` MUST describe how to request a recipe, how to
  add or change one and prove it with `check`, and how a pull request is
  reviewed and merged. The README MUST link it.

  - Test: manual: review of `CONTRIBUTING.md` against RCP-20, RCP-31,
    RCP-57, RCP-65 and RCP-406, and of the README's link
  - Since: #165

- RCP-578: An ID of a requirement, decision, criterion or question MUST
  have one definition in `docs/specs/`.

  The `test` job runs on the pull request's merge commit, so it also finds
  an ID that `main` got after the branch was cut. Two pull requests that
  take the same ID and merge without another run in between get past it,
  and the next run of any pull request then fails. RCP-423 has two
  definitions, from #204 and #223, and is exempt.

  - Test: `check/tests/test_specs.py`; CI `test` job
  - Since: #245

- RCP-57: Every pull request MUST request a review from `neat-bot`. That
  review MUST NOT be a condition for merging.

  The `request review` workflow requests `neat-bot` with the repository's
  own token when a pull request is opened, reopened or marked ready. It skips
  drafts, pull requests opened by bots, and pull requests from forks, whose
  token is read-only; on a fork the bot is requested by hand after a look at
  the pull request. `neat-bot` has read access only (terraform-homezone
  GHO-6a), so CODEOWNERS, which requests a code owner only with write access,
  cannot do it, and an approval by `neat-bot` counts toward no approval a
  ruleset requires.

  - Test: manual: on a new pull request the `request review` run succeeds and
    `gh pr view <n> --json reviewRequests` lists `neat-bot`;
    `gh api repos/kadet-hub/recipes/collaborators/neat-bot/permission` reports
    `read`
  - Since: #13 (CODEOWNERS, as RCP-44, an ID it shared with the
    designed-recipe rule), #18 (workflow)

## Implementation inventory

| Path | Purpose |
|---|---|
| `README.md` | Using a recipe (RCP-15) |
| `SECURITY.md` | Reporting a vulnerability (RCP-69) |
| `CONTRIBUTING.md` | Requests, recipe and `check` changes, review and merge (RCP-417) |
| `<name>/` | One recipe (RCP-1) |
| `check/check.py` | CLI, sources and their downloads (RCP-610), kind clusters (RCP-594, RCP-598), the steps of Migration (RCP-14), report; pins the Kapitan `next` image |
| `check/lint.py` | `check lint` (RCP-1 to RCP-7, RCP-66, RCP-17 to RCP-19, RCP-23, RCP-32, RCP-33, RCP-35, RCP-36, RCP-38, RCP-40, RCP-43, RCP-44, RCP-58, RCP-308, RCP-600) |
| `check/compare.py` | Normalization, pairing, classes, selectors, can-i (RCP-9 to RCP-12, RCP-243, RCP-600); changes against the base (RCP-21) |
| `check/tests/` | AC-1, AC-2, AC-5, AC-6, AC-9, AC-10, AC-13, AC-19, AC-21, AC-24, AC-26, AC-414 without a cluster; `negative.sh`, the negative cases of RCP-613, RCP-614 and RCP-616 |
| `check/pyproject.toml`, `check/uv.lock` | Kapitan 0.36.3, omegaconf 2.4.0.dev4, PyYAML; pip-audit in the group `audit` (RCP-68); ruff and shellcheck in the group `lint` (RCP-601), ty as well (RCP-613); the entry point `kadet-convert` ([converter.md](converter.md)) |
| `.github/workflows/ci.yml` | RCP-13, RCP-20, RCP-28, RCP-68, RCP-70, RCP-406, RCP-406a, RCP-423, RCP-592, RCP-601, RCP-607, RCP-611, RCP-613, RCP-614, RCP-618 |
| `.github/workflows/check-release.yml` | The SBOM release of a `check` tag (RCP-618) |
| `.gitleaks.toml` | The secret scan's allowlist (RCP-614) |
| `.pre-commit-config.yaml` | Gitleaks and ruff on each commit (RCP-615) |
| `.gitignore` | RCP-616 |
| `.github/workflows/check.yml` | The `check` jobs of one Kubernetes minor: RCP-20, RCP-21, RCP-70, RCP-271, RCP-423, RCP-592 |
| `.github/workflows/published.yml` | Whether `main` is published (RCP-597) |
| `.github/workflows/release.yml`, `check/release.py` | Version tags (RCP-603 to RCP-605, RCP-617), their proof (RCP-607) and publication (RCP-608) |
| `.github/workflows/request-review.yml` | requests `neat-bot` (RCP-57) |
| `.github/ISSUE_TEMPLATE/recipe-request.yml` | Recipe requests, listed on kadet-hub.org/wanted/ (CAT-41 in kadet-hub/registry) |
| Rulesets `tag creation`, `release tags` | RCP-31 |
| Environment `release` | RCP-605 |
| `.github/actions/tools/` | Pinned helm, kubectl, oras, gh, cloud-provider-kind (RCP-55) |
| `.github/actions/setup/` | uv and the artifact of the job `tools`, for `lint`, `check` and `convert` (RCP-423) |
| `renovate.json` | RCP-16, RCP-29, RCP-30 |
| `check/lint.py`, `check/check.py`, `.github/workflows/ci.yml` | Included recipes and prerequisites (RCP-47 to RCP-56) |
| `<name>/recipe.yaml`, `check/lint.py`, `check/check.py` | Required parameters and backends (RCP-260 to RCP-263) |
| `check/check.py` (`check select`), `.github/workflows/ci.yml` (`select`, `ci`, `concurrency`) | The recipes a pull request runs and the gate on them (RCP-13a, RCP-50 to RCP-50b, RCP-65a, RCP-422) |
