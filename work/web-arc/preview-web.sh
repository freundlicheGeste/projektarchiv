#!/usr/bin/env bash
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$HERE/../.." && pwd)"
PAGE="$PROJECT_DIR/docs/index.html"

"$HERE/build-web.sh"

echo "== Vorschau öffnen =="
open "$PAGE"
