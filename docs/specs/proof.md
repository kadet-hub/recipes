# Proof

Covers: what `check` proves at `renders` and `deploys`, how it compares the two sides, and its smoke tests. The level `migrates` is in [migration.md](migration.md).

Named here, defined in other files:

- [ci.md](ci.md): DEC-195, RCP-20, RCP-28, RCP-70
- [distribution.md](distribution.md): RCP-22
- [included-recipes.md](included-recipes.md): RCP-49, RCP-55
- [recipe-format.md](recipe-format.md): RCP-6
- [security.md](security.md): OQ-7
- [sources.md](sources.md): RCP-23, RCP-38, RCP-44, RCP-577
- [gitea.md](recipes/gitea.md): DEC-38

## Decisions

DEC-5: A recipe is proven at one of three levels, `renders`, `deploys` and
`migrates` (Proof). Every recipe reaches `renders`. Proving every recipe on
a running cluster does not scale to large charts and is not what a chart
catalog does either, so the higher levels are per recipe and shown in its
README.

## Proof

`check <name>` renders the source chart pinned by version and digest with
`tests/values.yaml`, compiles the recipe with the same values, and compares
the two. Helm hooks that only run inside `helm install` and test pods are
listed in the recipe's README and left out of the comparison.

`check` applies every object server-side. A client-side apply stores the
object as an annotation, and the API rejects that for CRDs above 256 KiB,
such as CloudNativePG's `clusters` and `poolers`. Null fields are dropped
before an apply, on both sides alike. A null leaves a field unset in a
manifest, and a server-side apply rejects it where the schema has no
`nullable`, as CloudNativePG's `cluster` chart renders
`bootstrap.initdb: null`.

`check` is one Python CLI in `check/`, run with
`uv run --locked --project check check/check.py`. Its lock pins Kapitan
0.36.3 with omegaconf 2.4.0.dev4, the install the consumers guide gives
users, and PyYAML. The Kapitan `next` image is pinned by digest in
`check/check.py`, and `--node-image` sets the kind node image (RCP-70).
helm, kubectl, kind, oras and gh come from `PATH`; CI installs them pinned
(RCP-28).

- RCP-24: `check` MUST compile every recipe with Kapitan 0.36.3 from its
  lock, and that compile alone decides the level. It MUST also compile the
  recipe with the image `ghcr.io/kadet-hub/kapitan:next@sha256:<digest>`,
  built by kadet-hub/kapitan from kapicorp/kapitan `master` plus open
  upstream pull requests, and report a failed compile or every output file
  that differs from 0.36.3, without changing its exit status.

  Users install 0.36.3. `next` shows early what the next Kapitan release
  changes for a recipe.

  - Test: CI `check` job, report line `kapitan next`
  - Since: #2, #3

- RCP-29a: Before it runs the `next` image, `check` MUST verify the image's
  attestation with `gh attestation verify`, issued to the workflow
  `.github/workflows/next.yml` of kadet-hub/kapitan on `refs/heads/next`,
  and MUST fail when the verification fails.

  The digest pins what the image contains. The attestation shows where it
  was built: by that workflow, from the commit its provenance names. The
  image runs Kapitan on the recipe, so an image of unknown origin does not
  run, although its compile never decides (RCP-24). The workflow attests
  each build since kapicorp/kapitan#1637 added the step, and earlier
  builds have no attestation, so the pin moved to an attested build in
  this change. With the outputs given (RCP-34), `check` compiles nothing
  with `next` and verifies nothing.

  - Test: `check/tests/test_check.py` (`NextAttestation`); CI `check` job, report line `kapitan next`
  - Since: #84

- RCP-25: `check` MUST leave out every chart object with the annotation
  `helm.sh/hook`, and MUST fail unless the README names each of them as
  `` `<Kind>/<name>` ``.

  - Test: CI `check` job, report lines `hook left out`
  - Since: #2

