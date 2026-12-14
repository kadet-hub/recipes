# DefectDojo

Covers: the recipe `defectdojo`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [included-recipes.md](../included-recipes.md): DEC-4, DEC-12
- [proof.md](../proof.md): RCP-25
- [recipe-format.md](../recipe-format.md): RCP-42, RCP-66, RCP-262
- [sources.md](../sources.md): RCP-23
- [postgresql.md](postgresql.md): RCP-60

DefectDojo is a vulnerability management platform. Scanners' reports are
imported through its REST API or web UI, and it deduplicates their findings
per product, so a reimport of the same scan closes the findings that are
gone. A Django application served by uWSGI behind nginx keeps the data in
PostgreSQL, and Celery runs background tasks through a Redis-compatible
broker.

DEC-491: `defectdojo` is a chart recipe on DefectDojo's chart
`defectdojo` 1.9.74, BSD-3-Clause, from the HTTP repository
`https://raw.githubusercontent.com/DefectDojo/django-DefectDojo/helm-charts`,
which publishes no OCI artifact (RCP-23). It runs DefectDojo 3.5.400, the
chart's `appVersion`, from `docker.io/defectdojo/defectdojo-django` and
`docker.io/defectdojo/defectdojo-nginx`, pinned to their indexes for amd64
and arm64. The chart writes the images without a registry, so
`tests/values.yaml` sets `images.django.image.registry` and
`images.nginx.image.registry` to `docker.io` (RCP-66).

Every container of the chart but nginx loads the Secret
`<release>-extrasecrets` through `envFrom` with `optional: true`, so the
pods start without it. The `kubernetes` generator renders `optional` on
an `env_from` item from 1.18.0 on (K8S-29 in kadet-hub/generators), and the
recipe pins that version.

DEC-492: PostgreSQL is the included recipe `postgresql`, and the Celery
broker the included recipe `valkey` (DEC-4, DEC-12). The chart's
subcharts would run Bitnami PostgreSQL 16.7.27 and CloudPirates' Valkey
0.25.13. `tests/values.yaml` turns them off and points the chart at
`postgresql-cluster-rw` with the password from `postgresql-cluster-app`
and at `valkey` with the password from `valkey-auth`. The recipe reads
the names from `applications.postgresql` (RCP-60). Django connects with
libpq's default `sslmode=prefer`, which encrypts with CloudNativePG's
certificate without verifying it.

DEC-493: `tests/values.yaml` sets `createSecret`, so the chart renders the
Secret `defectdojo` with the admin password, `DD_SECRET_KEY`,
`DD_CREDENTIAL_AES_256_KEY` and the metrics password, which it generates
at random on every render. The recipe takes them from required parameters
under `applications.defectdojo`, and `check` compares the Secret by its
keys. The host name has no meaningful default, so
`applications.defectdojo.host` is required too. It is `DD_ALLOWED_HOSTS`
and the `Host` header of the probes, and the site URL defaults to
`https://<host>`. The chart gives `DD_CREDENTIAL_AES_256_KEY` to uWSGI and
the initializer only, but the Celery worker needs it to read stored tool
credentials, so the recipe and `celery.worker.extraEnv` in
`tests/values.yaml` set it there too.

The recipe trusts the origin of the site URL in `DD_CSRF_TRUSTED_ORIGINS`,
which the chart leaves unset, and `tests/values.yaml` sets it in
`extraConfigs`. TLS ends at the Ingress or Gateway. Unless that proxy sends
`X-Forwarded-Proto: https`, Django takes the request for plain HTTP and
rejects the login form with its `https` origin.

DEC-494: `tests/values.yaml` sets `disableHooks` and
`initializer.staticName`, so the initializer is the plain Job
`defectdojo-initializer`. It waits for PostgreSQL, runs the migrations and
creates the admin on the first start, and is idempotent. As a hook it would
run only inside `helm install`, which a recipe has no equivalent of
(RCP-25). It keeps the chart's `ttlSecondsAfterFinished: 60`. The
Deployments wait in their init container `db-migration-checker` until the
migrations are done, as in the chart. The commands of both init
containers are the chart's text, so `init.yml` and `initializer.yml` have
the chart's license next to them (RCP-42).

DEC-495: `tests/values.yaml` sets uWSGI's `maxFd` to 102400 and its
memory to 640Mi requested with a 1Gi limit, where the chart leaves
`maxFd` unset and limits uWSGI to 512Mi. Without `maxFd` uWSGI sizes its
file descriptor table by the container's open-files limit, 2^31 under
containerd, and runs out of memory at start. With 512Mi its four workers
were killed on the first API request on kind. Both were measured on kind
with the same workloads before this recipe.

The chart's Ingress is off in `tests/values.yaml`. The target exposes the
Service `defectdojo-django` on port 80 and sends the host of
`applications.defectdojo.host`. Uploaded files stay on the chart's
default `emptyDir`. The Helm test `Pod/defectdojo-unit-tests` is left out
(RCP-25).

- RCP-581: `defectdojo` MUST render the chart's ServiceAccount, ConfigMap,
  Secret, Service, the Deployments `defectdojo-django`,
  `defectdojo-celery-beat` and `defectdojo-celery-worker` and the Job
  `defectdojo-initializer` with the values of DEC-491 to DEC-495, and the
  images of DEC-491 pinned to their indexes.

  - Test: `check defectdojo`; CI `check` job
  - Since: #241

- RCP-582: Every container of `defectdojo` but nginx MUST load the Secret
  `defectdojo-extrasecrets` through `envFrom` with `optional: true`.

  - Test: `check defectdojo`, the comparison with the chart
  - Since: #241

- RCP-583: `defectdojo` MUST take the host name, the admin password,
  `DD_SECRET_KEY`, `DD_CREDENTIAL_AES_256_KEY` and the metrics password
  from `applications.defectdojo` and MUST leave them unset.

  - Test: `check lint` (RCP-262)
  - Since: #241

- RCP-584: The `tests/smoke` of `defectdojo` MUST require the login page
  through the Service with the host of `DD_ALLOWED_HOSTS`, an API token for
  the admin and none for a wrong password. The login form, sent over plain
  HTTP with the `Origin` of `DD_SITE_URL`, MUST open a session that reads
  the profile page. With the token it MUST import a scan with one finding
  into a new product type, product and engagement and read the finding
  back. The Celery worker MUST answer a ping through Valkey. After the pod
  of `defectdojo-django` is replaced, the finding MUST still be there.

  - Test: CI `check` job, report line `smoke`
  - Since: #241

- AC-537 (RCP-581 to RCP-584): `check defectdojo --level deploys` passes
  in CI on each Kubernetes minor, with differences of the classes Selector
  scheme, Explicit default and Derived name only.

Not proven: an Ingress or Gateway in front of the Service, files attached
to findings, which live on an `emptyDir`, and Celery's scheduled tasks.

## Implementation inventory

| Value | Setting |
|---|---|
| defectdojo | chart `defectdojo` 1.9.74 of DefectDojo/django-DefectDojo from its HTTP repository, DefectDojo 3.5.400 (DEC-491), includes postgresql and valkey (DEC-492), host and keys required (DEC-493), the initializer as a plain Job (DEC-494), uWSGI with `maxFd` and 1Gi (DEC-495), `kubernetes` generator 1.18.0, level `deploys` (RCP-581 to RCP-584) |
