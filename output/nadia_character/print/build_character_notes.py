"""Build the offline character archive and its companion story from Markdown.

Runs from the repository root without third-party dependencies:

    python3 output/nadia_character/print/build_character_notes.py

Outputs:

- ``output/nadia_character/character-notes.html`` (styled reading page, links
  rewritten to in-package pages)
- ``output/nadia_character/docs/`` (both Markdown texts, with in-package links)
"""

from __future__ import annotations

import html as html_lib
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
PACKAGE_DIR = REPO_ROOT / "output" / "nadia_character"
SOURCE_DOC = REPO_ROOT / "docs" / "nadia_character_player_edition.md"
STORY_DOC = REPO_ROOT / "docs" / "nadia_story_courtyard.md"
PACKAGED_DOC = PACKAGE_DIR / "docs" / SOURCE_DOC.name
PACKAGED_STORY = PACKAGE_DIR / "docs" / STORY_DOC.name
NOTES_PAGE = PACKAGE_DIR / "character-notes.html"

#: Link rewrites for the reading page (sibling files at package root).
PAGE_REWRITES = (
    (f"]({STORY_DOC.name})", "](#courtyard)"),
    (r"[nadia_gameplay_system.md](nadia_gameplay_system.md)", "[完整玩法规格](gameplay.html)"),
    (r"[nadia_voice_script.md](nadia_voice_script.md)", "[语音台词与文件名](index.html#voice)"),
)
#: Link rewrites for the packaged Markdown copy (one directory level up).
MD_REWRITES = (
    (r"[nadia_gameplay_system.md](nadia_gameplay_system.md)", "[完整玩法规格](../gameplay.html)"),
    (r"[nadia_voice_script.md](nadia_voice_script.md)", "[语音台词与文件名](../index.html#voice)"),
)

_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_HEADING_RE = re.compile(r"^(#{1,3})\s+(.*)$")
_ORDERED_RE = re.compile(r"^(\d+)\.\s+(.*)$")
_BLOCK_STARTER_RE = re.compile(
    r"^(#{1,3}\s|\||---$|```|>\s|\d+\.\s|-\s)"
)


