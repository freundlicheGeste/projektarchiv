#!/usr/bin/env bash
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$HERE/../.." && pwd)"
DOCS="$PROJECT_DIR/docs"
REPO="freundlicheGeste/projektarchiv"

if [ ! -f "$DOCS/index.html" ]; then
  echo "docs/index.html fehlt – zuerst ./build-web.sh ausführen."
  exit 1
fi

echo "== Veröffentlichen =="
echo "Stand aus docs/: $(date -r "$DOCS/index.html" '+%d.%m.%Y %H:%M')"

cd "$PROJECT_DIR"
if [ ! -d .git ]; then
  git init -q -b main
fi

git add -A
if git diff --cached --quiet; then
  echo "Keine Änderungen zu veröffentlichen."
else
  git commit -q -m "Archiv aktualisiert"
fi

if ! gh repo view "$REPO" >/dev/null 2>&1; then
  OWNER="${REPO%%/*}"
  ACTIVE="$(gh api user --jq .login 2>/dev/null || true)"
  if [ "$ACTIVE" = "$OWNER" ]; then
    echo "Repository $REPO wird angelegt."
    gh repo create "$REPO" --public \
      --description "Das Archiv: Projekte, Werkzeuge und Werkstattberichte" \
      --source . --remote origin --push
  else
    echo "Das Repository $REPO ist nicht erreichbar."
    echo "Angemeldet ist '${ACTIVE:-niemand}', benötigt wird '$OWNER'."
    echo "Bitte einmal als $OWNER anmelden:"
    echo "  gh auth login"
    echo "  gh auth switch --user $OWNER"
    exit 1
  fi
fi

git remote get-url origin >/dev/null 2>&1 || \
  git remote add origin "https://github.com/$REPO.git"

git push -u origin main

if gh api "repos/$REPO/pages" >/dev/null 2>&1; then
  printf '{"source":{"branch":"main","path":"/docs"}}' | \
    gh api -X PUT "repos/$REPO/pages" --input - >/dev/null 2>&1 || true
else
  printf '{"source":{"branch":"main","path":"/docs"}}' | \
    gh api -X POST "repos/$REPO/pages" --input - >/dev/null 2>&1 || true
fi

echo "Fertig: https://freundlichegeste.github.io/projektarchiv/"
