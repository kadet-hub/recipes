# CI

Covers: which recipes a pull request runs, on which Kubernetes minors, and the jobs, tools and permissions of the workflow `ci`.

Named here, defined in other files:

- [distribution.md](distribution.md): RCP-22, RCP-607
- [included-recipes.md](included-recipes.md): RCP-48, RCP-49, RCP-55
- [proof.md](proof.md): RCP-270
- [renovate.md](renovate.md): RCP-30
- [security.md](security.md): RCP-19
- [sources.md](sources.md): RCP-23

## The recipes a pull request runs

- RCP-13: A recipe's README MUST state its proof level, and CI MUST run
  `check` at that level for every recipe a pull request changes and for
  every recipe once a week.

  - Test: CI `select` job; `check/tests/test_check.py` (`Select`)
  - Since: #2

- RCP-13a: A pull request that changes a file outside the recipes'
  directories, `docs/` and the files at the repository root MUST run every
  recipe. A manual run MUST run every recipe as well.

  `check/`, `.github/` and the `kubernetes-versions.json` commit in the
  `select` job reach every proof. A directory that is no recipe at the
  pull request's head, such as a recipe the pull request deletes, runs
  every recipe too, because `check select` cannot tell which recipes read
  it. `check select <base>` lists the changed files with `git diff
  --no-renames`, so a moved file counts at its old and at its new path.

  - Test: `check/tests/test_check.py` (`Select`); CI `select` job
  - Since: #2; outside the recipes and `docs/`: #181

- RCP-50: CI MUST also run `check` for every recipe that includes a recipe
  a pull request changes, at the including recipe's level.

  - Test: CI `select` job; `check/tests/test_check.py` (`Select`)
  - Since: #15; implemented: #31

- RCP-50a: CI MUST also run `check` for every recipe that requires a
  recipe a pull request changes, at the requiring recipe's level. A
  prerequisite of an included recipe or of another prerequisite counts
  too.

  `check` compiles every prerequisite from its own directory and installs
  it before the proof (RCP-55). A change to `cnpg` can therefore break the
  proof of `postgresql` and of every recipe that includes `postgresql`.
  Until #181 a pull request that changed only `cnpg/` ran `cnpg` alone.

  - Test: `check/tests/test_check.py` (`Select`); CI `select` job
  - Since: #181

- RCP-50b: A change below `<recipe>/tests/` other than to
  `tests/target.yml` MUST NOT run the recipes that include or require that
  recipe.

  `check` copies an included or required recipe without its `tests/` and
  compiles it from its `tests/target.yml` (RCP-49, RCP-55). Every other
  read of `tests/` in `check/` is of the recipe under proof. The chart
  render takes its `tests/values.yaml`, the `deploys` proof runs its
  `tests/smoke`, and `check lint` lints its own `tests/`. A change to an
  included or required recipe's classes, README or `tests/target.yml`
  still runs every recipe that includes or requires it (RCP-50, RCP-50a).
  On three minors, a change to `valkey/init.yml` runs valkey and its 10
  includers, 49 jobs that do not skip. One to `valkey/tests/smoke` runs
  valkey alone, 9 jobs.

  The selection does not cover a file that one recipe reads from another
  recipe's `tests/` by itself, such as a smoke test that calls a script of
  another recipe. No recipe does that at #181. Inputs that change without
  a commit are not covered either: the generator index `latest`, the chart
  and image registries and the Kapitan `next` image. The weekly run of
  RCP-13 covers those.

  - Test: `check/tests/test_check.py` (`Select`)
  - Since: #181

DEC-349: `select` runs the recipes whose proof reads a changed file:
the changed recipe, the recipes that include it and those that require it
(RCP-50 to RCP-50b). It leaves out the recipes that a changed recipe
includes or requires, because their proofs read nothing of it.
`check lint` compares a recipe's generator pins with those of every other
recipe (RCP-48), but a mismatch fails the lint of both recipes, and one of
them is the changed one. Running the included recipes of a changed parent
as well was considered. That adds a `lint` job and one `check` job per
minor for each included recipe, none of which could change its result.