- RCP-26: At level `renders`, `check` MUST apply for real only Namespaces,
  CRDs, ServiceAccounts and RBAC objects, and every other object only with
  a server-side dry run. At level `deploys` it MUST apply the recipe for
  real on the recipe's cluster, wait for the rollout of every Deployment,
  StatefulSet and DaemonSet, and run `tests/smoke` with `KUBECONFIG` set to
  that cluster. The smoke test's exit status decides.

  `renders` then starts no pod from a pull request, so it needs no
  approval on forks (RCP-20).

  - Test: CI `check` job
  - Since: #2

- RCP-593: When `tests/smoke` fails, `check` MUST add to its error the line
  number at which it failed.

  A test such as `[[ ... ]]`, `grep -q` or `jq -e` prints nothing when it
  fails. The rocketchat smoke test failed that way on 1.36 in run
  51052110162, and the log did not show at which check. `check` sets a
  trap that bash reads from `BASH_ENV`, so the smoke tests need no change.

  The number locates the failing pipeline. A command left of `||` is not
  named. Lines from a failure handler or an enclosing call can appear as
  well.

  - Test: `check/tests/test_check.py` (`SmokeFailure`)
  - Since: this change

- RCP-409: A `tests/smoke` MUST NOT end a pipe in a reader that can exit
  before its input ends, such as `grep -q`, `grep -m`, `head` or a `sed`
  or `awk` that quits. It reads the output whole first, into a variable or
  a here-string.

  Every smoke test runs under `pipefail`. Such a reader exits at its first
  match. A writer that still has output, such as `kubectl exec`,
  `kubectl logs` or `curl`, then dies from SIGPIPE or fails its write, and
  the pipe fails although the reader found what it looked for. On kind
  with Kubernetes 1.37.0, `kubectl exec ... | grep -q` failed every time
  the output came in two writes, with status 141 and nothing on stderr.
  kadet-hub/examples fixed the same pattern in the same way, in
  kadet-hub/examples#187 and kadet-hub/examples#189.
  #143 changed every such pipe in the smoke tests. A reader in a script
  without `pipefail`, such as one run with `sh -c` in a pod, and a writer
  whose status is ignored, as in `{ cmd || true; } | grep -q`, do not fail
  the pipe and stay as they are.

  - Test: manual: `grep -nE` over `*/tests/smoke` for a pipe into
    `grep -q`, `grep -m`, `grep -l`, `head`, or a `sed` or `awk` that
    quits finds only those two cases
  - Since: #143

- RCP-270: When a rollout at level `deploys` fails, `check` MUST add to
  its error the output of `kubectl describe` and the last 100 log lines of
  each container for every pod in the cluster that is neither ready nor
  completed.

  `check` deletes the cluster when the proof ends, so the error is all that
  remains of a pod that did not become ready. Up to check 0.15.0 a timeout
  printed only `timed out waiting for the condition`, as in the two
  failures DEC-195 explains. Pods of every namespace count, because a
  workload can wait for a prerequisite's pod. For a container that has not
  started, `kubectl logs` answers with the reason it waits, such as
  `ContainerCreating`, and the error carries that answer.

  - Test: `check/tests/test_check.py` (`RolloutFailure`)
  - Since: #104

- RCP-598: When `kind create cluster` fails with `port is already
  allocated`, `check` MUST delete the cluster and create it once more.

  kind picks a free port for the API server before Docker binds it, so
  another process can take the port in between. 5 isolated job failures
  between 2026-11-14 and 2026-12-22 show this error. A second failure and
  any other error end the proof.

  - Test: `check/tests/test_check.py` (`ClusterPort`)
  - Since: this change

