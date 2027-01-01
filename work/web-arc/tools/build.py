#!/usr/bin/env python3
"""Build the static archive site from every project folder."""

import hashlib
import html
import json
import re
import shutil
import sys
from datetime import date, datetime, timezone
from email.utils import format_datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import linkcheck
import media
from mdrender import Renderer, humanize, split_sections

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
PROJECT = WORK.parent.parent
ROOT = PROJECT.parent
OUT = PROJECT / "outputs" / "website"

MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni",
          "Juli", "August", "September", "Oktober", "November", "Dezember"]
PLATFORM_ORDER = ["macOS", "Windows", "Android", "Web"]
LANGUAGE_ORDER = ["Swift", "Kotlin", "C#", "Rust", "TypeScript", "HTML/CSS/JS"]

DEFAULT_HIDDEN = ["Start & Bau"]

warnings = []


def warn(message):
    warnings.append(message)
    print("  WARNUNG: " + message)


def load_config():
    with open(WORK / "config.json", encoding="utf-8") as handle:
        return json.load(handle)


def esc(value):
    return html.escape(str(value), quote=True)


def read(path):
    return path.read_text(encoding="utf-8", errors="replace")


def parse_folder(name):
    match = re.match(r"^(?P<name>.+?)\s*\((?P<code>[a-z0-9]+)\)$", name)
    if not match:
        return name, re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return match.group("name").strip(), match.group("code")


SMALL_WORDS = {"and", "at", "by", "for", "in", "of", "on", "or", "the", "to", "with"}


def display_name(value):
    """Write a project name with spaces, keeping acronyms together."""
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", value)
    text = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", " ", text)
    words = [word for word in text.split(" ") if word]
    for index, word in enumerate(words):
        if index and word.lower() in SMALL_WORDS:
            words[index] = word.lower()
    return " ".join(words)