A recipe whose `Requires:` line `check lint` rejects counts as requiring
every other recipe, so a malformed line makes `select` run more recipes,
never fewer.

A run that the workflow `release` calls checks the recipes of the tags it is
about to create (RCP-607).

This is how a run chooses its recipes:

```mermaid
flowchart TD
    accTitle: The recipes a run checks
    accDescr: A weekly or manual run checks every recipe. A run called by the workflow release checks the recipes it is about to tag. A pull request checks the recipes its changed files reach, and one changed file outside the recipes, docs/ and the root's files is enough for every recipe. A README whose Requires line check lint rejects is left out.
    run{"What started the run?"}
    file{"Where is a changed file?"}
    all["Every recipe"]
    tagged["The recipes release is about to tag"]
    readers["That recipe and every recipe that includes or requires it"]
    own["That recipe alone"]
    none["No recipe"]
    check["check at the README's level on each Kubernetes minor"]
    run -->|"weekly or manual"| all
    run -->|"the workflow release"| tagged
    run -->|"pull request"| file
    file -->|"check/, .github/ or another directory that is no recipe"| all
    file -->|"a recipe, also its tests/target.yml"| readers
    file -->|"a recipe's tests/, except target.yml"| own
    file -->|"docs/ or the repository root"| none
    all --> check
    tagged --> check
    readers --> check
    own --> check
```

## Kubernetes minors

DEC-19: The Kubernetes minors `check` runs on come from
`kubernetes-versions.json` of kadet-hub/renovate-config, fetched at a
pinned commit (RCP-70). renovate-config computes the three minors upstream
supports from upstream sources, with the node images and the kind release
that built them, for every kadet-hub repository. Three `kindest/node` pins
in `check/check.py` were considered. Renovate would move each pin's patch
and digest, but it cannot add a new minor and drop the oldest, so that step
would be a manual edit that nothing prompts.

