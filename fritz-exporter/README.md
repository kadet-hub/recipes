# fritz-exporter

fritz_exporter 4.0.3, a Prometheus exporter for the metrics of Fritz!Box
routers and repeaters over TR-064 and their web interface, designed in
kadet-hub on the project's image and rendered by the kadet-hub
`kubernetes` generator 1.18.0.

Source: `docker.io/pdreker/fritz_exporter:4.0.3@sha256:abe49b0f6b9d6e951c2b926ad030c5a771011abddb8a2018416ba6f7fbcafd4c`

Level: `deploys`

pdreker/fritz_exporter keeps a Helm chart in its repository, but publishes
only the image, a PyPI package and the documentation. No Helm repository
serves the chart, so the recipe is designed on the image (DEC-462 in
[docs/specs/recipes/fritz-exporter.md](../docs/specs/recipes/fritz-exporter.md)) and follows the chart's
Deployment where the [documentation](https://fritz-exporter.readthedocs.io/)
leaves a choice. fritz_exporter is Apache-2.0. The digest is that of the
index for linux/amd64, linux/arm64, linux/arm/v6 and linux/arm/v7, built
from release `fritzexporter-v4.0.3`, which `latest` pointed to on
2026-12-04.

The recipe renders the Deployment `fritz-exporter` with one replica, the
Service `fritz-exporter` on port 9787 named `metrics`, and the Secret
`fritz-exporter` with the config file. The pod runs as the image's user
65534, `nobody`, and passes Pod Security `restricted`.

## Include

```yaml
classes:
  - recipes.fritz-exporter
parameters:
  namespace: monitoring
  kapitan:
    vars:
      target: fritz-exporter
  applications:
    fritz-exporter:
      config: <ref>
```

## Required parameters

`applications.fritz-exporter.config` is the exporter's whole config file,
in the format of the documentation's
[config file](https://fritz-exporter.readthedocs.io/en/latest/configuration/#config-file)
section. It holds the devices' passwords, so set it as a ref. The recipe
writes it as `config.yaml` of the Secret `fritz-exporter`, mounted at
`/etc/fritz` (DEC-463 in the spec). It has to set
`listen_address: 0.0.0.0`, or the exporter listens on 127.0.0.1 only and
the Service gets no answer:

```yaml
listen_address: 0.0.0.0
devices:
  - name: router
    hostname: fritz.box
    username: prometheus
    password_file: /etc/fritz/router-password
```

Without the parameter the compile stops with `Interpolation key` and its
name.

## Settings

| Setting | Inventory |
|---|---|
| fritz_exporter version | `components.fritz-exporter.image`, tag and digest |
| devices, log level, `host_info`, `wifi_client_info`, TLS and the other keys of the config file | `applications.fritz-exporter.config` |
| a device's `password_file` | a further key of the Secret, `components.fritz-exporter.secrets.config.string_data.<key>.value`, as a ref, read as `/etc/fritz/<key>` |
| exporter port, `exporter_port` in the config file | `components.fritz-exporter.ports.metrics.container_port` with the same value |
| resources | `components.fritz-exporter.resources` |
| `nodeSelector`, `tolerations`, `affinity` | `components.fritz-exporter.node_selector`, `.tolerations`, `.affinity` |
| pod annotations, such as scrape annotations | `components.fritz-exporter.pod_annotations` |

The exporter reads the config file only at its start. After changing it,
restart the exporter with
`kubectl rollout restart deployment/fritz-exporter`.

There is no probe. The documentation names no health endpoint, and a probe
on `/metrics` would poll every device. At its start the exporter sets up
each device before it listens, which takes up to the device's
`connection_timeout`, 10 seconds by default, for a device that does not
answer.

The chart's ServiceMonitor is not part of the recipe. It needs the CRDs of
the Prometheus Operator. Point a scrape job or a ServiceMonitor of the
target at the Service `fritz-exporter`, port `metrics`. With
`host_info: true` a scrape can take 20 seconds or more, so raise the
job's scrape timeout.

Any list set in the target is appended to the recipe's list. To replace
one, set the key to `~` in a class included after the recipe and the new
list in the target.

## Proof

`check fritz-exporter --level deploys` with `tests/target.yml`, on kind for
each Kubernetes minor CI tests. The image has no Kubernetes objects to
compare with, so the recipe is proven by deploying it (RCP-44).

`tests/smoke` gets `/metrics` through the Service and the API server's
service proxy and expects `fritz_device_reachable{friendly_name="smoke"} 0.0`.
kind has no Fritz!Box, so the device `smoke` of `tests/target.yml` is
127.0.0.1 on port 1, which refuses at once. Its name exists only in the
config file, so the line shows that the exporter read the Secret and
listens on the pod's address. A server-side dry run of the label
`pod-security.kubernetes.io/enforce=restricted` on the namespace must
return no warning about the running pod.

## Not proven

Metrics from a real Fritz!Box over TR-064 or the web interface,
`password_file`, `use_tls`, remote access, `host_info`, and a scrape by
Prometheus.
