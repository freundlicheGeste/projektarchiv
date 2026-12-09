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

import media
from mdrender import Renderer, humanize, split_sections

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
PROJECT = WORK.parent.parent
ROOT = PROJECT.parent
OUT = PROJECT / "outputs" / "website"

MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni",
          "Juli", "August", "September", "Oktober", "November", "Dezember"]
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
         "XI", "XII", "XIII", "XIV", "XV"]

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


def is_gta(project, platforms):
    if "shdn" in platforms:
        return True
    for path in project.glob("work/*/**/*.csproj"):
        try:
            text = read(path)
        except OSError:
            continue
        if "ScriptHookVDotNet" in text:
            return True
    return False


def classify(project, platforms, meta):
    if meta.get("theme"):
        return meta["theme"]
    if is_gta(project, platforms):
        return "gta"
    if "rst" in platforms:
        return "rust"
    if {"mac", "android"} <= platforms:
        return "cross"
    if "mac" in platforms:
        return "mac"
    if "android" in platforms:
        return "android"
    if "gui" in platforms:
        return "gui"
    if platforms & {"win", "con"}:
        return "win"
    if "web" in platforms:
        return "web"
    return "other"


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


def discover(config):
    excluded = set(config.get("exclude", []))
    projects = []
    for entry in sorted(ROOT.iterdir(), key=lambda path: path.name.lower()):
        if not entry.is_dir() or entry.name.startswith("_") or entry.name in excluded:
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
        history = parse_history(info / "Versionshistorie.md")
        platforms = detect_platforms(entry)
        theme = classify(entry, platforms, meta)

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
            "theme": theme,
            "status": meta.get("status"),
            "tagline": meta.get("tagline") or first_sentence(intro),
            "intro": intro,
            "sections": sections,
            "history": history,
            "version": version,
            "first_date": first_date,
            "chapter_text": chapter_text,
            "hidden": DEFAULT_HIDDEN + list(meta.get("hideSections", [])),
            "icon": icon,
            "platforms": sorted(platforms),
            "meta": meta,
        })

    return projects


def arrange(config, projects):
    order = [theme["id"] for theme in config["themes"]]
    labels = {theme["id"]: theme["label"] for theme in config["themes"]}
    groups = {theme_id: [] for theme_id in order}

    for project in projects:
        groups.setdefault(project["theme"], []).append(project)

    for theme_id, items in groups.items():
        items.sort(key=lambda item: (item["first_date"] or date(9999, 1, 1),
                                     item["name"].lower()))

    counter = 0
    parts = []
    for index, theme_id in enumerate(order):
        items = groups.get(theme_id, [])
        if not items:
            continue
        for project in items:
            counter += 1
            project["number"] = counter
            project["part"] = labels[theme_id]
        parts.append({
            "id": theme_id,
            "label": labels[theme_id],
            "roman": ROMAN[index] if index < len(ROMAN) else str(index + 1),
            "items": items,
        })

    leftovers = groups.get("other", [])
    if leftovers and not any(part["id"] == "other" for part in parts):
        for project in leftovers:
            counter += 1
            project["number"] = counter
            project["part"] = labels.get("other", "Weitere")
        parts.append({"id": "other", "label": labels.get("other", "Weitere"),
                      "roman": ROMAN[len(parts)], "items": leftovers})

    return parts, counter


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
           page_image=None, page_description=None, absolute=False):
    prefix = base_url(config) + "/" if absolute else "../" * depth
    title = page_title if page_title else config["title"]
    assets = asset_version()
    canonical = base_url(config) + "/" + page_path
    heading = title + " · " + config["title"] if page_title else config["title"]
    description = page_description or config["description"]
    image = ('<meta property="og:image" content="%s">\n' % esc(page_image)
             if page_image else "")
    head_extra = (
        '<link rel="canonical" href="%s">\n'
        '<meta property="og:type" content="website">\n'
        '<meta property="og:site_name" content="%s">\n'
        '<meta property="og:locale" content="de_DE">\n'
        '<meta property="og:title" content="%s">\n'
        '<meta property="og:description" content="%s">\n'
        '<meta property="og:url" content="%s">\n'
        '%s'
        '<meta name="twitter:card" content="summary">\n'
        % (esc(canonical), esc(config["title"]), esc(heading),
           esc(description), esc(canonical), image))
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


