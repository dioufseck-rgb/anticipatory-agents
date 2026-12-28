#!/usr/bin/env bash
# Commit a batch of downloaded takeovers, each to results/depot-agent/<batch>-<arm>-p<past>.
# Used only by GitHub workflows. With "rehearsal" as the third argument nothing is committed.
set -euo pipefail
from="$1"; batch="$2"; kind="${3:-live}"
[[ "$batch" =~ ^[0-9]+$ ]] || { echo "bad batch id"; exit 1; }
if grep -rqE 'sk-(ant|proj)-[A-Za-z0-9_-]{20,}' "$from"; then echo "Credential scan failed; nothing saved."; exit 1; fi
saved=0
for dir in "$from"/*/; do
  [ -f "$dir/manifest.json" ] || continue
  name=$(python3 -c "import json,sys; m=json.load(open(sys.argv[1])); print('%s-p%d' % (m['arm'], m['seed']))" "$dir/manifest.json")
  [[ "$name" =~ ^[a-z]+-p[0-9]+$ ]] || { echo "bad run name"; exit 1; }
  to="results/depot-agent/$batch-$name"
  [ ! -e "$to" ] || { echo "$to already saved"; continue; }
  if [ "$kind" = rehearsal ]; then echo "rehearsal: would save $to ($(ls "$dir" | tr '\n' ' '))"; saved=$((saved + 1)); continue; fi
  mkdir -p "$to"
  for f in manifest.json result.json journal.jsonl; do [ ! -f "$dir/$f" ] || cp "$dir/$f" "$to/$f"; done
  git add -f "$to"; saved=$((saved + 1))
done
echo "$saved takeovers"
[ "$saved" -gt 0 ] && [ "$kind" != rehearsal ] || exit 0
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git commit -q -m "Save $saved takeovers of batch $batch"
for try in 1 2 3; do git pull -q --rebase origin depot-agent && git push -q origin HEAD:depot-agent && exit 0; sleep 5; done
exit 1
