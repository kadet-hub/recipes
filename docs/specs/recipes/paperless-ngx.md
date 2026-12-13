# Paperless-ngx

Covers: the recipe `paperless-ngx`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [recipe-format.md](../recipe-format.md): DEC-16
- [sources.md](../sources.md): DEC-10, DEC-20, DEC-21, RCP-37

Paperless-ngx is a document management system that runs OCR on scanned
documents and keeps them searchable. The project publishes no chart. Its
repository ships compose files in `docker/compose/`, one per database, each
also in a variant with Tika and Gotenberg for office documents.
`paperless-ngx` takes `docker-compose.postgres.yml` of v3.4.1, the newest
release on 2026-11-03, at commit `b67cfdf3fdfcde4883c4ac136c8545835f679d21`,
SHA-256 `85206b8ae6cd74db70998de6479b4c1f7b50c077772a1af2c026c9ecb35b689c`.
Its `env_file`, `docker-compose.env` in the same directory, sets only
`PAPERLESS_SECRET_KEY`, to `change-me`. Every compose file of the directory
also mounts the directories `./export` and `./consume`, which the
repository does not contain (DEC-21). The compose file and the image are
GPL-3.0. The recipe takes from them what the image dictates, such as
variable names, paths and the port, and copies no text, as DEC-16 reads it
for a copyleft chart.

| Service | Recipe |
|---|---|
| `webserver`, `ghcr.io/paperless-ngx/paperless-ngx:latest` | StatefulSet `paperless-ngx` on `3.4.1`, the tag `latest` pointed to, with the claims `data`, `media`, `consume` and `export` |
| `db`, `docker.io/library/postgres:18` | the included recipe `postgresql` (DEC-20) |
| `broker`, `docker.io/valkey/valkey:9-alpine` | the included recipe `valkey` (DEC-20) |

Paperless-ngx reads the database's host, name, user and password from the
Secret `<cluster>-app` of `postgresql`. The compose file sets the host `db`
and relies on the image's default `paperless` for the rest. It reaches
Valkey as `redis://:<password>@valkey:6379`, with the password from the
Secret `valkey-auth`, where the compose file has `redis://broker:6379`. The
password is part of a URL, so it must not contain characters a URL
reserves. The image's `HEALTHCHECK` requests port 8000 with `curl` and
becomes the readiness probe. The image starts as root and runs
paperless-ngx as the user `paperless`, UID 1000, so the target's namespace
needs the Pod Security level `baseline`. The compose file creates no
account. Paperless-ngx asks for a superuser on the first visit of its web
interface.

## The option `ai`

paperless-ai, MIT, analyzes the documents of a paperless-ngx instance with
an LLM and sets their title, tags and correspondent through the
paperless-ngx API. Its newest release is 3.0.9 of 2025-11-04, which the
option runs as
`docker.io/clusterzx/paperless-ai:3.0.9@sha256:2b65888163fd59716f1c8285b31c5bd0b30c9c3c192c42b516688e3887d4ba60`.
Its amd64 image is 4.3 GiB compressed, as it carries PyTorch next to
Node.js, and 8.2 GiB unpacked. containerd keeps a compressed layer until
it has unpacked it, so the pull needs about 12 GiB on the node at once.
The arm64 image is 0.6 GiB. On start its search service downloads two
models from Hugging Face.

The option, which a target includes as `recipes.paperless-ngx.ai`, renders
the StatefulSet `paperless-ngx-ai` with the claim `data` at `/app/data`, its
Service on port 3000 and the Secret `paperless-ngx-ai`, mounted as
`/app/data/.env` (DEC-22). The file points paperless-ai at
`http://paperless-ngx:8000/api` with the provider `custom`, which takes any
OpenAI-compatible endpoint, Ollama's among them. The target sets the rest:
the paperless-ngx user and its API token, the endpoint, the model, its API
key, and `JWT_SECRET`, which signs the logins of paperless-ai's web
interface and is a fixed string when unset (`routes/auth.js` of
clusterzx/paperless-ai 3.0.9).

