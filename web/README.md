# The React pages

The prototype's pages are React (the build plan), and `bash start.sh` opens them. The rules, the data, the AI calls and every word and number on a page stay in Python. The earlier Streamlit dashboard (`app.py`, `bash start.sh --old`) stays as the backup until after the speed run.

**What is here (steps R0 to R2, and Overview and Marketing of step R3):** the sign-in screen; the frame every page shares (the menu of the person's pages, who is signed in, Sign out); Today (the week's data package and a file of one's own, what was read, the row of marks, the four counts, the headings, what changed day by day, Start again); Pipeline; a company's page (the labels, the next step, Prepare the call, Ask AI, Write back what happened, the questions to confirm, Background and proof); For the partners; and, for the other sign-ins, Overview (management) and Marketing (the marketing leader and management). The whole demo script plays on these pages (`tests/test_demo_script_react.py`). Open data, the data admin's page, is the rest of step R3: it is in the data admin's menu and says that it is still in the dashboard.

## Open it

From the project folder:

```bash
bash start.sh
```

It gets the service's packages the first time (with the internet, once), builds the list when needed, starts the service at the first free port from 8760 and, on a Mac, opens the browser. Or by hand: `.venv/bin/pip install -r requirements.txt` once, then `.venv/bin/python -m server` and open <http://127.0.0.1:8760>. Close the window (or press Ctrl-C) to stop it. Node is not needed: the built pages are in `web/dist/`.

## How it is put together

| Part | Where |
|---|---|
| The rules and the data, unchanged | `calder_abm/`, `dashboard/*.py` |
| Each page as plain data: every word, number, group and order | `dashboard/views/` |
| The service: sign-in, what each person may see, the data as JSON, the built pages | `server/` |
| The pages, which only draw what the service sends | `web/src/` |
| The built pages: a page, a script, a style sheet and the typefaces | `web/dist/` |

- **Python decides, React draws.** Nothing is counted, grouped, ordered or worded in the browser: one module a page in `dashboard/views/` (`monday.py`, `today.py` for what is added, `pipeline.py`, `account.py`, `ask_ai.py`, `proof.py`, `partners_page.py`, with `frame.py`, `sign_in.py` and `words.py`). The earlier dashboard draws the same pages from the same functions, and tests hold the two side by side (`tests/test_views_monday.py`, `tests/test_server_pipeline.py`, `tests/test_server_account.py`, `tests/test_server_partners.py`). Even Pipeline's search and switches narrow the lines in Python.
- **The service checks every request.** Who is signed in is a cookie the page's script cannot read; restarting the service signs everyone out. What a person sees comes from their role in `config/roles.yaml`, as on the dashboard: their pages, and an account leader only their own companies. A change must come from the page itself (the header `X-Calder: 1`), and a request must be addressed to this computer. It is a demonstration sign-in, not real security.
- **Nothing comes from the internet.** The script, the styles and both typefaces are files in `web/dist/assets/`, served by the service, and the pages may load nothing else (`Content-Security-Policy`). The service records nothing about a request.

The addresses:

| Address | What |
|---|---|
| `GET /api/session` | Who is signed in, their pages and what they may do; or, signed out, what the sign-in screen shows |
| `POST /api/session` | Sign in: `{"person": "daniel", "passcode": "…"}` |
| `DELETE /api/session` | Sign out |
| `GET /api/monday` | Today on every review date, for the person signed in, with the week's data package and Start again |
| `POST /api/monday/package` | Add a data package by name: `{"name": "…"}` |
| `POST /api/monday/screen?ai=` | Add new data, before anything is added: what the tool can read in the chosen files, table by table (a form with the files; nothing is stored). With `ai=true`, pressed on the button that carries the cost, the model proposes how to read a table the rules do not know: it is sent headings only |
| `POST /api/monday/files` | Add the chosen files (a form with the files, and in `headings` the proposals the person left ticked, each with the seal the service gave it) |
| `POST /api/monday/start-again` | Take every added file and every note written here off the list |
| `GET /api/record.csv`, `GET /api/record.xlsx` | The record of what was done: the signed-in person's own rows, as a file to keep (`dashboard/record.py`, RULES.md rule 35) |
| `GET /api/pipeline?review=&q=&act_now=&files=&owner=` | Pipeline: the lines narrowed and counted in Python |
| `GET /api/accounts?review=` | The companies the person may open, and the one to open first |
| `GET /api/accounts/{id}?review=` | A company's page |
| `GET /api/accounts/{id}/proof?review=` | Background and proof, read when it is opened |
| `GET /api/accounts/{id}/call-sheet?review=&download=` | The call sheet, as it prints, or as a download |
| `GET`, `POST /api/accounts/{id}/ask` | Ask AI: the box, and a question (a saved answer, or a live call only with `live` and a key, after the cost was shown) |
| `POST /api/accounts/{id}/notes`, `DELETE /api/accounts/{id}/notes/{note}?review=` | Write back what happened, and take a note back |
| `GET /api/partners?review=&period=` | For the partners |
| `GET /api/partners/programs/{id}?review=`, `GET /api/partners/sheet?review=&period=` | A program's companies, and the sheet to download |

Any other address under `/api/` answers 404. Every other address opens the pages, so a link to a page works.

## Change a page

This needs Node 20 or newer.

```bash
cd web
npm install
npm run build
```

Commit `web/dist/` with the change. The build writes a fingerprint of its sources into `web/dist/source.sha256`; `tests/test_server.py` fails while the built pages are older than `web/src`, and `python -m server` says so when it starts.

To work on a page with it reloading as you edit, keep `python -m server` running and, in `web/`, run `npm run dev`, then open <http://localhost:5173>. Its requests to `/api` go to the service. (The development server of this version of Vite should not be left running: `npm audit` reports a known problem in it, fixed by the newer Vite of step R4. The built pages do not use it.)
