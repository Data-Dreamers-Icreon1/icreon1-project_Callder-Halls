# Calder Hollis account intelligence

**Know who to call on Monday, and why.**

A working prototype for a firm that is trying to win big clients. It reads the exports the firm already makes and, for each company, answers four questions:

- Who do I call?
- What do I do next?
- Why?
- What do we still not know?

Written rules make every decision. The AI only reads notes and explains, and code checks its answers. All companies, records and figures are **synthetic**: the firm, Calder Hollis, is fictional.

Team Data Dreamers (Prithvi Gali and Nafeisha), CDA 650, Fall 2026. Industry partner: Icreon.

## Start here

| If you want to | Open |
| --- | --- |
| Understand the whole project | `materials/Project Handbook.pdf` (the project book: the problem, the data, every experiment, the steps to replicate) |
| See it without running it | `materials/Prototype demo - video.mp4` (nine minutes) |
| See the final slides | `materials/Final presentation - slides.pdf` |
| Hear what we learned in the course | `materials/Course reflection - video.mp4` (five minutes) |
| Run it | The next section |
| Change the code | `RULES.md`, then section 11 of the handbook |

## Run it with Docker (the quickest way)

You need only [Docker Desktop](https://www.docker.com/products/docker-desktop/).

1. Download this repository (the green **Code** button, then **Download ZIP**) and unzip it.
2. Open Docker Desktop.
3. Double-click **Open with Docker.command** (Mac) or **Open with Docker (Windows).bat** (Windows). Or, in a terminal in this folder:

```bash
docker compose up --build
```

The first time takes a few minutes. The pages are then at <http://127.0.0.1:8760>. Press Ctrl+C in that window to stop. `docs/docker.md` has the details.

## Run it without Docker

You need Python 3.12 or 3.13.

```bash
bash start.sh
```

This makes `.venv`, gets the packages, builds the list and opens the pages at <http://127.0.0.1:8760>. Leave the window open while you use the pages. On a Mac you can double-click **Open Calder Hollis.command** instead.

## Sign in

The sign-in is for the demonstration only. It is not security.

| Person | Role | Passcode |
| --- | --- | --- |
| Daniel Reyes | Account leader | `daniel-2026` |

After signing in, press **Open** under **The existing data**. The other people (three more account leaders, a marketing leader, management and a data admin) are in `config/roles.yaml`; write `offer: all` under `sign_in` there to be offered all of them.

## The demo in three minutes

Follow `docs/demo-daniel.md`: three Mondays with Daniel. Each week he presses **Add the data package** on the Today page, the list is built again, and the page says what changed. He writes back a note, asks the AI about one company, prepares a call, and opens the Forecast and the Trained model.

## Check that it works

```bash
python -m calder_abm.check_settings   # must print only: Settings: all read.
python -m calder_abm.pipeline         # must end: Evaluation: 76 of 76 checks matched.
python -m pytest -q                   # the whole suite, about 25 minutes
```

Run these from this folder with the project's Python (`.venv/bin/python` after `bash start.sh`). The tests build their own copy of the data and do not change `data/`. GitHub also runs the check **Runs in Docker** at every change: it builds the container on a clean machine and plays a short test.

## What is in this repository

| Folder or file | What it holds |
| --- | --- |
| `calder_abm/` | The pipeline: reading files, finding each row's company, the rules, the check against the answer key |
| `config/` | Every threshold, word and rule, as settings files |
| `dashboard/` | What each page says, worked out in Python; the forecast and the trained model |
| `server/` | The service the pages talk to (this computer only) |
| `web/` | The React pages and their built copy |
| `data/` | The synthetic source files and the answer key |
| `Data packages/` | Five weekly files for the demo |
| `practice/` | Made-up files in other shapes, used by the tests |
| `ai_answers/` | Saved AI answers, so the demo needs no key |
| `tests/` | The automated tests; `tests/browser/` plays the pages in a real browser |
| `docs/` | The demo script, Docker, the forecast, and `docs/reference.md` (every part in detail) |
| `materials/` | The handbook, the slides, the demo video and the course reflection video |
| `RULES.md` | The rules the code must keep |
| `PIPELINE.md` | The pipeline, step by step |

## Your own data

After sign-in, choose **A new folder** instead of the existing data, then add your own CSV or Excel exports on the page. The page says, table by table, what it can read and what it leaves out. A folder's files, notes and answers stay inside that folder and never mix with the demonstration data.

## Live AI (optional)

Everything in the demo plays from saved answers: no key, no internet, no cost. To send new questions to the model:

1. Copy `.env.example` to `.env` and set the key for the provider (one line). Add the line `CALDER_AI_LIVE=on`.
2. With Docker, build with the AI packages: `CALDER_WITH_AI=1 docker compose up --build`.

The key stays in `.env`, which Git and the Docker image leave out. The cost is shown before every call, and a person has to press the button.

## What it is not

- **Not proven on real data.** The checks show the rules work as written, not that they are right for a real firm.
- **Not a live connection to a CRM.** A person adds the weekly files.
- **Not an AI or a forecast that decides.** The Forecast and the Trained model are shown on a company's page and decide nothing.
- **Not proof of cause.** The marketing page shows what goes with progress. It never says a program caused a sale.

Known open issues are listed in section 10 of the handbook.
