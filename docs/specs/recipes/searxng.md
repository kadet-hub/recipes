# SearXNG

Covers: the recipe `searxng`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [included-recipes.md](../included-recipes.md): DEC-12
- [recipe-format.md](../recipe-format.md): RCP-40, RCP-42
- [security.md](../security.md): RCP-19
- [sources.md](../sources.md): DEC-20, DEC-23, RCP-37, RCP-39

SearXNG is a metasearch engine. It sends a query to other search engines
and merges their results without tracking its users. The project publishes
no chart and no releases. Every commit on `master` is published as the
image `docker.io/searxng/searxng`, tagged `<date>-<commit>` and `latest`.
Its compose file is `container/docker-compose.yml` of searxng/searxng. That
file replaced searxng/searxng-docker, now archived with a notice of
2026-03-28 that points to it, whose compose file also ran Caddy as a
reverse proxy.
`searxng` takes the file at commit `cccbc9e158b0ac3bb2158e9841a647a5bec57b57`
of 2026-11-02, SHA-256
`0e56d5fa968a06e441353261f3134e7cea620c8a81d45a890842aef6c4d3ee11`. The
commit is the `org.opencontainers.image.revision` of the image
`2026.11.2-cccbc9e15`, which `latest` pointed to on 2026-11-03. The compose
file and the image are AGPL-3.0-or-later.

| Service | Recipe |
|---|---|
| `core`, `docker.io/searxng/searxng:latest` | StatefulSet `searxng` on `2026.11.2-cccbc9e15`, with the claim `core-data` and `/etc/searxng` from the ConfigMap `searxng` (DEC-23) |
| `valkey`, `docker.io/valkey/valkey:9-alpine` | the included recipe `valkey` (DEC-20), which SearXNG connects to (DEC-24) |

The current compose file has no proxy service. The documentation leaves a
reverse proxy to the operator of a public instance. The recipe leaves
exposure to the target, as the `ports` row of Compose sources says.

The compose file bind-mounts `./core-config/` at `/etc/searxng`. The
documentation creates the directory empty and has the user write
`settings.yml` there. On a start without that file the entrypoint copies
the image's `settings.template.yml` and replaces its `secret_key` with a
random string. The recipe's ConfigMap holds the template's two settings,
`use_default_settings: true` and `server.image_proxy: true`. They are
values the image dictates, not text under RCP-42. The template enables only
the format `html`, so `/search?format=json` answers 403 until the target's
settings add `json`.

The secret key signs the URLs of the image proxy and hashes the names of
the keys SearXNG writes to Valkey. It is `applications.searxng.secret_key`,
which the target sets. It reaches SearXNG as `SEARXNG_SECRET`, which
overrides `server.secret_key` of the file (`searx/settings_defaults.py`).

SearXNG reaches Valkey through `SEARXNG_VALKEY_URL`,
`valkey://:<password>@valkey:6379/0`, with the password from the Secret
`valkey-auth`. The password is part of a URL, so it must not contain
characters a URL reserves. With the limiter off, as in the template,
SearXNG stores only the token of its link-token check there, whenever it
renders an HTML page (`searx/botdetection/link_token.py`). It checks the
connection once at start. If Valkey does not answer then, SearXNG runs
without it until it restarts (`searx/valkeydb.py`). The compose service's
arguments `--save 300 1 --save 60 1000 --loglevel warning` are not
rendered, because `valkey` keeps its own configuration (DEC-12).

- RCP-74: `searxng` MUST mount `settings.yml` from the ConfigMap `searxng`
  at `/etc/searxng` and set `SEARXNG_SECRET` from
  `applications.searxng.secret_key`, which the recipe leaves unset.

  Without the key the compile stops with
  `Interpolation key 'applications.searxng.secret_key' not found` (RCP-19,
  RCP-40).

  - Test: `check searxng`; manual: compile of `tests/target.yml` without
    the key
  - Since: #66

- RCP-185: `searxng` MUST have a readiness probe on `/healthz` of the
  port `http`, and no liveness probe.

  The compose file and the image define no health check. Without a
  readiness probe `rollout status` returned before SearXNG answered, which
  the open-webui-searxng example in kadet-hub/examples ran into. `/healthz`
  answers `OK` once the web app serves requests and does not depend on
  Valkey or on the search engines. A liveness probe on it would restart a
  pod that is only slow, which nothing upstream asks for.

  - Test: `check searxng` (`rollout status`, then RCP-75)
  - Since: #87

## Proof

`searxng` is at level `deploys`. `tests/target.yml` sets the secret key and
the Valkey password, and replaces the settings with the recipe's plus the
format `json`.

- RCP-75: The `tests/smoke` of `searxng` MUST get `OK` from `/healthz`
  through the Service and search for `kubernetes` with `format=json`
  through the Service, requiring the query and a list of results in the
  response. After it loads the start page, it MUST find the link token
  `SearXNG_limiter.token` in Valkey.

  The search engines may not answer from a CI runner, so the results may
  be empty and are not counted. The token needs SearXNG to reach Valkey
  with the password from `valkey-auth`. SearXNG checks that connection only
  at start, and on kind its pod can start before Valkey answers, so the
  smoke test restarts it first.

  - Test: CI `check` job
  - Since: #66

## Decisions

DEC-24: `searxng` connects SearXNG to the included recipe `valkey`
(SearXNG). The image's settings template sets no Valkey URL, so with the
compose file as it is SearXNG leaves the compose service `valkey` unused.
The documentation names Valkey for the limiter, SearXNG's bot protection,
with `valkey` as the host of its URL. Leaving the connection out was
considered. `valkey` would then run without a client and still require
its password, and no request of the smoke test could need both services
(RCP-39).

## Verification

- AC-28 (RCP-37, RCP-74, RCP-75): `check searxng --level deploys` passes
  in CI, its report lists the objects of `valkey` as included, and its
  smoke test finds the link token in Valkey. `tests/target.yml` without
  `applications.searxng.secret_key` stops the compile with
  `Interpolation key 'applications.searxng.secret_key' not found`.

## Implementation inventory

| Value | Setting |
|---|---|
| searxng | `container/docker-compose.yml` of searxng/searxng at `cccbc9e`, SearXNG `2026.11.2-cccbc9e15`, `kubernetes` generator 1.18.0, includes valkey, level `deploys` (RCP-74, RCP-75) |
