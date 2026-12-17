# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Jorge Sanchez
"""mdr: a markdown reader for the terminal.  mdr FILE [-t THEME] [-w COLS] [-P]  (stdin if no FILE)

Long documents open in a browser: scroll, Tab through links, Enter or click to follow, Backspace to go back."""

__version__ = "0.1.0"

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import termios
import tty
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

from rich import box
from rich.cells import cell_len
from rich.color import ANSI_COLOR_NAMES, ColorSystem, ColorType
from rich.console import Console
from rich.markdown import Heading, Markdown, TableElement
from rich.rule import Rule
from rich.segment import Segment
from rich.style import Style
from rich.table import Table
from rich.text import Text
from rich.theme import Theme

# Palette roles: h1..h6, strong, em, code fg/bg, link, dim, bullet, border, stripe; plus a pygments code theme.
THEMES = {
    "catppuccin": dict(
        h=["#f5c2e7", "#89b4fa", "#94e2d5", "#a6e3a1", "#f9e2af", "#bac2de"],
        strong="#f5e0dc",
        em="#f2cdcd",
        code=("#fab387", "#313244"),
        link="#89dceb",
        dim="#6c7086",
        bullet="#cba6f7",
        border="#45475a",
        stripe="#1e1e2e",
        pyg="monokai",
    ),
    "tokyonight": dict(
        h=["#bb9af7", "#7aa2f7", "#7dcfff", "#9ece6a", "#e0af68", "#a9b1d6"],
        strong="#c0caf5",
        em="#c0caf5",
        code=("#ff9e64", "#292e42"),
        link="#2ac3de",
        dim="#565f89",
        bullet="#bb9af7",
        border="#3b4261",
        stripe="#1f2335",
        pyg="one-dark",
    ),
    "gruvbox": dict(
        h=["#fb4934", "#fabd2f", "#b8bb26", "#8ec07c", "#83a598", "#d3869b"],
        strong="#ebdbb2",
        em="#ebdbb2",
        code=("#fe8019", "#3c3836"),
        link="#83a598",
        dim="#928374",
        bullet="#fe8019",
        border="#504945",
        stripe="#32302f",
        pyg="gruvbox-dark",
    ),
    "nord": dict(
        h=["#88c0d0", "#81a1c1", "#8fbcbb", "#a3be8c", "#ebcb8b", "#d8dee9"],
        strong="#eceff4",
        em="#e5e9f0",
        code=("#d08770", "#3b4252"),
        link="#88c0d0",
        dim="#616e88",
        bullet="#b48ead",
        border="#4c566a",
        stripe="#2e3440",
        pyg="nord",
    ),
    "dracula": dict(
        h=["#ff79c6", "#bd93f9", "#8be9fd", "#50fa7b", "#f1fa8c", "#f8f8f2"],
        strong="#f8f8f2",
        em="#f8f8f2",
        code=("#ffb86c", "#44475a"),
        link="#8be9fd",
        dim="#6272a4",
        bullet="#ff79c6",
        border="#44475a",
        stripe="#21222c",
        pyg="dracula",
    ),
    "solarized": dict(
        h=["#d33682", "#268bd2", "#2aa198", "#859900", "#b58900", "#93a1a1"],
        strong="#eee8d5",
        em="#93a1a1",
        code=("#cb4b16", "#073642"),
        link="#268bd2",
        dim="#586e75",
        bullet="#6c71c4",
        border="#073642",
        stripe="#002b36",
        pyg="solarized-dark",
    ),
    "light": dict(
        h=["#8839ef", "#1e66f5", "#179299", "#40a02b", "#df8e1d", "#5c5f77"],
        strong="#4c4f69",
        em="#4c4f69",
        code=("#d20f39", "#e6e9ef"),
        link="#1e66f5",
        dim="#8c8fa1",
        bullet="#8839ef",
        border="#bcc0cc",
        stripe="#eff1f5",
        pyg="xcode",
    ),
}
# Colours by name only: they follow the terminal's own palette, as a shell prompt or status line does.
THEMES["terminal"] = dict(
    h=["green", "blue", "cyan", "magenta", "yellow", "default"],
    strong="default",
    em="default",
    code=("yellow", "default"),
    link="cyan",
    dim="bright_black",
    bullet="green",
    border="bright_black",
    stripe="default",
    pyg="ansi_dark",
)
# Low-saturation colours on the terminal's own background: one warm accent, muted cool tones.
THEMES["soft"] = dict(
    h=["#d4a37f", "#9fb4c7", "#a3b8a8", "#b8a3c4", "#c9b27c", "#8a8f98"],
    strong="default",
    em="default",
    code=("#c9a98a", "default"),
    link="#8fa6b8",
    dim="#7d828a",
    bullet="#b08f78",
    border="#5a5f66",
    stripe="default",
    pyg="nord-darker",
)
# Claude Code's dark theme (approximate). A Claude Code pane maps these exact values back to the theme's
# keys (CLAUDE_KEYS), so there they follow the person's own Claude theme.
CLAUDE_KEYS = {
    "#d77757": "claude",
    "#b1b9f9": "permission",
    "#48968c": "planMode",
    "#af87ff": "merged",
    "#4782c8": "ide",
    "#999999": "inactive",
    "#888888": "promptBorder",
}
THEMES["claude"] = dict(
    h=["#d77757", "#d77757", "#b1b9f9", "#48968c", "#af87ff", "#999999"],
    strong="default",
    em="default",
    code=("#b1b9f9", "default"),
    link="#4782c8",
    dim="#999999",
    bullet="#d77757",
    border="#888888",
    stripe="default",
    pyg="ansi_dark",
)
DEFAULT_THEME = "gruvbox"
H_MARKS = {"h1": "█ ", "h2": "▌ ", "h3": "▎ "}
SAMPLE = """# Heading one
## Heading two
### Heading three
Text with **bold**, *italic*, `inline code` and a [link](https://example.com).

- a bullet
  1. a number

| column | value |
|:-------|------:|
| alpha  |   1.0 |
| beta   |  22.5 |

> a quote

```python
def f(x):
    return x + 1  # comment
```
"""


