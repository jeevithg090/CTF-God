#!/usr/bin/env bash
# Gracefully stop all lanes (in-flight jobs finish; unfinished ones are re-queued on next start).
cd "$(dirname "$0")/.." || exit 1
DATA="${CTF_DATA:-data}"
for pidf in "$DATA"/pids/*.pid; do
  [[ -f $pidf ]] || continue
  name=$(basename "$pidf" .pid)
  touch "$DATA/STOP_$name"
  pid=$(cat "$pidf")
  if kill -0 "$pid" 2>/dev/null; then
    pkill -TERM -P "$pid" 2>/dev/null; kill -TERM "$pid" 2>/dev/null
    echo "stopping $name (pid $pid)"
  fi
  rm -f "$pidf"
done
