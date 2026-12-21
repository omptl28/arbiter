"""A small Markdown-to-HTML converter for Arbiter's own reports.

It handles what the report writers emit: headings, paragraphs, bullet lists,
pipe tables (with right-aligned columns), horizontal rules, **bold**, *italic*,
`code` and [links](url). Everything is HTML-escaped first, so text from the
store can never inject markup. Not a general Markdown parser.
"""

from __future__ import annotations

import re
from html import escape

_CODE = re.compile(r"`([^`]+)`")
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_ITALIC = re.compile(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])")
_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_SAFE_URL = re.compile(r"^(https?://|#|[\w./-]+$)")


def inline(text: str) -> str:
    """Escape, then apply inline formatting. Code spans are protected from the other rules."""
    codes: list[str] = []

    def keep(m: re.Match) -> str:
        codes.append(f"<code>{m.group(1)}</code>")
        return f"\x00{len(codes) - 1}\x00"

    s = _CODE.sub(keep, escape(text, quote=False))
    s = _BOLD.sub(r"<strong>\1</strong>", s)
    s = _ITALIC.sub(r"<em>\1</em>", s)

    def link(m: re.Match) -> str:
        url = m.group(2)
        if not _SAFE_URL.match(url):
            return m.group(1)
        ext = ' rel="noopener" target="_blank"' if url.startswith("http") else ""
        return f'<a href="{escape(url)}"{ext}>{m.group(1)}</a>'

    s = _LINK.sub(link, s)
    return re.sub("\x00(\\d+)\x00", lambda m: codes[int(m.group(1))], s)


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _is_sep(line: str) -> bool:
    return bool(re.fullmatch(r"\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?", line.strip()))


def to_html(md: str, heading_offset: int = 0) -> str:
    """Convert report Markdown to HTML. `heading_offset` demotes headings (1 turns # into <h2>)."""
    lines = md.splitlines()
    out: list[str] = []
    para: list[str] = []
    i = 0

    def flush() -> None:
        if para:
            out.append(f"<p>{inline(' '.join(para))}</p>")
            para.clear()

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            flush()
            i += 1
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if m:
            flush()
            level = min(6, len(m.group(1)) + heading_offset)
            out.append(f"<h{level}>{inline(m.group(2))}</h{level}>")
            i += 1
            continue
        if stripped in ("---", "***"):
            flush()
            out.append("<hr>")
            i += 1
            continue
        if stripped.startswith("|") and i + 1 < len(lines) and _is_sep(lines[i + 1]):
            flush()
            head = _cells(stripped)
            right = [c.strip().endswith(":") and not c.strip().startswith(":") for c in _cells(lines[i + 1])]
            i += 2
            body = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                body.append(_cells(lines[i]))
                i += 1

            def cell(tag: str, k: int, text: str) -> str:
                cls = ' class="num"' if k < len(right) and right[k] else ""
                return f"<{tag}{cls}>{inline(text)}</{tag}>"

            rows = "".join("<tr>" + "".join(cell("td", k, c) for k, c in enumerate(r)) + "</tr>" for r in body)
            out.append('<div class="ab-table"><table><thead><tr>' +
                       "".join(cell("th", k, c) for k, c in enumerate(head)) +
                       f"</tr></thead><tbody>{rows}</tbody></table></div>")
            continue
        if re.match(r"^[-*]\s+", stripped):
            flush()
            items = []
            while i < len(lines) and re.match(r"^\s*[-*]\s+", lines[i]):
                item = re.sub(r"^\s*[-*]\s+", "", lines[i])
                i += 1
                while i < len(lines) and lines[i].startswith("  ") and lines[i].strip() and \
                        not re.match(r"^\s*[-*]\s+", lines[i]):
                    item += " " + lines[i].strip()  # wrapped continuation line
                    i += 1
                items.append(f"<li>{inline(item)}</li>")
            out.append("<ul>" + "".join(items) + "</ul>")
            continue
        para.append(stripped)
        i += 1
    flush()
    return "\n".join(out)