def make_theme(p: dict) -> Theme:
    styles = {f"markdown.h{i + 1}": f"bold {c}" for i, c in enumerate(p["h"])}
    styles["markdown.h6"] = f"italic {p['h'][5]}"
    return Theme(
        {
            **styles,
            "markdown.strong": f"bold {p['strong']}",
            "markdown.em": f"italic {p['em']}",
            "markdown.emph": f"italic {p['em']}",
            "markdown.code": f"{p['code'][0]} on {p['code'][1]}",
            "markdown.link": f"underline {p['link']}",
            "markdown.link_url": p["dim"],
            "markdown.block_quote": f"italic {p['dim']}",
            "markdown.item.bullet": f"bold {p['bullet']}",
            "markdown.item.number": f"bold {p['bullet']}",
            "markdown.hr": p["border"],
            "mdr.border": p["border"],
            "mdr.header": f"bold {p['h'][1]}",
            "mdr.stripe": f"on {p['stripe']}",
        }
    )


class LeftHeading(Heading):
    """Left-aligned headings with a bar marker; h1/h2 get a rule underneath."""

    def __rich_console__(self, console, options):
        text = Text(H_MARKS.get(self.tag, ""), style=f"markdown.{self.tag}") + self.text
        text.justify = "left"
        yield Text()
        yield text
        if self.tag in ("h1", "h2"):
            yield Rule(style=f"markdown.{self.tag}", characters="━" if self.tag == "h1" else "─")


class CleanTable(TableElement):
    """Rounded table, rows striped, long cells wrap inside their column."""

    def __rich_console__(self, console, options):
        table = Table(
            box=box.ROUNDED,
            border_style="mdr.border",
            header_style="mdr.header",
            row_styles=["", "mdr.stripe"],
            expand=False,
        )
        if self.header and self.header.row:
            for cell in self.header.row.cells:
                table.add_column(cell.content, justify=cell.justify or "left", overflow="fold")
        if self.body:
            for row in self.body.rows:
                table.add_row(*(c.content for c in row.cells))
        yield table


class Doc(Markdown):
    elements = {**Markdown.elements, "heading_open": LeftHeading, "table_open": CleanTable}


