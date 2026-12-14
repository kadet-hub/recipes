# Paperless-ngx

Covers: the recipe `paperless-ngx`.

For every recipe: [recipe-format.md](../recipe-format.md), [sources.md](../sources.md), [proof.md](../proof.md) and [security.md](../security.md).

Named here, defined in other files:

- [distribution.md](../distribution.md): RCP-31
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
paperless-ngx API. The option runs release 4.1.0 of 2026-11-17 as
`docker.io/clusterzx/paperless-ai:4.1.0@sha256:ccc6cb3ef433ccf3bcf8ed5d27cb0d0e0802d3f567a80c2fae90ae7e7b6d32cd`.
4.0.0 rewrote paperless-ai as one Node.js process. The amd64 image of 4.1.0
is 118 MiB compressed, the arm64 image 111 MiB. With the default settings
its document chat downloads the embedding model
`Xenova/multilingual-e5-small` from Hugging Face into `/app/data/models`
the first time it indexes (`src/server/rag/service.ts` of
clusterzx/paperless-ai 4.1.0). Where the download fails, paperless-ai
logs it, still tags the document and searches by keywords only, as a run
of the proof without access to Hugging Face showed. The option sets no
resources. In a run outside this repository, paperless-ai 4.0.0 was
OOMKilled at a memory limit of `1Gi` while its first start embedded 6913
passages of 764 documents. 4.1.0 embeds with the same
`src/server/rag/localEmbedder.ts` and `embedWorker.ts`, 16 passages per
call in a worker thread with up to 4 threads, and its memory is not
measured. OCR is off by default and downloads PaddleOCR models on first
use.

The option, which a target includes as `recipes.paperless-ngx.ai`, renders
the StatefulSet `paperless-ngx-ai` with the claim `data` at `/app/data`, its
Service on port 3000 and the Secret `paperless-ngx-ai` (DEC-350). The
container's variables point paperless-ai at `http://paperless-ngx:8000/api`
with the provider `custom`, which takes any OpenAI-compatible endpoint,
Ollama's among them. The target sets the rest: the paperless-ngx user and
its API token, the endpoint, the model, its API key, and `JWT_SECRET`,
which signs the logins of paperless-ai's web interface. paperless-ai 4.1.0
stores the user's name and finds the user through the token. It warns
about a `JWT_SECRET` shorter than 32 characters and generates one when it
is unset (`src/server/config/store.ts`).

DEC-350: The option sets paperless-ai's settings as variables of the
container `paperless-ngx-ai` and mounts `/app/data/.env` read-only as a
seed with the API URL and the token. paperless-ai 4.x keeps its settings in
`/app/data/config.json` and reads `.env` only while neither `config.json`
nor `config.json.bak` exists. It then copies the file's values into
`config.json` once and marks the setup complete when the URL and the token
are set (`ConfigStore.load` in `src/server/config/store.ts`). No variable
marks the setup complete, and the automatic processing runs only once it is
(`src/server/processing/engine.ts`), so the seed stays. paperless-ai reads
the variable names of 3.x from its environment on every start. They win
over `config.json`, and the settings page shows them locked (`ENV_MAPPINGS`
in `src/server/config/legacy.ts`). A changed target therefore reaches an
instance whose `config.json` exists. The seed holds only what the setup
needs. paperless-ai copies the token into `config.json` on the claim, and
the endpoint's key and `JWT_SECRET` stay in the Secret. The whole settings
file as a seed, as for 3.0.9, was considered. paperless-ai would read it
only on the first start. Variables without a seed were considered too. On
an empty claim paperless-ai then waits for the web setup and processes
nothing.

The variables are those of the file that the option rendered for 3.0.9.
The keys of the Secret are named like the variables, and its key `env` is
the seed. dotenv 17.4.2, which reads the seed, ends a value without quotes
at `#` or a line break. A token that paperless-ngx generates is 40
hexadecimal characters.

A claim from 3.0.9 can stay. 4.1.0 reads the seed on its first start and
imports the old `documents.db` with the documents analyzed before
(`importLegacyDatabase` in `src/server/db/database.ts`). On 2026-12-14 the
rendering of this recipe was applied over a running 1.0.2 on kind. The API
server took every object, the log named one imported document, the next scan
queued none, and a second document got its title from paperless-ai.

A target that replaced the settings file of 1.0.2 has to change. The README
of 1.0.2 named `secrets.settings.string_data.env.value` as the place for
settings. 4.1.0 copies that file into `config.json` once, and the variables
of the option win over `config.json` on every start. A target
with another provider in the file would compile and then use `custom`. The version
after 1.0.2 is therefore a major one (RCP-31), and the README has the steps
of the upgrade.

