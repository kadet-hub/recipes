# opnsense-exporter

opnsense-exporter, a Prometheus exporter for the OPNsense firewall's API,
rendered by the kadet-hub `kubernetes` generator 1.16.0 from the Docker
Compose example in the README of AthennaMind/opnsense-exporter v0.0.22.

<!-- renovate: tag=v0.0.22 -->
Source: `https://github.com/AthennaMind/opnsense-exporter/blob/6631539ccdeda678ca2f66a02aebe209a0d71766/README.md@sha256:15eecde2633b838b767a076d56da94a5eecd45486b4f36d4a6ff526e5c216469`

Level: `deploys`

The project ships its compose example only as the code block "With
environment variables" under "Docker Compose" in its README, so the
`Source` line pins the README (DEC-28 in the spec). The commit is the tag
`v0.0.22`, from which the image `0.0.22` was built. The exporter and its
image are Apache-2.0. The pinned digest is a multi-arch index.

## Include

```yaml
classes:
  - recipes.opnsense-exporter
parameters:
  namespace: monitoring
  kapitan:
    vars:
      target: opnsense-exporter
  applications:
    opnsense-exporter:
      address: <host>
      api_key: <ref>
      api_secret: <ref>
```

## Required parameters

`applications.opnsense-exporter.address` is the host name or address of
the firewall's API, with `:<port>` where it is not 443.
`applications.opnsense-exporter.api_key` and
`applications.opnsense-exporter.api_secret` are the key and secret of an
OPNsense API key, set as refs with the backend of your choice. Without any
of them the compile stops with `Interpolation key ... not found`.

## Settings

| Setting | Inventory |
|---|---|
| exporter version | `components.opnsense-exporter.image`, tag and digest |
| protocol, `https` | `components.opnsense-exporter.args.protocol` |
| the label `opnsense_instance` of every series, `instance1` as in the compose example | `components.opnsense-exporter.args.instance-label` |
| a self-signed certificate on the firewall | `components.opnsense-exporter.env.OPNSENSE_EXPORTER_OPS_INSECURE`, `"true"` |
| collectors to switch off, such as IPsec or OpenVPN | `components.opnsense-exporter.env.OPNSENSE_EXPORTER_DISABLE_<COLLECTOR>`, `"true"`, as the project's README lists them |
| other flags | `components.opnsense-exporter.args.<key>`, such as `log-level: --log.level=debug` |
| resources | `components.opnsense-exporter.resources` |

A target changes one argument by its key, or drops it with `~`. Lists set
in the target are appended to the recipe's lists.

The Service `opnsense-exporter` is a ClusterIP Service with `/metrics`
on port 8080, where Prometheus scrapes it. Each scrape calls the firewall's
API once per enabled collector, so the scrape interval sets the load on the
API.

## Mapping

The service `opnsense-exporter` becomes the component
`opnsense-exporter`. Its name stays, so no reference is rewritten.

| Compose | Recipe |
|---|---|
| service `opnsense-exporter` | Deployment `opnsense-exporter`, Service `opnsense-exporter`, Secret `opnsense-exporter` with `OPNSENSE_EXPORTER_OPS_API_KEY` and `OPNSENSE_EXPORTER_OPS_API_SECRET` |
| `ghcr.io/athennamind/opnsense-exporter:latest` | `ghcr.io/athennamind/opnsense-exporter:0.0.22@sha256:401499b59154d320de6a48875caea06483139b9cfda8940380daf3a987d3d4d5`, which `latest` was at migration |
| `command` | `args` with the keys `protocol`, `address`, `instance-label` and `listen-address`. `--opnsense.address` takes `applications.opnsense-exporter.address` in place of `ops.example.com` (DEC-465). |
| `OPNSENSE_EXPORTER_OPS_API_KEY`, `OPNSENSE_EXPORTER_OPS_API_SECRET` | from `applications.opnsense-exporter.api_key` and `api_secret` in the Secret `opnsense-exporter` |
| port `8080:8080` | Service port `http` on 8080, `ClusterIP` |
| no `user`, the image runs as root | UID and GID 65534 under `security_profile: restricted` (DEC-464) |
| `restart: always`, `container_name`, `version` | not rendered |

The compose example "With docker secrets" next to it reads the credentials
from files through `OPS_API_KEY_FILE` and `OPS_API_SECRET_FILE` and
needs Swarm secrets created outside the file. The recipe follows the first
example.

## Proof

`check opnsense-exporter --level deploys` with `tests/target.yml`, on kind
for each Kubernetes minor CI tests. A compose file has no Kubernetes objects
to compare with, so the recipe is proven by deploying it (RCP-38).
`tests/target.yml` points the exporter at a fake API over plain HTTP,
which `tests/smoke` starts.

`tests/smoke` checks that

- the pod passes the Pod Security level `restricted`
- `/metrics` answers on port 8080 through the Service
  `opnsense-exporter`, with series labelled with the compose example's
  `opnsense_instance` `instance1`
- the scrape calls the fake API with the key and secret of
  `tests/target.yml` as HTTP basic auth.

The fake API is busybox `nc` on port 8080 behind the Service
`opnsense-exporter-smoke` and answers every request with `{}`.

Not tested: a real OPNsense, HTTPS to the firewall, and the metrics of each
collector.