- RCP-70: CI MUST run `check` for every recipe of RCP-13 once per
  Kubernetes minor in `kubernetes-versions.json` of
  kadet-hub/renovate-config, on that minor's node image and with the kind
  release the file names. `check` MUST name the node image in its report.

  The file lists the three minors upstream supports. Each has the newest
  patch that the latest kind release has a node image for, pinned by
  digest, and the file names that kind release with the SHA-256 of its
  binary (KV-1 to KV-6 in renovate-config's
  [spec](https://github.com/kadet-hub/renovate-config/blob/main/docs/specs/kubernetes-versions.md)).
  The `select` job fetches it at a commit of renovate-config, and the
  `check` job runs once per minor and recipe (RCP-592). Renovate moves the commit
  through the preset `github>kadet-hub/renovate-config`, which
  `renovate.json` extends, so a new minor replaces the oldest in one pull
  request.

  `renders` runs once per minor as well, because its dry run and the
  answers of `kubectl auth can-i` come from the node image's API server.
  `lint` starts no cluster and runs once.

  kind comes from the file, not from `.github/actions/tools`. kind's
  release notes bind a node image to the kind release that built it, and a
  kind pin of its own would let Renovate move kind without the images.
  Without `--node-image`, kind creates the clusters from its default image.

  kubectl stays on its pin of RCP-28, the newest minor. Against the oldest
  minor that is two minors apart, one more than the Kubernetes version skew
  policy supports for kubectl. The legs of the oldest minor show whether
  the kubectl commands of `check` and the smoke tests still work there.

  The URL in `select` names the commit followed by the comment
  `# kubernetes-versions-<date>`, the tag on that commit, which the preset
  matches.

  - Test: CI `check` job, one leg per minor, report line `node image`;
    `check/tests/test_check.py`; manual: Renovate dry run
  - Since: #59, #61

- RCP-592: A job matrix in `.github/workflows/` MUST have one dimension.

  GitHub allows at most 256 jobs per matrix and fails the run above that
  ([limits](https://docs.github.com/en/actions/reference/limits)). One
  matrix of recipe and minor reaches 255 jobs at 85 recipes, and there were
  78 on 2026-12-22. The `check` job in `ci.yml` is therefore a matrix of
  the minors only. For each minor it calls `check.yml`, whose matrix has one
  job per recipe. `lint` has one job per recipe as well, so the next limit
  is 256 recipes.

  - Test: `check/tests/test_workflows.py` (`Workflows`)
  - Since: this change

## Disk space of the runners

GitHub runs some `ubuntu-24.04` jobs on AWS, and the job log names the
cloud under `Runner Image Provisioner`. Those runners have a root
filesystem of 72 GB with 17 GB free. The runners on Azure have 91 to 92 GB
free. That held for all 116 jobs of three probes on a fork on 2026-11-05,
5 of them on AWS. Next to the images it pulls into the kind node, a proof
needs room for the node image (1.3 GB) and the Kapitan `next` image
(0.9 GB). Most recipes fit: in five CI runs of 2026-11-05, 19 legs of
other recipes ran on AWS and passed. paperless-ai of `paperless-ngx` does
not fit (DEC-195).

DEC-195: The `check` job removes the Android SDK, .NET, GHC and GHCup that
the runner image preinstalls when the root filesystem has less than 30 GB
free, before `check` runs. `paperless-ngx` failed twice in CI because
`rollout status` of `paperless-ngx-ai` timed out after 900 seconds (runs
41944637582 on 1.35 and 41971837975 on 1.37). Both legs ran on AWS. The
other 52 legs from 2026-11-04 to 2026-11-05 ran on Azure and passed. In
one of the probes, `check paperless-ngx --level deploys` on 1.37 failed
the same way on all 4 runners on AWS. The report of RCP-270 showed why:
containerd could not extract paperless-ai's PyTorch layer with
`no space left on device`, and the kubelet retried the pull until the wait
ended. After the removal, which left about 39 GB free, the check passed on
the same 4 runners. On Azure the removal frees 22 GB and took 32 to 196
seconds in 6 jobs, so the job skips it where the space is there. A longer
wait was considered. The pull fails, it is not slow. A larger runner was
considered too. It is billed per minute, while the standard runners are
free for this public repository.

- RCP-271: Before `check` runs, the CI `check` job MUST free disk space by
  removing preinstalled toolchains that `check` does not use, when the
  runner's root filesystem has less than 30 GB free.

  30 GB leaves room above what the proof of `paperless-ngx` needs. On kind
  1.36 the node held 16.6 GB while it pulled paperless-ai, sampled every 10
  seconds, and the node and Kapitan images add 2.2 GB.

  - Test: CI `check` job, the `df` output of the step; manual: the probe
    of DEC-195
  - Since: #104

## The required check

- RCP-65: A pull request MUST NOT merge unless the CI job `ci` passed. `ci`
  needs every other job of the run and fails when one of them failed or
  was cancelled. A pull request that changes no recipe skips `lint` and
  `check`, and `ci` passes then.

  The `lint` and `check` jobs are a matrix whose names carry the recipe, so
  no fixed job name could be a required check without `ci`. The `main`
  ruleset requires `ci`, so an approved pull request with a failed proof
  stays blocked.

  - Test: CI `ci` job; manual: `gh api repos/kadet-hub/recipes/rulesets`
  - Since: #47

- RCP-65a: `ci` MUST fail when `select` chose a recipe and `lint` or
  `check` did not succeed. It MUST also fail when `select` chose every
  recipe and `convert` did not succeed.

  A skipped job there means the run left out a proof it needed, for
  example after an edit of an `if:`.

  - Test: CI `ci` job; manual: workflow review
  - Since: #181

`ci` decides after every other job:

```mermaid
flowchart TD
    accTitle: The result of the job ci
    accDescr: The required check passes only when no job failed and no proof that select chose was left out.
    failed{"A job failed or was cancelled?"}
    chosen{"select chose a recipe?"}
    proven{"lint and check succeeded?"}
    all{"select chose every recipe?"}
    convert{"convert succeeded?"}
    blocked["ci fails, the pull request cannot merge"]
    passed["ci passes"]
    failed -->|"yes"| blocked
    failed -->|"no"| chosen
    chosen -->|"no"| passed
    chosen -->|"yes"| proven
    proven -->|"no"| blocked
    proven -->|"yes"| all
    all -->|"no"| passed
    all -->|"yes"| convert
    convert -->|"no"| blocked
    convert -->|"yes"| passed
```

- RCP-422: A push to a pull request MUST cancel the `ci` run of its
  previous head.

  Renovate rebases its branches when `main` moves, and every push started a
  run next to the one still queued or running. From 2026-11-12 18:58 to
  2026-11-13 07:12 UTC, 15 pull request runs went on after a newer push to
  the same branch, with 1276 jobs that did not skip between them, 1178 of
  them in five runs of every recipe. These are lower bounds: the job list
  of 8 other runs failed to load. The workflow's `concurrency` group is the
  pull request's number. A manual or weekly run gets a group of its own and
  cancels nothing.

  - Test: manual: a second push to a pull request cancels the run of the
    first head
  - Since: #181

- RCP-611: Every job of a workflow that runs on a runner MUST set
  `timeout-minutes`.

  GitHub ends a job without a limit after six hours. The downloads in
  `.github/actions/tools` use `curl` without a time limit, so one that
  hangs would hold a runner and its run that long. The jobs `test`,
  `select`, `tools`, `lint`, `deps`, `version` and `ci` get 15 minutes. In
  run 51488602343 the slowest of them, `test`, took 151 seconds. `check` and
  `convert` keep their 30 minutes. A job that calls another workflow has
  no limit of its own, the jobs it calls have theirs.

  - Test: `check/tests/test_workflows.py`
    (`test_every_job_has_a_time_limit`)
  - Since: #284

## Permissions, tools and dependencies

- RCP-20: CI MUST run pull requests with `pull_request`, never
  `pull_request_target`, with `permissions: {}` and no secrets, and MUST NOT
  write caches from pull request runs. The `deploys` and `migrates` levels
  MUST wait for a maintainer's approval on pull requests from forks.
  Releases run in a separate workflow on `main`.

  `deploys` applies the pull request's manifests to kind inside the runner.
  The kind node is a privileged container, so a hostPath pod reaches the
  runner's file system.

  On a pull request from a fork, the `check` job of a recipe above
  `renders` runs in the environment `fork-pull-request`, whose required
  reviewer is a maintainer. The jobs use only the run's `GITHUB_TOKEN`,
  read-only, which `gh attestation verify` needs.

  - Test: manual: workflow review; actionlint in the CI `test` job
  - Since: #2

- RCP-28: CI MUST run the unit tests of `check`, actionlint and
  `check lint` on every pull request. Every action MUST be pinned by commit
  SHA, and every tool CI downloads by version and SHA-256.

  The tools are installed by `.github/actions/tools` and kind from the file
  of RCP-70, both once per run in the job `tools` (RCP-423), uv by
  `astral-sh/setup-uv` with its cache off.

  The workflows and the actions in `.github/actions/` MUST fetch what they
  download from GitHub with the job's `GITHUB_TOKEN`.

  A release asset comes through the REST API with `gh release download`,
  because github.com ignores a token on a release download URL.
  `kubernetes-versions.json` comes from raw.githubusercontent.com with the
  token as a Bearer header. GitHub rate-limits anonymous requests more
  tightly, and on 2026-11-08, during its timeouts for unauthenticated
  users, the anonymous downloads in the tools step of #143 failed with
  HTTP 504. setup-uv downloads uv with the token by default. The SHA-256
  checks stay as they are. check's own downloads of RCP-23 sources are
  still anonymous.

  - Test: CI `test` and `lint` jobs; actionlint (`test`) and zizmor (`deps`)
  - Since: #2; downloads with the job's token: #145

- RCP-423: CI MUST download the tools of RCP-28, kind and the attestations
  `check` verifies once per run, in the job `tools`, and hand them to
  `lint`, `check` and `convert` as an artifact of the run. When
  `ATTESTATION_BUNDLES` names a directory with a bundle for a digest,
  `check` MUST verify that digest's attestation against the bundle, and
  through the API otherwise.

  The `GITHUB_TOKEN` of every job draws on one budget per repository.
  GitHub documents 1,000 REST requests per hour for it. The job `tools` of
  run 47556761661 on #223 logged a core limit of 5,000 per hour. In run
  47544875411 of #216, 12 legs of other recipes failed with `HTTP 403: API
  rate limit exceeded for installation`, in the tools step, where
  `gh release download` reports it as `release not found`, or in
  `gh attestation verify`. The budget is shared, so a run that checks
  every recipe also fails the runs of other pull requests.

  A run that checks every recipe made about 3,400 REST requests by our own
  count of 58 recipes on three minors. Each `lint` job and each `check`
  leg downloaded oras, gh and cloud-provider-kind, each leg kind as well, at
  two requests per asset: about 1,750. Each leg also looked up the
  attestation of the index and of every generator once per compile of the
  recipe, its base, its included recipes and its prerequisites, and that
  of the `next` image: about 1,670. A `zulip` leg made 25 of those. The
  job `tools` makes about 20. Run 47544875411 took 52 minutes and its
  first 403 came after 50. About 3,400 requests of one run plus those of
  parallel pull request runs within an hour exceed the observed 5,000.

  The verification stays in every job. `gh attestation verify --bundle`
  checks the bundle's signature, certificate identity and owner offline,
  against the trust root it fetches from tuf-repo.github.com, outside the
  API. The bundles are those of the index `check` resolves as `latest`
  and of every digest a recipe, `check/check.py` or `check/convert.py`
  pins at the head and at the base. A digest without a bundle, such as an
  index published during the run, goes through the API as before. A pin
  whose bundle download fails gets a warning in the job `tools` and goes
  through the API as well, so `check` reports its own error for it. An
  artifact belongs to its run, unlike a cache, which RCP-20 rules out for
  pull request runs. The job `tools` logs the core rate limit before its
  downloads, which shows the actual budget.

  - Test: `check/tests/test_check.py` (`AttestationBundle`); CI `tools`
    job
  - Since: #223

- RCP-68: CI MUST fail when pip-audit reports an advisory for a package in
  `check/uv.lock`, or zizmor a finding in `.github/`.

  The job `deps` runs on every pull request and in the weekly run of `ci`,
  so an advisory published after a merge fails the next Monday run. It
  exports the whole lock with hashes, and pip-audit looks up every pinned
  version in PyPI's vulnerability data. With `--strict` a package it cannot
  look up fails the job too. There is no ignore list, so an advisory
  without a fixed release fails every pull request until a fix is released.
  When an upstream cap holds the fix back, RCP-67 lifts it.

  pip-audit is the lock's group `audit`, pinned by version and hash, and
  Renovate moves it with the other packages (RCP-30). zizmor is a release
  asset pinned like actionlint. It runs with the job's read-only token, so
  its online audits also check that each pinned action commit belongs to
  the action's repository and that no pinned action has a known advisory.
  A finding that does not apply is ignored on its line with
  `# zizmor: ignore[<audit>]` and the reason.

  The images a recipe pins are not gated here. kadet-hub/registry is to
  show their advisories on each recipe's catalog page.

  - Test: CI `deps` job; manual: the job's commands on a copy of the lock
    with cryptography 48.0.1 fail
  - Since: #53

- RCP-601: CI MUST fail when ruff reports a finding in `check/`, or
  shellcheck one of level warning or above in a recipe's `tests/smoke`.

  Both are the lock's group `lint`, pinned and moved like pip-audit.
  `check/pyproject.toml` names ruff's rules (Pyflakes and pycodestyle's
  import, statement and syntax error rules), because ruff's default set
  grows with its releases. In ruff 0.17 the default set also holds style
  rules.

  - Test: CI `test` job; manual: `ruff check check` fails on an unused
    variable, and `shellcheck -S warning` on `user=admin`
  - Since: this change

- RCP-613: CI MUST fail when ty reports an error in `check/` outside
  `check/tests/`.

  ty is MIT licensed, has no dependencies and is pinned in the lock's group
  `lint`. mypy was considered. It depends on pathspec, which is MPL-2.0.
  The tests stay out: their 11 findings on 2026-12-26 were stubs and
  fixtures that build partial objects on purpose. ty 1.5.0 also exits 1 on
  a warning, such as `unsupported-base` on the conditional base class of
  `check.Loader`, which carries an inline `ty: ignore` for it.

  - Test: CI `test` job; `check/tests/negative.sh`, which the job runs,
    appends the uncalled `def _typo() -> int: return "x"` to a copy of
    `release.py` and expects ty to exit 1 with
    `error[invalid-explicit-return]`
  - Since: this change

- RCP-614: CI MUST fail when Gitleaks reports a secret in the history of the
  commit under test.

  The job `test` downloads Gitleaks by version and SHA-256 (RCP-28) and
  runs `gitleaks git` on a full clone, with the findings redacted.
  `.gitleaks.toml` extends the default rules and allows only what the
  history held on 2026-12-26: the chart's checksum annotations, the digests
  in `external-secrets/README.md` and the dummy credentials below
  `<recipe>/tests/`, which are recognised by their value. A new dummy
  credential carries `smoke` in its value. An inline `gitleaks:allow`
  comment was considered. It changes recipe files and so releases recipes.
  Fingerprints in `.gitleaksignore` were considered too. The squash merge
  gives a changed line a new commit and so a new fingerprint on `main`.

  On 2026-12-26 Gitleaks 8.30.1 checked a scratch repository, one commit
  per case, with
  `gitleaks git --log-opts=HEAD~1..HEAD --config .gitleaks.toml --redact .`.
  A made-up `ghp_` token in `app/config.yml` exited 1. The same token in
  `app/tests/values.yaml` exited 1 too, so a test path alone is not
  allowed. A token with `smoke` in its value in `app/tests/smoke.yaml`
  exited 0. The full history of the branch, 268 commits, exited 0 with
  `.gitleaks.toml`. With the default rules alone it had 25 findings,
  counted once per file, rule and line: 14 dummy credentials below
  `<recipe>/tests/`, 10 `checksum/secret*` annotations and 1 digest in
  `external-secrets/README.md`. None was a real credential, so nothing was
  rotated.

  - Test: CI `test` job; `check/tests/negative.sh`, which the job runs: a
    made-up key fails, a `smoke` one passes, the job's history scan with
    `--log-opts=HEAD` fails a one-commit repository holding a made-up key,
    and the smoke test of `stalwart` passes with its allowlist entry and
    fails without it
  - Since: this change

- RCP-615: `.pre-commit-config.yaml` MUST run Gitleaks on the staged changes
  and ruff on `check/`.

  The Gitleaks hook is pinned by commit and names `.gitleaks.toml`, ruff
  comes from `check/uv.lock`. `renovate.json` enables the `pre-commit`
  manager to move the pin. A local Renovate 45.55.0 run with
  `--platform=local --dry-run=extract` on 2026-12-26 found
  `gitleaks/gitleaks` `v8.30.1` with its commit in
  `.pre-commit-config.yaml`.

  pre-commit itself is pinned where it is installed: `uv tool install
  pre-commit==4.7.0` puts it on `PATH`, so the hook script `pre-commit
  install` writes keeps working after `uv cache clean`.

  - Test: manual: `pre-commit run --all-files`
  - Since: this change

- RCP-616: The root `.gitignore` MUST exclude local environment files,
  kubeconfigs, virtual environments, caches and compiled output.

  - Test: CI `test` job; `check/tests/negative.sh` expects
    `git check-ignore -v .env compiled/x` to name both paths where
    `compiled/` does not exist
  - Since: this change

- RCP-618: The job `deps` MUST export `check/uv.lock` as a CycloneDX SBOM
  and keep it as the artifact `check-sbom` of the run. A `check-vX.Y.Z` tag
  MUST get a GitHub release with that SBOM as its asset.

  `uv export --format cyclonedx1.5` writes the SBOM from the lock, with
  every package's purl and the SHA-256 of each distribution, so no SBOM
  tool joins the lock. The workflow `check-release` runs on the push of a
  `check-vX.Y.Z` tag, not of a candidate with a suffix, and creates the
  release with the job's `contents: write` token. The step refuses a ref
  that is not exactly `check-vX.Y.Z`. A rerun uploads the SBOM again over
  the release it finds, a draft of an aborted run included, and publishes
  it.

  uv names the root component `recipes-check` 0.1.0, the version in
  `check/pyproject.toml`. The release asset replaces it with the tag's
  version, which is `VERSION` in `check/check.py` (RCP-22). The artifact
  of `deps` keeps 0.1.0, as it belongs to no release.

  This public repository uploads nothing to Dependency-Track and holds no
  secret for it. Ingesting the SBOM into Dependency-Track is tracked on
  the operator's side, outside this repository.

  - Test: CI `deps` job, artifact `check-sbom`;
    `check/tests/test_workflows.py`
    (`test_check_release_reruns_and_refuses_candidates`); manual: after the next
    `check-vX.Y.Z` tag, `gh release view <tag> -R kadet-hub/recipes` lists
    `check-sbom.cdx.json`
  - Since: this change

- RCP-67: `check/pyproject.toml` MAY lift a dependency's version constraint
  only to reach a release that fixes a published advisory. The override is
  removed once upstream allows the fixed release.

  The override is an entry of `override-dependencies` under `[tool.uv]`: a
  lower bound on the fixed release, with a comment that names the upstream
  change. GI-16 does the same for the registry's sandbox. Kapitan 0.36.3
  requires `cryptography<49`, and `check` overrides it to 50.0.0 or later
  (PYSEC-2026-3552, PYSEC-2026-3553, PYSEC-2026-3554) until a Kapitan
  release contains kapicorp/kapitan#1632. In Kapitan only the ref functions
  import cryptography, and a recipe has no refs (RCP-19).

  The registry gate and the `to-recipe` skill run `check` from a release
  tag (RCP-22), so they get the fixed version with the next `check`
  release.

  - Test: CI `test` and `check` jobs install and compile with the
    overridden version (partial: no check calls Kapitan's ref functions)
  - Since: #52

## Verification

- AC-16 (RCP-50): a pull request that changes only `valkey/` runs `check`
  for `valkey` and `nextcloud`.

- AC-26 (RCP-65, RCP-70): on a pull request that changes `.github/`, the
  `check` job runs every recipe once per minor of
  `kubernetes-versions.json`, each report names that minor's node image,
  and `ci` stays the one required check. `check`'s tests pass
  `--node-image` to `kind create cluster` and no `--image` without it.

- AC-419 (RCP-13, RCP-13a, RCP-50 to RCP-50b): `check/tests/test_check.py`
  (`Select`) selects a changed recipe with the recipes that include or
  require it, also through an included recipe, and not the recipes it
  includes. A change to a recipe's `tests/smoke` selects that recipe
  alone, one to its `tests/target.yml` its includers too. `check/`,
  `.github/actions/tools/`, `.github/workflows/ci.yml` and a directory
  that is no recipe select every recipe. `docs/` and the root's files
  select none.

- AC-420 (RCP-65a, RCP-422): on a pull request that changes one recipe
  that no other recipe includes or requires, `ci` runs `lint` once and
  `check` once per minor for that recipe and passes. A second push to a
  pull request cancels the run of the first head.

- AC-421 (RCP-28, RCP-423): on a pull request that changes
  `.github/workflows/ci.yml`, only the jobs `test`, `deps` and `tools`
  download release assets or attestations, and every `lint` job and
  `check` leg reports its generators with `attestation and index
  verified` and passes.

## Implementation inventory

| Value | Setting |
|---|---|
| Environment | `fork-pull-request`, required reviewer: a maintainer |
| Kubernetes minors (RCP-70) | `kubernetes-versions.json` of kadet-hub/renovate-config at `843255e` (`kubernetes-versions-2026-11-02`): 1.37.0, 1.36.4, 1.35.8, kind v0.33.0 |
