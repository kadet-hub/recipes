# PowerDNS

Covers: the recipes `external-dns-powerdns` and `powerdns`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [included-recipes.md](../included-recipes.md): RCP-47, RCP-48
- [recipe-format.md](../recipe-format.md): RCP-3
- [security.md](../security.md): RCP-18
- [sources.md](../sources.md): RCP-23, RCP-308

powerdns was the third, the PowerDNS part of the kadet-hub/examples recipe
`external-dns-powerdns` ([Recipes from kadet-hub/examples](../sources.md#recipes-from-kadet-hubexamples)). PowerDNS
publishes no chart and no Kustomize base. The compose file in PowerDNS/pdns
builds its three services from the repository's Dockerfiles, and a `build`
without a published `image` is a gap of Compose sources. The recipe runs
`docker.io/powerdns/pdns-auth-51`, which PowerDNS builds, on the 5.1
release line that the examples recipe followed. PowerDNS publishes one
repository per release line, such as `pdns-auth-50` and `pdns-auth-51`, and
on 2026-10-25 `pdns-auth-52` held only `5.2.0-alpha0`.

As in the examples recipe, PowerDNS keeps its zones in SQLite on the claim.
The claim hides the image's empty database, so an init container copies it
onto an empty claim, and a second one creates the zone
`applications.powerdns.zone` when the database lacks it. The examples
recipe's check read an A record that external-dns wrote. Without
external-dns, `tests/smoke` writes the record through the API and reads it
back over DNS.

The readiness probe connects to the API's port 8081. pdns_server opens it
after port 53: in five starts of the pinned image, 53 accepted connections
after 0.08 to 0.13 seconds and 8081 about 0.03 seconds later. With the
probe on port 53, the CI run on main of 2026-11-04 marked the pod ready on
Kubernetes 1.37 before the API listened, and `tests/smoke` got `Connection
refused` from it. Changed in #83.

The probe does not cover the Service. `check` runs `tests/smoke` once
`kubectl rollout status` returns, and the Service `powerdns` gets the
ready pod as its endpoint a moment later. Until then the Service refuses
connections. In the CI run of #139 on Kubernetes 1.37, the smoke test's
first API request through the Service got `Connection refused` from a
ready pod. The smoke test therefore asks `GET /api/v1/servers/localhost`
through the Service for up to a minute before it writes the record, as the
smoke tests of vaultwarden and other recipes wait for their Service.
Changed in #142.

`pdnsutil zone create` writes the SOA from the setting
`default-soa-content`. Its default,
`a.misconfigured.dns.server.invalid hostmaster.@ 0 10800 3600 604800 3600`,
names a placeholder primary in the reserved top-level domain `.invalid`.
powerdns 1.0.0 and 1.0.1 and the kadet-hub/examples recipe created their
zones with that primary. The init container `zone` replaces it with
`ns1.<zone>.` through `pdnsutil rrset replace`, on the zone it has just
created and on a zone an earlier version created. TTL, hostmaster, serial
and timers stay. The serial does not rise, because the recipe sets up no
secondary that would need it to transfer the change. An SOA with another
primary was set by the operator and stays as it is. Changed in #92.

Setting `default-soa-content` to `ns1.@ hostmaster.@ ...` was considered.
pdnsutil 5.1 reads settings only from its configuration file, so the init
container would have to write one, and the setting does not change a zone
that exists.

The zone has no address record for `ns1.<zone>`. Clients reach PowerDNS at
an address the target decides, such as the cluster IP of the Service
`powerdns` or a load balancer, and a Service created anew gets another
cluster IP. The recipe has no address it could write, and its README names
this as a constraint.

On each start of the pod, the two init containers prepare the zone:

```mermaid
flowchart TD
    accTitle: The zone of powerdns at the start of the pod
    accDescr: An init container fills an empty claim, the next one creates a missing zone and replaces PowerDNS's default primary in its SOA. An SOA with another primary stays as it is.
    database{"Database on the claim?"}
    seed["Copy the image's empty database"]
    zone{"Zone in the database?"}
    create["Create the zone"]
    soa{"SOA names the default primary?"}
    replace["Replace the primary by ns1 in the zone"]
    start["PowerDNS starts"]
    database -->|"no"| seed
    database -->|"yes"| zone
    seed --> zone
    zone -->|"no"| create
    zone -->|"yes"| soa
    create --> soa
    soa -->|"yes"| replace
    soa -->|"no"| start
    replace --> start
```

- RCP-194: The init container `zone` of `powerdns` MUST create the zone
  `applications.powerdns.zone` with an SOA record whose primary is
  `ns1.<zone>.` and whose hostmaster is `hostmaster.<zone>.`.

  - Test: `powerdns/tests/smoke` reads the SOA through the Service
    `powerdns`; CI `check` job of `powerdns` and `external-dns-powerdns`
  - Since: #92

- RCP-195: When the SOA of the zone `applications.powerdns.zone` names the
  primary `a.misconfigured.dns.server.invalid.`, the init container `zone`
  MUST replace that primary with `ns1.<zone>.` and keep the rest of the
  record. It MUST NOT change an SOA with another primary.

  - Test: manual: on kind, the claim of powerdns 1.0.1 started with this
    version, then an SOA with another primary set through the API and the
    pod restarted (#92)
  - Since: #92

`external-dns-powerdns` combines two projects and moved in two steps.
PowerDNS ships no chart and moved first, as the designed recipe `powerdns`.
external-dns ships its chart only in the HTTP repository
`https://kubernetes-sigs.github.io/external-dns/`, and it needs a
ClusterRole, which a designed recipe could not have before RCP-308. An OCI
chart is asked for in kubernetes-sigs/external-dns#4630, open since 2024. external-dns
followed as the chart recipe `external-dns-powerdns` on the chart
`external-dns` 1.23.0 from that repository (RCP-23), with external-dns
0.23.0. It includes `powerdns` (RCP-47) and requires nothing.

The chart names its objects after the release, which is the recipe's name,
so the Deployment, Service, ServiceAccount and ClusterRole are
`external-dns-powerdns`. The examples recipe named them `external-dns`, and
the ClusterRole and its binding `dns-external-dns`. Keeping `external-dns`
through `fullnameOverride` was considered. RCP-18 rules out the component
`external-dns`, and the generator names a workload after its component, as
with Kafka's `events`. The rename costs no data. external-dns keeps its
state in the zone, as TXT records with its owner ID, so a Deployment of the
new name with the same `--txt-owner-id`, `kadet-hub-recipe`, takes the
records over. The ClusterRole and its binding come from
`generators.kubernetes.rbac.external-dns-powerdns`. A component's
`cluster_role` would be named `<namespace>-external-dns-powerdns`, which
RCP-3 rejects.

The parent writes nothing below `applications.powerdns` (RCP-18). external-dns
filters on `applications.powerdns.zone`, so the target sets the zone once
for both recipes. It reads the API key from the Secret `powerdns`, key
`api-key`, which `powerdns` renders, and reaches the API through the Service
`powerdns`. Both recipes pin the same `kubernetes` generator (RCP-48), so
`powerdns` moved from 1.8.0 to 1.9.0 in the same change. The chart
installs the CRDs of DNSEndpoint and DNSRecord from its `crds/` directory
with every release.
The recipe copies them from the chart's archive, and external-dns reads them
only with the source `crd`, which the recipe does not set. `tests/smoke` is
the examples recipe's check: PowerDNS answers an A record with the cluster
IP of a Service annotated with a hostname in the zone.

## Implementation inventory

| Value | Setting |
|---|---|
| First chart from an HTTP repository | external-dns-powerdns, chart `external-dns` 1.23.0 of kubernetes-sigs/external-dns, external-dns 0.23.0, includes powerdns, level `deploys` |
| powerdns | `docker.io/powerdns/pdns-auth-51` 5.1.5, SQLite on the claim `data`, zone `applications.powerdns.zone` with the SOA primary `ns1.<zone>.` set by the init container `zone` (RCP-194, RCP-195), `kubernetes` generator 1.18.0, level `deploys` |