- RCP-599: When a proof stops with an error, `check` MUST write the error
  to the file `--report` names. A command that exceeds its time limit and a
  download that fails are such errors. For a time limit, the error MUST name
  the command, the limit and the end of the command's output.

  The job summary shows only this file. Before check 0.26.4 it said `no
  report` in these cases, and a time limit ended `check` with a Python
  traceback. The error for `kapitan inventory` (RCP-262, RCP-263) names only
  the command and the limit.

  The compile with `next` and the compile of the base never decide, so a time
  limit there does not stop the proof. Their report line names the command and
  the limit. A `kubectl` call that collects the state of a pod after a failed
  rollout adds such a line to the error of the rollout.

  - Related: RCP-21, RCP-24, RCP-270
  - Test: `check/tests/test_check.py` (`Errors`, `RolloutFailure`,
    `BaseChanges`, `NextAttestation`)
  - Since: this change

- RCP-610: `check` MUST try a download up to three times before it fails:
  `oras resolve`, `oras pull`, `helm pull`, `gh attestation verify` and the
  HTTP downloads of a source.

  One failed job makes a run of every recipe red, and a person has to rerun
  it. In run 51084963889 `gh attestation verify` failed once because ghcr.io
  answered `MANIFEST_UNKNOWN` for the digest of the index, and the second
  attempt of the job passed.

  `check` waits 5 seconds before the second attempt and 10 before the third,
  and writes each failed attempt to stderr. The comparison of a download
  with its digest is not repeated.

  Two failures are final and not tried again. One is a command that reaches
  its time limit, so the limit stays the longest it runs and its error
  reaches the report (RCP-599). The other is an HTTP answer with a client
  error, such as 404 for a file that moved. 408 and 429 are tried again,
  because they pass later. A wrong reference that `oras`, `helm` or `gh`
  reports fails three times, so its error comes 15 seconds later than
  before: their exit status does not tell it from the `MANIFEST_UNKNOWN`
  above.

  - Test: `check/tests/test_check.py` (`Retry`)
  - Since: #282

- RCP-27: `check` MUST pull each generator a recipe pins only after
  verifying it as the consumers guide describes: the attestation of the
  latest index, that index listing the digest under the pinned version and
  not yanked, and the attestation of the generator itself.

  - Test: CI `lint` and `check` jobs, report line `generator`
  - Since: #2

- RCP-594: The clusters of `check` MUST pull Docker Hub images by digest
  from `mirror.gcr.io`, and from Docker Hub when the mirror does not
  deliver them.

  Docker Hub limits the downloads per address, and the runners pull without
  a login. 12 isolated job failures between 2026-11-14 and 2026-12-22 show
  `429 Too Many Requests`. `mirror.gcr.io` is Google's public cache of
  Docker Hub. On 2026-12-22 it had the manifests of all 50 Docker Hub
  images in the compiled recipes.

  containerd reads the order from a `hosts.toml` that kind mounts into the
  node. The mirror gets only the capability `pull`, so a tag without a
  digest is still resolved at Docker Hub and cannot be out of date. The
  digest proves the content, whichever host delivers it.

  The kind node image, `docker.io/kindest/node`, does not come through the
  mirror. The runner's Docker pulls it from Docker Hub before the node and
  its `hosts.toml` exist, so a 429 there still fails the job.

  - Test: `check/tests/test_check.py` (`ClusterCreate`); manual: with
    `registry-1.docker.io` pointed at 127.0.0.1 in the node's
    `/etc/hosts`, `crictl pull` of an image by digest succeeds, and fails
    without the mirror's `hosts.toml`. With `mirror.gcr.io` pointed there
    instead, the pull succeeds from Docker Hub
  - Since: this change

| Level | What is proven | Cluster |
|---|---|---|
| `renders` | Same objects after server-side dry run and normalization, selectors select the same objects, same permissions for every subject | kind, API server only |
| `deploys` | `renders`, and a fresh install becomes ready and passes `tests/smoke` | kind |
| `migrates` | `deploys`, and a running Helm release is replaced by the recipe while `tests/smoke` keeps passing | kind |

For a compose source and a designed recipe, `renders`, also as part of
`deploys`, proves the recipe side only (RCP-38, RCP-44), and there is no
`migrates` level.

