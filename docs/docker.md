# Running the prototype with Docker

The same prototype as `bash start.sh`, in a container: the pages, the service behind them, the synthetic data and the
saved AI answers. It runs the same way on a Mac, on Windows and on Linux, and it needs no Python on the computer.

## Start it

You need Docker Desktop (Mac, Windows) or Docker Engine with Compose (Linux).

**With one double-click:** open Docker Desktop, then double-click **Open with Docker.command** (Mac) or **Open with
Docker (Windows).bat** in the project folder. It builds, starts, and opens the pages in the browser; if Docker is
missing or not running it says so in one sentence. After that first time the container is also in Docker Desktop
(under Containers, `calder-hollis`), with its own Start and Stop buttons. The Windows starter has not been tried on a
Windows computer.

**With one command**, from the project folder:

```bash
docker compose up --build
```

The first start needs the internet once: Docker downloads its Python image and the packages. Then the container puts
the synthetic data in its volume, builds the account list (about ten seconds, with the saved AI answers) and starts the
pages. Open <http://127.0.0.1:8760> and sign in as **Daniel Reyes**, passcode `daniel-2026`.

- Stop it: Ctrl-C in that window, or `docker compose down`. The account list, notes and the record are kept.
- Start again from the synthetic data: `docker compose down -v` (removes the volume), then `docker compose up`.
- Without Compose:

  ```bash
  docker build -t calder-hollis .
  docker run --rm -p 127.0.0.1:8760:8760 -v calder-data:/data calder-hollis
  ```

The pages answer on this computer only. The port is published on 127.0.0.1, and the service still refuses any
address that is not this computer's, as it does outside Docker.

If the prototype already runs on this computer with `start.sh`, it holds port 8760: stop it first, or publish the
container on another port (`-p 127.0.0.1:8770:8760`, then open <http://127.0.0.1:8770>).

## Checked at every change

On GitHub, the check **Runs in Docker** (`.github/workflows/docker.yml`) does this on a clean computer whenever the
project changes: `docker compose up --build`, wait until the pages answer, sign in as Daniel Reyes, count his 30
companies, start a new folder, stop the container and start it again, and see that the folder was kept
(`docker/smoke.py`; run it yourself with `python3 docker/smoke.py`). No key is used.

## What is where

| In the image (the same for everyone) | In the volume `/data` (this computer's own) |
|---|---|
| The program, the built pages (`web/dist`) | The account list (`calder_abm.db`), built on the first start |
| The settings (`config/`) | A copy of the synthetic data, made on the first start |
| The synthetic data and the saved AI answers | Notes, the record of what was done, added files, a person's own folders of data |
| No key, ever | The partner view (`Calder-Hollis-Partner-View.html`) |

The container runs as a person of its own (`calder`), who may write to `/data` only.

## Settings when it starts

| Setting | What it does | Default |
|---|---|---|
| `CALDER_SIGN_IN` | Who the sign-in offers: `all`, or ids from `config/roles.yaml` (`daniel,anne`) | Daniel only (`sign_in` in `config/roles.yaml`) |
| `CALDER_BUILD_AI` | How the first build reads the notes: `saved` (the saved AI answers), `off` (the phrase list only) or `live` | `saved` |
| `CALDER_AI_LIVE` | `on` allows a live call to an AI model; anything else shows saved answers only | `off` |

With Compose, put them under `environment:` in `compose.yaml`, or in `.env`. With `docker run`, use `-e`, for example
`-e CALDER_SIGN_IN=all`.

## The AI key

Nothing about AI is needed for the demo: the saved answers come with the image. For live AI:

1. Copy `.env.example` to `.env` and fill in the key for the provider you use (one line). Add the line
   `CALDER_AI_LIVE=on`.
2. Build with the AI packages: `CALDER_WITH_AI=1 docker compose up --build`.

Once that is done, you are all set. The key is read from `.env` when the container starts. It is never copied into the
image (`.dockerignore` leaves `.env` out), and it is never shown on a page.

## A company's own settings

Every settings file can be replaced when the container starts, without building again: mount it over the one in the
image, read-only. For example, a cover for a holiday, in a copy of `config/roles.yaml`:

```yaml
# compose.override.yaml
services:
  calder:
    volumes:
      - ./my-settings/roles.yaml:/app/config/roles.yaml:ro
```

The settings are checked when the service starts; a mistake is named in the window and the pages do not start. A
date in the settings (a cover's `from` and `to`, for example) is measured against the list's review dates, which follow
the data (November 11, 2026 for the synthetic data), not against the calendar.

## Tests in the container

For the project folder only: a copy unzipped from the zip that is sent to a teammate carries no tests.

From a Git clone of the project, on a Mac or Linux:

```bash
docker compose build
docker run --rm --network none --user root -v calder-test-tmp:/work -v "$PWD/.git:/app/.git:ro" --entrypoint sh calder-hollis:local -c \
  'unset CALDER_DATA_DIR CALDER_PARTNER_OUT CALDER_AI_LIVE CALDER_BUILD_AI; export HOME=/work/home TMPDIR=/work/tmp; mkdir -p "$HOME" "$TMPDIR"; cd /app && python -m pytest -q -p no:cacheprovider --basetemp=/work/tmp/pt'
docker volume rm calder-test-tmp
```

It takes about half an hour, with no network. Its temporary files need about 4 GB, so they go in the volume
`calder-test-tmp` (a temporary folder in memory of 3 GB is too small: tests then fail for want of space). The project's
`.git` is lent to the container, read-only, because the image is not a clone: 37 tests check what a clone says and
reads ("git checkout config/today.yaml", which copy this is). Without it the program rightly says "unzip the file you
were sent again" instead, and those tests fail.

The browser checks (`tests/browser/pages.py`, `search.py`, `a11y.py`) run from the computer against
<http://127.0.0.1:8760> while the container runs.

## Comparing AI models in the container

The comparison of three models on the same 134 notes (`docs/ai-model-decision.md`) is kept as saved answers. It is
scored again with no network and no key:

```bash
docker run --rm --network none --user root --entrypoint sh calder-hollis:local -c 'unset CALDER_DATA_DIR; cd /app && \
  python -m calder_abm.evaluate --ai-notes tests/fixtures/notes_reworded.csv --compare candidates --from-runs \
  ai_answers/runs/20261107T222548Z_candidates_anthropic* ai_answers/runs/20261107T230411Z_candidates_openai* \
  ai_answers/runs/20261107T232557Z_candidates_google*'
```

A new live comparison calls the models and costs money. With the keys in `.env` and an image built with
`CALDER_WITH_AI=1`, it is `CALDER_AI=live python -m calder_abm.evaluate --ai-notes tests/fixtures/notes_reworded.csv
--compare candidates --runs 3` in the container (`docker compose run --rm --entrypoint python calder -m
calder_abm.evaluate ...`). From the recorded runs, three runs of the three models cost about $0.36 at most. The
step-up models cost 2.5 to 20 times more per token (`config/ai_reader.yaml`). Agree the cost before any live run.

## Known limits

- The page's footer says "This copy: app" with no date or commit: the image holds no Git history and no `VERSION` file.
- The times the service writes (the footer's "started") are the container's clock, UTC.
- One copy at a time per port: the container is not part of `start.sh`'s "only the newest copy runs".
