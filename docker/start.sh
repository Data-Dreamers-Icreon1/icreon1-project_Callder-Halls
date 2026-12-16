#!/bin/sh
# What the container does when it starts (the Dockerfile's ENTRYPOINT), as start.sh does on a Mac:
#   1. the first time, put the synthetic data in the volume (/data), where the account list and everything a person
#      writes are kept;
#   2. build the account list when it is missing or was built by an older version of the rules (with the saved AI
#      answers, CALDER_BUILD_AI=saved, as on the presenting computer; off and live are the other choices);
#   3. start the pages, listening inside the container. Its port is published on this computer's address only.
# No key is read here. A key reaches the program only as a setting given when the container is started.
set -eu
DATA="${CALDER_DATA_DIR:-/data}"
if [ ! -d "$DATA/raw" ]; then
  echo "First start: putting the synthetic data in $DATA."
  cp -R /app/data/. "$DATA"/
  rm -f "$DATA"/*.db
fi
if ! python -m calder_abm.db "$DATA/calder_abm.db" >/dev/null 2>&1; then
  echo "Building the account list (AI: ${CALDER_BUILD_AI:-saved}). This takes a minute."
  CALDER_AI="${CALDER_BUILD_AI:-saved}" CALDER_QUIET_BUILD=1 python -m calder_abm.pipeline >/dev/null
fi
exec python -m server --host 0.0.0.0 --port 8760
