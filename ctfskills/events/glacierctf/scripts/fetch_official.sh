#!/usr/bin/env bash
# Shallow-clone the official GlacierCTF repos (challenge source + author solves) for reading.
# Skips blobs >1 MB (handout tarballs, kernels), so the four repos come to roughly 1.4 GB on disk;
# pass a year to fetch only that one.
#   fetch_official.sh [year ...]      default: 2022 2023 2024 2025
#   GLACIER_DIR=/path fetch_official.sh   default: ${TMPDIR:-/tmp}/glacierctf-official
set -euo pipefail
DEST="${GLACIER_DIR:-${TMPDIR:-/tmp}/glacierctf-official}"
mkdir -p "$DEST"
years=("$@"); [ ${#years[@]} -eq 0 ] && years=(2022 2023 2024 2025)
for y in "${years[@]}"; do
  repo="GlacierCTF${y}_writeups"; [ "$y" = 2022 ] && repo="GlacierCTF2022"
  if [ -d "$DEST/$y/.git" ]; then echo "[=] $y already at $DEST/$y"; continue; fi
  echo "[+] cloning LosFuzzys/$repo -> $DEST/$y"
  git clone -q --depth 1 --filter=blob:limit=1m "https://github.com/LosFuzzys/$repo.git" "$DEST/$y"
done
echo
echo "Write-ups:  find '$DEST' -iname 'writeup*.md' -not -path '*/lib/*'"
echo "Solves:     find '$DEST' -path '*solution*' -name exploit -o -path '*solution*' -name '*.py'"
echo "Note: the exploit scripts are the authors' code - read them; run only inside a throwaway container."
