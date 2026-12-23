# cert-manager

The cert-manager controller, cainjector and webhook with their RBAC, and
optionally the CRDs, rendered by the kadet-hub `kubernetes` generator 1.18.0.

Derived from the cert-manager Helm chart v1.21.2:

Source: `oci://quay.io/jetstack/charts/cert-manager:v1.21.2@sha256:634dce9c13b56677a2c05e2ab76c312d0be2664022d5dd05815da67e1fd5f610`

Level: `migrates`

## Include

```yaml
classes:
  - recipes.cert-manager
  - recipes.cert-manager.crds   # the chart's crds.enabled
parameters:
  namespace: cert-manager
  kapitan:
    vars:
      target: cert-manager
```

`crds.yml` copies `vendor/cert-manager.crds.yaml` from the cert-manager
release v1.21.2, SHA-256
`262fef78478492cd35b73a1b227106b7802f9c056361d1f561d04b32d751337f`.

## Required parameters

No parameter has to be set.

## Settings

| Chart value | Inventory |
|---|---|
| `namespace` (release namespace) | `namespace` |
| `image.tag` of all images | the `image` lines and `components.cert-manager.args.acme-http01-solver-image`, tag and digest each |
| `global.logLevel` | `applications.cert-manager.log_level` |
| `global.leaderElection.namespace` | `applications.cert-manager.leader_election_namespace` |
| `replicaCount`, `webhook.replicaCount`, `cainjector.replicaCount` | `components.cert-manager.replicas`, `components.cert-manager-webhook.replicas`, `components.cert-manager-cainjector.replicas` |
| `resources` | `components.<component>.resources` |
| `nodeSelector` | `applications.cert-manager.component_defaults.node_selector` |
| `tolerations`, `affinity` | `components.<component>.tolerations`, `components.<component>.affinity` |
| `podAnnotations` | `applications.cert-manager.component_defaults.pod_annotations` |
| `extraArgs` | `components.<component>.args.<key>`, a new key for an extra argument or a recipe key such as `verbosity` to replace one |
| `webhook.timeoutSeconds` | `timeoutSeconds` in `components.cert-manager-webhook.webhooks` and `validating_webhooks` |

`args` is a mapping and renders in the recipe's key order, with new keys
after them. A string value is one argument, a list several, and `~` drops
the entry, for example `components.cert-manager.args.verbosity: --v=4`.

Any other list set in the target is appended to the recipe's list. To
replace one, set the key to `~` in a class included after the recipe and the
new list in the target.

## Left out

The chart's `startupapicheck` hook runs only inside `helm install`, where it
waits until the webhook answers. `tests/smoke` checks the same on the
installed recipe. These hook objects are not rendered:
`Job/cert-manager-startupapicheck`,
`ServiceAccount/cert-manager-startupapicheck`,
`Role/cert-manager-startupapicheck:create-cert` and
`RoleBinding/cert-manager-startupapicheck:create-cert`.

## Renamed RBAC objects

The generator rejects `:` in names. Each role keeps its own entry and its
binding.

| Chart | Recipe |
|---|---|
| `cert-manager:leaderelection` | `cert-manager-leaderelection` |
| `cert-manager-cainjector:leaderelection` | `cert-manager-cainjector-leaderelection` |
| `cert-manager-controller-approve:cert-manager-io` | `cert-manager-controller-approve-cert-manager-io` |
| `cert-manager-webhook:subjectaccessreviews` | `cert-manager-webhook-subjectaccessreviews` |
| `cert-manager-webhook:dynamic-serving` | `cert-manager-webhook-dynamic-serving` |

## Proof

`check cert-manager --level migrates` with `tests/values.yaml`
(`crds.enabled: true`) and `tests/target.yml`, on kind for each Kubernetes
minor CI tests. The objects outside RBAC differ only in these classes:

- Selector scheme: the Deployments and Services select on `name`, the chart
  on `app.kubernetes.io/name`, `instance` and `component`.
- Explicit default: the pods set `automountServiceAccountToken: true`.
- Port by name: the controller's and the cainjector's Service target
  `http-metrics`, the chart's `9402`.
- Derived name: the controller's container is named `cert-manager`, the
  webhook configurations `cert-manager-cert-manager-webhook`, and container
  ports are sorted by name.

All ServiceAccounts and users bound to `view`, `edit` and `admin` have the
same permissions. `aggregate-to-cluster-reader` targets an OpenShift role and
is not tested. `tests/smoke` has a self-signed ClusterIssuer issue a
Certificate.

## Replacing a Helm release

`check cert-manager --level migrates` runs these steps on kind against a
release that helm 4.3.1 installed from the chart with `tests/values.yaml`,
while `tests/smoke` runs in a loop. helm 4 installs with server-side apply,
which step 5 relies on. A release that Helm 3 installed keeps the chart's
labels after step 5, which is not tested.

1. Delete the release's Helm secrets `sh.helm.release.v1.cert-manager.*`.
2. Delete the Deployments `cert-manager`, `cert-manager-cainjector` and
   `cert-manager-webhook` with `--cascade=orphan`, because their selectors
   change.
3. Apply the recipe without its three Services with
   `kubectl apply --server-side --force-conflicts`, and wait for the
   rollout of the three Deployments. For this apply, set
   `webhooks[0].clientConfig.caBundle` in both webhook configurations
   `cert-manager-cert-manager-webhook` to the value the chart's
   `cert-manager-webhook` has:
   `kubectl get validatingwebhookconfiguration cert-manager-webhook -o jsonpath='{.webhooks[0].clientConfig.caBundle}'`.
   Without it, requests for cert-manager resources fail until cainjector
   has set the value. Later applies do not need it.
4. Apply the Services `cert-manager`, `cert-manager-cainjector` and
   `cert-manager-webhook` the same way.
5. Apply every object of the recipe and every object step 7 keeps, such
   as the CRDs, once more with only its `apiVersion`, `kind`, name and
   namespace, with
   `kubectl apply --server-side --field-manager helm`. This removes the
   fields only the chart set, such as `app.kubernetes.io/managed-by: Helm`.
6. Wait 10 seconds, then delete the orphaned ReplicaSets of the three
   Deployments.
7. Delete the webhook configurations `cert-manager-webhook` and the RBAC
   objects listed under Renamed RBAC objects by their chart names.
