#!/usr/bin/env bash
# Double-click on a Mac to open the Calder Hollis prototype in the browser. The first time, it sets itself up (a minute
# or two; it needs the internet once). It says which copy this is, and it stops an older copy that is running on this
# computer, so that only one copy runs, the newest. Everything is done by start.sh, beside this file: this file only
# runs it, with the saved AI answers, and keeps the window open when something went wrong, so it can be read.
# It never runs git. The teammate zip's "Open the prototype.command" is this same file.
cd "$(dirname "$0")" || exit 1
CALDER_BUILD_AI=saved bash start.sh
status=$?
echo
# 0, or 130 and 143: it was stopped (Ctrl+C in this window, or another starter, which stops the older copy).
case "$status" in
  0 | 130 | 143)
    echo "The prototype has stopped. To open it again, double-click this file again."
    exit 0
    ;;
esac
read -r -p "Press Enter to close this window. " _
exit "$status"
