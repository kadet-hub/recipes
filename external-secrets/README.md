# external-secrets

The External Secrets Operator 3.0.0 with its validating webhook, its cert
controller and their RBAC, and optionally the CRDs, rendered by the
kadet-hub `kubernetes` generator 1.18.0 from the project's Helm chart
`external-secrets` 3.0.0.

Source: `oci://ghcr.io/external-secrets/charts/external-secrets:3.0.0@sha256:5dd124b65ae97d5196aab684427b79ee55d513036839d7e44a940d95c3ef3f86`

Level: `deploys`

The operator, its chart and its CRDs are Apache-2.0. The image is built for
amd64, arm64, ppc64le and s390x. The project supports only its newest minor
release and lists Kubernetes 1.37 for 3.0. The webhook's `preStop` sleep
needs Kubernetes 1.30 or later.

The operator runs once per cluster and watches every namespace, so install
it in a target of its own. It can read and write every Secret in the
cluster.

## Include

```yaml
classes:
  - recipes.external-secrets
  - recipes.external-secrets.crds   # the chart's installCRDs
parameters:
  namespace: external-secrets
  kapitan:
    vars:
      target: external-secrets
```

`crds.yml` copies the 25 CRDs of the release from `config/crds/bases` of
external-secrets/external-secrets at `v3.0.0`, one file each. Their SHA-256
are in `crds.yml`. Some are too large for a client-side `kubectl apply`, so
apply them with `--server-side`.

## Required parameters

No parameter has to be set.

## Stores and secrets

