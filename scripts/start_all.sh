#!/usr/bin/env bash
# Start every crawl lane as a detached background process (survives closing the terminal).
# Re-running is safe: lanes already running are left alone. Stop with scripts/stop_all.sh.
#
#   scripts/start_all.sh             # crawl lanes only; write-ups stay in the local database
#   scripts/start_all.sh --sync      # also upload to the Hugging Face dataset in CTF_HF_REPO
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PYTHON:-.venv/bin/python}"
DATA="${CTF_DATA:-data}"
LOGS="${CTF_LOGS:-logs}"
case "${1:-}" in
  ""|--sync) ;;
  *) echo "usage: $0 [--sync]"; exit 1 ;;
esac
[ -x "$PY" ] || command -v "$PY" >/dev/null || { echo "No Python at $PY. Run 'uv sync' first, or set PYTHON."; exit 1; }
mkdir -p "$LOGS" "$DATA/pids"

KEEP_AWAKE=()
command -v caffeinate >/dev/null 2>&1 && KEEP_AWAKE=(caffeinate -i)     # macOS: no idle sleep while crawling

start() {  # name command...
  local name=$1 pidf="$DATA/pids/$1.pid"; shift
  if [[ -f $pidf ]] && kill -0 "$(cat "$pidf")" 2>/dev/null; then
    echo "$name already running (pid $(cat "$pidf"))"; return
  fi
  rm -f "$DATA/STOP_$name"
  nohup "${KEEP_AWAKE[@]+"${KEEP_AWAKE[@]}"}" "$PY" -m ctfscrape "$@" >>"$LOGS/$name.stdout" 2>&1 &
  echo $! >"$pidf"
  echo "started $name (pid $!)"
}

start ctftime work ctftime "${CTFTIME_THREADS:-1}"
start github  work github  "${GITHUB_THREADS:-6}"
start web     work web     "${WEB_THREADS:-16}"
start archive work archive "${ARCHIVE_THREADS:-5}"     # CTFtime pages via Wayback snapshots
if [[ ${1:-} == --sync ]]; then
  start sync sync-loop "${SYNC_INTERVAL:-1800}"
fi