`check` goes through the levels in this order:

```mermaid
flowchart TD
    accTitle: What check proves at each level
    accDescr: For a chart or a release manifest, check compares both sides and then deploys the recipe. For a chart it can also replace a Helm release. A compose or designed recipe starts with the deployment. Left out are check lint, the compile with the image next, a Helm hook the README does not name, which fails the check, and the level renders of a compose or designed recipe, which compares nothing.
    compile["Compile the recipe with Kapitan 0.36.3"]
    source{"Source?"}
    compare["Dry run of both sides, each on its own kind cluster"]
    equal{"Same objects, selections and permissions?"}
    level{"Level above renders?"}
    deploy["Apply the recipe for real"]
    ready{"Every rollout done?"}
    smoke{"tests/smoke exits with 0?"}
    migrates{"Level migrates?"}
    steps["Replace a Helm release by the recipe"]
    held{"Every smoke run passed, no object labelled by Helm?"}
    passed["check passes"]
    failed["check fails"]
    compile --> source
    source -->|"chart or release manifest"| compare
    source -->|"compose file or image"| deploy
    compare --> equal
    equal -->|"no"| failed
    equal -->|"yes"| level
    level -->|"no"| passed
    level -->|"yes"| deploy
    deploy --> ready
    ready -->|"no"| failed
    ready -->|"yes"| smoke
    smoke -->|"no"| failed
    smoke -->|"yes"| migrates
    migrates -->|"no"| passed
    migrates -->|"yes, chart only"| steps
    steps --> held
    held -->|"no"| failed
    held -->|"yes"| passed
```

- RCP-8: Each side MUST be compared on its own fresh kind cluster. Every
  namespace either side names MUST exist before the dry run, and the
  target namespace MUST be the context's namespace.

  A dry run merges with objects that already exist, which can hide a
  missing field on both sides. `kubectl apply -n` rejects objects that name
  another namespace, such as cert-manager's leader election Roles in
  `kube-system`, so the namespace is set in the context instead.

  - Test: `check/tests/test_compare.py`; CI `check` job
  - Since: #2

- RCP-9: Normalization MUST drop exactly these fields and nothing else:
  `uid`, `resourceVersion`, `creationTimestamp`, `managedFields`,
  `generation`, `status`, the annotation
  `kubectl.kubernetes.io/last-applied-configuration`, labels and
  annotations whose key starts with `helm.sh/` or `meta.helm.sh/`, the labels
  `app.kubernetes.io/managed-by` and `app.kubernetes.io/version`, the labels
  that only identify an object (`app`, `name`, `app.kubernetes.io/name`,
  `app.kubernetes.io/instance`, `app.kubernetes.io/component`,
  `app.kubernetes.io/part-of`, `chart`, `release`, `heritage`, `component`),
  the labels the API server adds to the pod template of a Job
  (`controller-uid`, `batch.kubernetes.io/controller-uid`, `job-name`,
  `batch.kubernetes.io/job-name`), also on a Job whose labels equal its
  template's, and image digests on the recipe side, those in environment
  variables and in a custom resource's `spec.image` included.
  Secrets the chart generates are compared by key.

  A custom resource such as Prometheus Operator's Prometheus names the image
  its operator runs in `spec.image`. A recipe pins it by digest (RCP-6),
  while a chart usually writes the tag only. The same holds for an operator
  that gets the images it starts in environment variables. Values that set the
  recipe's reference in the chart would hide a new tag of the chart.

  Keeping the identifying labels would force a recipe to copy the chart's
  label scheme. What selects on them is checked by RCP-10 instead. Every
  other label and annotation stays, because ingress controllers, meshes
  and monitoring read them.

  Strimzi's chart puts `chart`, `release` and `heritage` on every object,
  set from the chart's name and version, the release name and `Helm`, as
  charts scaffolded by older versions of `helm create` do. Its
  `component` label names the template, such as `deployment` or
  `service-account`, like `app.kubernetes.io/component`. The `kubernetes`
  generator renders only the `name` label on ServiceAccounts and
  ConfigMaps, so a recipe cannot carry these labels, and `heritage: Helm`
  would name a manager that does not manage the object.

  When it creates a Job, also in a dry run, the API server sets the
  `controller-uid` labels of the pod template to the Job's UID, which
  differs on each side, and selects on `batch.kubernetes.io/controller-uid`.
  That selector difference is of the class Selector scheme (RCP-12). A Job
  without labels of its own gets those of its pod template, the generated
  ones included, while the `kubernetes` generator always labels a Job.
  The labels of a Job that differ from its template's are its own and
  stay, also a `job-name` the chart sets. A chart that adds a Job, such as one that creates an admin through
  `extraDeploy`, would otherwise never compare equal. The `job-name` labels
  name the Job, which the pairing already compares. A Job with
  `manualSelector: true` gets none of these labels, but the `kubernetes`
  generator has no key for it, and Kubernetes advises against it.

  - Test: `check/tests/test_compare.py`; CI `check` job
  - Since: #2; `chart`, `release`, `heritage`, `component`: #29; the
    labels of a Job: #127; a custom resource's `spec.image`: #220;
    environment variables: this change

