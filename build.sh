#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
set -euo pipefail
cd -- "$(dirname -- "$0")"

offline=0
repro=0
for flag in "$@"; do
  case "$flag" in
    --offline) offline=1 ;;
    --check-reproducible) repro=1 ;;
    -h|--help)
      echo 'Usage: ./build.sh [--offline] [--check-reproducible]'
      echo 'Default: install locked dependencies, build, test and package.'
      echo '--offline                Reuse installed dependencies without downloading.'
      echo '--check-reproducible     Run two clean builds and compare all SHA-256 values.'
      exit 0 ;;
    *) echo "Unknown option: $flag" >&2; exit 2 ;;
  esac
done

export UV_PROJECT_ENVIRONMENT=.build/venv
export PYTHONHASHSEED=0 PYTHONUTF8=1 TZ=UTC
unset PYTHONPATH PYTHONHOME PYTHONOPTIMIZE NODE_PATH
command -v node >/dev/null || { echo "Install Node.js (see .nvmrc)." >&2; exit 1; }
node -e 'if (Number(process.versions.node.split(".")[0]) < 20) process.exit(1)' || {
  echo "Node.js 20 or newer is required (see .nvmrc)." >&2; exit 1
}
if [[ $offline -eq 0 ]]; then
  command -v uv >/dev/null || { echo "Install uv before the first build." >&2; exit 1; }
  command -v npm >/dev/null || { echo "Install npm before the first build." >&2; exit 1; }
  uv sync --locked --no-dev --link-mode copy
  npm ci --include=dev --ignore-scripts --no-audit --no-fund
  npm run setup:browser
fi
python="$UV_PROJECT_ENVIRONMENT/bin/python"
if [[ ! -x $python || ! -f node_modules/playwright/package.json ]]; then
  echo 'The build environment is missing. Run ./build.sh once with network access.' >&2
  exit 1
fi
if [[ $repro -eq 1 ]]; then
  exec "$python" scripts/build.py --check-reproducible
fi
exec "$python" scripts/build.py