def render_contents(config, parts, projects, prefix=""):
    out = ['<section class="cover">',
           '<p class="kicker">%s</p>' % esc(config["author"]),
           '<h1>%s</h1>' % esc(config["title"]),
           '<p class="subtitle">%s</p>' % esc(config["subtitle"]),
           '<p class="stats"><span>%d Projekte</span></p>' % len(projects),
           '</section>']

    foreword_path = WORK / "content" / "vorwort.md"
    if foreword_path.is_file():
        renderer = Renderer()
        out.append('<section class="foreword">%s</section>'
                   % renderer.render(read(foreword_path)))

    out.append('<section class="contents">')
    out.append('<div class="contents-head"><h2>Inhalt</h2>'
               '<label class="filter"><span>Filtern</span>'
               '<input type="search" data-filter placeholder="Projekt oder Kürzel" '
               'aria-label="Projekte filtern"></label></div>')
    out.append('<p class="filter-empty" data-empty hidden>Kein Projekt gefunden.</p>')

    for part in parts:
        out.append('<section class="part" data-part id="%s">' % esc(part["id"]))
        out.append('<h2 class="part-title"><span class="part-no">%s</span>'
                   '<span class="part-label">%s</span>'
                   '<span class="part-count">%d</span></h2>'
                   % (part["roman"], esc(part["label"]), len(part["items"])))
        out.append('<ol class="chapter-list">')
        for project in part["items"]:
            search = " ".join([project["name"], project["code"], project["tagline"],
                               project["part"]]).lower()
            out.append('<li class="chapter-row" data-search="%s">' % esc(search))
            out.append('<a href="%s%s/index.html">' % (prefix, project["code"]))
            out.append('<span class="chapter-no">%02d</span>' % project["number"])
            out.append(tile(project, "small", prefix))
            out.append('<span class="chapter-main"><span class="chapter-name">%s</span>'
                       '<span class="chapter-tag">%s</span></span>'
                       % (esc(project["name"]), esc(project["tagline"])))
            meta_bits = []
            if project["version"]:
                meta_bits.append(esc(project["version"]))
            if project["first_date"]:
                meta_bits.append(str(project["first_date"].year))
            out.append('<span class="chapter-meta">%s</span>' % " · ".join(meta_bits))
            out.append('</a></li>')
        out.append('</ol></section>')

    out.append('</section>')
    return "\n".join(out)