- RCP-600: `check` MUST treat `spec.template` and
  `spec.jobTemplate.spec.template` as a pod template only when it is a
  mapping.

  A custom resource can hold something else there. The `Database` of
  CloudNativePG has the name of a database template, a string, and
  `check` ended with `AttributeError` on it.

  - Test: `check/tests/test_compare.py` (`test_string_template_is_kept`),
    `check/tests/test_lint.py` (`test_string_template_is_no_pod_template`)
  - Since: this change

- RCP-10: Every selector on both sides MUST select the same objects, judged
  on the labels before normalization: a workload's selector its own pods, a
  Service's endpoints the pods of the same workload, and a NetworkPolicy,
  PodDisruptionBudget or ServiceMonitor the same pods or Services as on the
  chart side.

  - Test: `check/tests/test_compare.py`; CI `check` job
  - Since: #2

- RCP-11: RBAC MUST be compared by what it grants. `check` collects every
  subject a binding on either side names and diffs
  `kubectl auth can-i --list` for each one, in every namespace either side
  binds a Role in, with sorted verbs. ClusterRoles that aggregate into the
  built-in roles are covered by a test user bound to `view`, `edit` and
  `admin`.

  A group is listed as a test user in that group. `check` lists only once
  the built-in roles carry the rules aggregated into them. Labels that
  aggregate into roles kind does not have, such as OpenShift's
  `cluster-reader`, are reported as not tested.

  RBAC object names do not take part in the comparison. The `kubernetes`
  generator rejects `:` in names, so a recipe renames objects like
  `cert-manager-controller-approve:cert-manager-io` and lists the renames
  in its README.

  A RoleBinding without a namespace binds in the target namespace, where
  RCP-8 applies it. `helm template` leaves the namespace of an object out
  when the chart's template does, as the Keycloak Operator's chart does for
  its RoleBinding to `view`.

  - Test: `check/tests/test_compare.py`; `check/tests/test_check.py`
    (`Aggregation`); CI `check` job
  - Since: #2; RoleBinding without a namespace: #24

