#!/usr/bin/env bash
# Commit one downloaded run to results/depot-agent/<run id>. Used only by GitHub workflows.
set -euo pipefail
from="$1"; id="$2"; to="results/depot-agent/$id"
[[ "$id" =~ ^[0-9]+$ ]] || { echo "bad run id"; exit 1; }
[ ! -e "$to" ] || { echo "$to already saved"; exit 0; }
if grep -rqE 'sk-(ant|proj)-[A-Za-z0-9_-]{20,}' "$from"; then echo "Credential scan failed; nothing saved."; exit 1; fi
mkdir -p "$to"
for f in manifest.json result.json journal.jsonl; do [ ! -f "$from/$f" ] || cp "$from/$f" "$to/$f"; done
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add -f "$to"
git commit -q -m "Save depot agent run $id"
for try in 1 2 3; do git pull -q --rebase origin depot-agent && git push -q origin HEAD:depot-agent && exit 0; sleep 5; done
exit 1
