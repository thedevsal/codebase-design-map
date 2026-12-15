#!/bin/bash
# Build the fake project with its git history, then run the three reports on it.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
out="${1:-$here/../out}"
mkdir -p "$out"
python "$here/make_demo_repo.py" "$out/fakeproject" >/dev/null
cd "$out"
echo "\$ cdmap inventory fakeproject --out inventory.tsv"
python -m cdmap inventory fakeproject --out inventory.tsv
echo
echo "\$ cdmap map fakeproject --out design-map.md"
python -m cdmap map fakeproject --out design-map.md
echo
echo "\$ cdmap refs fakeproject reports --new var/reports --out refs-reports.md"
python -m cdmap refs fakeproject reports --new var/reports --out refs-reports.md --tsv refs-reports.tsv
if grep -rq "never-in-output" "$out"/*.tsv "$out"/*.md; then
    echo "FAIL: a secret-looking file was read" >&2
    exit 1
fi
