#!/usr/bin/env bash
set -euo pipefail

VERSION="0.0.13"

HERE="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$HERE/../.." && pwd)"
HIST="$PROJECT_DIR/info/Versionshistorie.md"
OUT="$PROJECT_DIR/outputs/website"
DOCS="$PROJECT_DIR/docs"

echo "== Das Archiv – Build $VERSION =="

if [ -f "$HIST" ]; then
  TOP="$(awk -F'|' 'NR>2 && $2 ~ /[0-9]/ {gsub(/^[ \t]+|[ \t]+$/,"",$2); print $2; exit}' "$HIST")"
  if [ "${TOP:-}" != "$VERSION" ]; then
    echo "WARNUNG: oberste Zeile der Versionshistorie nennt '${TOP:-leer}', Build ist '$VERSION'."
  else
    echo "Version konsistent mit Versionshistorie: $VERSION"
  fi
fi

python3 "$HERE/tools/build.py"

echo "== Vorschau nach docs spiegeln =="
mkdir -p "$DOCS"
rsync -a --delete "$OUT"/ "$DOCS"/
touch "$DOCS/.nojekyll"

echo "Fertig: $OUT"
echo "Vorschau (offline): $DOCS/index.html"
echo "Öffnen: ./preview-web.sh"