def absolute_links(doc: Doc, base: Path) -> None:
    """Relative links become file:// URLs from the document's folder (anchors kept)."""
    stack = list(doc.parsed)
    while stack:
        tok = stack.pop()
        stack.extend(tok.children or [])
        if tok.type != "link_open":
            continue
        href = str(tok.attrs.get("href", ""))
        if not href or urlparse(href).scheme or href.startswith("#"):
            continue
        path, _, frag = href.partition("#")
        url = "file://" + quote(str((base / unquote(path)).resolve()))
        tok.attrs["href"] = url + (f"#{frag}" if frag else "")


def make_doc(src: str, theme: str, base: Path | None) -> tuple[Doc, Console]:
    p = THEMES[theme]
    doc = Doc(src, code_theme=p["pyg"], inline_code_theme=p["pyg"], hyperlinks=True)
    if base:
        absolute_links(doc, base)
    return doc, Console(theme=make_theme(p), color_system="truecolor", force_terminal=True)


def render(src: str, theme: str, width: int, base: Path | None) -> str:
    doc, console = make_doc(src, theme, base)
    console.width = width
    with console.capture() as cap:
        console.print(doc)
    return cap.get()


ANSI_NAMES = {num: name for name, num in ANSI_COLOR_NAMES.items() if num < 16}


# ---------------------------------------------------------------- interactive browser


def slug(text: str) -> str:
    """GitHub-style heading anchor."""
    text = re.sub(r"[^\w\- ]", "", text.strip().lower())
    return text.replace(" ", "-")


@dataclass
class Page:
    """A document laid out at one width: its lines, its links and its heading anchors."""

    lines: list[list[Segment]]
    plain: list[str]
    links: list[tuple[str, list[tuple[int, int, int]]]]  # href, spans (line, col0, col1)
    anchors: dict[str, int]


def layout(src: str, theme: str, width: int, base: Path | None) -> Page:
    doc, console = make_doc(src, theme, base)
    console.width = width
    lines = console.render_lines(doc, console.options.update(width=width), pad=True)
    plain = ["".join(s.text for s in line) for line in lines]
    groups: dict[object, tuple[str, list]] = {}
    for i, line in enumerate(lines):
        col = 0
        for seg in line:
            w = cell_len(seg.text)
            st = seg.style
            if st is not None and st.link:
                href, spans = groups.setdefault(st.link_id or st.link, (st.link, []))
                if spans and spans[-1][0] == i and spans[-1][2] == col:
                    spans[-1] = (i, spans[-1][1], col + w)
                else:
                    spans.append((i, col, col + w))
            col += w
    anchors, start = {}, 0
    for tok in doc.parsed:
        if tok.type != "inline" or not tok.map:
            continue
        prev = doc.parsed[doc.parsed.index(tok) - 1]
        if prev.type != "heading_open":
            continue
        title = tok.content
        for i in range(start, len(plain)):
            if title[:40] and title[:40].strip() in plain[i]:
                anchors.setdefault(slug(title), i)
                start = i + 1
                break
    return Page(lines, plain, list(groups.values()), anchors)


def hexcolor(color) -> str | None:
    """A rich Color as #rrggbb, or by name for the terminal's 16 (red, cyanBright, gray); None for its default."""
    if color is None or color.is_default:
        return None
    if color.type == ColorType.STANDARD and color.number is not None:
        name = ANSI_NAMES[color.number]
        return "gray" if name == "bright_black" else re.sub(r"^bright_(\w+)$", r"\1Bright", name)
    return color.get_truecolor().hex