def page_links(config, project, depth):
    prefix = "../" * depth
    return {
        "home": prefix + "index.html",
        "chapter": prefix + project["code"] + "/index.html",
        "docs": prefix + project["code"] + "/funktionen/index.html",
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


def chapter_page(config, project, parts, links, depth):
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

    meta_bits = [esc(project["part"])]
    if project["status"]:
        meta_bits.append(esc(project["status"]))
    if project["version"]:
        meta_bits.append("Version %s" % esc(project["version"]))
    if project["first_date"]:
        meta_bits.append("seit %s %d" % (MONTHS[project["first_date"].month - 1],
                                         project["first_date"].year))

    previous, following = neighbours(project, parts)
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
<nav class="crumbs"><a href="%(home)s">Inhalt</a><span>/</span><a href="%(home)s#%(part_id)s">%(part)s</a></nav>
<article class="chapter">
  <header class="chapter-head">
    <div class="chapter-head-text">
      <p class="kicker">Kapitel %(number)02d · %(part)s</p>
      <h1>%(name)s</h1>
      <p class="chapter-sub">%(meta)s</p>
    </div>
    %(tile)s
  </header>
  <div class="lead">%(lead)s</div>
  %(narrative)s
  %(media)s
  <div class="features">%(features)s</div>
  %(recent)s
  <nav class="chapter-links">
    <a class="book-link" href="%(docs)s"><span>Funktionen und Steuerung</span><span class="arrow">→</span></a>
    <a class="book-link" href="%(changelog)s"><span>Versionshistorie</span><span class="arrow">→</span></a>
  </nav>
</article>
%(pager)s
""" % {
        "home": links["home"], "part": esc(project["part"]),
        "part_id": esc(project["theme"]),
        "number": project["number"], "name": esc(project["name"]),
        "meta": " · ".join(meta_bits), "tile": tile(project, "large", prefix),
        "lead": lead, "narrative": narrative, "media": media_block,
        "features": features, "recent": recent,
        "docs": links["docs"], "changelog": links["changelog"], "pager": "".join(pager),
    }
    icon = ("%s/%s" % (base_url(config), project["icon_url"])
            if project.get("icon_url") else None)
    return layout(config, project["name"], body, depth, active="contents",
                  page_path=project["code"] + "/", page_image=icon,
                  page_description=project["tagline"])


def neighbours(project, parts):
    flat = []
    for part in parts:
        flat.extend(part["items"])
    index = flat.index(project)
    previous = flat[index - 1] if index > 0 else None
    following = flat[index + 1] if index + 1 < len(flat) else None
    return previous, following


def docs_page(config, project, links, depth):
    prefix = "../" * depth
    hidden = project["hidden"]
    renderer = Renderer(lambda href: resolve_link(project, links, href))

    sections = [(title, text) for title, text in project["sections"]
                if title not in hidden]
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
    <h2>Funktionen und Steuerung</h2>
    <ol>%(toc)s</ol>
  </aside>
  <article class="doc">
    <header class="doc-head">
      <p class="kicker">%(part)s</p>
      <h1>%(name)s</h1>
      <p class="chapter-sub">Funktionen, Einstellungen, Abhängigkeiten und Steuerung</p>
    </header>
    %(body)s
    <p class="back"><a href="%(chapter)s">← Zurück zum Kapitel</a></p>
  </article>
</div>
""" % {
        "home": links["home"], "chapter": links["chapter"], "name": esc(project["name"]),
        "part": esc(project["part"]), "toc": toc_html, "body": "\n".join(body_parts),
    }
    icon = ("%s/%s" % (base_url(config), project["icon_url"])
            if project.get("icon_url") else None)
    return layout(config, "%s – Funktionen und Steuerung" % project["name"],
                  body, depth, active="contents",
                  page_path=project["code"] + "/funktionen/", page_image=icon,
                  page_description="%s: Funktionen, Einstellungen und Steuerung im Überblick."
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
    <p class="kicker">%(part)s · Versionshistorie</p>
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
        "part": esc(project["part"]), "count": len(project["history"]),
        "since": ("%s %d" % (MONTHS[project["history"][-1]["date"].month - 1],
                             project["history"][-1]["date"].year)
                  if project["history"] else "–"),
        "timeline": "".join(timeline), "longform": longform,
    }
    icon = ("%s/%s" % (base_url(config), project["icon_url"])
            if project.get("icon_url") else None)
    return layout(config, "%s – Versionshistorie" % project["name"],
                  body, depth, active="contents",
                  page_path=project["code"] + "/changelog/", page_image=icon,
                  page_description="%s: Versionshistorie mit %d Einträgen."
                                   % (project["name"], len(project["history"])))


def chronik_page(config, projects, parts, depth):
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
                   '<span class="chronik-part">%s</span></li>'
                   % (project["first_date"].strftime("%d.%m.%Y"), prefix,
                      project["code"], esc(project["name"]), esc(project["part"])))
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
        for row in project["history"]:
            entries.append((row["date"], project["name"].lower(), project, row))
    entries.sort(key=lambda entry: entry[1])
    entries.sort(key=lambda entry: entry[0], reverse=True)

    items = []
    for when, _, project, row in entries[:60]:
        link = "%s/%s/changelog/#%s" % (base, project["code"],
                                        version_anchor(row["version"]))
        page = "%s/%s/changelog/" % (base, project["code"])
        published = datetime(when.year, when.month, when.day, tzinfo=timezone.utc)
        items.append("""<item>
<title>%s %s</title>
<link>%s</link>
<guid isPermaLink="true">%s</guid>
<pubDate>%s</pubDate>
<category>%s</category>
<description><![CDATA[<p>%s</p><p><a href="%s">Zur Versionshistorie</a></p>]]></description>
</item>""" % (esc(project["name"]), esc(row["version"]), esc(link), esc(link),
              format_datetime(published), esc(project["part"]),
              renderer.inline(row["change"]), esc(page)))

    # Keep the feed file stable between builds that add no version note.
    newest = (datetime(entries[0][0].year, entries[0][0].month, entries[0][0].day,
                       tzinfo=timezone.utc) if entries
              else datetime.now(timezone.utc))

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
  <p>Der gesuchte Eintrag liegt vielleicht unter <a href="%s/">Inhalt</a>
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
        urls.append("%s/%s/funktionen/" % (base, code))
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
    projects = discover(config)
    parts, total = arrange(config, projects)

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
        layout(config, None, render_contents(config, parts, projects), 0, active="contents"),
        encoding="utf-8")

    (OUT / "chronik").mkdir(exist_ok=True)
    (OUT / "chronik" / "index.html").write_text(
        chronik_page(config, projects, parts, 1), encoding="utf-8")

    (OUT / "feed.xml").write_text(feed_page(config, projects), encoding="utf-8")
    (OUT / "404.html").write_text(not_found_page(config), encoding="utf-8")
    (OUT / "sitemap.xml").write_text(sitemap_page(config, projects), encoding="utf-8")
    (OUT / "robots.txt").write_text(robots_text(config), encoding="utf-8")

    for project in projects:
        folder = OUT / project["code"]
        (folder / "funktionen").mkdir(parents=True, exist_ok=True)
        (folder / "changelog").mkdir(parents=True, exist_ok=True)
        links = page_links(config, project, 1)
        (folder / "index.html").write_text(
            chapter_page(config, project, parts, links, 1), encoding="utf-8")
        (folder / "funktionen" / "index.html").write_text(
            docs_page(config, project, page_links(config, project, 2), 2), encoding="utf-8")
        (folder / "changelog" / "index.html").write_text(
            changelog_page(config, project, page_links(config, project, 2), 2), encoding="utf-8")

    print("Kapitel: %d in %d Teilen" % (total, len(parts)))
    print("Seiten: %d" % (2 + total * 3))
    print("Medien: %s (config.json)" % ("an" if include_media else "aus"))
    if warnings:
        print("Hinweise: %d" % len(warnings))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