- RCP-12: After normalization the object diff MUST be empty, except for
  differences of the classes below. `check` reports each remaining
  difference with its class.

  | Class | Example | Why it is accepted |
  |---|---|---|
  | Selector scheme | the generator selects on `name`, the chart on `app.kubernetes.io/*` | RCP-10 proves the same selection |
  | Explicit default | pod `automountServiceAccountToken: true` where the chart leaves it unset, or `false` where its ServiceAccount sets `false`, a container's empty `securityContext` or `lifecycle`, a Certificate's `privateKey.rotationPolicy: Always` | same value as the ServiceAccount's, every field unset as on the other side, or cert-manager's default since 1.18 |
  | Port by name | `targetPort: http-metrics` against `9402` | resolves to the same container port |
  | Derived name | container named after the component, webhook configuration `<ns>-<component>`, sorted container ports | names the generator derives, no change in behaviour |
  | Referenced Secret | a Secret only in the recipe that a pod of the chart side reads through a `secretKeyRef` | the chart reads a Secret that the user creates, RCP-243 |

  The two cert-manager runs ended with exactly these differences. A class
  is added here only with the run that needs it.

  `check` accepts a difference only where its class holds: a selector
  difference where RCP-10 found the same selection, `true` where the other
  side is unset and the pod's ServiceAccount does not disable the token,
  `false` where the other side is unset and that ServiceAccount does,
  `{}` as a container's `securityContext` or `lifecycle` where the other
  side has none,
  `Always` as a cert-manager Certificate's `privateKey.rotationPolicy`
  where the other side leaves it unset, a port name that resolves to the other side's number in the selected pods
  or the same pod, a first container named after its workload, container
  ports that are the same set sorted by name, and a webhook configuration
  named `<namespace>-...` with the same webhooks. A Secret only in the
  recipe is accepted only as RCP-243 describes.

  The `kubernetes` generator renders `securityContext: {}` on a container
  that sets no `security_context`. The Keycloak Operator's chart sets none.

  The redis-ha chart, a subchart of oauth2-proxy 10.7.1, renders
  `lifecycle: {}` on its container `sentinel`, and the generator writes
  `lifecycle` only when it is not empty. The API server keeps the empty
  object. On kind with Kubernetes 1.37.0, a Pod and a StatefulSet applied
  with `lifecycle: {}` on one container read back `{}` there, in a
  server-side dry run and once stored, and no `lifecycle` on the container
  that had none. An empty `lifecycle` sets no handler, so the container
  runs as one without it. `kadet-convert` meets this difference
  (CNV-5 in [converter.md](converter.md)).

  The `certmanager` generator 1.1.0 renders `privateKey.rotationPolicy:
  Always` on every Certificate, and the RabbitMQ Cluster Operator's
  manifest sets no `privateKey`. cert-manager 1.18 made `Always` the
  default behind the feature gate `DefaultPrivateKeyRotationPolicyAlways`,
  which is on by default, and its release notes announce the gate as GA
  for 1.19. A recipe whose report shows this difference therefore requires
  cert-manager 1.18 or later with that gate on, and its README says so.

  - Test: `check/tests/test_compare.py`; CI `check` job
  - Since: #2; empty `securityContext`: #24; `rotationPolicy`: #30; Referenced Secret: #103; a pod's `false`: #116; empty `lifecycle`: #139

DEC-166: `check` accepts a Secret that only the recipe renders when pods
of the chart side read it by name (Referenced Secret, RCP-243). A chart
often takes credentials from a Secret that the user creates next to it,
through an `existingSecret` value or through extra environment variables
with a `secretKeyRef`. The chart renders no object for that Secret, and
the recipe, which takes the credentials as parameters, renders it. Until
this change a recipe could do this only where the chart could render the
same Secret itself from `tests/values.yaml`, as gitea does through
`extraDeploy` (DEC-38) and open-webui through `extraResources`.
stirling-pdf-chart 4.0.0 has no such value. Taking the credentials as
plain environment values was considered. A ref of the target would then
end up in the Deployment, which DEC-38 rejects. Requiring the chart to
render the Secret, through a change upstream, was considered as well. It
would hold the recipe back until the project releases the change. The
class checks the names and keys that the chart side reads, not the values,
as Secrets are compared by key (RCP-9).

