"""Minimal Markdown renderer for the project documentation.

Supports headings, paragraphs, lists, tables, code blocks, block quotes,
horizontal rules, bold, italic, inline code and links. Paragraphs are joined
so hard-wrapped documents keep flowing naturally.
"""

import html
import re


def slugify(text):
    text = text.strip().lower()
    for source, target in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.replace(source, target)
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-") or "abschnitt"


def humanize(filename):
    name = re.sub(r"\.[a-z0-9]+$", "", filename, flags=re.I)
    name = re.sub(r"^\d+[-_ ]*", "", name)
    name = name.replace("-", " ").replace("_", " ").strip()
    return name[:1].upper() + name[1:] if name else filename


class Renderer:
    def __init__(self, link_resolver=None):
        self.link_resolver = link_resolver or (lambda href: href)
        self.used_ids = {}

    def unique_id(self, text):
        base = slugify(text)
        count = self.used_ids.get(base, 0)
        self.used_ids[base] = count + 1
        return base if count == 0 else f"{base}-{count + 1}"

    def inline(self, text):
        codes = []

        def stash(match):
            codes.append(match.group(1))
            return "\x00%d\x00" % (len(codes) - 1)

        text = re.sub(r"`([^`]+)`", stash, text)
        text = html.escape(text, quote=False)

        def link(match):
            label = match.group(1)
            href = match.group(2).strip()
            label = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", label)
            resolved = self.link_resolver(href)
            if resolved is None:
                return label
            return '<a href="%s">%s</a>' % (resolved.replace('"', "%22"), label)

        text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, text)
        text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
        text = re.sub(r"(?<![\w*])\*([^*\n]+?)\*(?![\w*])", r"<em>\1</em>", text)

        def unstash(match):
            code = html.escape(codes[int(match.group(1))], quote=False)
            return "<code>%s</code>" % code

        return re.sub(r"\x00(\d+)\x00", unstash, text)

    def is_block_start(self, lines, index):
        line = lines[index]
        if not line.strip():
            return True
        if line.startswith("```") or line.startswith("#") or line.startswith(">"):
            return True
        if re.match(r"^\s*---+\s*$", line):
            return True
        if re.match(r"^\s*([-*+]|\d+\.)\s+", line):
            return True
        if "|" in line and index + 1 < len(lines):
            nxt = lines[index + 1]
            if re.match(r"^\s*\|?[\s:|-]*-[\s:|-]*\|?\s*$", nxt):
                return True
        return False

    def table(self, lines, index):
        def cells(row):
            row = row.strip()
            if row.startswith("|"):
                row = row[1:]
            if row.endswith("|"):
                row = row[:-1]
            return [cell.strip() for cell in row.split("|")]

        header = cells(lines[index])
        index += 2
        rows = []
        while index < len(lines) and lines[index].strip() and "|" in lines[index]:
            rows.append(cells(lines[index]))
            index += 1
        out = ['<div class="table-wrap"><table><thead><tr>']
        out.extend("<th>%s</th>" % self.inline(cell) for cell in header)
        out.append("</tr></thead><tbody>")
        for row in rows:
            cells_html = []
            for cell_index, cell in enumerate(row):
                label = header[cell_index] if cell_index < len(header) else ""
                cells_html.append('<td data-label="%s">%s</td>'
                                  % (html.escape(label, quote=True), self.inline(cell)))
            out.append("<tr>%s</tr>" % "".join(cells_html))
        out.append("</tbody></table></div>")
        return "".join(out), index

    def list_block(self, lines, index):
        ordered = bool(re.match(r"^\s*\d+\.\s+", lines[index]))
        items = []
        while index < len(lines):
            match = re.match(r"^\s*([-*+]|\d+\.)\s+(.*)$", lines[index])
            if not match:
                break
            buffer = [match.group(2)]
            index += 1
            while (index < len(lines) and lines[index].strip()
                   and not re.match(r"^\s*([-*+]|\d+\.)\s+", lines[index])
                   and not lines[index].startswith("#")):
                buffer.append(lines[index].strip())
                index += 1
            items.append(" ".join(buffer))
        tag = "ol" if ordered else "ul"
        body = "".join("<li>%s</li>" % self.inline(item) for item in items)
        return "<%s>%s</%s>" % (tag, body, tag), index

    def render(self, text, heading_offset=0):
        lines = text.replace("\r\n", "\n").replace("\t", "    ").split("\n")
        out = []
        index = 0
        total = len(lines)
        while index < total:
            line = lines[index]
            if not line.strip():
                index += 1
                continue

            if line.startswith("```"):
                index += 1
                buffer = []
                while index < total and not lines[index].startswith("```"):
                    buffer.append(lines[index])
                    index += 1
                index += 1
                code = html.escape("\n".join(buffer), quote=False)
                out.append("<pre><code>%s</code></pre>" % code)
                continue

            heading = re.match(r"^(#{1,6})\s+(.*)$", line)
            if heading:
                level = min(6, len(heading.group(1)) + heading_offset)
                title = heading.group(2).strip()
                out.append('<h%d id="%s">%s</h%d>' % (
                    level, self.unique_id(title), self.inline(title), level))
                index += 1
                continue

            if re.match(r"^\s*---+\s*$", line):
                out.append("<hr>")
                index += 1
                continue

            if "|" in line and index + 1 < total:
                nxt = lines[index + 1]
                if re.match(r"^\s*\|?[\s:|-]*-[\s:|-]*\|?\s*$", nxt):
                    table, index = self.table(lines, index)
                    out.append(table)
                    continue

            if re.match(r"^\s*([-*+]|\d+\.)\s+", line):
                block, index = self.list_block(lines, index)
                out.append(block)
                continue

            if line.startswith(">"):
                buffer = []
                while index < total and lines[index].startswith(">"):
                    buffer.append(lines[index][1:].lstrip())
                    index += 1
                inner = self.render("\n".join(buffer), heading_offset)
                out.append("<blockquote>%s</blockquote>" % inner)
                continue

            buffer = []
            while index < total and not self.is_block_start(lines, index):
                buffer.append(lines[index].strip())
                index += 1
            if buffer:
                out.append("<p>%s</p>" % self.inline(" ".join(buffer)))

        return "\n".join(out)


def split_sections(text):
    """Split a document into its introduction and the sections starting at '## '."""
    lines = text.replace("\r\n", "\n").split("\n")
    title = None
    cleaned = []
    for line in lines:
        if title is None and line.startswith("# "):
            title = line[2:].strip()
            continue
        cleaned.append(line)

    intro = []
    sections = []
    current = None
    for line in cleaned:
        if line.startswith("## "):
            if current is not None:
                sections.append(current)
            current = [line]
        elif current is None:
            intro.append(line)
        else:
            current.append(line)
    if current is not None:
        sections.append(current)

    parsed = []
    for block in sections:
        heading = block[0][3:].strip()
        parsed.append((heading, "\n".join(block)))

    return title, "\n".join(intro).strip(), parsed
