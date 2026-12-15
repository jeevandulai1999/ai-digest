#!/usr/bin/env bash
# Build today's issue, commit everything and push. Run from the repo root:
#   scripts/publish.sh [run.py args, e.g. --no-audio --days 3]
set -euo pipefail

cd "$(dirname "$0")/.."
[ -f pipeline/run.py ] || { echo "run from the repo (pipeline/run.py not found)" >&2; exit 1; }

python3 pipeline/run.py "$@"

git add -A
if git diff --cached --quiet; then
  echo "nothing to commit" >&2
else
  git commit -m "Issue $(date -u +%F)"
fi
git push origin main
