#!/usr/bin/env bash
# Store a Hugging Face token in a PRIVATE Kaggle dataset so CLI-started Kaggle runs can read it
# (Kaggle does not give UI "Secrets" to runs started via `kaggle kernels push`).
#
# The token is read with a hidden prompt, checked against Hugging Face, uploaded as
# hf_token.txt, and the local temporary copy is deleted. It is never printed and never
# passed on a command line. Re-run this to rotate the token (creates a new dataset version).
set -euo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
KAGGLE="${KAGGLE:-kaggle}"
export CTF_HF_REPO="${CTF_HF_REPO:-jeevithg/ctf-writeups}" CTF_BRAIN_REPO="${CTF_BRAIN_REPO:-jeevithg/ctf-brain}"
SLUG="hf-token-ctfbrain"

USER_NAME="$("$KAGGLE" config view 2>/dev/null | awk -F': ' '/username/{print $2}' | tr -d ' ')"
[ -n "$USER_NAME" ] || { echo "Not logged in to Kaggle. Run: $KAGGLE auth login"; exit 1; }

echo "Paste the token HERE when asked (not at the normal shell prompt). Input stays hidden."
OK=""
for attempt in 1 2 3; do
  printf "Hugging Face token (attempt %s of 3, hidden): " "$attempt"
  IFS= read -rs TOK
  echo
  TOK="$(printf '%s' "$TOK" | tr -d '[:space:]')"
  case "$TOK" in
    hf_*) ;;
    *) echo "  That does not look like a token (it should start with hf_). Try again."; continue ;;
  esac
  # Verify the token without ever printing it.
  if HF_TOKEN_IN="$TOK" "$PY" - <<'PY'
import os, sys
from huggingface_hub import HfApi
dataset = os.environ["CTF_HF_REPO"]
api = HfApi(token=os.environ["HF_TOKEN_IN"])
try:
    w = api.whoami()
except Exception as e:
    sys.exit(f"  Hugging Face rejected this token ({type(e).__name__}): it is wrong, revoked, or incomplete.")
print("  token belongs to:", w.get("name"))
try:
    api.repo_info(dataset, repo_type="dataset")
    print(f"  can read {dataset}: yes")
except Exception:
    sys.exit(f"  This token cannot read {dataset}. Give it read access.")
role = ((w.get("auth") or {}).get("accessToken") or {}).get("role")
print("  token type:", role or "unknown")
if role == "read":
    sys.exit(f"  This is a READ-only token. The notebook must push to {os.environ['CTF_BRAIN_REPO']}: use a write or fine-grained token.")
PY
  then OK=1; break; fi
done
[ -n "$OK" ] || { unset TOK; echo "No valid token after 3 attempts. Create a new one at https://huggingface.co/settings/tokens and re-run."; exit 1; }

T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
umask 077
printf '%s' "$TOK" > "$T/hf_token.txt"
unset TOK
cat > "$T/dataset-metadata.json" <<EOF
{"title": "$SLUG", "id": "$USER_NAME/$SLUG", "licenses": [{"name": "other"}]}
EOF

if "$KAGGLE" datasets status "$USER_NAME/$SLUG" >/dev/null 2>&1; then
  "$KAGGLE" datasets version -p "$T" -m "rotate token" -q >/dev/null
  echo "Updated PRIVATE dataset $USER_NAME/$SLUG with the new token."
else
  "$KAGGLE" datasets create -p "$T" -q >/dev/null          # private by default (no --public)
  echo "Created PRIVATE dataset $USER_NAME/$SLUG."
fi
echo "Done. The local temporary copy has been deleted."