def parse_history(path):
    """Read the version history as a list of (version, date, change)."""
    rows = []
    if not path.is_file():
        return rows
    for line in read(path).split("\n"):
        if not line.strip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 3:
            continue
        version = cells[0]
        date_match = re.match(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$", cells[1])
        if not date_match:
            continue
        if not re.match(r"^\d+\.\d+", version):
            continue
        day, month, year = (int(part) for part in date_match.groups())
        try:
            when = date(year, month, day)
        except ValueError:
            continue
        rows.append({
            "version": version,
            "date": when,
            "change": cells[2],
        })
    return rows


def version_key(value):
    parts = [int(part) for part in re.findall(r"\d+", value or "")][:3]
    return tuple(parts + [0] * (3 - len(parts))) if parts else ()


def read_version(project):
    for pattern, regex in (
        ("work/*/*.csproj", r"<Version>\s*([^<\s]+)\s*</Version>"),
        ("work/*/Cargo.toml", r'(?m)^version\s*=\s*"([^"]+)"'),
        ("work/*/app/build.gradle.kts", r'versionName\s*=\s*"([^"]+)"'),
        ("work/*/Info.plist",
         r"<key>CFBundleShortVersionString</key>\s*<string>([^<]+)</string>"),
    ):
        for path in sorted(project.glob(pattern)):
            match = re.search(regex, read(path))
            if match:
                return match.group(1).strip()
    return None


def detect_platforms(project):
    platforms = set()
    for path in (project / "work").glob("*-*"):
        if path.is_dir():
            platforms.add(path.name.split("-")[0])
    return platforms


def badge_labels(platforms, table, order, override=None):
    """Expand the work-folder prefixes into labels, deduplicated and ordered."""
    labels = []
    if override:
        labels = [str(label) for label in override]
    else:
        for prefix in sorted(platforms):
            labels.extend(table.get(prefix, []))
    unique = []
    for label in labels:
        if label not in unique:
            unique.append(label)
    rank = {label: index for index, label in enumerate(order)}
    return sorted(unique, key=lambda label: (rank.get(label, len(order)), label))


def first_sentence(text, limit=150):
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    match = re.match(r"(.+?[.!?])(\s|$)", text)
    sentence = match.group(1) if match else text
    if len(sentence) > limit:
        sentence = sentence[:limit].rsplit(" ", 1)[0] + " …"
    return sentence


def media_manifest(project, code):
    """Collect media from info/web/media and prepare the build targets."""
    source = project / "info" / "web" / "media"
    manifest = {"hero_video": None, "hero_poster": None,
                "screenshots": [], "clips": []}
    if not source.is_dir():
        return manifest

    target_dir = OUT / "assets" / "media" / code

    def url(final):
        return versioned("assets/media/%s/%s" % (code, final), target_dir / final)

    for name in ("hero.mp4", "hero.webm"):
        candidate = source / name
        if candidate.is_file():
            target_dir.mkdir(parents=True, exist_ok=True)
            final = media.prepare_video(candidate, target_dir / candidate.name)
            manifest["hero_video"] = url(final)
            break

    for name in ("hero.jpg", "hero.png", "hero.webp"):
        candidate = source / name
        if candidate.is_file():
            target_dir.mkdir(parents=True, exist_ok=True)
            final = media.prepare_image(candidate, target_dir / candidate.name)
            manifest["hero_poster"] = url(final)
            break

    shots = source / "screenshots"
    if shots.is_dir():
        for candidate in sorted(shots.iterdir()):
            if candidate.suffix.lower() not in media.IMAGE_EXTENSIONS:
                continue
            target_dir.mkdir(parents=True, exist_ok=True)
            final = media.prepare_image(candidate, target_dir / candidate.name)
            manifest["screenshots"].append({
                "src": url(final),
                "caption": humanize(candidate.name),
            })

    clips = source / "clips"
    if clips.is_dir():
        for candidate in sorted(clips.iterdir()):
            if candidate.suffix.lower() not in media.VIDEO_EXTENSIONS:
                continue
            target_dir.mkdir(parents=True, exist_ok=True)
            final = media.prepare_video(candidate, target_dir / candidate.name)
            manifest["clips"].append({
                "src": url(final),
                "caption": humanize(candidate.name),
            })

    return manifest


def project_entries():
    entries = []
    for entry in sorted(ROOT.iterdir(), key=lambda path: path.name.lower()):
        if not entry.is_dir() or entry.name.startswith("_") or entry.name == "Altprojekte":
            continue
        entries.append(entry)
    legacy_root = ROOT / "Altprojekte"
    if legacy_root.is_dir():
        for entry in sorted(legacy_root.iterdir(), key=lambda path: path.name.lower()):
            if entry.is_dir() and not entry.name.startswith("_"):
                entries.append(entry)
    return entries


def discover(config):
    excluded = set(config.get("exclude", []))
    projects = []
    for entry in project_entries():
        if entry.name in excluded:
            continue
        info = entry / "info"
        description = info / "Beschreibung.md"
        if not description.is_file():
            continue

        name, code = parse_folder(entry.name)
        meta = {}
        meta_path = info / "web" / "meta.json"
        if meta_path.is_file():
            try:
                meta = json.loads(read(meta_path))
            except json.JSONDecodeError as error:
                warn("%s: meta.json ist fehlerhaft (%s)" % (entry.name, error))

        text = read(description)
        title, intro, sections = split_sections(text)
        if title:
            title = re.sub(r"\s*\(%s\)\s*$" % re.escape(code), "", title).strip()
        history_path = info / "Versionshistorie.md"
        history = parse_history(history_path)
        history_modified = None
        if history_path.is_file():
            history_modified = datetime.fromtimestamp(history_path.stat().st_mtime,
                                                      timezone.utc).replace(microsecond=0)
        platforms = detect_platforms(entry)
        platform_table = config.get("platforms", {})
        language_table = config.get("languages", {})
        for prefix in sorted(platforms):
            missing = []
            if prefix not in platform_table and not meta.get("platforms"):
                missing.append("platforms")
            if prefix not in language_table and not meta.get("languages"):
                missing.append("languages")
            if missing:
                warn("%s: unbekanntes Präfix '%s' in work/ (fehlt in config.json: %s)"
                     % (entry.name, prefix, ", ".join(missing)))
        platform_badges = badge_labels(platforms, platform_table,
                                       PLATFORM_ORDER, meta.get("platforms"))
        language_badges = badge_labels(platforms, language_table,
                                       LANGUAGE_ORDER, meta.get("languages"))
        if not platform_badges:
            warn("%s: keine Plattform erkannt" % entry.name)
        if not language_badges:
            warn("%s: keine Sprache erkannt" % entry.name)

        version = meta.get("version") or (history[0]["version"] if history else read_version(entry))
        code_version = read_version(entry)
        if code_version and history:
            known = {version_key(row["version"]) for row in history}
            if version_key(code_version) not in known:
                warn("%s: Quellcode nennt %s, diese Version fehlt in der Versionshistorie (oben %s)"
                     % (entry.name, code_version, history[0]["version"]))

        first_date = history[-1]["date"] if history else None
        chapter_text = ""
        chapter_path = info / "web" / "kapitel.md"
        if chapter_path.is_file():
            chapter_text = read(chapter_path)

        icon = None
        for candidate in sorted((entry / "resources").glob("*_icon.png")):
            icon = candidate
            break

        if meta.get("latest_date"):
            try:
                first_date = datetime.strptime(meta["latest_date"], "%d.%m.%Y").date()
            except ValueError:
                pass

        projects.append({
            "dir": entry,
            "name": meta.get("name") or display_name(title or name),
            "code": meta.get("code") or code,
            "status": meta.get("status"),
            "tagline": meta.get("tagline") or first_sentence(intro),
            "intro": intro,
            "sections": sections,
            "history": history,
            "history_modified": history_modified,
            "version": version,
            "first_date": first_date,
            "chapter_text": chapter_text,
            "hidden": DEFAULT_HIDDEN + list(meta.get("hideSections", [])),
            "icon": icon,
            "platforms": sorted(platforms),
            "platform_badges": platform_badges,
            "language_badges": language_badges,
            "meta": meta,
        })

    return projects


def number_projects(projects):
    """Number projects chronologically by their first entry, oldest starting at 01."""
    dated = sorted([project for project in projects if project["first_date"]],
                   key=lambda item: (item["first_date"], item["name"].casefold(),
                                     item["code"]))
    for index, project in enumerate(dated, start=1):
        project["number"] = index
    for project in projects:
        project.setdefault("number", None)
    return projects


def order_projects(projects):
    return sorted(projects, key=lambda item: (item["name"].casefold(), item["code"]))


def project_kicker(project):
    if project["number"]:
        return "Kapitel %02d" % project["number"]
    return "Kapitel"


def asset_version():
    digest = hashlib.md5()
    for name in ("css/site.css", "js/site.js"):
        path = WORK / "theme" / "assets" / name
        if path.is_file():
            digest.update(path.read_bytes())
    return digest.hexdigest()[:8]


def base_url(config):
    return (config.get("base_url") or
            "https://freundlichegeste.github.io/projektarchiv").rstrip("/")


def file_hash(path):
    digest = hashlib.md5()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()[:8]


def versioned(url, path):
    return "%s?v=%s" % (url, file_hash(path))


def favicon_url():
    path = OUT / "assets" / "img" / "favicon.svg"
    return versioned("assets/img/favicon.svg", path) if path.is_file() \
        else "assets/img/favicon.svg"


def layout(config, page_title, body, depth, active=None, page_path="",
           page_description=None, absolute=False):
    prefix = base_url(config) + "/" if absolute else "../" * depth
    title = page_title if page_title else config["title"]
    assets = asset_version()
    canonical = base_url(config) + "/" + page_path
    heading = title + " · " + config["title"] if page_title else config["title"]
    description = page_description or config["description"]
    head_extra = ('<link rel="canonical" href="%s">\n' % esc(canonical))
    return """<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s</title>
<meta name="description" content="%s">
<meta name="color-scheme" content="light dark">
%s<link rel="icon" href="%s%s" type="image/svg+xml">
<link rel="alternate" type="application/rss+xml" title="%s – RSS-Feed" href="%sfeed.xml">
<script>try{var arcTheme=localStorage.getItem("arc-theme");if(arcTheme==="light"||arcTheme==="dark")document.documentElement.setAttribute("data-theme",arcTheme);}catch(e){}</script>
<link rel="stylesheet" href="%sassets/css/site.css?v=%s">
</head>
<body>
<a class="skip-link" href="#main">Zum Inhalt</a>
<header class="site-head">
  <a class="brand" href="%sindex.html"><span class="brand-mark">fg</span><span class="brand-name">%s</span></a>
  <nav class="site-nav">
    <a href="%sindex.html"%s>Inhalt</a>
    <a href="%schronik/index.html"%s>Chronik</a>
    <button type="button" class="theme-toggle" data-mode="auto" aria-label="Darstellung: Automatisch" title="Darstellung: Automatisch">
      <svg class="icon icon-auto" viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6" fill="none" stroke="currentColor" stroke-width="1.4"/><path d="M8 2a6 6 0 0 1 0 12z" fill="currentColor"/></svg>
      <svg class="icon icon-light" viewBox="0 0 16 16" aria-hidden="true" hidden><circle cx="8" cy="8" r="3.2" fill="currentColor"/><g stroke="currentColor" stroke-width="1.3" stroke-linecap="round"><path d="M8 1v2M8 13v2M1 8h2M13 8h2M3.1 3.1l1.4 1.4M11.5 11.5l1.4 1.4M12.9 3.1l-1.4 1.4M4.5 11.5l-1.4 1.4"/></g></svg>
      <svg class="icon icon-dark" viewBox="0 0 16 16" aria-hidden="true" hidden><path d="M13 9.6A5.8 5.8 0 0 1 6.4 3 5.7 5.7 0 1 0 13 9.6z" fill="currentColor"/></svg>
    </button>
  </nav>
</header>
<main id="main">
%s
</main>
<dialog class="lightbox" aria-label="Bildansicht">
  <button type="button" class="close" aria-label="Schließen">×</button>
  <img src="" alt="">
  <p class="lightbox-caption"></p>
</dialog>
<footer class="site-foot">
  <p>%s · %s · <span class="foot-note">Stand %s</span> · <a href="%sfeed.xml">RSS-Feed</a></p>
</footer>
<script src="%sassets/js/site.js?v=%s" defer></script>
</body>
</html>
""" % (
        esc(heading),
        esc(description),
        head_extra, prefix, favicon_url(), esc(config["title"]), prefix, prefix, assets,
        prefix, esc(config["title"]),
        prefix, ' class="is-active"' if active == "contents" else "",
        prefix, ' class="is-active"' if active == "chronik" else "",
        body,
        esc(config["title"]), esc(config["author"]), date.today().strftime("%d.%m.%Y"),
        prefix, prefix, assets,
    )


def tile(project, size="normal", prefix=""):
    if project.get("icon_url"):
        lazy = "" if size == "large" else ' loading="lazy"'
        return ('<span class="tile tile-%s tile-icon"><img src="%s%s" alt=""%s></span>'
                % (size, prefix, esc(project["icon_url"]), lazy))
    return ('<span class="tile tile-%s"><span>%s</span></span>'
            % (size, esc(project["code"])))


def badges(labels, kind="platform"):
    if not labels:
        return ""
    items = "".join('<span class="badge badge-%s">%s</span>' % (kind, esc(label))
                    for label in labels)
    return '<span class="badges">%s</span>' % items


def render_contents(config, projects, prefix=""):
    out = ['<section class="cover">',
           '<p class="kicker">%s</p>' % esc(config["author"]),
           '<h1>%s</h1>' % esc(config["title"]),
           '<p class="subtitle">%s</p>' % esc(config["subtitle"]),
           '<p class="stats"><span>%d Kapitel</span></p>' % len(projects),
           '</section>']

    foreword_path = WORK / "content" / "vorwort.md"
    if foreword_path.is_file():
        renderer = Renderer()
        out.append('<section class="foreword">%s</section>'
                   % renderer.render(read(foreword_path)))

    out.append('<section class="contents">')
    out.append('<div class="contents-head"><h2>Inhaltsverzeichnis</h2>'
               '<div class="sort-toggle" role="group" aria-label="Sortierung">'
               '<button type="button" data-sort="alpha" aria-pressed="true">Alphabetisch</button>'
               '<button type="button" data-sort="chrono" aria-pressed="false">Chronologisch</button>'
               '</div>'
               '<label class="filter"><span>Filtern</span>'
               '<input type="search" data-filter placeholder="Projekt oder Kürzel" '
               'aria-label="Projekte filtern"></label>'
               '</div>')
    out.append('<p class="filter-empty" data-empty hidden>Kein Projekt gefunden.</p>')

    out.append('<ol class="chapter-list">')
    for project in projects:
        number = project["number"] or 0
        search = " ".join([project["name"], project["code"], project["tagline"],
                           "Kapitel %02d" % number if number else ""]
                          + project["platform_badges"] + project["language_badges"]).lower()
        out.append('<li class="chapter-row" data-search="%s" data-name="%s" data-number="%03d">'
                   % (esc(search), esc(project["name"]), number))
        out.append('<a href="%s%s/index.html">' % (prefix, project["code"]))
        out.append(tile(project, "small", prefix))
        out.append('<span class="chapter-main"><span class="chapter-name">%s</span>'
                   '<span class="chapter-tag">%s</span></span>'
                   % (esc(project["name"]), esc(project["tagline"])))
        info_bits = []
        if project["number"]:
            info_bits.append('<span class="chapter-number">Kapitel %02d</span>'
                             % project["number"])
        if project["version"]:
            info_bits.append('<span class="chapter-version">%s</span>'
                             % esc(project["version"]))
        meta_bits = []
        if info_bits:
            meta_bits.append('<span class="chapter-info">%s</span>' % " · ".join(info_bits))
        meta_bits.append(badges(project["platform_badges"]))
        out.append('<span class="chapter-meta">%s</span>' % "".join(meta_bits))
        out.append('</a></li>')
    out.append('</ol>')

    out.append('</section>')
    return "\n".join(out)


def page_links(config, project, depth):
    prefix = "../" * depth
    return {
        "home": prefix + "index.html",
        "chapter": prefix + project["code"] + "/index.html",
        "docs": prefix + project["code"] + "/handbuch/index.html",
        "changelog": prefix + project["code"] + "/changelog/index.html",
        "chronik": prefix + "chronik/index.html",
    }


def resolve_link(project, links, href):
    if href.startswith(("http://", "https://", "mailto:", "#")):
        return href
    name = href.split("#")[0]
    if name.endswith(".md"):
        base = name.split("/")[-1]
        if base in ("Versionshistorie.md", "Changelog.md"):
            return links["changelog"]
        if base == "Beschreibung.md":
            return links["chapter"]
        if base == "Tastenbelegung-und-Funktionen.md":
            return links["docs"]
    return None


def render_sections(project, links, hidden, only=None):
    renderer = Renderer(lambda href: resolve_link(project, links, href))
    out = []
    for title, text in project["sections"]:
        if title in hidden:
            continue
        if only is not None and title != only:
            continue
        out.append(renderer.render(text, heading_offset=0))
    return "\n".join(out)


def section_titles(project, hidden):
    return [title for title, _ in project["sections"] if title not in hidden]


def chapter_page(config, project, projects, links, depth):
    prefix = "../" * depth
    hidden = project["hidden"]
    renderer = Renderer(lambda href: resolve_link(project, links, href))

    lead = renderer.render(project["intro"]) if project["intro"] else ""
    features = render_sections(project, links, hidden, only="Funktionen")
    if not features:
        for title, _ in project["sections"]:
            if title not in hidden and title not in ("Plattformen", "Berechtigungen"):
                features = render_sections(project, links, hidden, only=title)
                break

    narrative = ""
    if project["chapter_text"]:
        narrative = '<div class="narrative">%s</div>' % renderer.render(project["chapter_text"])

    media_block = ""
    manifest = project.get("media") or {}
    if manifest.get("hero_video") or manifest.get("hero_poster"):
        poster = (' poster="%s%s"' % (prefix, manifest["hero_poster"])
                  if manifest.get("hero_poster") else "")
        if manifest.get("hero_video"):
            media_block += ('<figure class="hero-media"><video autoplay muted loop playsinline%s>'
                            '<source src="%s%s" type="video/mp4"></video></figure>'
                            % (poster, prefix, manifest["hero_video"]))
        else:
            media_block += ('<figure class="hero-media"><img src="%s%s" alt=""></figure>'
                            % (prefix, manifest["hero_poster"]))

    if manifest.get("screenshots"):
        shots = []
        for shot in manifest["screenshots"]:
            shots.append('<figure class="shot"><button type="button" class="shot-button" '
                         'data-full="%s%s"><img src="%s%s" alt="%s" loading="lazy"></button>'
                         '<figcaption>%s</figcaption></figure>'
                         % (prefix, shot["src"], prefix, shot["src"],
                            esc(shot["caption"]), esc(shot["caption"])))
        media_block += '<div class="gallery%s">%s</div>' % (
            " gallery-single" if len(shots) == 1 else "", "".join(shots))

    if manifest.get("clips"):
        clips = []
        for clip in manifest["clips"]:
            clips.append('<figure class="clip"><video controls playsinline preload="metadata" '
                         'src="%s%s"></video><figcaption>%s</figcaption></figure>'
                         % (prefix, clip["src"], esc(clip["caption"])))
        media_block += '<div class="gallery gallery-clips">%s</div>' % "".join(clips)

    recent = ""
    if project["history"]:
        items = []
        for row in project["history"][:3]:
            items.append('<li><span class="version">%s</span>'
                         '<span class="date">%s</span>'
                         '<span class="change">%s</span></li>'
                         % (esc(row["version"]), row["date"].strftime("%d.%m.%Y"),
                            renderer.inline(row["change"])))
        recent = ('<section class="recent"><h2>Neueste Änderungen</h2>'
                  '<ol class="timeline timeline-compact">%s</ol>'
                  '<p class="more"><a href="%s">Alle Versionen ansehen</a></p></section>'
                  % ("".join(items), links["changelog"]))

    meta_bits = []
    if project["version"]:
        meta_bits.append("Version %s" % esc(project["version"]))
    if project["first_date"]:
        meta_bits.append("Entstanden im %s %d"
                         % (MONTHS[project["first_date"].month - 1],
                            project["first_date"].year))

    previous, following = neighbours(project, projects)
    pager = ['<nav class="pager" aria-label="Kapitel blättern">']
    if previous:
        pager.append('<a class="pager-prev" href="%s%s/index.html">'
                     '<span class="pager-label">Voriges Kapitel</span>'
                     '<span class="pager-name">%s</span></a>'
                     % (prefix, previous["code"], esc(previous["name"])))
    else:
        pager.append('<span></span>')
    if following:
        pager.append('<a class="pager-next" href="%s%s/index.html">'
                     '<span class="pager-label">Nächstes Kapitel</span>'
                     '<span class="pager-name">%s</span></a>'
                     % (prefix, following["code"], esc(following["name"])))
    pager.append('</nav>')

    body = """
<nav class="crumbs"><a href="%(home)s">Inhalt</a><span>/</span><span>%(name)s</span></nav>
<article class="chapter">
  <header class="chapter-head">
    <p class="kicker"><span class="kicker-project">%(kicker)s</span>%(badges)s</p>
    <div class="chapter-head-body">
      %(tile)s
      <div class="chapter-head-text">
        <h1>%(name)s</h1>
        <p class="chapter-sub">%(meta)s</p>
      </div>
    </div>
  </header>
  <div class="lead">%(lead)s</div>
  %(narrative)s
  %(media)s
  <div class="features">%(features)s</div>
  %(recent)s
  <nav class="chapter-links">
    <a class="book-link" href="%(docs)s"><span>Handbuch</span><span class="arrow">→</span></a>
    <a class="book-link" href="%(changelog)s"><span>Versionshistorie</span><span class="arrow">→</span></a>
  </nav>
</article>
%(pager)s
""" % {
        "home": links["home"], "kicker": esc(project_kicker(project)),
        "name": esc(project["name"]),
        "meta": " · ".join(meta_bits), "tile": tile(project, "large", prefix),
        "badges": badges(project["platform_badges"]) + badges(project["language_badges"],
                                                              "language"),
        "lead": lead, "narrative": narrative, "media": media_block,
        "features": features, "recent": recent,
        "docs": links["docs"], "changelog": links["changelog"], "pager": "".join(pager),
    }
    return layout(config, project["name"], body, depth, active="contents",
                  page_path=project["code"] + "/",
                  page_description=project["tagline"])


def neighbours(project, projects):
    index = projects.index(project)
    previous = projects[index - 1] if index > 0 else None
    following = projects[index + 1] if index + 1 < len(projects) else None
    return previous, following


def docs_page(config, project, links, depth):
    prefix = "../" * depth
    hidden = project["hidden"]
    renderer = Renderer(lambda href: resolve_link(project, links, href))

    sections = [(title, text) for title, text in project["sections"]
                if title not in hidden and title != "Funktionen"]
    extras = []
    controls = project["dir"] / "info" / "Tastenbelegung-und-Funktionen.md"
    if controls.is_file():
        _, intro, control_sections = split_sections(read(controls))
        if intro:
            extras.append(("Tastenbelegung", renderer.render(intro)))
        for title, text in control_sections:
            extras.append((title, renderer.render(text)))

    toc = []
    body_parts = []
    for title, text in sections:
        rendered = renderer.render(text)
        match = re.search(r'<h2 id="([^"]+)"', rendered)
        toc.append((title, match.group(1) if match else ""))
        body_parts.append(rendered)
    for title, rendered in extras:
        match = re.search(r'<h2 id="([^"]+)"', rendered)
        toc.append((title, match.group(1) if match else ""))
        body_parts.append(rendered)

    toc_html = "".join('<li><a href="#%s">%s</a></li>' % (anchor, esc(title))
                       for title, anchor in toc if anchor)
    body = """
<nav class="crumbs"><a href="%(home)s">Inhalt</a><span>/</span><a href="%(chapter)s">%(name)s</a></nav>
<div class="doc-layout">
  <aside class="doc-toc">
    <p class="kicker">%(name)s</p>
    <h2>Handbuch</h2>
    <ol>%(toc)s</ol>
  </aside>
  <article class="doc">
    <header class="doc-head">
      <p class="kicker">%(kicker)s</p>
      <h1>%(name)s</h1>
      <p class="chapter-sub">Bedienung, Einstellungen, Voraussetzungen und Berechtigungen</p>
    </header>
    %(body)s
    <p class="back"><a href="%(chapter)s">← Zurück zum Kapitel</a></p>
  </article>
</div>
""" % {
        "home": links["home"], "chapter": links["chapter"], "name": esc(project["name"]),
        "kicker": esc(project_kicker(project)), "toc": toc_html,
        "body": "\n".join(body_parts),
    }
    return layout(config, "%s – Handbuch" % project["name"],
                  body, depth, active="contents",
                  page_path=project["code"] + "/handbuch/",
                  page_description="%s: Bedienung, Einstellungen und Voraussetzungen im Überblick."
                                   % project["name"])


def changelog_page(config, project, links, depth):
    prefix = "../" * depth
    renderer = Renderer(lambda href: resolve_link(project, links, href))

    timeline = []
    for row in project["history"]:
        timeline.append('<li id="%s"><span class="version">%s</span>'
                        '<span class="date">%s</span>'
                        '<span class="change">%s</span></li>'
                        % (esc(version_anchor(row["version"])), esc(row["version"]),
                           row["date"].strftime("%d.%m.%Y"),
                           renderer.inline(row["change"])))

    changelog = project["dir"] / "info" / "Changelog.md"
    longform = ""
    if changelog.is_file():
        title, intro, sections = split_sections(read(changelog))
        parts = [renderer.render(intro)] if intro else []
        for _, text in sections:
            parts.append(renderer.render(text))
        longform = ('<section class="longform"><h2>Ausführlicher Bericht</h2>%s</section>'
                    % "\n".join(parts))

    body = """
<nav class="crumbs"><a href="%(home)s">Inhalt</a><span>/</span><a href="%(chapter)s">%(name)s</a></nav>
<article class="worklog">
  <header class="doc-head">
    <p class="kicker">%(kicker)s · Versionshistorie</p>
    <h1>%(name)s</h1>
    <p class="chapter-sub">%(count)d Versionen seit %(since)s</p>
  </header>
  <section>
    <h2>Versionshistorie</h2>
    <ol class="timeline">%(timeline)s</ol>
  </section>
  %(longform)s
  <p class="back"><a href="%(chapter)s">← Zurück zum Kapitel</a></p>
</article>
""" % {
        "home": links["home"], "chapter": links["chapter"], "name": esc(project["name"]),
        "kicker": esc(project_kicker(project)), "count": len(project["history"]),
        "since": ("%s %d" % (MONTHS[project["history"][-1]["date"].month - 1],
                             project["history"][-1]["date"].year)
                  if project["history"] else "–"),
        "timeline": "".join(timeline), "longform": longform,
    }
    return layout(config, "%s – Versionshistorie" % project["name"],
                  body, depth, active="contents",
                  page_path=project["code"] + "/changelog/",
                  page_description="%s: Versionshistorie mit %d Einträgen."
                                   % (project["name"], len(project["history"])))


def chronik_page(config, projects, depth):
    prefix = "../" * depth
    ordered = sorted([project for project in projects if project["first_date"]],
                     key=lambda item: item["name"].lower())
    ordered.sort(key=lambda item: item["first_date"], reverse=True)
    missing = [project for project in projects if not project["first_date"]]

    out = ['<article class="chronik">',
           '<header class="doc-head"><p class="kicker">Anhang</p>'
           '<h1>Chronik</h1>'
           '<p class="chapter-sub">Alle Projekte nach dem Datum ihres ersten Eintrags, absteigend sortiert.</p></header>']

    current_key = None
    out.append('<ol class="chronik-list">')
    for project in ordered:
        key = (project["first_date"].year, project["first_date"].month)
        if key != current_key:
            out.append('<li class="chronik-month"><h2>%s %d</h2></li>'
                       % (MONTHS[key[1] - 1], key[0]))
            current_key = key
        out.append('<li><span class="chronik-date">%s</span>'
                   '<a href="%s%s/index.html">%s</a>'
                   '%s</li>'
                   % (project["first_date"].strftime("%d.%m.%Y"), prefix,
                      project["code"], esc(project["name"]),
                      badges(project["language_badges"], "language")))
    out.append('</ol>')

    if missing:
        out.append('<h2>Ohne Datum</h2><ul>')
        for project in missing:
            out.append('<li><a href="%s%s/index.html">%s</a></li>'
                       % (prefix, project["code"], esc(project["name"])))
        out.append('</ul>')

    out.append('</article>')
    return layout(config, "Chronik", "\n".join(out), depth, active="chronik",
                  page_path="chronik/")


def version_anchor(version):
    return "v" + re.sub(r"[^A-Za-z0-9._-]+", "-", str(version)).strip("-")


def feed_page(config, projects):
    """Build an RSS feed with the newest version notes across all projects."""
    base = base_url(config)
    renderer = Renderer(lambda href: href
                        if href.startswith(("http://", "https://", "mailto:")) else None)

    entries = []
    for project in projects:
        modified = project.get("history_modified")
        for index, row in enumerate(project["history"]):
            published = datetime(row["date"].year, row["date"].month, row["date"].day,
                                 tzinfo=timezone.utc)
            # The newest note carries the moment its history file was written, so
            # readers can order it by time instead of a bare date.
            if index == 0 and modified and modified.astimezone().date() >= row["date"]:
                published = modified
            entries.append((published, project["name"].lower(), project, row))
    entries.sort(key=lambda entry: entry[1])
    entries.sort(key=lambda entry: entry[0], reverse=True)

    items = []
    for published, _, project, row in entries[:60]:
        link = "%s/%s/changelog/#%s" % (base, project["code"],
                                        version_anchor(row["version"]))
        page = "%s/%s/changelog/" % (base, project["code"])
        items.append("""<item>
<title>%s %s</title>
<link>%s</link>
<guid isPermaLink="true">%s</guid>
<pubDate>%s</pubDate>
%s
<description><![CDATA[<p>%s</p><p><a href="%s">Zur Versionshistorie</a></p>]]></description>
</item>""" % (esc(project["name"]), esc(row["version"]), esc(link), esc(link),
              format_datetime(published),
              "\n".join("<category>%s</category>" % esc(label)
                        for label in project["language_badges"]),
              renderer.inline(row["change"]), esc(page)))

    # Keep the feed file stable between builds that add no version note.
    newest = entries[0][0] if entries else datetime.now(timezone.utc)

    return """<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
<title>%s</title>
<link>%s/</link>
<description>%s</description>
<language>de</language>
<generator>Das Archiv</generator>
<ttl>1440</ttl>
<lastBuildDate>%s</lastBuildDate>
<atom:link href="%s/feed.xml" rel="self" type="application/rss+xml"/>
%s
</channel>
</rss>
""" % (esc(config["title"]), base, esc(config["description"]),
       format_datetime(newest), base, "\n".join(items))


def not_found_page(config):
    base = base_url(config)
    body = """<section class="cover">
  <p class="kicker">Fehler 404</p>
  <h1>Nicht gefunden</h1>
  <p class="subtitle">Diese Seite gibt es nicht.</p>
</section>
<section class="foreword">
  <p>Der gesuchte Eintrag liegt vielleicht im <a href="%s/">Inhaltsverzeichnis</a>
  oder in der <a href="%s/chronik/">Chronik</a>.</p>
</section>""" % (base, base)
    return layout(config, "Nicht gefunden", body, 0, page_path="404.html",
                  absolute=True)


def sitemap_page(config, projects):
    base = base_url(config)
    urls = ["%s/" % base, "%s/chronik/" % base]
    for project in projects:
        code = project["code"]
        urls.append("%s/%s/" % (base, code))
        urls.append("%s/%s/handbuch/" % (base, code))
        urls.append("%s/%s/changelog/" % (base, code))
    return ('<?xml version="1.0" encoding="utf-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "".join("  <url><loc>%s</loc></url>\n" % esc(url) for url in urls)
            + "</urlset>\n")


def robots_text(config):
    return "User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % base_url(config)


def copy_assets(config, projects):
    assets = OUT / "assets"
    (assets / "css").mkdir(parents=True, exist_ok=True)
    (assets / "js").mkdir(parents=True, exist_ok=True)
    (assets / "img").mkdir(parents=True, exist_ok=True)
    for name in ("css/site.css", "js/site.js", "img/favicon.svg"):
        source = WORK / "theme" / "assets" / name
        if source.is_file():
            shutil.copy2(source, assets / name)

    icons = assets / "icons"
    icons.mkdir(parents=True, exist_ok=True)
    for project in projects:
        project["icon_url"] = None
        if not project["icon"]:
            continue
        target = icons / (project["code"] + ".png")
        if not target.exists() or project["icon"].stat().st_mtime > target.stat().st_mtime:
            media.prepare_icon(project["icon"], target)
        project["icon_url"] = versioned("assets/icons/%s.png" % project["code"], target)


def main():
    config = load_config()
    projects = order_projects(number_projects(discover(config)))

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    include_media = config.get("media", True)
    for project in projects:
        if include_media:
            project["media"] = media_manifest(project["dir"], project["code"])
        else:
            project["media"] = {"hero_video": None, "hero_poster": None,
                                "screenshots": [], "clips": []}

    copy_assets(config, projects)

    (OUT / "index.html").write_text(
        layout(config, None, render_contents(config, projects), 0, active="contents"),
        encoding="utf-8")

    (OUT / "chronik").mkdir(exist_ok=True)
    (OUT / "chronik" / "index.html").write_text(
        chronik_page(config, projects, 1), encoding="utf-8")

    (OUT / "feed.xml").write_text(feed_page(config, projects), encoding="utf-8")
    (OUT / "404.html").write_text(not_found_page(config), encoding="utf-8")
    (OUT / "sitemap.xml").write_text(sitemap_page(config, projects), encoding="utf-8")
    (OUT / "robots.txt").write_text(robots_text(config), encoding="utf-8")

    for project in projects:
        folder = OUT / project["code"]
        (folder / "handbuch").mkdir(parents=True, exist_ok=True)
        (folder / "changelog").mkdir(parents=True, exist_ok=True)
        links = page_links(config, project, 1)
        (folder / "index.html").write_text(
            chapter_page(config, project, projects, links, 1), encoding="utf-8")
        (folder / "handbuch" / "index.html").write_text(
            docs_page(config, project, page_links(config, project, 2), 2), encoding="utf-8")
        (folder / "changelog" / "index.html").write_text(
            changelog_page(config, project, page_links(config, project, 2), 2), encoding="utf-8")

    problems, checked = linkcheck.check_site(OUT)
    for problem in problems:
        print("  FEHLER: " + problem)
    if problems:
        print("Linkprüfung: %d Seiten, %d tote Verweise" % (checked, len(problems)))
        return 1

    print("Kapitel: %d" % len(projects))
    print("Seiten: %d" % (2 + len(projects) * 3))
    print("Medien: %s (config.json)" % ("an" if include_media else "aus"))
    print("Linkprüfung: %d Seiten, 0 tote Verweise" % checked)
    if warnings:
        print("Hinweise: %d" % len(warnings))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