The recipe renders no SecretStore, ClusterSecretStore, ExternalSecret or
PushSecret. The kadet-hub
[`external-secrets` generator](https://kadet-hub.org/generators/external-secrets/)
renders stores, ExternalSecrets, PushSecrets and Password generators in the
targets that need them. PushSecret and Password need its 1.1.0 or later.

## Settings

| Chart value | Inventory |
|---|---|
| `namespace` (release namespace) | `namespace` |
| `image.tag` of all three Deployments | `applications.external-secrets.component_defaults.image`, tag and digest |
| `log.level` of all three Deployments | `applications.external-secrets.log_level` |
| `concurrent` | `components.external-secrets.args.concurrent` |
| `extraArgs` | `components.<component>.args.<key>` |
| `replicaCount` with `leaderElect` | `components.external-secrets.replicas` with `components.external-secrets.args.enable-leader-election: --enable-leader-election=true` |
| `webhook.replicaCount` | `components.external-secrets-webhook.replicas` |
| `webhook.lifecycle`, `webhook.terminationGracePeriodSeconds` | `components.external-secrets-webhook.lifecycle`, `.grace_period` |
| `resources`, `webhook.resources`, `certController.resources` | `components.<component>.resources` |
| `nodeSelector`, `tolerations`, `affinity` | `components.<component>.node_selector`, `.tolerations`, `.affinity` |
| `podAnnotations` | `components.<component>.pod_annotations` |

The components are `external-secrets`, `external-secrets-webhook` and
`external-secrets-cert-controller`. `args` is a mapping and renders in the
recipe's key order, with new keys after them. Any other list set in the
target is appended to the recipe's list.

The cert controller writes its CA only into the webhook configurations
`secretstore-validate` and `externalsecret-validate` with the label
`external-secrets.io/component: webhook`. Do not rename them or drop the
label. Until it has written the CA, the API server rejects every SecretStore,
ClusterSecretStore and ExternalSecret.

The Secret `external-secrets-webhook` is rendered without data, as by the
chart. The cert controller fills it.

## Roles for users

`external-secrets-view` is aggregated into `view`, `edit` and `admin`,
and `external-secrets-edit` into `edit` and `admin`. A user with `edit`
in a namespace reads every kind there and writes ExternalSecrets and
PushSecrets.

`external-secrets-platform-admin` writes SecretStores, ClusterSecretStores,
ClusterExternalSecrets, ClusterPushSecrets and the generators, and patches
and deletes GeneratorStates. It is bound to no one. Bind it only to
administrators: a store or a generator has the controller connect to an
endpoint its author chooses, with some providers under the controller's own
identity.

## Upgrading from 2.x

This is a major version of the recipe. A target compiles unchanged, but
the upgrade takes permissions from `edit` and `admin` and can need the
stored objects migrated, which RCP-31 counts as major.

The operator's
[migration guide](https://github.com/external-secrets/external-secrets/blob/v3.0.0/docs/guides/migration-3.0.md)
has the commands for both checks. Run them on 2.x.

1. The CRDs of ExternalSecret, ClusterExternalSecret, SecretStore and
   ClusterSecretStore have only the version `v1`. If
   `status.storedVersions` of one of them names `v1beta1`, the API server
   rejects the new CRD. Rewrite the stored objects and patch the status as
   the guide describes. Do not delete the CRD.
2. Users, pipelines and GitOps tools that write stores or generators through
   `edit` or `admin` are denied after the upgrade, deletes included. Create
   their stores and generators for them, or bind them to
   `external-secrets-platform-admin` once it exists.
3. Apply the recipe. The controller removes the finalizers that 2.x set on
   namespaces and ClusterExternalSecrets.

On kind the recipe was applied with `kubectl apply --server-side
--force-conflicts` over its 2.15.0 version, on a cluster whose
`storedVersions` named only `v1`. Steps 1 and 2 are not tested.

## Left out

The chart renders no hooks and no test pods. Its subchart
`bitwarden-sdk-server`, which only the Bitwarden Secrets Manager provider
needs, is off by default and not part of the recipe. The same holds for the
ServiceMonitors, NetworkPolicies, PodDisruptionBudgets and the Grafana
dashboard.

## Proof

`check external-secrets --level deploys` with `tests/values.yaml` and
`tests/target.yml`, on kind for each Kubernetes minor CI tests. The objects differ only in these classes:

- Selector scheme: the Deployments and the Service select on `name`, the
  chart on `app.kubernetes.io/name` and `app.kubernetes.io/instance`.
- Explicit default: the ServiceAccounts set
  `automountServiceAccountToken: true`, as the chart's pods do.
- Derived name: the containers of the webhook and the cert controller are
  named after their Deployments, the chart's `webhook` and
  `cert-controller`, and container ports are sorted by name.

Both ServiceAccounts with roles and users bound to `view`, `edit` and
`admin` have the same permissions. The recipe splits some of the chart's
rules, which grants the same. `external-secrets-platform-admin` is bound to
no one, so `check` does not compare it.

No role aggregated into `view`, `edit` or `admin` covers
ClusterExternalSecrets, in the chart 2.15.0 as in 3.0.0. Only the
controller and `external-secrets-platform-admin` have them. Adding the kind
to `external-secrets-view` or `external-secrets-edit` would give users
bound to `view`, `edit` or `admin` more than the chart does, and `check`
would report that as a difference.

The image is pinned to the digest of its index for four platforms, as
`skopeo` printed it on 2026-12-24:

```
$ skopeo inspect --format '{{.Name}} {{.Digest}}' docker://ghcr.io/external-secrets/external-secrets:v3.0.0
ghcr.io/external-secrets/external-secrets sha256:2400b8eb28f4e58ddfba772facbe46bb8cffd0dae3c8d66a75bfe8744d1c2069
$ skopeo inspect --raw docker://ghcr.io/external-secrets/external-secrets:v3.0.0
mediaType: application/vnd.oci.image.index.v1+json
  linux/ppc64le sha256:363d53eb5e08a14d8ce90a8e665b57992921def7433371509a426a7105501ddc
  linux/arm64 sha256:3afdaa3213dad1a0901b8cfb6b5f66275d523c7e089cce39677e7bd2c04ff8d2
  linux/s390x sha256:90160f0bc33fdb8112a0b8e365bb79d1f648641a2e79c951eec477e73ccecd65
  linux/amd64 sha256:a73bf849e56bf78b311ebea093a1730fda3eab5691336240c314a7969b9fabcf
```

`tests/smoke` creates a SecretStore of the operator's test provider `fake`
and has each webhook configuration deny an invalid object. A password that
the operator generates as hex goes through a PushSecret into the store and
comes back through an ExternalSecret with the same value. No real store is
part of the proof.

## Replacing a Helm release

Not tested. A release named `external-secrets` in `external-secrets` has
the same object names.

1. Delete the Deployments `external-secrets`, `external-secrets-webhook` and
   `external-secrets-cert-controller` with `--cascade=orphan`, because their
   selectors change.
2. Delete the release's Helm secrets `sh.helm.release.v1.external-secrets.*`.
   Do not run `helm uninstall`: it deletes the CRDs and with them every
   store and ExternalSecret.
3. Apply the recipe with `kubectl apply --server-side --force-conflicts`.
4. Once the recipe's pods are ready, delete the orphaned ReplicaSets.
