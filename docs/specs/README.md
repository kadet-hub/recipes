# Specs

One spec per area, and the spec of the recipes (`RCP-`, `DEC-`, `AC-`, `OQ-`) in one file per topic
and one per recipe. The format is that of the registry's
[specs](https://github.com/kadet-hub/registry/tree/main/docs/specs): problem
and decisions, subject sections with requirements, open questions and the
implementation inventory last. Requirements carry an area prefix, are never
renumbered and name their check (`Test:`) and origin (`Since:`). A change to a
recipe, the check or CI starts by editing the spec it touches, in the same pull
request, as its first commit.

| File | What is in it | Read it to |
|---|---|---|
| [overview.md](overview.md) | Status, problem, recipe requests, contributing, review, which code implements which requirement | get to know the repository, or find the code of a requirement |
| [recipe-format.md](recipe-format.md) | Files of a recipe, class files, README, `recipe.yaml`, what `check lint` requires | write or change a recipe |
| [sources.md](sources.md) | The `Source` line, compose files, release manifests, designed recipes, recipes that replace one of kadet-hub/examples, the recipe `valkey` | start a recipe, or move one to another source |
| [included-recipes.md](included-recipes.md) | Recipes that include others, prerequisites such as operators and `gateway-api` | add a `recipes.<other>` class or a `Requires:` line |
| [proof.md](proof.md) | `check` at `renders` and `deploys`, comparison, accepted differences, smoke tests | write `tests/`, read a report or change `check` |
| [migration.md](migration.md) | The level `migrates`, the steps from a Helm release to a recipe, the recipe `cert-manager` | replace a running release |
| [security.md](security.md) | What a class may contain, changes against the base, reporting a vulnerability | change `check lint` or review an update |
| [ci.md](ci.md) | Recipes a pull request runs, Kubernetes minors, jobs, tools and permissions | change `.github/` or `check select` |
| [renovate.md](renovate.md) | Which updates are proposed and which merge by themselves | change `renovate.json` or handle its pull requests |
| [distribution.md](distribution.md) | Fetching a recipe, releases of recipes and of `check`, the registry | release, or change how a recipe is consumed |
| [converter.md](converter.md) | `kadet-convert`: a chart and values to a `kubernetes` generator inventory, proven with `check` (`CNV-`) | change the converter |
| `recipes/<recipe>.md` | One recipe: design, requirements, proof and pinned versions | change that recipe |

A recipe's file has the name of its directory. These share one:

| Recipe | File |
|---|---|
| `cert-manager` | [migration.md](migration.md) |
| `cnpg` | [recipes/postgresql.md](recipes/postgresql.md) |
| `external-dns-powerdns` | [recipes/powerdns.md](recipes/powerdns.md) |
| `keycloak-operator` | [recipes/keycloak.md](recipes/keycloak.md) |
| `kube-prometheus-stack-crds` | [recipes/kube-prometheus-stack.md](recipes/kube-prometheus-stack.md) |
| `rabbitmq-cluster-operator` | [recipes/rabbitmq.md](recipes/rabbitmq.md) |
| `strimzi` | [recipes/kafka.md](recipes/kafka.md) |
| `valkey` | [sources.md](sources.md) |

[recipes.md](recipes.md) holds what has not moved to these files yet: the
recipes without a file in `recipes/`, and the topics it lists as sections.

A new requirement, decision, criterion or question goes into the file of its
topic or recipe, a new recipe into a new `recipes/<recipe>.md`, and neither
changes this index. An ID has the next free number of its prefix, counted over
all files and the open pull requests:

```sh
grep -rhoE '\bRCP-[0-9]+' docs/specs | sort -Vu | tail -1   # the highest number in use
grep -rnE '^(- )?RCP-23\b' docs/specs                        # where an ID is defined
git blame -C --minimal docs/specs/proof.md                   # history before the split of recipes.md
```