paperless-ai checks the file at start: the token against `/api/documents/`
and one chat completion at the endpoint. It repeats the check every 5
seconds, up to 60 times, and then stays unconfigured until it restarts.
Once configured, it analyzes the documents at start and every 30 minutes.
Its `HEALTHCHECK`, `/health`, becomes the readiness probe and checks only
paperless-ai's own database. The route that `routes/setup.js` serves has
the configuration check commented out.

`/setup` answers without a login. A `POST` to it points paperless-ai's API
client at the URL it names until the pod restarts, before writing the file
fails. The web setup creates the login user only after it has written the
file, so with the option the web interface has no user. The tagging runs
without one. The image sets no `USER`. The option drops every capability
and privilege escalation, as paperless-ai's own compose file does.

- RCP-72: With the option `ai`, `paperless-ngx` MUST render paperless-ai
  with `/app/data/.env` from a Secret, whose values come from
  `applications.paperless-ngx.ai.user`, `.token`, `.url`, `.model`,
  `.api_key` and `.jwt_secret`, which the target sets. Without the option
  it MUST render no object of paperless-ai.

  - Test: `check paperless-ngx`; manual: compile of `tests/target.yml`
    without the option
  - Since: #63

## Proof

`paperless-ngx` is at level `deploys`, with `cnpg` installed through
`postgresql`. `tests/target.yml` sets a secret key other than the compose
file's `change-me`, which paperless-ngx 3.4.1 refuses at start
(`src/paperless/settings/__init__.py`), runs one PostgreSQL instance and
includes the option `ai`. It adds two
components that only the proof uses. `paperless-ngx-llm` runs busybox's
`httpd` with a script that answers every chat completion with the same
reply, the title `tagged by paperless-ai`. The Job `paperless-ngx-token` waits until paperless-ngx has migrated
its database, then creates the superuser `admin` and its API token with
the value the option's settings name, through `manage.py shell`. A real
LLM is not tested.

- RCP-73: The `tests/smoke` of `paperless-ngx` MUST copy a PDF into the
  claim `consume` and find the document by its text through
  `/api/documents/` on the Service port as the superuser. With the option
  `ai` it MUST restart `paperless-ngx-ai` once the document exists, reach
  `/health` through its Service, and then find the document under the
  title of the endpoint's reply through the API.

  Consuming the file needs the consumer, the task queue in Valkey, the
  database and the claim `media`. The title needs paperless-ai to read the
  document with the token, call the endpoint and write the title back.
  paperless-ai gives up on the API after its 60 tries and analyzes at
  start, and on kind its pod can start minutes before paperless-ngx
  answers, so the restart makes the check independent of that order.

  - Test: CI `check` job
  - Since: #63

## Decisions

DEC-22: paperless-ai is the option `ai` of `paperless-ngx`, designed on its
image like a designed recipe (Paperless-ngx). It runs only against a
paperless-ngx API and needs a token of it. A recipe of its own was
considered. clusterzx/paperless-ai ships a compose file, which would be its
source (DEC-10), and that file sets `network_mode`, `cap_drop` and
`security_opt`, on which Compose sources stop. paperless-ai reads its
settings only from the file `/app/data/.env`, which its web setup writes.
The option renders that file from a Secret, so the target sets every
setting, and the web setup and the settings page cannot save.

## Verification

- AC-27 (RCP-37, RCP-72, RCP-73): `check paperless-ngx --level deploys`
  passes in CI, its report lists the objects of `postgresql` and `valkey`
  as included and `cnpg` as installed, and its smoke test finds the PDF
  copied into `consume` through the API, and then under the title that
  paperless-ai set from the stub's reply. `tests/target.yml` without the
  option `ai` compiles
  without the objects of `paperless-ngx-ai`.

## Implementation inventory

| Value | Setting |
|---|---|
| paperless-ngx | `docker/compose/docker-compose.postgres.yml` of paperless-ngx 3.4.1, `kubernetes` generator 1.18.0, includes postgresql and valkey, option `ai` with paperless-ai 3.0.9, level `deploys` (RCP-72, RCP-73) |
