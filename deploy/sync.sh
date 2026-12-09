#!/usr/bin/env bash
# Copies the tracked tree to the box (~/collatz-golf). Then on the box: deploy/install.sh (app) or deploy/bootstrap.sh (first time).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/.."
HOST="${HOST:-golf}"
git ls-files -z | rsync -a --delete --from0 --files-from=- ./ "$HOST:collatz-golf/"
