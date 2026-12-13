# Pi-hole

Covers: the recipe `pihole`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [recipe-format.md](../recipe-format.md): DEC-16, RCP-40
- [security.md](../security.md): RCP-19
- [sources.md](../sources.md): DEC-10, DEC-21, DEC-29, RCP-23, RCP-37

Pi-hole is a DNS server for a home or office network. It answers queries
for domains on its blocklists with an unroutable address, so ads and
trackers fail to load on every device that uses it as its resolver. Its
DNS core FTL also serves the web interface and the API that manage the
lists. The project publishes no chart. pi-hole/docker-pi-hole, EUPL-1.2,
builds the image `docker.io/pihole/pihole` and carries its compose example
as a code block in `README.md` (DEC-28). `pihole` takes the README at
commit `ffd0a489a633d0f2512818c46fd651ac50789175` of 2026-10-30, the tag
of release `2026.10.1`, the newest on 2026-11-03, SHA-256
`003d42d4097951284d6334af39399076490c696711b21f70081953ca3dd5596d`. The
commit is the `org.opencontainers.image.revision` of the image
`2026.10.1`, which `latest` pointed to on 2026-11-03, with Pi-hole Core
v6.5, Web v6.6.1 and FTL v6.8. The recipe takes from the image what it
dictates, such as variable names, ports, paths and its `HEALTHCHECK`
command, and copies no other text, as DEC-16 reads it for a copyleft chart.

The example's one service becomes the StatefulSet `pihole`. Its relative
bind mount `./etc-pihole`, which the repository does not contain, becomes
the claim `etc-pihole` at `/etc/pihole` (DEC-21). The published ports, DNS
on 53 over TCP and UDP, HTTP on 80 and HTTPS on 443, become the Service
`pihole` (DEC-30). FTL serves HTTPS with a self-signed certificate it
generates. `FTLCONF_dns_listeningMode: ALL`, which the example sets for
Docker's bridge network, lets FTL answer clients outside the pod's own
subnet, such as pods on other nodes.

The image starts as root and runs FTL as the user `pihole`, UID 1000. Its
start script gives FTL each capability FTL uses that the container has.
Without `cap_add` these are `CHOWN`, `NET_BIND_SERVICE` and `NET_RAW` of
the runtime's defaults (DEC-29). The target's namespace needs the Pod
Security level `baseline`. At its first start the image downloads its
default blocklist, the hosts file of StevenBlack/hosts on
raw.githubusercontent.com, into the claim, and a cron job in the container
updates it weekly.

Pi-hole's DHCP server is not set up. The example leaves its port 67/udp
commented out, and the server needs `NET_ADMIN`. DHCP broadcasts do not
cross into a container's network, so Pi-hole's documentation runs DHCP
with host networking, a macvlan network or a DHCP relay
(`docs/docker/DHCP.md` of pi-hole/docs). Host networking is `network_mode`,
a gap of Compose sources. The NTP server that FTL starts on port 123/udp is
not published either, as in the example.

- RCP-80: The `Source` line of `pihole` MUST name `README.md` of
  pi-hole/docker-pi-hole at the commit the image's tag was built from, with
  the README's SHA-256.

  `check` fetches the README at that commit and fails on another SHA-256
  (RCP-23). The commit is the image's `org.opencontainers.image.revision`.

  - Test: `check lint`; CI `check` job, report line `compose`; manual:
    the image's label
  - Since: #68

- RCP-81: `pihole` MUST set `FTLCONF_webserver_api_password` from the
  Secret `pihole`, whose value is `applications.pihole.password`, which the
  recipe leaves unset.

  Without the password the compile stops with
  `Interpolation key 'applications.pihole.password' not found` (RCP-19,
  RCP-40). Unset, the image would assign a random password and print it to
  the log.

  - Test: `check pihole`; manual: compile of `tests/target.yml` without
    the password
  - Since: #68

## Proof

`pihole` is at level `deploys`. `tests/target.yml` sets the example's
password and points Pi-hole's upstream at the cluster's DNS,
`kube-dns.kube-system.svc.cluster.local`. The image's default upstreams
are Google's resolvers `8.8.8.8` and `8.8.4.4`, which a network may not
let a pod reach.

- RCP-82: The `tests/smoke` of `pihole` MUST, from a pod of its own and
  through the Service `pihole`, resolve `example.com` over UDP and over
  TCP, log in at `/api/auth` on port 80 with the password of the Secret
  `pihole`, get 401 there with another password, get an answer on port
  443, deny a domain through the API, and then get `0.0.0.0` for that
  domain over UDP and over TCP.

  The test pod runs Pi-hole's image, which carries `dig` and `curl`.
  `0.0.0.0` is the answer of FTL's default blocking mode `NULL`. The domain
  lies under the reserved TLD `.example`, so it is NXDOMAIN until it is
  denied, and the check does not depend on the blocklist download. FTL
  answers the API before it reloads its lists (`src/api/list.c` of FTL
  v6.8), so the smoke test asks again for up to 20 seconds.

  - Test: CI `check` job, report line `smoke`
  - Since: #68

## Decisions

DEC-28: `pihole` takes its compose file from the code block in `README.md`
of pi-hole/docker-pi-hole, and its `Source` line names that README
(Pi-hole). The repository ships no other compose file for Pi-hole alone.
`examples/docker-compose-caddy-proxy.yml` adds Caddy on a network of its
own with an external volume, and Compose sources stop on both. `check` and
the registry gate verify only the SHA-256 of the file a `Source` line
names, so a README pins the compose file as a compose file would. A
designed recipe on the image was considered. The project ships a compose
example, which DEC-10 puts first, and its documentation starts from it.

DEC-30: `pihole` renders one Service `pihole` of type `ClusterIP`, with DNS
on port 53 over both TCP and UDP (Pi-hole). Kubernetes allows both
protocols on one Service port, as `powerdns` renders it. A Service per
protocol was considered. Clients would get two names for one DNS server,
and two LoadBalancer Services get two addresses unless the implementation
shares one. Exposing the Service, such
as with `type: LoadBalancer`, is left to the target, because whether a
load balancer serves TCP and UDP on one address depends on its
implementation.

## Verification

- AC-32 (RCP-37, RCP-80 to RCP-82): `check pihole --level deploys` passes
  in CI on each Kubernetes minor, and its smoke test gets `0.0.0.0` for
  the denied domain over UDP and over TCP. `tests/target.yml` without
  `applications.pihole.password` stops the compile with
  `Interpolation key 'applications.pihole.password' not found`.

## Implementation inventory

| Value | Setting |
|---|---|
| pihole | compose example in `README.md` of docker-pi-hole 2026.10.1 at `ffd0a48`, Pi-hole Core v6.5, Web v6.6.1 and FTL v6.8, `kubernetes` generator 1.18.0, level `deploys` (RCP-80 to RCP-82) |
