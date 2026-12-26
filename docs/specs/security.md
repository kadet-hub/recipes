# Security

Covers: what a recipe may contain, how `check lint` enforces it, what a reviewer sees of an update, and how to report a vulnerability.

Named here, defined in other files:

- [ci.md](ci.md): RCP-20, RCP-70
- [distribution.md](distribution.md): OQ-2
- [proof.md](proof.md): RCP-11, RCP-27, RCP-34
- [recipe-format.md](recipe-format.md): RCP-3, RCP-6, RCP-33, RCP-35, RCP-260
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

The owner's rule is permissive licences only (MIT, Apache-2.0, BSD, ISC,
Zlib and similar). These entries of `check/uv.lock` do not meet it, by the
installed package metadata on 2026-12-26. All other entries did. `check`
ships none of them: `uv` downloads them from PyPI to the machine that runs
it. None has been replaced, and accepting them is the owner's decision
(OQ-18).

| Package | Licence | Why it stays |
|---|---|---|
| yamllint | GPL-3.0-or-later | `kapitan.cli` imports it at start (`kapitan lint`) |
| jinja2-ansible-filters | GPL-3.0 | dependency of copier, which `kapitan.cli` imports at start (`kapitan init`) |
| certifi | MPL-2.0 | required by Kapitan and requests |
| pathspec | MPL-2.0 | dependency of copier and yamllint |
| kapicorp-reclass | Artistic-2.0 | `kapitan.targets` imports it at start |
| the ShellCheck binary in shellcheck-py (the wrapper is MIT) | GPL-3.0 | only the CI lint of the smoke tests runs it (RCP-601). No permissive shell linter replaces it |

Removing one of the first five takes a change in Kapitan.

The licences of the images and charts the recipes deploy are not covered
here. Some of that software is AGPL-3.0, such as Grafana.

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

- OQ-18: May `check` keep depending on the packages under "Licences of
  check's dependencies", or must Kapitan drop them first? Undecided, and it
  changes no behaviour until decided.

- OQ-7: Not checked yet: how far the consumer workflow's gVisor sandbox
  contains a recipe that breaks RCP-17, and whether `helm template` itself
  can be attacked by a chart while `check` renders it. `template` has no
  cluster access, which limits functions like `lookup`, but that is not
  verified.