def page_json(page: Page) -> dict:
    """The laid-out page as data: per line, runs of text with one style each."""
    lines = []
    for line in page.lines:
        runs: list[dict] = []
        for seg in line:
            st = seg.style
            run = {"t": seg.text}
            if st is not None:
                for key, val in (("fg", hexcolor(st.color)), ("bg", hexcolor(st.bgcolor)), ("l", st.link)):
                    if val:
                        run[key] = val
                for key, flag in (("b", st.bold), ("i", st.italic), ("u", st.underline), ("d", st.dim)):
                    if flag:
                        run[key] = 1
            if runs and {k: v for k, v in runs[-1].items() if k != "t"} == {k: v for k, v in run.items() if k != "t"}:
                runs[-1]["t"] += run["t"]
            else:
                runs.append(run)
        while runs and len(runs[-1]) == 1 and not runs[-1]["t"].strip():
            runs.pop()
        if runs and "bg" not in runs[-1]:
            runs[-1]["t"] = runs[-1]["t"].rstrip()
        lines.append(runs)
    links = [{"href": href, "spans": spans} for href, spans in page.links]
    return {"lines": lines, "links": links, "anchors": page.anchors, "keys": CLAUDE_KEYS}


KEYS = "↑↓/jk scroll  space/b page  tab link  ⏎ open  ⌫ back  / search  q quit"


