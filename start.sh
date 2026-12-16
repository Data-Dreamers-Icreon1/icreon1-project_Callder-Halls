#!/usr/bin/env bash
# Start the prototype: set it up the first time, build the account list when it is missing or was built by an older
# version of the rules, stop any older copy of the pages that runs on this computer, and open the pages (React, served
# by python -m server, on this computer only) at the first free port from 8760.
#   bash start.sh          the React pages, at the first free port from 8760 (the browser opens on a Mac)
#   bash start.sh --old    the earlier Streamlit dashboard, at http://127.0.0.1:8741 (or the next free port; the browser opens on a Mac)
# The files to double-click (Open Calder Hollis.command and Open the earlier dashboard.command in the project folder,
# Open the prototype.command in the teammate zip) only run this file, with CALDER_BUILD_AI=saved: the build then uses
# the saved AI answers, as the presenting computer does, and the pages are started without CALDER_AI. By hand, the
# build uses CALDER_AI as set in your shell (off when it is not set); for the saved AI answers run:
# CALDER_AI=saved bash start.sh
#
# Afterwards exactly one copy of the pages runs on this computer, the newest (server/copies.py): an older copy is
# stopped, but only once this one is ready to start, and a newer copy is left running (then this one does not start,
# the browser opens the newer one, and the status is 4). Nothing but a copy of the prototype is ever stopped. The
# earlier dashboard is touched only with --old. Git is never run: on a Mac without the developer tools, running Git
# opens a box that asks to install them. This is the bash of a Mac (3.2): no associative arrays, no mapfile.
set -uo pipefail
cd "$(dirname "$0")" || exit 1
OLD=""
if [ "${1:-}" = "--old" ]; then OLD="--old"; fi
BUILD_AI="${CALDER_AI:-${CALDER_BUILD_AI:-off}}"
unset CALDER_BUILD_AI

# Python 3.12 or 3.13. 3.14 and newer have no ready-made pandas 2.2.3 and try to build it for many minutes. On a Mac,
# /usr/bin/python3 is Apple's 3.9, which cannot install the packages, and without the developer tools running it opens
# a box that asks to install them: it is never run.
good_python() { "$1" -c 'import sys; sys.exit(0 if (3, 12) <= sys.version_info[:2] <= (3, 13) else 1)' 2>/dev/null; }
PY=""
for name in python3.13 python3.12 python3 /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 /Library/Frameworks/Python.framework/Versions/3.12/bin/python3 /opt/homebrew/bin/python3.13 /usr/local/bin/python3.13 /opt/homebrew/bin/python3.12 /usr/local/bin/python3.12; do
  found=$(command -v "$name" 2>/dev/null) || continue
  if [ "$found" = /usr/bin/python3 ]; then continue; fi
  if good_python "$found"; then
    PY="$found"
    break
  fi
