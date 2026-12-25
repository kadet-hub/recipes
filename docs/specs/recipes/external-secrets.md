# External Secrets Operator

Covers: the recipe `external-secrets`.

For every recipe: [recipe-format.md](../recipe-format.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [distribution.md](../distribution.md): RCP-31
- [proof.md](../proof.md): RCP-12
- [recipe-format.md](../recipe-format.md): DEC-2

The External Secrets Operator keeps Kubernetes Secrets in step with an
external store such as OpenBao or a cloud secret manager. An ExternalSecret
names the values to read and the Secret to write, a SecretStore or
ClusterSecretStore says how to reach the store, and a PushSecret writes in
the other direction. `external-secrets` deploys the operator from the
project's chart `external-secrets` 3.0.0, published at
`oci://ghcr.io/external-secrets/charts/external-secrets`. Operator and chart
are Apache-2.0. 3.0.0 of 2026-12-18 was the newest release on 2026-12-24.
The project supports only its newest minor release, and its support table
lists Kubernetes 1.37 for 3.0.

3.0.0 is a major release of the operator. Its
[migration guide](https://github.com/external-secrets/external-secrets/blob/v3.0.0/docs/guides/migration-3.0.md)
names four changes, and the chart's defaults carry three of them into the
recipe.

The CRDs of ExternalSecret, ClusterExternalSecret, SecretStore and
ClusterSecretStore have only the version `v1`. 2.15.0 still listed
`v1beta1`, unserved. The API server rejects the new CRDs on a cluster whose
`status.storedVersions` names `v1beta1`, which a cluster first installed
before v0.16.0 does until its objects are rewritten.

The chart's role `external-secrets-edit`, aggregated into `edit` and
`admin`, writes only ExternalSecret and PushSecret. The writes on
SecretStore, ClusterSecretStore, ClusterPushSecret and the generators moved
to the new ClusterRole `external-secrets-platform-admin`, which also writes
ClusterExternalSecret and may patch and delete a GeneratorState. It is
neither aggregated nor bound. A store or a generator makes the controller
connect to an endpoint its author chooses, with some providers under the
controller's own identity, which is why the project no longer gives these
writes to every user with `edit`.

The controller sets no finalizers on namespaces and ClusterExternalSecrets
any more and removes those that 2.x set. Its ClusterRole keeps `patch` on
namespaces for that and loses `update`. The chart's controller role now
reads `stssessiontokens` in its rule for the other 17 generator kinds,
where 2.15.0 had a rule of its own, and `external-secrets-view` reads it
too.

The fourth change rejects `1.0` and `1.1` as the minimum TLS version. The
recipe passes no `--tls-min-version`, as the chart does by default.

Outside the guide, the webhook's pod now sleeps 10 seconds in a `preStop`
hook and has `terminationGracePeriodSeconds: 30`, so it serves until the
API server stops sending requests
([#7323](https://github.com/external-secrets/external-secrets/pull/7323)).
The `sleep` action needs Kubernetes 1.30, and the chart's `kubeVersion`
rose to that.

A target that includes the recipe compiles unchanged. The upgrade takes the
writes on stores and generators from `edit` and `admin`, and a cluster
whose `storedVersions` names `v1beta1` has to migrate its stored objects
before the API server accepts the CRDs. RCP-31 makes either of the two a
major version, so the release that follows the chart to 3.0.0 is a major
one. The README has the steps of the upgrade.

On 2026-12-24 the rendering at 3.0.0 was applied server-side over the
running recipe at 2.15.0 on kind 1.37.0. The API server took the four CRDs,
whose `storedVersions` was `["v1"]`. The controller removed the finalizer
that 2.15.0 had set on a namespace and on a ClusterExternalSecret and logged
both. An ExternalSecret from before the upgrade followed a changed value in
its store. A user bound to `edit` could create ExternalSecrets and
PushSecrets and no SecretStore, a user bound to
`external-secrets-platform-admin` could create SecretStores and no
ExternalSecret, and `tests/smoke` passed.

One image runs as three Deployments. `external-secrets` is the controller,
`external-secrets-webhook` serves the validating webhooks for the two store
kinds and for ExternalSecret, and `external-secrets-cert-controller` issues
the webhook's certificate from a CA of its own. The cert controller writes
CA and certificate into the Secret `external-secrets-webhook`, which the
chart renders empty, and the CA into the webhook configurations.

DEC-488: `external-secrets` renders the chart's defaults and no SecretStore,
ClusterSecretStore, ExternalSecret or PushSecret. Stores and their
credentials belong to the consumer, and the kadet-hub `external-secrets`
generator renders stores, ExternalSecrets, PushSecrets and Password
generators in the target that needs them.
The chart's subchart `bitwarden-sdk-server` is off by default and left out.
Issuing the webhook's certificate with cert-manager, the chart's
`webhook.certManager.enabled`, was considered. It would make `cert-manager`
a prerequisite for a certificate that the cert controller issues without it.

DEC-489: The webhook configurations keep the chart's names
`secretstore-validate` and `externalsecret-validate` and its label
`external-secrets.io/component: webhook`. The cert controller 3.0.0 reads
only configurations with this label
(`pkg/controllers/webhookconfig/webhookconfig.go`), and its ClusterRole may
update only these two names. The webhooks have `failurePolicy: Fail`, so
without the CA the API server rejects every SecretStore, ClusterSecretStore
and ExternalSecret. The component `external-secrets-webhook` renders both
configurations with `webhook_labels` and the mapping form of
`validating_webhooks`. The `kubernetes` generator has both keys from 1.17.0
on, so the recipe cannot run on an older pin.

DEC-490: The CRDs are the option `crds`, because the chart has the value
`installCRDs` for them (DEC-2). They are copied from `config/crds/bases` of
external-secrets/external-secrets at `v3.0.0`, one file per CRD. The files
below the chart's `templates/crds` hold Helm templating, and the project's
`deploy/crds/bundle.yaml` is above the registry's limit of 1 MiB. `check`
compares the copies with the CRDs the chart renders.

- RCP-585: `external-secrets` MUST run the image
  `ghcr.io/external-secrets/external-secrets:v3.0.0` as the Deployments
  `external-secrets`, `external-secrets-webhook` and
  `external-secrets-cert-controller` with the chart's RBAC, and MUST NOT
  render a SecretStore, ClusterSecretStore, ExternalSecret or PushSecret
  (DEC-488).

  - Test: `check external-secrets --level renders` (RCP-12) (partial: does
    not compare `external-secrets-platform-admin`, which is bound to no
    one); RCP-588
  - Since: #243

- RCP-586: `external-secrets` MUST render the webhook configurations
  `secretstore-validate` and `externalsecret-validate` with the label
  `external-secrets.io/component: webhook` (DEC-489).

  On kind 1.37.0 without the label, both configurations stayed without a
  `caBundle`, the cert controller did not become ready and the smoke test
  failed with `certificate signed by unknown authority`.

  - Test: `check external-secrets --level renders` (RCP-12); RCP-588
  - Since: #243

- RCP-587: The option `crds` MUST copy the 25 CRDs of the release
  unchanged, one file each, with its SHA-256 in `crds.yml` (DEC-490).

  - Test: `check external-secrets --level renders` (partial: compares the
    CRDs, not the SHA-256)
  - Since: #243

- RCP-588: The `tests/smoke` of `external-secrets` MUST have each webhook
  configuration admit a valid and deny an invalid object. It MUST generate a
  hex password with a Password generator, write it into a SecretStore of the
  provider `fake` with a PushSecret, and read the same value back with an
  ExternalSecret.

  The provider `fake` keeps its values in the controller's memory, so the
  value can reach the second Secret only through both directions of the
  controller.

  - Test: CI `check` job, report line `smoke`
  - Since: #243

- AC-536 (RCP-585 to RCP-588): `check external-secrets --level deploys`
  passes in CI on each Kubernetes minor, with only the classes Selector
  scheme, Explicit default and Derived name left.

Not proven: a real store such as OpenBao, ClusterExternalSecret and
ClusterPushSecret, more than one replica with leader election, the renewal
of the webhook's certificate, the replacement of a Helm release, and an
upgrade of a cluster whose `storedVersions` names `v1beta1`.

## Implementation inventory

| Value | Setting |
|---|---|
| external-secrets | chart `external-secrets` 3.0.0 of external-secrets/external-secrets, controller, webhook and cert controller with the chart's defaults, no stores or ExternalSecrets (DEC-488), CRDs as the option `crds` (DEC-490), `kubernetes` generator 1.18.0, level `deploys` (RCP-585 to RCP-588) |
