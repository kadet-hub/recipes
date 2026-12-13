# External Secrets Operator

Covers: the recipe `external-secrets`.

For every recipe: [recipe-format.md](../recipe-format.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [proof.md](../proof.md): RCP-12
- [recipe-format.md](../recipe-format.md): DEC-2

The External Secrets Operator keeps Kubernetes Secrets in step with an
external store such as OpenBao or a cloud secret manager. An ExternalSecret
names the values to read and the Secret to write, a SecretStore or
ClusterSecretStore says how to reach the store, and a PushSecret writes in
the other direction. `external-secrets` deploys the operator from the
project's chart `external-secrets` 2.15.0, published at
`oci://ghcr.io/external-secrets/charts/external-secrets`. Operator and chart
are Apache-2.0. 2.15.0 of 2026-11-10 was the newest release on 2026-12-12.
The project supports only its newest minor release, and its support table
lists Kubernetes 1.37 for 2.15.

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
`external-secrets.io/component: webhook`. The cert controller 2.15.0 reads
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
external-secrets/external-secrets at `v2.15.0`, one file per CRD. The files
below the chart's `templates/crds` hold Helm templating, and the project's
`deploy/crds/bundle.yaml` is above the registry's limit of 1 MiB. `check`
compares the copies with the CRDs the chart renders.

- RCP-585: `external-secrets` MUST run the image
  `ghcr.io/external-secrets/external-secrets:v2.15.0` as the Deployments
  `external-secrets`, `external-secrets-webhook` and
  `external-secrets-cert-controller` with the chart's RBAC, and MUST NOT
  render a SecretStore, ClusterSecretStore, ExternalSecret or PushSecret
  (DEC-488).

  - Test: `check external-secrets --level renders` (RCP-12); RCP-588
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
of the webhook's certificate, and the replacement of a Helm release.

## Implementation inventory

| Value | Setting |
|---|---|
| external-secrets | chart `external-secrets` 2.15.0 of external-secrets/external-secrets, controller, webhook and cert controller with the chart's defaults, no stores or ExternalSecrets (DEC-488), CRDs as the option `crds` (DEC-490), `kubernetes` generator 1.18.0, level `deploys` (RCP-585 to RCP-588) |
