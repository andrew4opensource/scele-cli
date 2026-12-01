#!/usr/bin/env sh
# Build the web UI into src/scele/ui/static/.
#
#   scripts/build-ui.sh            build
#   scripts/build-ui.sh --archive  also write dist/scele-ui-<version>.tar.gz
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT"

command -v npm >/dev/null 2>&1 || { echo "error: Node.js and npm are needed to build the web UI" >&2; exit 1; }

(cd web && npm ci --no-audit --no-fund && npm run build)

rm -rf src/scele/ui/static
cp -R web/out src/scele/ui/static

if [ "${1:-}" = "--archive" ]; then
    version=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' src/scele/__init__.py)
    mkdir -p dist
    COPYFILE_DISABLE=1 tar -czf "dist/scele-ui-$version.tar.gz" -C src/scele/ui/static .
    echo "Wrote dist/scele-ui-$version.tar.gz"
fi

echo "Built the web UI into src/scele/ui/static/"
