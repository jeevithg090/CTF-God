#!/usr/bin/env bash
# Build a Kaggle kernel and push it, which also starts it.
#   ./push.sh smoke      # GPU: 40k-row training check
#   ./push.sh full       # GPU: full training run
#   ./push.sh skills     # CPU: build the detailed skill pack from the brain on the Hub
#   ./push.sh docs       # GPU: build the docs reference index (after a training run)
#   ./push.sh smoke norun   # create/update the notebook without running it
# One-time setup: `pip install kaggle`, `kaggle auth login`, then ./store_hf_token.sh
set -euo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
KAGGLE="${KAGGLE:-kaggle}"
case "${1:-}" in
  smoke|full|skills|docs) ;;
  *) echo "usage: $0 smoke|full|skills|docs [norun]"; exit 1 ;;
esac

KAGGLE_USERNAME="${KAGGLE_USERNAME:-$("$KAGGLE" config view 2>/dev/null | awk -F': ' '/username/{print $2}' | tr -d ' ' || true)}"
[ -n "$KAGGLE_USERNAME" ] || { echo "Can't determine your Kaggle username. Run: $KAGGLE auth login"; exit 1; }
export KAGGLE_USERNAME

ACC=(--accelerator NvidiaTeslaT4)
case "$1" in
  smoke|full) D="ctf-brain-$1"; "$PY" kernels.py "$1" ;;
  docs)       D=ctf-docs-build; "$PY" make_docs_notebook.py ;;
  skills)     D=ctf-skills-build; ACC=(); "$PY" make_skills_notebook.py ;;
esac
EXTRA=(); [ "${2:-}" = "norun" ] && EXTRA=(--no-run)
"$KAGGLE" kernels push -p "build/$D" "${ACC[@]+"${ACC[@]}"}" "${EXTRA[@]+"${EXTRA[@]}"}"
echo "Pushed $KAGGLE_USERNAME/$D. Check with: $KAGGLE kernels status $KAGGLE_USERNAME/$D"