- RCP-243: `check` MUST accept a Secret only in the recipe when a pod of
  the chart side in the Secret's namespace reads it by name, through
  `env[].valueFrom.secretKeyRef`, `envFrom[].secretRef` or a `secret`
  volume of a container or init container, and the Secret has exactly the
  keys those pods read. `envFrom` and a `secret` volume without `items`
  read every key. `check` MUST report each such Secret with the class
  Referenced Secret, and MUST fail on any other object only in the recipe.

  A reference on the recipe side alone does not count, because the recipe
  could otherwise add any Secret by reading it itself. A key that the
  chart side does not read is an extra value no source asked for, and a
  key it reads that the Secret lacks would stop the pod.

  - Test: `check/tests/test_compare.py` (`ReferencedSecret`); CI `check`
    job, report line `difference: Referenced Secret`
  - Since: #103

- AC-146 (RCP-243): `check/tests/test_compare.py` accepts a Secret that
  the chart side reads through `secretKeyRef`, `envFrom` and a `secret`
  volume with exactly its keys, and denies an unreferenced Secret, an
  extra key, a missing key, a reference on the recipe side only, a Secret
  in another namespace and an object of another kind. CI `check` passes
  for every recipe with the same verdict as before.

## Given outputs

- RCP-34: `check <name> --level renders` MUST accept the compiled output of
  the recipe and the rendered chart, or the release manifest, as input, and
  then run neither Kapitan nor helm. For a compose source or a designed
  recipe it MUST take the compiled output alone.

  The registry gate compiles and renders in its gVisor sandbox and gives
  `check` only the two outputs (DEC-21 there), so a chart that attacks
  `helm template` (OQ-7) or a generator stays inside the sandbox. In this
  repository's CI `check` keeps compiling and rendering itself.

  The gate runs the pinned `check` release (RCP-22) as:

  ```sh
  uv run --locked --project check check/check.py <recipes>/<name> \
    --level renders --compiled <out> --rendered <file>
  ```

  `<recipes>` holds the recipe's directory at the recipe's commit, and next
  to it the directory of each recipe it includes (RCP-49) and of each
  prerequisite (RCP-55), as in this repository. `check` reads their
  READMEs, class files and `tests/target.yml` there.

  `<out>` is a Kapitan output path. It holds `compiled/<recipe>/` for the
  recipe and for each of those recipes. Each is the compile of that
  recipe's own `tests/target.yml`, whose `kapitan.vars.target` is the
  recipe's name. `check` fails when one is missing.

  `<file>` is the unfiltered output of
  `helm template <name> <chart> -n <namespace> -f tests/values.yaml --include-crds`,
  with the flag of RCP-577 and the release name and namespace of RCP-23, or
  the release manifest as downloaded. `check` leaves out the hooks itself
  (RCP-25).

  `check` rejects the flags at another level, `--compiled` alone for a
  chart or a release manifest, and `--rendered` for a compose source or a
  designed recipe, which have nothing to render. With the flags `check`
  pulls no generator, chart, manifest or compose file and does not compile
  with Kapitan `next` (RCP-24). The generator attestations (RCP-27) and
  the digest of the chart, manifest or compose file (RCP-23) are then the
  gate's to verify (REC-6, REC-7 there), and the report says the outputs
  were given. Linting the output, the comparison and the proof on kind run
  as without the flags.

  - Test: `check/tests/test_check.py`; the registry's `gate-selftest`
  - Since: #41; compose sources and designed recipes: #45

## Verification

- AC-2 (RCP-8 to RCP-12): `check`'s tests run the comparison on fixtures
  that differ by a dropped label, an unchanged selector that no longer
  matches, a lost RoleBinding to a group, a Job from two dry runs, and an
  accepted difference of each class, and fail or pass accordingly.

- AC-24 (RCP-34, RCP-38, RCP-44): `check`'s tests run miniflux and mysql
  at `renders` on a given compiled output: lint fails on an RBAC object,
  otherwise the apply of RCP-26 runs on one cluster and nothing is
  compared, and `--rendered` is rejected. `check miniflux --level renders`
  and `check mysql --level renders` pass.
