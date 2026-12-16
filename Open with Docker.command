#!/usr/bin/env bash
# Double-click on a Mac to run the Calder Hollis prototype in Docker: no Python is needed, only Docker Desktop.
# It builds the container the first time (a few minutes, with the internet), starts it, and opens the pages in the
# browser once they answer. Everything is done by Docker with the files in this folder (compose.yaml, Dockerfile):
# this file only checks that Docker is there, says what is happening, and keeps the window open when something went
# wrong, so it can be read. It never runs git, and it reads no key: a key file (.env) in this folder, if there is one,
# is handed to the container by Docker when it starts and is never part of the image.
cd "$(dirname "$0")" || exit 1
ADDRESS="http://127.0.0.1:8760"

stay() {  # one sentence, and the window stays open
  echo
  echo "$1"
  echo
  read -r -p "Press Enter to close this window. " _
  exit 1
}

echo
echo "Calder Hollis prototype, in Docker."
echo "Its folder: $PWD"
echo

[ -f compose.yaml ] || stay "This folder has no compose.yaml. Unzip the file you were sent (or download the project) again, then double-click this file in the new folder."
command -v docker >/dev/null 2>&1 || stay "Docker Desktop is not installed. Get it free from https://www.docker.com/products/docker-desktop/ , install it, open it, then double-click this file again."
docker info >/dev/null 2>&1 || stay "Docker Desktop is not running. Open Docker Desktop, wait until it says it is running, then double-click this file again."
docker compose version >/dev/null 2>&1 || stay "This Docker has no 'docker compose'. Update Docker Desktop, then double-click this file again."

# Already running in Docker (this folder's own container): open it, and start nothing twice.
if [ -n "$(docker compose ps -q --status running 2>/dev/null)" ]; then
  echo "It is already running in Docker. Opening $ADDRESS ."
  open "$ADDRESS" 2>/dev/null
  exit 0
fi
# Something else answers at the address (a copy started with Open the prototype.command): one way at a time.
if curl -s -o /dev/null --noproxy '*' --max-time 2 "$ADDRESS/api/health"; then
  stay "A copy of the prototype is already running at $ADDRESS, not in Docker. Close its window, then double-click this file again."
fi

echo "Building and starting. The first time takes a few minutes and needs the internet."
echo "The pages open in your browser by themselves. Leave this window open while you use them; close it to stop."
echo
# The browser, once the pages answer (the first start also builds the account list inside the container).
(
  for _ in $(seq 1 240); do
    if curl -s -o /dev/null --noproxy '*' --max-time 2 "$ADDRESS/api/health"; then
      echo
      echo "The prototype is at $ADDRESS . Sign in as Daniel Reyes."
      open "$ADDRESS" 2>/dev/null
      break
    fi
    sleep 3
  done
) &
WAITER=$!
docker compose up --build
status=$?
kill "$WAITER" 2>/dev/null
echo
# 0 and 130: it was stopped (Ctrl+C in this window). What was added and written is kept in Docker's volume.
case "$status" in
  0 | 130)
    echo "The prototype has stopped. What you added and wrote is kept. To open it again, double-click this file again."
    exit 0
    ;;
esac
stay "Docker could not build or start the prototype. The lines above say why. If they say the port is already in use, another program holds $ADDRESS: close it and try again."
