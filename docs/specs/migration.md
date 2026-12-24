# Migration

Covers: the steps that replace a running Helm release with a recipe, the level `migrates`, and `cert-manager`, which proves them.

Named here, defined in other files:

- [ci.md](ci.md): RCP-13
- [proof.md](proof.md): RCP-12
- [sources.md](sources.md): RCP-591

Replacing a running Helm release cannot be a plain `kubectl apply`:
`Deployment.spec.selector` is immutable, objects the recipe names
differently stay behind, and Helm still owns the objects. The recipe's
README documents these steps, and the `migrates` level runs them on a kind
cluster where helm installed the chart with `tests/values.yaml`.

CI checks `valkey` at `deploys` and skips the Helm migration. The manual
[Valkey procedure](../../valkey/README.md#replacing-a-helm-release) stops
the chart's pod first so only one server writes to the claim at a time.

1. Delete the release's Helm secrets (`sh.helm.release.v1.<release>.*`), so
   Helm forgets the release without deleting its objects.
2. Delete each Deployment whose selector changed with `--cascade=orphan`,
   so its pods keep serving.
3. Apply the recipe without its Services with
   `kubectl apply --server-side --force-conflicts`, and wait for the
   rollout of its workloads. In a webhook configuration under a new name,
   each webhook carries the `caBundle` of the chart's webhook of the same
   name (RCP-595).
4. Apply the recipe's Services the same way.
5. Apply every object of the recipe and every object step 7 keeps once
   more with only its `apiVersion`, `kind`, name and namespace, as the
   field manager `helm`.
6. Wait 10 seconds, then delete the ReplicaSets that the Deployments of
   step 2 left behind.
7. Delete the objects the chart rendered under a name the recipe does not
   use, from the list `check` prints.

A Service selects the recipe's pods from the moment it is applied, and the
chart's pods leave it then. Step 4 therefore comes after the recipe's pods
are ready. `spec.selector` of a Service is an atomic map for server-side
apply, so `--force-conflicts` replaces it whole.

helm 4.3.1 installs with server-side apply as the field manager `helm`. The
applies of steps 3 and 4 take over the fields the recipe sets. The fields
only the chart sets, such as its labels and its `meta.helm.sh/`
annotations, stay with `helm`. In step 5 `helm` applies the objects without
them, which removes them. On an object the release does not own, the step
changes nothing.

Helm 3.17.0 installs with the operation `Update` under the same manager
name. After step 5, a ServiceAccount it installed kept every chart label. A
release that Helm 3 installed is therefore not covered by these steps.

The wait of step 6 is for kube-proxy. The Service's EndpointSlices drop the
chart's pods at once, but a node sends new connections to them until
kube-proxy has rewritten its rules. Those connections are refused once the
pods are gone. On kind, kube-proxy runs in `iptables` mode with
`minSyncPeriod: 1s`, and its rules dropped the chart's webhook pod 1.2 to
1.4 seconds after step 4 began. A cluster with more nodes can take longer,
which `check` does not measure.

Step 7 deletes no CustomResourceDefinition, Namespace or
PersistentVolumeClaim, because their deletion takes data with it. `check`
prints such an object as kept. A release manifest is installed without
helm, so a recipe from one has no level `migrates`.

`check` runs `tests/smoke` in a loop from step 1 to the end of step 7, one
run after the other. A failed step ends the proof at once, without waiting
for the run in flight. A smoke test of a recipe at `migrates` therefore
exercises the application again on every run. cert-manager's deletes its
Certificate and Secret first, so each run is a new issuance.

The proof at `migrates` runs the steps against the cluster while the smoke test repeats:

```mermaid
sequenceDiagram
    accTitle: The proof at the level migrates
    accDescr: check installs the chart with helm, runs the smoke test before, during and after the seven steps, and then looks for objects that still carry Helm's label. A failed step, which ends the proof at once, is left out.
    participant check
    participant smoke as tests/smoke
    participant cluster as kind cluster
    Note over check: print what steps 2 and 7 delete and keep
    check->>cluster: install the chart with helm
    check->>smoke: run once, must pass
    par Smoke test
        loop From step 1 to the end of step 7
            smoke->>cluster: exercise the application, must pass
        end
    and Steps
        check->>cluster: 1. delete the release's Helm secrets
        check->>cluster: 2. delete Deployments with a changed selector
        check->>cluster: 3. apply the recipe without its Services
        cluster-->>check: rollouts done
        check->>cluster: 4. apply the Services
        check->>cluster: 5. apply as field manager helm
        Note over check,cluster: 10 seconds for kube-proxy
        check->>cluster: 6. delete the ReplicaSets of step 2
        check->>cluster: 7. delete the chart's leftovers
    end
    check->>smoke: run once, must pass
    check->>cluster: list objects labelled managed-by Helm
    cluster-->>check: none, or the proof fails
```

DEC-348: The steps apply the Services only after the rollout, release
Helm's fields with an apply as `helm`, and delete the chart's pods 10
seconds after the Services switched. The first proposal applied the recipe
in one step, deleted the orphaned ReplicaSets once the recipe's pods were
ready, and released nothing.

Both were measured on one-node kind v0.33.0 clusters with cert-manager
v1.21.2, installed with helm 4.3.1 and `tests/values.yaml`. Three probes
ran from 5 seconds before step 1 until 30 seconds after step 7. The
control-plane node, where kube-apiserver runs, opened a new TLS connection
to the ClusterIP of `cert-manager-webhook` about every 0.3 seconds. About
every 0.7 seconds, a server-side dry run created a Certificate and a
CertificateRequest, which both webhooks admit. `tests/smoke` ran in a loop
as above.

| Steps | Kubernetes | New connections refused | Dry runs failed | Smoke runs failed | Objects labelled `managed-by: Helm` after |
|---|---|---|---|---|---|
| First proposal | 1.37.0 | 16 of 130, from 1.5 to 6.4 s after the apply | 0 of 57 | 0 of 30 | 37 |
| First proposal | 1.35.8 | 18 of 134, from 1.6 to 7.1 s after the apply | 0 of 62 | 0 of 22 | 37 |
| Steps above, without the wait | 1.37.0 | 1 of 154, 1.0 s after step 4 began | 1 of 71 | 1 of 29 | 0 |
| Steps above, without the wait | 1.37.0 | 1 of 156, 1.4 s after step 4 began | 0 of 72 | 0 of 40 | 0 |
| Steps above | 1.37.0 | 0 of 185 | 0 of 86 | 0 of 34 | 0 |
| Steps above | 1.37.0 | 0 of 188 | 0 of 86 | 0 of 51 | 0 |
| Steps above | 1.35.8 | 0 of 186 | 0 of 87 | 0 of 64 | 0 |

With the first proposal, the recipe's webhook pod became ready about 5
seconds after the apply, as the `initialDelaySeconds: 5` of its readiness
probe allows. New connections were refused in that time. The dry runs and
the smoke test still passed, because kube-apiserver kept using its open
connection to the chart's webhook pod, which the orphaned ReplicaSet kept
running. A request that kube-apiserver had sent on a new connection in that
time would have been refused like the node's. The 37 objects were the 6
CRDs, 11 ClusterRoles, 8 ClusterRoleBindings, 3 ServiceAccounts and 3
Services, and the 3 Endpoints and 3 EndpointSlices to which Kubernetes
copies a Service's labels.

Without the wait, the chart's pods went while the node still sent new
connections to them. In the first of those two runs, a dry run and a smoke
run failed as well. The dry run failed with `InternalError` from
kube-apiserver, and the log cut its message off.

With the steps above, cert-manager's webhook stayed available, which
answers the question the first proposal left open.

The recipe's webhook configurations are new objects (Derived name, RCP-12).
Before check 0.26.2, step 3 created them without `caBundle`, and cainjector
set it 9 to 26 ms later. kube-apiserver calls the chart's and the recipe's
configurations, and without `caBundle` it cannot verify the webhook's
certificate. A request for a cert-manager resource in that window failed,
because the webhooks' `failurePolicy` is `Fail`. No probe above hit the
window, but CI did. Between 2026-12-14 and 2026-12-22, 5 of 93 cert-manager
jobs failed in it.

- RCP-595: A webhook that step 3 creates MUST have a `caBundle` from its
  first version on, when the webhook of the same name in the chart's
  configuration of the same kind has one.

  Both configurations call the same webhook, whose CA stays in the Secret
  `cert-manager-webhook-ca`. On kind with Kubernetes 1.36.4, a watch saw no
  version without `caBundle` when it was copied, and 2 of 4 without the
  copy. cainjector then applies the same value and owns the field too, so
  a later apply of the recipe, which has no `caBundle`, keeps it.

  - Test: `check/tests/test_check.py` (`Migrate`); CI `check` job of
    cert-manager; manual: AC-542, for the steps in the README
  - Since: this change

Step 2 keeps the chart's pod running next to the recipe's. That does not
work for a Deployment whose ReadWriteOnce claim the recipe takes over. On the
same node both servers use the same files. On another node the recipe's pod
waits for the claim. With the steps above, both Jellyfin servers ran on one
claim on kind.

- RCP-606: Where the Deployments of the chart and the recipe mount the same
  ReadWriteOnce claim, the README's steps MUST delete the chart's with
  `--cascade=foreground` before they apply the recipe.

  `kubectl delete` then returns once the chart's pod is gone. The price is
  an outage until the recipe's pod is ready. `valkey` scales its Deployment
  to zero first, which has the same effect (RCP-591).

  - Test: manual: AC-545
  - Since: this change

`tests/smoke` in a loop passed the first proposal as well. A refused new
connection reaches it only when kube-apiserver has no open one. The
measurement above therefore shows that step 4 and the wait close the gap,
and `check/tests/test_check.py` keeps their order (AC-414). Removing
`app.kubernetes.io/managed-by` with `kubectl label` was considered for
step 5. It would also work for a release that Helm 3 installed, but it
leaves every other field only the chart set, such as `helm.sh/chart`, and
RCP-14a would still pass. Waiting for kube-proxy on a signal was
considered. kube-proxy reports no sync through the API, and reading a
node's rules works only on kind and for one proxy mode.

- RCP-14: A recipe at level `migrates` MUST pass `tests/smoke` before,
  during and after the steps above.

  During means that every run of the loop passes. `check` runs at least
  one.

  - Test: `check <name> --level migrates`, report lines `migrates: ...
    smoke`; `check/tests/test_check.py` (`Migrate`); CI `check` job of
    cert-manager
  - Since: #176

- RCP-14a: After the steps, no object in the cluster may carry the label
  `app.kubernetes.io/managed-by: Helm`.

  `check` lists every resource type the API server can list, in every
  namespace.

  - Test: `check <name> --level migrates`, report line
    `migrates: no object labelled app.kubernetes.io/managed-by: Helm`;
    `check/tests/test_check.py` (`Migrate`); CI `check` job of
    cert-manager
  - Since: #176

- RCP-14b: Before step 1, `check` MUST print the Deployments of step 2,
  the objects step 7 deletes and the objects it keeps.

  The README's steps for users refer to this list.

  - Test: `check/tests/test_check.py` (`MigrationPlan`, `Migrate`); CI
    `check` job, report lines `migrates: selector changed` and
    `migrates: leftover`
  - Since: #176

- AC-414 (RCP-14 to RCP-14b): `check/tests/test_check.py` runs the steps in
  their order against a fake cluster, prints the Deployment with a changed
  selector and the leftover, keeps a CRD and a claim, and fails on a failed
  smoke run during the steps and on an object labelled by Helm.

- AC-542 (RCP-595): On kind, install the chart of cert-manager with helm 4
  and follow the steps in `cert-manager/README.md` by hand, while server-side
  dry runs of a Certificate repeat. No dry run fails, and a watch shows no
  version of the recipe's webhook configurations without `caBundle`. Without
  the CA in step 3, the watch shows two such versions.

- AC-545 (RCP-606): On kind, install the chart with helm 4 and
  `tests/values.yaml`, netbox without that file's affinity. Write a file to
  each claim and follow the README's steps. Delete mattermost's Job, which
  only that file adds, before the recipe is applied. No pod mounts a claim
  after the Deployment is deleted, the chart's and the recipe's pod never run
  at the same time, the claims keep their UIDs and files, and `tests/smoke`
  passes.

## Verification

- AC-3 (RCP-13, RCP-14, RCP-14a): cert-manager v1.21.2 passes
  `check cert-manager --level migrates` in CI on each Kubernetes minor.

## Implementation inventory

| Value | Setting |
|---|---|
| First recipe | cert-manager, chart v1.21.2, level `migrates` |
| Migration (RCP-14) | helm of `.github/actions/tools`, 10 s from the Services to the ReplicaSets (`SERVICE_SWITCH_WAIT`), leftovers kept: CustomResourceDefinition, Namespace, PersistentVolumeClaim (`KEPT_KINDS`) |
