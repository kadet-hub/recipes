# defectdojo

DefectDojo 3.5.400, a vulnerability management platform that imports scanner reports and deduplicates their findings, rendered by the kadet-hub `kubernetes` generator 1.18.0 from DefectDojo's Helm chart 1.9.74. PostgreSQL and Valkey are included recipes.

Source: `https://raw.githubusercontent.com/DefectDojo/django-DefectDojo/helm-charts/defectdojo:1.9.74@sha256:763a64f7e38d84b02d1984840e9f2267de8a4f235bb4cb6fa18ee65acd8bdc45`

Level: `deploys`

The chart comes from [DefectDojo/django-DefectDojo](https://github.com/DefectDojo/django-DefectDojo),
directory `helm/defectdojo`, and DefectDojo is BSD-3-Clause. The recipe runs
`docker.io/defectdojo/defectdojo-django` and
`docker.io/defectdojo/defectdojo-nginx` 3.5.400, the chart's
`appVersion`, both built for amd64 and arm64. `postgresql` requires
`cnpg`, so install `cnpg` first, in a target of its own.

## Include

```yaml
classes:
  - recipes.defectdojo
parameters:
  namespace: defectdojo
  kapitan:
    vars:
      target: defectdojo
  applications:
    defectdojo:
      host: <host name>
      admin_password: <ref>
      secret_key: <ref>
      credential_aes_key: <ref>
      metrics_password: <ref>
    valkey:
      password: <ref>
```

The recipe includes `recipes.postgresql` and `recipes.valkey`. Pin only
this recipe in the fetch inventory. The consumer workflow adds `postgresql`
and `valkey` at the digests this version's index record lists under
`includes`. Kapitan's `--fetch` reads no index, so for a local compile pull
them by digest as the recipe's page on kadet-hub.org shows.

## Required parameters

`applications.defectdojo.host` is the host name users open DefectDojo
at. Django admits only that host (`DD_ALLOWED_HOSTS`), the probes send it,
and the site URL defaults to `https://<host>`.

The Secret `defectdojo` carries the others.
`applications.defectdojo.admin_password` is the password of the user
`admin`, which the initializer creates on the first start. A later change
does not reach the user. Change it in DefectDojo.
`applications.defectdojo.secret_key` is Django's `DD_SECRET_KEY`, which
signs sessions. `applications.defectdojo.credential_aes_key` is
`DD_CREDENTIAL_AES_256_KEY`, which encrypts the credentials of tool
configurations, so keep it for the life of the database.
`applications.defectdojo.metrics_password` protects nginx' metrics
endpoint for the user `monitoring`. `openssl rand -hex 32` prints values
that fit all four.

`applications.valkey.password`, which the included recipe `valkey`
requires, is the password of Valkey's user `default`, with which Celery
connects to its broker. DefectDojo writes it into a `redis://` URL without
encoding, so use letters and digits only, as `openssl rand -hex 32` prints
them.

Set the host as a plain value and all others as refs with the backend of
your choice. Without one of them the compile stops with
`Interpolation key '<key>' not found`. `postgresql` requires no parameter.

## Settings

`<a>` stands for `applications.defectdojo`, `<django>` for
`components.defectdojo-django`, `<config>` for
`generators.kubernetes.configs.defectdojo.data`.

| Chart value | Inventory |
|---|---|
| `images.django.image.tag`, `images.nginx.image.tag` | `<a>.image` and `<a>.nginx_image`, tag and digest |
| `host`, `alternativeHosts` | `<a>.host`, for more hosts `<config>.DD_ALLOWED_HOSTS.value` and their origins in `<config>.DD_CSRF_TRUSTED_ORIGINS.value`, both comma-separated |
| `siteUrl` | `<a>.site_url`, `https://<host>`, without a path or a trailing slash |
| `django.replicas` | `<django>.replicas`, 1 |
| `celery.worker.replicas` | `components.defectdojo-celery-worker.replicas`, 1 |
| `django.uwsgi.resources` | `<django>.resources`, 640Mi requested and a 1Gi limit |
| `django.uwsgi.appSettings.processes`, `.threads`, `.maxFd` | `<config>.DD_UWSGI_NUM_OF_PROCESSES.value` and `<config>.DD_UWSGI_NUM_OF_THREADS.value`, 4 each, `<config>.DD_UWSGI_MAX_FD.value`, 102400 |
| `celery.worker.appSettings.poolType` | `<config>.DD_CELERY_WORKER_POOL_TYPE.value`, `solo`. `prefork` also needs the chart's values for it, `<config>.DD_CELERY_WORKER_AUTOSCALE_MIN.value` 2, `<config>.DD_CELERY_WORKER_AUTOSCALE_MAX.value` 8, `<config>.DD_CELERY_WORKER_CONCURRENCY.value` 8 and `<config>.DD_CELERY_WORKER_PREFETCH_MULTIPLIER.value` 128 |
| `admin.user`, `admin.mail` | `<config>.DD_ADMIN_USER.value`, `admin`, `<config>.DD_ADMIN_MAIL.value` |
| `extraConfigs` | `<config>.<variable>.value` |
| `extraSecrets` | a Secret `defectdojo-extrasecrets` in the target, which every container but nginx loads if it exists |
| `imagePullPolicy` | `pull_policy` of each component and container, `Always` |
| `nodeSelector`, `tolerations`, `affinity` | `node_selector`, `tolerations`, `affinity` of each component |

Each `value` in `<config>` is a string, so quote numbers. The Service
`defectdojo-django` is a ClusterIP Service on port 80, nginx' port 8080. An
Ingress or Gateway in the target exposes it, and it has to send the host of
`<a>.host`. TLS ends there. Unless the proxy sends
`X-Forwarded-Proto: https`, Django takes the request for plain HTTP and
rejects the login form, whose `Origin` is `https://<host>`. The recipe
therefore trusts the origin of `<a>.site_url` in `DD_CSRF_TRUSTED_ORIGINS`,
which the chart leaves unset. Uploaded files live on an `emptyDir`, as the
chart's default renders them, and are lost when the pod is replaced.

The containers read `<config>` and the Secrets only at start, so after
changing one restart the pods with
`kubectl rollout restart deployment/defectdojo-django deployment/defectdojo-celery-worker deployment/defectdojo-celery-beat`.

Any list set in the target is appended to the recipe's list. To replace
one, set the key to `~` in a class included after the recipe and the new
list in the target.

## Left out

The chart's Helm test `Pod/defectdojo-unit-tests` is not rendered, because
`check` leaves out hooks.

`tests/values.yaml` turns off the chart's Ingress, its PostgreSQL and
Valkey subcharts and its hooks, so the initializer is a plain Job named
`defectdojo-initializer`. It runs the migrations and creates the admin
on the first start, and the Job goes 60 seconds after it finished, as the
chart's `initializer.keepSeconds`. A Job's pod template cannot change, so
a new image needs the Job deleted first.

## Proof

`check defectdojo --level deploys` with `tests/values.yaml` and
`tests/target.yml`, on kind for each Kubernetes minor CI tests, with `cnpg`
installed first. The objects of `postgresql` and `valkey` are left out of
the comparison and applied with the recipe. `tests/values.yaml` points the
chart at the included recipes, the Secrets `postgresql-cluster-app` and
`valkey-auth`, names the images' registry `docker.io` and sets the values
the recipe changes. `DD_CSRF_TRUSTED_ORIGINS` is one, as Settings
describes. The Celery worker gets `DD_CREDENTIAL_AES_256_KEY`, which the
chart gives to uWSGI and the initializer only, because it reads the stored
tool credentials too. uWSGI's `maxFd` is 102400, because without it uWSGI
sizes its file descriptor table by the open-files limit, 2^31 under
containerd, and runs out of memory at start. uWSGI gets 640Mi requested and
a 1Gi limit, because its four workers took more than the chart's 512Mi on
the first API request on kind.

The workloads and the Service select on `name`, the chart on
`defectdojo.org/component`, `app.kubernetes.io/name` and `instance`, and
both select the same pods. The ServiceAccount `defectdojo` sets
`automountServiceAccountToken: true`, the API default. The main
containers are named after their component, the chart's `uwsgi`, `celery`
and `initializer`. The chart generates the values of the Secret
`defectdojo`, so only its keys are compared.

`tests/smoke` requires the login page through the Service with the host of
`DD_ALLOWED_HOSTS`, an API token for the admin and none with a wrong
password. The login form, sent with the `Origin` of `DD_SITE_URL`, opens a
session that reads the profile page. With the token it imports a scan with
one finding into a new product type, product and engagement and reads the
finding back. The Celery worker answers a ping through Valkey. After the
uWSGI pod is replaced, the token and the finding are still there.

## Replacing a Helm release

Not tested. A release named `defectdojo` has the same object names. Its
data is in the database the release ran, which this recipe does not read
when it was the chart's PostgreSQL subchart. Moving the data is not covered
here.

1. Set `applications.defectdojo.secret_key` and `.credential_aes_key` to
   the keys of the release's Secret `defectdojo`, such as from
   `kubectl get secret defectdojo -o jsonpath='{.data.DD_SECRET_KEY}' | base64 -d`.
   With another AES key DefectDojo cannot read the credentials it encrypted.
2. Delete the Deployments `defectdojo-django`, `defectdojo-celery-beat`
   and `defectdojo-celery-worker` with `--cascade=orphan`, because their
   selectors change.
3. Delete the release's Helm secrets `sh.helm.release.v1.defectdojo.*`.
4. Apply the recipe with `kubectl apply --server-side --force-conflicts`.
5. Once the recipe's pods are ready, delete the orphaned ReplicaSets and
   the release's Ingress `defectdojo`.