done
# What python3 is here, for a message, without running Apple's stand-in.
seen_python() {
  local found
  found=$(command -v python3 2>/dev/null) || { echo "no python3"; return; }
  if [ "$found" = /usr/bin/python3 ]; then echo "only Apple's python3"; else "$found" --version 2>&1 | head -n 1; fi
}
# Where to get Python: the Mac's own page on a Mac, the general one elsewhere.
PYTHON_AT="https://www.python.org/downloads/"
if [ "$(uname)" = "Darwin" ]; then PYTHON_AT="https://www.python.org/downloads/macos/"; fi
# A Python for server/copies.py, which needs the standard library only: this folder's own, or the one found above.
std_python() {
  if [ -x .venv/bin/python ] && .venv/bin/python -c "import sys" 2>/dev/null; then echo .venv/bin/python; elif [ -n "$PY" ]; then echo "$PY"; fi
}
copies() {
  local python
  python=$(std_python)
  if [ -z "$python" ]; then return 0; fi
  "$python" -m server.copies "$@"
}
# Two small files of this window in the temporary folder: the port of a newer copy, and the installer's lines.
PORTFILE=$(mktemp "${TMPDIR:-/tmp}/calder-port.XXXXXX" 2>/dev/null) || PORTFILE=""
LOG=$(mktemp "${TMPDIR:-/tmp}/calder-setup.XXXXXX" 2>/dev/null) || LOG=""
# Remove them; only a plain file is ever removed.
forget() {
  local file
  for file in "$@"; do
    if [ -n "$file" ] && [ -f "$file" ]; then rm -f "$file"; fi
  done
}
open_now() {
  if [ -n "$1" ] && [ "$(uname)" = "Darwin" ]; then open "http://127.0.0.1:$1/"; fi
}
# The copy that runs is newer than this one: the browser opens it, and this one does not start.
newer_is_running() {
  open_now "$(head -n 1 "$PORTFILE" 2>/dev/null)"
  forget "$PORTFILE" "$LOG"
  exit 4
}
# Something went wrong: say it in plain words, say which copy still runs (it was not touched), and stop here.
fail() {
  echo
  local line
  for line in "$@"; do echo "$line"; done
  if [ -n "$(std_python)" ]; then copies running $OLD; fi
  forget "$PORTFILE" "$LOG"
  exit 1
}
# A long step: its own lines go to a log file, and every ten seconds the window says it is still working.
quietly() {
  local ticker status
  (
    n=0
    while sleep 10; do
      kill -0 $$ 2>/dev/null || exit 0
      n=$((n + 10))
      echo "  Still working: $n seconds so far. Leave this window open."
    done
  ) &
  ticker=$!
  "$@" >"${LOG:-/dev/null}" 2>&1
  status=$?
  kill "$ticker" 2>/dev/null
  wait "$ticker" 2>/dev/null
  return $status
}
# Why the installer failed, in one sentence, then its last lines for whoever helps.
installer_failed() {
  echo
  if grep -qiE "No space left on device" "$LOG" 2>/dev/null; then
    echo "The disk is full. Free some space, then start this again."
  elif grep -qiE "Permission denied|Read-only file system" "$LOG" 2>/dev/null; then
    echo "This folder cannot be written to, so the prototype cannot set itself up here. Copy the whole folder into your Documents folder, then start the copy."
  elif grep -qiE "Could not find a version|No matching distribution|Failed to establish|Name or service not known|nodename nor servname|name resolution|ProxyError|Proxy|SSLError|CERTIFICATE_VERIFY_FAILED|timed out|Network is unreachable|Connection refused|Connection reset|RemoteDisconnected|Max retries" "$LOG" 2>/dev/null; then
    echo "The packages could not be downloaded. The first start needs the internet: connect to the internet, then start this again."
  else
    echo "The packages could not be installed."
  fi
  echo "The installer's last lines, for whoever helps you:"
  if grep -q "^ERROR" "$LOG" 2>/dev/null; then grep "^ERROR" "$LOG" | tail -n 3; else tail -n 4 "$LOG" 2>/dev/null; fi | cut -c 1-300 | sed 's/^/  /'
}
# Why the account list could not be built, in one sentence, then its last line or lines for whoever helps. A full disk
# and a folder that cannot be written get the installer's own sentences, not six lines of a traceback.
build_failed() {
  echo
  if grep -qiE "No space left on device|disk is full" "$LOG" 2>/dev/null; then
    echo "The disk is full. Free some space, then start this again."
    echo "The last line of the build, for whoever helps you:"
    tail -n 1 "$LOG" 2>/dev/null | cut -c 1-300 | sed 's/^/  /'
  elif grep -qiE "Permission denied|Read-only file system|readonly database" "$LOG" 2>/dev/null; then
    echo "This folder cannot be written to, so the account list cannot be built here. Copy the whole folder into your Documents folder, then start the copy."
    echo "The last line of the build, for whoever helps you:"
    tail -n 1 "$LOG" 2>/dev/null | cut -c 1-300 | sed 's/^/  /'
  else
    echo "The account list could not be built. Its last lines, for whoever helps you:"
    tail -n 6 "$LOG" 2>/dev/null | cut -c 1-300 | sed 's/^/  /'
  fi
}

