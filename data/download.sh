#!/usr/bin/env bash
# Download all Mendeley dataset files listed in manifest.tsv and verify SHA-256.
set -u
cd "$(dirname "$0")/.."
MANIFEST="data/manifest.tsv"
fail=0; ok=0; skip=0
while IFS=$'\t' read -r url sha dest; do
  [ -z "$url" ] && continue
  if [ -f "$dest" ]; then
    have=$(sha256sum "$dest" | cut -d' ' -f1)
    if [ "$have" = "$sha" ]; then
      echo "SKIP (verified): $dest"; skip=$((skip+1)); continue
    fi
    echo "Re-downloading (hash mismatch/incomplete): $dest"
  fi
  echo "GET $dest"
  curl -fL --retry 5 --retry-delay 5 -C - -o "$dest" "$url" || { echo "FAIL download: $dest"; fail=$((fail+1)); continue; }
  have=$(sha256sum "$dest" | cut -d' ' -f1)
  if [ "$have" = "$sha" ]; then
    echo "OK verified: $dest"; ok=$((ok+1))
  else
    echo "FAIL sha mismatch: $dest (got $have want $sha)"; fail=$((fail+1))
  fi
done < "$MANIFEST"
echo "---- done: $ok downloaded+verified, $skip already-verified, $fail failed ----"
exit $fail