class Browser:
    def __init__(self, theme: str, width_arg: int | None):
        self.theme, self.width_arg = theme, width_arg
        self.history: list[tuple[Path | None, str, int]] = []  # (file, source, top)
        self.file: Path | None = None
        self.src = ""
        self.top, self.sel, self.msg = 0, -1, ""
        self.search = ""
        self.pending: list[str] = []  # keys read but not handled yet
        self.fd = os.open("/dev/tty", os.O_RDWR)
        p = THEMES[theme]
        self.bar = Style(color=p["strong"], bgcolor=p["border"])
        self.hi = Style(reverse=True, bold=True)

    # -- documents
    def load(self, file: Path | None, src: str, anchor: str = "") -> None:
        self.file, self.src, self.top, self.sel = file, src, 0, -1
        self.relayout()
        if anchor:
            self.goto_anchor(anchor)

    def relayout(self) -> None:
        cols, rows = os.get_terminal_size(self.fd)
        self.cols, self.rows = cols, rows - 1
        self.width = self.width_arg or min(cols, 120)
        base = self.file.parent if self.file else Path.cwd()
        self.page = layout(self.src, self.theme, self.width, base)
        self.top = max(0, min(self.top, self.max_top))

    @property
    def max_top(self) -> int:
        return max(0, len(self.page.lines) - self.rows)

    def goto_anchor(self, anchor: str) -> None:
        line = self.page.anchors.get(slug(unquote(anchor)))
        if line is None:
            self.msg = f"no heading #{anchor}"
        else:
            self.top = min(line, self.max_top)

    def follow(self, href: str) -> None:
        url = urlparse(href)
        if href.startswith("#"):
            self.goto_anchor(href[1:])
            return
        if url.scheme == "file":
            path = Path(unquote(url.path))
            if path.suffix.lower() in (".md", ".markdown") and path.is_file():
                self.history.append((self.file, self.src, self.top))
                self.load(path, path.read_text(encoding="utf-8"), url.fragment)
                return
            if not path.exists():
                self.msg = f"not found: {path}"
                return
        subprocess.run(["open", href], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.msg = f"opened {href}"

    def back(self) -> None:
        if not self.history:
            self.msg = "no previous page"
            return
        file, src, top = self.history.pop()
        self.load(file, src)
        self.top = min(top, self.max_top)

    # -- links and search
    def select(self, step: int) -> None:
        links = self.page.links
        if not links:
            self.msg = "no links"
            return
        visible = [k for k, (_, sp) in enumerate(links) if self.top <= sp[0][0] < self.top + self.rows]
        if self.sel < 0 or not (self.top <= links[self.sel][1][0][0] < self.top + self.rows):
            after = [k for k in range(len(links)) if links[k][1][0][0] >= self.top]
            self.sel = (visible or after or [0])[0 if step > 0 else -1]
        else:
            self.sel = (self.sel + step) % len(links)
        line = links[self.sel][1][0][0]
        if not (self.top <= line < self.top + self.rows):
            self.top = max(0, min(line - self.rows // 3, self.max_top))

    def find(self, step: int) -> None:
        if not self.search:
            return
        n, needle = len(self.page.plain), self.search.lower()
        for k in range(1, n + 1):
            i = (self.top + step * k) % n
            if needle in self.page.plain[i].lower():
                self.top = min(i, self.max_top)
                return
        self.msg = f"not found: {self.search}"

    def link_at(self, row: int, col: int) -> int:
        line = self.top + row
        for k, (_, spans) in enumerate(self.page.links):
            if any(ln == line and c0 <= col < c1 for ln, c0, c1 in spans):
                return k
        return -1

    # -- drawing
    def draw(self) -> None:
        out = ["\x1b[H"]
        spans = set()
        if self.sel >= 0 and self.sel < len(self.page.links):
            spans = {(ln, c0, c1) for ln, c0, c1 in self.page.links[self.sel][1]}
        for r in range(self.rows):
            i = self.top + r
            if i < len(self.page.lines):
                col = 0
                for seg in self.page.lines[i]:
                    st = (seg.style or Style()).update_link(None)
                    w = cell_len(seg.text)
                    if any(ln == i and c0 <= col < c1 for ln, c0, c1 in spans):
                        st = st + self.hi
                    out.append(st.render(seg.text, color_system=ColorSystem.TRUECOLOR))
                    col += w
            out.append("\x1b[0m\x1b[K\r\n")
        out.append(self.status())
        os.write(self.fd, "".join(out).encode())

    def status(self) -> str:
        n = len(self.page.lines)
        pct = 100 if n <= self.rows else round(100 * (self.top + self.rows) / n)
        name = self.file.name if self.file else "stdin"
        if self.msg:
            right = self.msg
        elif 0 <= self.sel < len(self.page.links):
            right = "→ " + self.short(self.page.links[self.sel][0])
        else:
            right = KEYS
        left = f" {name}{'  ⌫ ' + str(len(self.history)) if self.history else ''}  {pct}% "
        text = (left + " " + right)[: self.cols].ljust(self.cols)
        return self.bar.render(text, color_system=ColorSystem.TRUECOLOR) + "\x1b[0m"

    def short(self, href: str) -> str:
        """A file link as a path relative to the current document's folder."""
        url = urlparse(href)
        if url.scheme != "file":
            return href
        base = self.file.parent if self.file else Path.cwd()
        rel = os.path.relpath(unquote(url.path), base)
        return rel + (f"#{url.fragment}" if url.fragment else "")

    def prompt(self, label: str) -> str:
        buf = ""
        while True:
            line = self.bar.render(f" {label}{buf}"[: self.cols].ljust(self.cols), color_system=ColorSystem.TRUECOLOR)
            os.write(self.fd, f"\x1b[{self.rows + 1};1H{line}\x1b[0m".encode())
            typed = "".join(self.pending) or os.read(self.fd, 64).decode(errors="ignore")
            self.pending.clear()
            for i, ch in enumerate(typed):
                if ch in ("\r", "\n"):
                    self.pending = list(self.keys(typed[i + 1 :]))
                    return buf
                if ch in ("\x1b", "\x03"):
                    return ""
                if ch == "\x7f":
                    buf = buf[:-1]
                elif ch.isprintable():
                    buf += ch

    # -- input
    def handle(self, key: str) -> bool:
        """One key or mouse event; returns False to quit."""
        self.msg = ""
        page = self.rows - 1
        m = re.fullmatch(r"\x1b\[<(\d+);(\d+);(\d+)([Mm])", key)
        if m:
            b, x, y, kind = int(m[1]), int(m[2]), int(m[3]), m[4]
            if b == 64:
                self.top = max(0, self.top - 3)
            elif b == 65:
                self.top = min(self.max_top, self.top + 3)
            elif b == 0 and kind == "M" and y <= self.rows:
                k = self.link_at(y - 1, x - 1)
                if k >= 0:
                    self.sel = k
                    self.follow(self.page.links[k][0])
            return True
        moves = {
            "j": 1,
            "\x1b[B": 1,
            "\x0e": 1,
            "k": -1,
            "\x1b[A": -1,
            "\x10": -1,
            " ": page,
            "f": page,
            "\x1b[6~": page,
            "b": -page,
            "\x1b[5~": -page,
            "d": page // 2,
            "u": -page // 2,
        }
        if key in moves:
            self.top = max(0, min(self.max_top, self.top + moves[key]))
        elif key in ("g", "\x1b[H", "<"):
            self.top = 0
        elif key in ("G", "\x1b[F", ">"):
            self.top = self.max_top
        elif key == "\t":
            self.select(1)
        elif key == "\x1b[Z":
            self.select(-1)
        elif key in ("\r", "\n"):
            if 0 <= self.sel < len(self.page.links):
                self.follow(self.page.links[self.sel][0])
            else:
                self.msg = "tab to pick a link first"
        elif key in ("\x7f", "h", "\x1b[D"):
            self.back()
        elif key == "/":
            self.search = self.prompt("/") or self.search
            self.find(1)
        elif key == "n":
            self.find(1)
        elif key == "N":
            self.find(-1)
        elif key == "\x1b":
            self.sel = -1
        elif key in ("q", "Q", "\x03"):
            return False
        return True

    def keys(self, data: str):
        """Split a read into keys: escape sequences, mouse reports, single characters."""
        pat = re.compile(r"\x1b\[<\d+;\d+;\d+[Mm]|\x1b\[[0-9;]*[~A-Za-z]|\x1bO[A-Za-z]|.", re.S)
        for m in pat.finditer(data):
            yield m.group(0).replace("\x1bO", "\x1b[")

    def run(self) -> None:
        old = termios.tcgetattr(self.fd)
        resized = []
        signal.signal(signal.SIGWINCH, lambda *_: resized.append(1))
        # alternate screen, hidden cursor, mouse clicks and wheel (SGR)
        os.write(self.fd, b"\x1b[?1049h\x1b[?25l\x1b[?1000h\x1b[?1006h")
        try:
            tty.setraw(self.fd)
            self.draw()
            while True:
                try:
                    data = os.read(self.fd, 1024).decode(errors="ignore")
                except InterruptedError:
                    data = ""
                if resized:
                    resized.clear()
                    self.relayout()
                self.pending = list(self.keys(data))
                while self.pending:
                    if not self.handle(self.pending.pop(0)):
                        return
                self.draw()
        finally:
            os.write(self.fd, b"\x1b[?1000l\x1b[?1006l\x1b[?25h\x1b[?1049l")
            termios.tcsetattr(self.fd, termios.TCSADRAIN, old)


def main() -> None:
    ap = argparse.ArgumentParser(prog="mdr", description=__doc__)
    ap.add_argument("file", nargs="?", help="markdown file (default: stdin)")
    ap.add_argument(
        "-t",
        "--theme",
        default=os.environ.get("MDR_THEME", DEFAULT_THEME),
        choices=THEMES,
        help=f"colour theme (default: $MDR_THEME or {DEFAULT_THEME})",
    )
    ap.add_argument("--themes", action="store_true", help="show a sample in every theme")
    ap.add_argument("-w", "--width", type=int, help="text width (default: terminal, max 120)")
    ap.add_argument("-P", "--no-pager", action="store_true", help="print instead of browsing")
    ap.add_argument("--json", action="store_true", help="print the laid-out page as JSON (for other viewers)")
    a = ap.parse_args()

    term = shutil.get_terminal_size((100, 40))
    width = a.width or min(term.columns, 120)
    if a.themes:
        sys.stdout.write("".join(f"\n\x1b[1;7m {n} \x1b[0m\n" + render(SAMPLE, n, width, None) for n in THEMES))
        return
    file = Path(a.file).resolve() if a.file else None
    src = file.read_text(encoding="utf-8") if file else sys.stdin.read()
    base = file.parent if file else Path.cwd()
    if a.json:
        json.dump(page_json(layout(src, a.theme, a.width or 100, base)), sys.stdout, ensure_ascii=False)
        return
    out = render(src, a.theme, width, file.parent if file else Path.cwd())
    fits = out.count("\n") < term.lines and "\x1b]8;" not in out
    if a.no_pager or not sys.stdout.isatty() or fits:
        sys.stdout.write(out)
        return
    browser = Browser(a.theme, a.width)
    browser.load(file, src)
    browser.run()


def run() -> None:
    """Console entry point: quiet on a closed pipe or Ctrl+C."""
    try:
        main()
    except (BrokenPipeError, KeyboardInterrupt):
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