With the setup complete, paperless-ai scans paperless-ngx 3 seconds after
start and then every 30 minutes, and a failed scan waits for the next. Its
`HEALTHCHECK` requests `/health` with Node.js, as the image has no curl,
and becomes the readiness probe with an interval of 30 seconds and a
timeout of 10. `/health` checks only paperless-ai's own database.

The seed creates no login account, and the web setup answers without a
login until the first account exists (`preHandler` in
`src/server/http/app.ts`). The first visitor of the web interface creates
it. An account reads the text of every document the token reaches through
`/api/documents/:id` and changes the settings that no variable sets. The
tagging runs without an account. The image sets no `USER`. The option drops
every capability and privilege escalation, as paperless-ai's own compose
file does.

- RCP-72: With the option `ai`, `paperless-ngx` MUST render paperless-ai
  with its settings from `applications.paperless-ngx.ai.user`, `.token`,
  `.url`, `.model`, `.api_key` and `.jwt_secret`, which the target sets.
  Without the option it MUST render no object of paperless-ai.

  Revised in #196: the settings were the file `/app/data/.env`
  alone, which paperless-ai 4.x reads only on its first start (RCP-482).

  - Test: `check paperless-ngx`; manual: compile of `tests/target.yml`
    without the option
  - Since: #63, #196

- RCP-482: With the option `ai`, `paperless-ngx` MUST set each setting of
  RCP-72 as a variable of the container `paperless-ngx-ai`, the token, the
  endpoint's key and `JWT_SECRET` from keys of the Secret
  `paperless-ngx-ai`. It MUST mount the key `env` of that Secret read-only
  as `/app/data/.env`, with only `PAPERLESS_API_URL` and
  `PAPERLESS_API_TOKEN`.

  The variables reach paperless-ai on every start, the seed only on the
  first (DEC-350).

  - Test: `check paperless-ngx --level deploys`, the check of
    `config.json` in RCP-73
  - Since: #196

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
  `ai` it MUST find that `/app/data/config.json` marks the setup complete
  and stores a provider other than `custom`, restart `paperless-ngx-ai`
  once the document exists, reach `/health` through its Service, and then
  find the document under the title of the endpoint's reply through the
  API.

  Consuming the file needs the consumer, the task queue in Valkey, the
  database and the claim `media`. The title needs paperless-ai to read the
  document with the token, call the endpoint and write the title back.
  paperless-ai scans at start and then every 30 minutes, and on kind its
  pod can start minutes before paperless-ngx answers, so the restart makes
  the check independent of that order. `config.json` exists before the
  restart, so afterwards paperless-ai reads it and not the seed, and the
  title needs the variables of RCP-482 to win over the file's provider.
  Revised in #196: the check of `config.json`, for paperless-ai 4.1.0.

  - Test: CI `check` job
  - Since: #63, #196

## Decisions

DEC-22: paperless-ai is the option `ai` of `paperless-ngx`, designed on its
image like a designed recipe (Paperless-ngx). It runs only against a
paperless-ngx API and needs a token of it. A recipe of its own was
considered. clusterzx/paperless-ai ships a compose file, which would be its
source (DEC-10), and that file sets `network_mode`, `cap_drop` and
`security_opt`, on which Compose sources stop. paperless-ai reads its
settings only from the file `/app/data/.env`, which its web setup writes.
The option renders that file from a Secret, so the target sets every
setting, and the web setup and the settings page cannot save. Revised in
#196: paperless-ai 4.x reads that file only on its first start, and
the option sets the settings as variables (DEC-350).

## Verification

- AC-27 (RCP-37, RCP-72, RCP-73, RCP-482): `check paperless-ngx --level
  deploys` passes in CI, its report lists the objects of `postgresql` and
  `valkey` as included and `cnpg` as installed, and its smoke test finds
  the PDF copied into `consume` through the API, then the migrated seed in
  `config.json`, and then the document under the title that
  paperless-ai set from the stub's reply. `tests/target.yml` without the
  option `ai` compiles
  without the objects of `paperless-ngx-ai`.

## Implementation inventory

| Value | Setting |
|---|---|
| paperless-ngx | `docker/compose/docker-compose.postgres.yml` of paperless-ngx 3.4.1, `kubernetes` generator 1.18.0, includes postgresql and valkey, option `ai` with paperless-ai 4.1.0, level `deploys` (RCP-72, RCP-73, RCP-482, DEC-350) |
