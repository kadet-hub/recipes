# Renovate

Covers: which updates Renovate proposes, and which of them it merges itself.

Named here, defined in other files:

- [ci.md](ci.md): RCP-28, RCP-70
- [proof.md](proof.md): RCP-24
- [recipe-format.md](recipe-format.md): RCP-66
- [security.md](security.md): RCP-21
- [sources.md](sources.md): RCP-23

## Pins and merging

- RCP-30: Renovate MUST propose updates for every pin of RCP-28, the
  packages in `check/uv.lock`, the `kubernetes-versions.json` commit of
  RCP-70, the hook pins of `.pre-commit-config.yaml` and the generators a
  recipe pins.

- RCP-30a: Renovate MUST merge its own pull request once every check on it
  passed, unless it is a major update, lock file maintenance, a digest
  update of a GitHub Action or of a `pre-commit` hook, the `next` pin
  (RCP-29), the `kubernetes-versions.json` commit (RCP-70), or moves a
  `Source` line or a `# renovate: Source` class line (RCP-16, RCP-21a).

  Renovate merges without GitHub's auto-merge (`platformAutomerge: false`),
  so it waits for every check, and through a bypass of the `main` ruleset in
  `pull_request` mode, which allows no direct push. Lock file maintenance
  takes the newest releases without the three days of release age. A digest
  update of an action or a hook under an unchanged version is a moved tag,
  the pattern of a hijacked action. A source update is a new chart or image
  that RCP-21 leaves to a reviewer. A new `kubernetes-versions.json` can add a
  Kubernetes minor and drop the oldest, which decides what the recipes
  support.

  - Test: manual: `renovate.json` `automerge` rules; `gh api repos/kadet-hub/recipes/rulesets` lists Integration 2740 with `bypass_mode: pull_request` on `main`
  - Since: #56, #59; `pre-commit` hook digests: this change

  `renovate.json` follows kadet-hub/examples. A tool pin carries a
  `# renovate:` comment, a release asset its SHA-256 and an image its
  digest. Renovate waits three days after a release whose registry
  reports a release date.
  helm and kubectl are not GitHub release assets, so Renovate
  moves only their version, and the tools step fails until their SHA-256
  is set from the publisher's checksum file. Python stays on 3.13, which
  `requires-python` pins. omegaconf stays on 2.4.0.dev4, because later
  releases removed `ListMergeMode`, which Kapitan 0.36.3 needs
  (kapicorp/kapitan#1621).

  Lock file maintenance refreshes `check/uv.lock` once a week, in
  Renovate's default window before 04:00 UTC on Monday. It is the only
  update for packages that `check/pyproject.toml` does not name, such as
  cryptography, which Kapitan and its dependencies require. It runs
  `uv lock --upgrade`, which takes the newest releases without the three
  days.

  A GitHub vulnerability alert gets its pull request at once, outside the
  weekly windows and without the release age. That is Renovate's default
  for `vulnerabilityAlerts`, which overrides the package rules, so
  `renovate.json` sets nothing for it. Renovate acts only on alerts for
  packages it extracts: the direct dependencies in `check/pyproject.toml`
  and the action pins. An alert for a transitive package such as
  cryptography waits for lock file maintenance or a maintainer.

  Renovate pushes only `renovate/` branches. The `branches` ruleset admits
  only the admin role to every branch but `main` and `renovate/**`, and
  the `renovate branches` ruleset admits Renovate and the admin role to
  `renovate/**`, as REV-3 does in kadet-hub/registry.

  - Test: manual: Renovate dry run; `gh api repos/kadet-hub/recipes/rulesets`
  - Since: #3; lock file maintenance: #55; `kubernetes-versions.json` commit: #59

- RCP-609: A pull request of Renovate that changes a file under `check/`
  MUST raise the patch version of `VERSION` in `check/check.py` and in the
  status line of `overview.md`.

  The job `version` fails a change under `check/` that keeps `VERSION`
  (RCP-406), and no proof starts then (RCP-406a). Renovate's pull requests
  there waited for a person to add that commit. #235, the `next` pin, was
  open since 2026-12-08 and #264, PyYAML 6.0.5, since 2026-12-19, both with
  a failed `version` job.

  The package rule for `check/**` sets Renovate's `bumpVersions` with one
  pattern per file. Renovate 45.38.0 applies it to every branch that
  changed a package file or an artifact and does not look at the update
  type (`lib/workers/repository/update/branch/bump-versions.ts`). A dry
  run with that version on 2026-12-24 raised both files for a `patch`
  update, PyYAML 6.0.5, and for a `lockFileMaintenance` update. Renovate
  works out the new version when it creates or rebases the branch. It rebases a pull request it merges itself when
  `main` moves. One that waits for a reviewer (RCP-30a) is rebased only on
  a conflict, and the same new version on both sides is none. Such a pull
  request can therefore carry a version that `main` has reached already,
  and its reviewer has Renovate rebase it before the merge.

  - Test: `check/tests/test_workflows.py` (`Renovate`); manual: AC-546
  - Since: #281

Whether an update waits for a reviewer depends on what it moves:

```mermaid
flowchart TD
    accTitle: Which updates Renovate merges itself
    accDescr: Renovate merges an update once every check passed, unless the update moves the source of a recipe or is of a kind that needs a reviewer. New digests of image lines that name no source are left out, because RCP-30a and renovate.json treat them differently.
    source{"Moves a Source line, or a line marked Source or upstream?"}
    kind{"Major update, lock file maintenance, digest of a GitHub Action, next pin or kubernetes-versions.json?"}
    checks{"Every check passed?"}
    review["Waits for a reviewer"]
    open["Stays open"]
    merge["Renovate merges it"]
    source -->|"yes"| review
    source -->|"no"| kind
    kind -->|"yes"| review
    kind -->|"no"| checks
    checks -->|"no"| open
    checks -->|"yes"| merge
```

- RCP-612: When Renovate moves the digest of a class image line, the same
  pull request MUST move every line `imageName:` that pins this image in a
  recipe's `tests/values.yaml` or `tests/smoke`.

  `check` compares `postgresql/cluster.yml` with the chart rendered from
  `postgresql/tests/values.yaml`, where `cluster.imageName` pins the same
  PostgreSQL image. No manager read that line. #159 and #251 moved the class
  line alone, and `check postgresql` then failed on every minor with a
  difference in `spec.imageName` (#178). `cnpg/tests/smoke` creates its
  test Cluster with the same image, so it follows too. The smoke test then
  runs the image the recipe `postgresql` ships.

  A manager of its own reads these lines, with the dependency type `image`
  of the class lines. The three lines name one image and one new digest,
  so Renovate puts them on one branch. In a dry run with Renovate 45.38.0
  on 2026-12-24 the lookup returned the same three updates for each of the
  three lines: 18.7 as `minor`, 19.0 as `major` and the new digest of
  `18.6-system-trixie` as `digest`. The rule for the type `image` disables
  the first two, and the third became one commit with the three files.

  The manager reads no other pinned image of a smoke test. The seven lines
  that pin loki, seaweedfs and busybox for the tests of alloy, velero,
  librechat, open-webui, opnsense-exporter and paperless-ngx are fixtures
  of those tests. They take no part in the comparison with a chart, so no
  check fails when one of them ages. `tests/smoke` joins the weekly
  window and the wait for a reviewer of RCP-30a.

  - Test: manual: AC-547
  - Since: #285

- RCP-21a: A pull request that moves a recipe to a new chart version
  MUST NOT merge automatically.

  - Test: manual: `renovate.json` `automerge` rules (RCP-30a)
  - Since: #56 (RCP-30a)

## Sources and images

- RCP-16: Renovate MUST open a pull request when the chart a recipe is
  derived from has a new release. The pull request runs `check` at
  `renders`, so the diff of the new chart against the recipe is visible.

  Renovate moves the README's `Source` line to the new version and its
  digest. The recipe's images, vendored files and values stay at the old
  version, so `check` fails and its report is the diff a maintainer
  works from. The images follow the chart, so Renovate moves none of them
  to a new tag; the maintainer moves each one in its single line (RCP-66).
  Images a recipe runs ahead of the chart are the exception below.

  When upstream rebuilds a pinned image tag, Renovate proposes the tag's
  new digest for every image line of a class file. A package rule keeps
  those lines on their tag, which moves by hand with the chart or, for a
  designed recipe, with the `Source` line. Docker Hub gives no release
  timestamps for repositories with more than 1000 tags, such as
  `library/nextcloud` and `library/postgres`, so a digest update needs
  none. A dry run on 2026-10-29 proposed new digests for the nextcloud,
  postgresql and miniflux database images, and no new tag.

  A line `imageName:` in a recipe's `tests/values.yaml` or `tests/smoke`
  moves in the same pull request (RCP-612).

  Renovate opens and updates the pull requests for `Source` lines and class
  image lines only on Mondays from 00:00 to 06:00 Europe/Berlin, so a
  recipe's source moves at most once a week and a maintainer reviews the
  week's chart and image updates together. `updateNotScheduled: false`
  keeps Renovate from pushing to an open pull request outside that window.
  Where Renovate gets release timestamps, the repository's three days of
  release age apply as well. GitHub raises no vulnerability alerts for
  images or charts, so a security fix in one can wait up to a week plus
  three days. A maintainer who needs it sooner moves the pin by hand.

  For a designed recipe Renovate moves the image of the `Source` line in
  the same way. The class line that runs that image carries the comment
  `# renovate: Source` above it, and Renovate moves that line in the same
  pull request, because both name the same image. `check lint` fails when
  the two differ (RCP-23). kafka's `applications.kafka.version` and
  `metadata_version` are Kafka settings of the `Kafka` resource, not image
  tags, so they stay and are raised by hand. A package rule keeps the image on the release line the README
  names. For mysql that is MySQL's 9.7 LTS line: from 26.7 on, Oracle
  numbers the Innovation releases by calendar, so the rule allows versions
  below 10. For mongodb it is MongoDB's 9.0 major release. MongoDB supports
  a major release for five years and stops patching a minor release once
  the next one is out, so the rule allows only tags that start with `9.0.`.
  It is the regex `/^9\.0\./`, because Renovate falls back to npm semver
  for a range such as `<9.1`, reads `9.0.4-ubi9-slim` as a prerelease and
  then allows no tag at all.

  Renovate gets no release timestamp for the mongodb image. Docker Hub
  refuses anonymous requests for tag list pages after the tenth, and the
  image has more than 1000 tags. With `minimumReleaseAgeBehaviour:
  timestamp-required`, the repository's three days would hold every update
  of it, so the image has no minimum release age, as the `next` pin of
  RCP-29 has none. MongoDB pushes the newest patch tag again with almost
  every daily build, and the weekly window above keeps its digest to one
  move a week. Docker Hub credentials for Renovate were considered. They would give
  timestamps, but a tag pushed again with each build would reach the three
  days only once MongoDB stops rebuilding it, one release late.

  powerdns needs no package rule. `pdns-auth-51` holds the 5.1 releases and
  their prereleases, whose tags carry a suffix such as `5.1.0-beta1`, and
  Renovate's docker versioning proposes no suffixed tag for a pin without
  one. The next release line is another repository, which a maintainer
  moves to. Docker Hub lists the repository's 11 tags on one page, so
  Renovate gets their release timestamps.

  The rabbitmq image, a Docker Official Image, has more than 1000 tags too,
  so Renovate gets no release timestamp for it. A package rule makes the
  timestamp optional for the image. Without the rule a dry run held
  `4.4.0-management` as pending, and with it the dry run proposed it.
  docker-library rebuilds the image when RabbitMQ's entry in its
  official-images library changes or the Ubuntu base image does. Between
  2026-07-25 and 2026-10-25 the entry changed 13 times and Ubuntu's 7 times.
  That moves the digest at most about twice a week, and the weekly window
  above bundles those moves into one. Renovate's docker versioning
  proposes only tags with the suffix `-management`, which keeps the variant.

  A package rule groups the `Source` lines of `keycloak-operator` and
  `keycloak` into one pull request, because one operator supports only the
  Keycloak version it was released with ([Keycloak](recipes/keycloak.md)). Keycloak has no
  long-term support line, so no rule holds the version. The rebuild tags
  such as `26.8.1-1` carry a suffix, which Renovate's docker versioning
  proposes for no pin without one, so a rebuild reaches the pins as a new
  digest of `26.8.1`.

  A package rule groups the `Source` lines of `strimzi` and `kafka` into
  one pull request, because Strimzi builds its Kafka images per release
  and runs the image a Kafka names ([Kafka](recipes/kafka.md)). The image's tags have the form
  `<strimzi>-kafka-<kafka>`. Renovate's docker versioning reads
  `kafka-4.3.1` as a compatibility suffix and proposes only tags with the
  same suffix, so the image moves to a newer Strimzi release of the same
  Kafka version. A move to another Kafka version is a maintainer's change,
  together with the Kafka's `version` and `metadata_version`.

  For a chart from an HTTP repository Renovate's `helm` datasource reads
  the repository's `index.yaml`. It proposes a new version with the
  `digest` of its index entry, which has no `sha256:` prefix, so the
  manager captures only the hex digits after `sha256:`. The entry's
  `created` is the release timestamp, so the three days apply. With the
  external-dns chart at 1.22.0, a dry run proposed 1.23.0 with the digest
  of its archive.

  For a compose source Renovate moves the `Source` line to the project's
  next release (formerly OQ-10). An HTML comment directly above the line
  names the release tag of the pinned commit, such as
  `<!-- renovate: tag=2.5.9 -->` for uptime-kuma. Renovate's `github-tags`
  datasource then moves the tag and the commit of the URL together. The
  SHA-256 stays, so `check` fails on it when the release changed the file,
  and the maintainer maps the change from the new file. An unchanged file
  passes with the new commit.

  The image of the compose file's main service comes from the same
  release, such as `louislam/uptime-kuma:2.5.9`. Its class line carries the
  comment `# renovate: upstream` above it, and Renovate moves its tag and
  digest with the `docker` datasource. A package rule per compose recipe
  groups that image with the `Source` line into one pull request. The
  images of the other services stay on their tags, as the compose file
  pins them.

  SearXNG publishes no releases ([SearXNG](recipes/searxng.md)). Its comment names the branch,
  `<!-- renovate: branch=master -->`, and the `git-refs` datasource moves
  the commit to the branch's newest. `git-refs` gives no release
  timestamps, so a package rule makes the timestamp optional for it. A
  regex versioning reads the image tags `<date>-<commit>` by their date
  alone, so of several images of one day Renovate may propose any. A dry
  run with the image at `2026.11.1-10db664f1` proposed `2026.11.2-d138f443b`
  and the commit of `2026.11.2-cccbc9e15`. Before merging, the maintainer
  sets the image and the `Source` commit to the same commit, the image's
  `org.opencontainers.image.revision`.

  gitea, semaphore and immich run an image ahead of the chart's
  `appVersion`, because the chart's version is affected by an advisory
  ([Gitea](recipes/gitea.md), [Semaphore](recipes/semaphore.md), [Immich](recipes/immich.md)). Every line that names that version carries
  `# renovate: upstream`. Above the class image line the marker stands
  alone. Above the tag in `tests/values.yaml` and gitea's `version` label
  it names the image, as in `# renovate: upstream docker.gitea.com/gitea`.
  Renovate moves them all to the newest image in one pull request, which
  waits for a reviewer like a `Source` line. The README's prose keeps the
  old version until the maintainer updates it in that pull request. A
  package rule groups immich's server and machine learning images, which
  run the same release.

  For a release manifest Renovate moves the tag and the SHA-256 of the
  `Source` line with the datasource `github-release-attachments`, as it
  moves the tool pins of RCP-30. It downloads the assets of the pinned
  release until one has the pinned SHA-256, hashes the asset of the same
  name in the new release, and waits the three days from the release's
  date. Assets of equal size are tried in the order the API lists them, so
  for the RabbitMQ Cluster Operator it may take `cluster-operator-ghcr-io.yml`
  for `cluster-operator.yml` ([Release manifests](sources.md#release-manifests)). Should the two differ in
  a later release, `check` fails on the proposed SHA-256 (RCP-23).

  - Test: manual: Renovate dry run
  - Since: #3; designed recipes: #14; mongodb: #17, #20; powerdns: #19;
    keycloak: #26; release manifests: #22, #25; kafka: #34; HTTP
    repository: #23; rabbitmq: #36; digests of rebuilt tags: #55;
    compose sources and images ahead of the chart: #82

## The Kapitan image next

- RCP-29: Renovate MUST move the `next` pin of RCP-24 to the current
  digest of the tag `next`, in one pull request at a time that it updates
  only in a daily schedule window and that does not merge automatically.

  kadet-hub/kapitan rebuilds `next` up to every 15 minutes and tags each
  build `next-<sha>` and `next`. Renovate cannot order the `next-<sha>`
  tags, so the pin names the moving tag `next` and Renovate updates its
  digest, as it does for `latest`. The pin's report line names the
  digest. The commit an image was built from is in its
  `org.opencontainers.image.revision` label and in kadet-hub/kapitan#1.
  The window, 00:00 to 06:00 Europe/Berlin, keeps a build every 15
  minutes from turning into a stream of pull requests.
  `updateNotScheduled: false` keeps Renovate from pushing to the open pull
  request outside it. Without it, #235 had 82 CI runs by 2026-12-22.
  The pin has no minimum release age: a digest update of a moving tag has
  no release timestamp, so the repository's `minimumReleaseAge` with
  `minimumReleaseAgeBehaviour: timestamp-required` would hold it forever.

  - Test: manual: Renovate dry run
  - Since: #3; release age exempted: #11

## Verification

- AC-7 (RCP-16, RCP-29, RCP-30, RCP-30a): a local Renovate dry run on this
  repository extracts the chart of every chart recipe, the image of every
  designed recipe, the `next` pin, the generator
  pins, every tool and action pin and the `check` lock, and sets none of
  the updates RCP-30a excludes to merge automatically. With mysql one patch release back, it
  proposes the next 9.7 release and no 26.x.

- AC-546 (RCP-609): a Renovate dry run on a branch with PyYAML one patch
  release back plans a commit for its PyYAML branch that changes
  `check/check.py` and `docs/specs/overview.md` next to the lock, and the
  same two files for lock file maintenance. After the merge, the `version`
  job of #264 passes.

- AC-547 (RCP-612): a Renovate dry run limited to `postgresql/` and `cnpg/`
  finds the PostgreSQL image in `postgresql/cluster.yml`,
  `postgresql/tests/values.yaml` and `cnpg/tests/smoke` and plans one
  commit that moves all three to the new digest.

## Open questions

- OQ-5: Does Renovate's chart update only report the diff (RCP-16), or does
  an agent run `to-recipe` on the new chart and propose the changed recipe?
