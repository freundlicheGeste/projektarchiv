"""Check internal links and anchors in the generated site."""

import html
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

ATTRIBUTE_RE = re.compile(r'\b(href|src|poster|data-full)\s*=\s*"([^"]*)"')
ID_RE = re.compile(r'\bid\s*=\s*"([^"]*)"')
EXTERNAL_PREFIXES = ("http:", "https:", "mailto:", "tel:", "data:", "javascript:")


def _ids(path, cache):
    if path not in cache:
        text = path.read_text(encoding="utf-8")
        cache[path] = {html.unescape(value) for value in ID_RE.findall(text)}
    return cache[path]


def _relative(root, path):
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def check_site(root):
    root = Path(root).resolve()
    cache = {}
    problems = []
    pages = sorted(root.rglob("*.html"))
    for page in pages:
        page_label = _relative(root, page)
        text = page.read_text(encoding="utf-8")
        for attribute, raw in ATTRIBUTE_RE.findall(text):
            value = html.unescape(raw).strip()
            if not value or value.startswith("//"):
                continue
            if value.lower().startswith(EXTERNAL_PREFIXES):
                continue
            parts = urlsplit(value)
            path_part = unquote(parts.path)
            fragment = unquote(parts.fragment)
            if path_part:
                if path_part.startswith("/"):
                    target = (root / path_part.lstrip("/")).resolve()
                else:
                    target = (page.parent / path_part).resolve()
                if target != root and root not in target.parents:
                    problems.append('%s: %s="%s" – Ziel liegt außerhalb der Seite'
                                    % (page_label, attribute, raw))
                    continue
            else:
                target = page
            if target.is_dir():
                target = target / "index.html"
            if not target.is_file():
                problems.append('%s: %s="%s" – Datei fehlt' % (page_label, attribute, raw))
                continue
            if fragment and target.suffix.lower() in (".html", ".htm"):
                if fragment not in _ids(target, cache):
                    problems.append('%s: %s="%s" – Anker #%s fehlt in %s'
                                    % (page_label, attribute, raw, fragment,
                                       _relative(root, target)))
    return problems, len(pages)
