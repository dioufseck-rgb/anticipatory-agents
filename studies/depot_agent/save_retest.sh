#!/usr/bin/env bash
# Commit one free re-test: each folder <from>/<run> goes to results/depot-agent/<run>/retest-<id>.
# Used only by GitHub workflows.
set -euo pipefail
from="$1"; id="$2"
[[ "$id" =~ ^[0-9]+$ ]] || { echo "bad id"; exit 1; }
if grep -rqE 'sk-(ant|proj)-[A-Za-z0-9_-]{20,}' "$from"; then echo "Credential scan failed; nothing saved."; exit 1; fi
saved=0
for dir in "$from"/*/; do
  run=$(basename "$dir")
  [[ "$run" =~ ^[0-9]+(-[a-z]+-p[0-9]+)?$ ]] || { echo "bad run name"; exit 1; }
  [ -d "results/depot-agent/$run" ] || { echo "no saved run $run"; exit 1; }
  compgen -G "$dir*.json" > /dev/null || continue
  to="results/depot-agent/$run/retest-$id"
  mkdir -p "$to"; cp "$dir"*.json "$to"/
  git add -f "$to"; saved=$((saved + 1))
done
[ "$saved" -gt 0 ] || { echo "no finished jobs to save"; exit 0; }
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git commit -q -m "Save free re-test $id of $saved depot agent runs"
for try in 1 2 3; do git pull -q --rebase origin depot-agent && git push -q origin HEAD:depot-agent && exit 0; sleep 5; done
exit 1