# 1. Which copy this is.
echo
if [ -n "$(std_python)" ]; then
  copies this
else
  if [ -f VERSION ]; then echo "Calder Hollis prototype, the copy of $(head -n 1 VERSION | tr -cd '[:print:]')."; else echo "Calder Hollis prototype."; fi
  echo "Its folder: $PWD"
fi

# 2. A newer copy is running: open it, and set nothing up here.
copies newer $OLD ${PORTFILE:+--port-file "$PORTFILE"}
if [ $? -eq 4 ]; then newer_is_running; fi

# 3. The set-up, once. A folder that cannot be written cannot be set up; one that was set up still opens.
SAID=""  # set once a step of the set-up said something: an empty line comes before the first
said() {
  if [ -z "$SAID" ]; then echo; fi
  SAID=1
  echo "$1"
}
# (An empty folder is made and taken away again: nothing is left, and no file is ever removed.)
if ! mkdir .calder-write-check 2>/dev/null; then
  if [ ! -d .venv ]; then
    fail "This folder cannot be written to, so the prototype cannot set itself up here: $PWD" \
      "Copy the whole folder into your Documents folder, then start the copy."
  fi
  # The pages open only when the account list is there and current: it cannot be built in such a folder. (The
  # window used to say "The pages open", then show a traceback and "This copy cannot start".)
  LIST=data/calder_abm.db
  if ! .venv/bin/python -m calder_abm.db "$LIST" >/dev/null 2>&1; then
    fail "This folder cannot be written to, and its account list is not built yet, so this copy cannot start here: $PWD" \
      "Copy the whole folder into your Documents folder, then start the copy."
  fi
  said "This folder cannot be written to. The pages open, but adding data and writing notes will not work."
  echo "Copy the whole folder into your Documents folder and start the copy to use them."
fi
rmdir .calder-write-check 2>/dev/null
# A .venv made by mistake with another Python, or whose Python is no longer here, is made again (a working one is kept).
if [ -d .venv ] && ! good_python .venv/bin/python \
  && ! .venv/bin/python -c 'import sys, pandas, yaml, fastapi, uvicorn; sys.exit(0 if sys.version_info >= (3, 12) else 1)' 2>/dev/null; then
  if [ -z "$PY" ]; then
    fail "The folder .venv was made with $(.venv/bin/python --version 2>/dev/null || echo 'a Python that is no longer here'), which cannot run the prototype." \
      "Install Python 3.13 from $PYTHON_AT (not 3.14 or newer), then start this again."
  fi
  said "The folder .venv was made with $(.venv/bin/python --version 2>/dev/null || echo 'a Python that is no longer here'), which cannot run the prototype."
  echo "It is removed and made again with $("$PY" --version 2>&1)."
  rm -rf .venv
fi
# A set-up stopped half way, or a .venv copied from another computer: no pip and no packages. It is made again.
if [ -d .venv ] && ! .venv/bin/python -m pip --version >/dev/null 2>&1 && ! .venv/bin/python -c "import yaml, pandas, fastapi" 2>/dev/null; then
  said "The set-up in .venv is not complete. Making it again."
  rm -rf .venv
fi
if [ ! -d .venv ]; then
  if [ -z "$PY" ]; then
    fail "This needs Python 3.13 (or 3.12). This computer has $(seen_python)." \
      "Install Python 3.13 from $PYTHON_AT (not 3.14 or newer), then start this again."
  fi
  said "Setting up. This happens once, takes a minute or two, and needs the internet."
  if ! quietly "$PY" -m venv .venv; then
    rm -rf .venv
    installer_failed
    fail "The set-up stopped before it began. Nothing was changed outside this folder."
  fi
