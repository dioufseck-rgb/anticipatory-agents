#!/usr/bin/env bash
# Commit one free re-test to results/depot-agent/<run>/retest-<id>. Used only by GitHub workflows.
set -euo pipefail
from="$1"; run="$2"; id="$3"; to="results/depot-agent/$run/retest-$id"
[[ "$run" =~ ^[0-9]+$ && "$id" =~ ^[0-9]+$ ]] || { echo "bad id"; exit 1; }
compgen -G "$from/*.json" > /dev/null || { echo "no finished jobs to save"; exit 0; }
if grep -rqE 'sk-(ant|proj)-[A-Za-z0-9_-]{20,}' "$from"; then echo "Credential scan failed; nothing saved."; exit 1; fi
mkdir -p "$to"; cp "$from"/*.json "$to"/
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add -f "$to"
git commit -q -m "Save free re-test $id of depot agent run $run"
for try in 1 2 3; do git pull -q --rebase origin depot-agent && git push -q origin HEAD:depot-agent && exit 0; sleep 5; done
exit 1