def render_inline(text: str) -> str:
    """Convert bold and link spans in one escaped inline chunk."""
    text = html_lib.escape(text, quote=False)
    text = _BOLD_RE.sub(r"<strong>\1</strong>", text)
    text = _LINK_RE.sub(lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>', text)
    return text


def convert_blocks(markdown: str) -> str:
    """Convert the constrained Markdown subset used by the player-edition doc."""
    lines = markdown.splitlines()
    out: list[str] = []
    index = 0
    total = len(lines)

    def current() -> str:
        return lines[index].strip()

    while index < total:
        line = current()
        if not line:
            index += 1
            continue

        if line.startswith("```"):
            buffer: list[str] = []
            index += 1
            while index < total and not current().startswith("```"):
                buffer.append(lines[index])
                index += 1
            index += 1  # closing fence
            out.append("<pre>" + html_lib.escape("\n".join(buffer), quote=False) + "</pre>")
            continue

        if line == "---":
            out.append("<hr>")
            index += 1
            continue

        heading = _HEADING_RE.match(line)
        if heading:
            level = len(heading.group(1))
            body = render_inline(heading.group(2))
            out.append(f"<h{level}>{body}</h{level}>")
            index += 1
            continue

        if line.startswith("|"):
            rows: list[list[str]] = []
            while index < total and current().startswith("|"):
                cells = [cell.strip() for cell in current().strip().strip("|").split("|")]
                rows.append(cells)
                index += 1
            data = [row for row in rows if not all(re.fullmatch(r":?-{2,}:?", c) for c in row)]
            head, *body = data
            table = ["<div class=\"notes-table-wrap\"><table>", "<thead><tr>"]
            table += [f"<th>{render_inline(c)}</th>" for c in head]
            table.append("</tr></thead><tbody>")
            for row in body:
                table.append("<tr>" + "".join(f"<td>{render_inline(c)}</td>" for c in row) + "</tr>")
            table.append("</tbody></table></div>")
            out.append("".join(table))
            continue

        if line.startswith("> "):
            paragraphs: list[list[str]] = [[]]
            while index < total:
                stripped = current()
                if stripped.startswith("> "):
                    paragraphs[-1].append(stripped[2:].strip())
                    index += 1
                elif stripped == "":
                    lookahead = index
                    while lookahead < total and lines[lookahead].strip() == "":
                        lookahead += 1
                    if lookahead < total and lines[lookahead].strip().startswith("> "):
                        paragraphs.append([])
                        index = lookahead
                    else:
                        break
                else:
                    break
            inner = "".join(
                f"<p>{render_inline(' '.join(part))}</p>" for part in paragraphs if part
            )
            out.append(f"<blockquote>{inner}</blockquote>")
            continue

        ordered = _ORDERED_RE.match(line)
        if ordered:
            items: list[str] = []
            while index < total:
                match = _ORDERED_RE.match(current())
                if not match:
                    break
                items.append(match.group(2))
                index += 1
            out.append("<ol>" + "".join(f"<li>{render_inline(item)}</li>" for item in items) + "</ol>")
            continue

        if line.startswith("- "):
            items = []
            while index < total and current().startswith("- "):
                items.append(current()[2:].strip())
                index += 1
            out.append("<ul>" + "".join(f"<li>{render_inline(item)}</li>" for item in items) + "</ul>")
            continue

        paragraph = [line]
        index += 1
        while index < total and current() and not _BLOCK_STARTER_RE.match(current()):
            paragraph.append(current())
            index += 1
        out.append("<p>" + render_inline(" ".join(paragraph)) + "</p>")

    return "\n".join(out)


def render_story(story: str) -> str:
    """Keep the narrator and chapter title separate from Nadia's final entry."""
    heading, byline, body = story.split("\n\n", 2)
    if not heading.startswith("# ") or not (byline.startswith("*") and byline.endswith("*")):
        raise ValueError(f"Expected a title and italic byline in {STORY_DOC.name}")
    return f"""      <article class="shell manuscript" id="courtyard" aria-labelledby="courtyard-title">
        <header>
          <p>{render_inline(byline[1:-1])}</p>
          <h2 id="courtyard-title">{render_inline(heading[2:])}</h2>
        </header>
{convert_blocks(body)}
        <div class="manuscript-links">
          <a href="index.html#story">回到角色故事</a>
          <a href="docs/{STORY_DOC.name}">手记原文 Markdown</a>
        </div>
      </article>"""


def build_notes_page(markdown: str, story: str) -> str:
    """Wrap converted blocks in the shared theme shell."""
    body = convert_blocks(markdown)
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="娜蒂娅「两衡之间」纯文字版角色档案">
  <meta name="theme-color" content="#071426">
  <link rel="icon" href='data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><rect width="24" height="24" rx="5" fill="%23071426"/><circle cx="12" cy="12" r="9" fill="none" stroke="%239be8ff" stroke-width="1.6"/><circle cx="12" cy="12" r="5.6" fill="none" stroke="%239be8ff" stroke-width="1.2"/><circle cx="12" cy="12" r="1.7" fill="%23e6c77c"/></svg>'>
  <meta property="og:type" content="website">
  <meta property="og:title" content="娜蒂娅｜两衡之间 · 文字档案">
  <meta property="og:description" content="阅读娜蒂娅的故事「第三条曲线」与「双衡之章」第一幕之后的绘图员手记。">
  <meta property="og:image" content="assets/nadia_splash_v4_canonical_refined.png">
  <title>娜蒂娅｜两衡之间 · 文字档案</title>
  <link rel="stylesheet" href="theme.css">
  <script src="ui.js" defer></script>
</head>
<body class="notes-page">
  <div class="ambient" aria-hidden="true">
    <div class="ambient-glow ambient-glow--one"></div>
    <div class="ambient-glow ambient-glow--two"></div>
    <div class="ambient-aurora"></div>
    <div class="ambient-stars"></div>
    <div class="ambient-snow-drift"><div class="ambient-snow"></div></div>
  </div>
  <header class="topbar">
    <div class="shell topbar-inner">
      <a class="brand" href="index.html" title="回到主页">
        <svg class="brand-mark" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9.2" fill="none" stroke="currentColor" stroke-width="1.5"/><circle cx="12" cy="12" r="5.6" fill="none" stroke="currentColor" stroke-width="1.1"/><circle cx="12" cy="12" r="1.7" fill="currentColor"/></svg>
        <span class="brand-text">NADIA SADOVA / TEXT ARCHIVE</span>
      </a>
      <nav aria-label="页面导航">
        <a href="index.html">角色档案</a>
        <a href="gameplay.html">玩法规格</a>
        <a href="skills.html">技能表现</a>
        <a href="postcards.html">收藏卡</a>
        <a href="character-notes.html" aria-current="page">文字档案</a>
        <span class="nav-sep" aria-hidden="true"></span>
        <a href="docs/nadia_character_player_edition.md">档案原文</a>
      </nav>
    </div>
  </header>

  <main>
    <section class="section notes-section">
      <div class="shell notes-shell">
{body}
      </div>
{render_story(story)}
    </section>
  </main>

  <footer>
    <div class="shell footer-line">
      <span>娜蒂娅「两衡之间」 / ORIGINAL FAN CHARACTER</span>
      <span>文字档案 · 由角色设定文档生成</span>
    </div>
  </footer>
  <script>
    document.querySelectorAll('.notes-shell > h1, .notes-shell > h2, .notes-shell > h3, .notes-shell > p, .notes-shell > blockquote, .notes-shell > hr').forEach((el) => el.setAttribute('data-reveal', ''));
  </script>
</body>
</html>
"""


def rewrite_links(markdown: str, rewrites: tuple[tuple[str, str], ...]) -> str:
    """Apply in-package link rewrites to the document text."""
    for pattern, replacement in rewrites:
        markdown = markdown.replace(pattern, replacement)
    return markdown


def main() -> None:
    source = SOURCE_DOC.read_text(encoding="utf-8")
    story = STORY_DOC.read_text(encoding="utf-8")
    page = build_notes_page(rewrite_links(source, PAGE_REWRITES), story)

    PACKAGED_DOC.parent.mkdir(parents=True, exist_ok=True)
    PACKAGED_DOC.write_text(rewrite_links(source, MD_REWRITES), encoding="utf-8")
    PACKAGED_STORY.write_text(story, encoding="utf-8")
    NOTES_PAGE.write_text(page, encoding="utf-8")
    print(f"wrote {NOTES_PAGE.relative_to(REPO_ROOT)}")
    print(f"wrote {PACKAGED_DOC.relative_to(REPO_ROOT)}")
    print(f"wrote {PACKAGED_STORY.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