fi
# Packages missing (a first start, a set-up stopped late, or a package added to requirements.txt since): once. The
# pages need the first six; streamlit is the earlier dashboard, the backup.
if ! .venv/bin/python -c "import yaml, pandas, openpyxl, fastapi, uvicorn, python_multipart, streamlit" 2>/dev/null; then
  said "Getting the packages the prototype needs. This happens once, and needs the internet."
  quietly .venv/bin/python -m pip install -q -r requirements.txt
  if ! .venv/bin/python -c "import yaml, pandas, openpyxl, fastapi, uvicorn, python_multipart" 2>/dev/null; then
    installer_failed
    fail "This copy cannot start until its packages are installed."
  fi
  if ! .venv/bin/python -c "import streamlit" 2>/dev/null; then
    echo "The earlier dashboard's package could not be installed: the pages open, the earlier dashboard does not."
  fi
fi
# With a key file (.env) in this folder, new questions can be sent to the AI. That needs the AI packages, once. The
# file itself is never read here.
if [ -f .env ] && [ -f requirements-ai.txt ] && ! .venv/bin/python -c "import google.genai" 2>/dev/null; then
  said "A key file (.env) is here. Getting the AI packages, once."
  if ! quietly .venv/bin/python -m pip install -q -r requirements-ai.txt; then
    echo "The AI packages could not be installed. Saved answers still work; new questions to the AI do not."
  fi
fi
# The settings, before anything is built (calder_abm/check_settings.py): a mistake in a settings file stops the start
# here with its one sentence, in about half a second, not after the build; the older copy still runs and is named.
# The service checks them again when it starts (python -m server).
.venv/bin/python -m calder_abm.check_settings --quiet || fail
# The account list: built when it is missing or was built by an older version (python -m calder_abm.db data/calder_abm.db).
if ! .venv/bin/python -m calder_abm.db data/calder_abm.db >/dev/null 2>&1; then
  said "Building the account list. Under a minute."
  if ! quietly env CALDER_AI="$BUILD_AI" .venv/bin/python -m calder_abm.pipeline; then
    build_failed
    fail "This copy cannot start until the list is built."
  fi
fi
forget "$LOG"

# 4. The checks before the pages start, all before any other copy is stopped, so a check that fails leaves the older
# copy working. The settings are checked at the end of step 3, before the list is built (above). python -m server.check
# is not run here: step 5 finds the other copies and stops the older ones itself. By hand, from the project folder,
# .venv/bin/python -m server.check names every copy that answers on this computer and the one address to use.

# 5. Only one copy runs: stop the older ones. A newer one that started meanwhile is left running.
copies stop $OLD ${PORTFILE:+--port-file "$PORTFILE"}
if [ $? -eq 4 ]; then newer_is_running; fi
forget "$PORTFILE"

# 6. The first free port, the browser once the pages answer, and the pages.
# The first free port from $1 to $2: one where nothing answers and that can be bound (server/copies.py; SO_REUSEADDR,
# as the pages' own server uses, so a copy stopped a moment ago does not hold its port for a minute).
free_port() {
  .venv/bin/python -m server.copies port "$1" "$2"
}
# Open the browser once the pages answer at $1 (on a Mac; elsewhere, open the address the window names).
open_when_ready() {
  (
    for _ in $(seq 1 90); do
      if curl -s -o /dev/null --noproxy '*' --max-time 2 "http://127.0.0.1:$1/"; then
        open_now "$1"
        break
      fi
      sleep 1
    done
  ) &
}
echo
if [ -n "$OLD" ]; then
  # The earlier dashboard: 8741, or the next free port when something else holds it.
  PORT=$(free_port 8741 8759)
  [ -z "$PORT" ] && PORT=8741
  echo "The earlier dashboard is at http://127.0.0.1:$PORT . Leave this window open while you use it. Close it to stop."
  open_when_ready "$PORT"
  exec .venv/bin/streamlit run app.py --server.port "$PORT" --server.address 127.0.0.1 --server.headless true
fi
# The first free port from 8760: normally 8760 itself, now that an older copy is stopped.
PORT=$(free_port 8760 8779)
[ -z "$PORT" ] && PORT=8760
echo "The prototype is at http://127.0.0.1:$PORT . Leave this window open while you use it. Close it to stop."
echo
open_when_ready "$PORT"
exec .venv/bin/python -m server --port "$PORT"
