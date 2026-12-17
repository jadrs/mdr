import fcntl
import os
import pty
import re
import select
import signal
import struct
import sys
import termios
import time
from pathlib import Path

import pyte
import pytest

import mdr

ANSI = re.compile(r"\x1b\[[0-9;]*m|\x1b\]8;[^\x1b]*\x1b\\")


def plain(text: str) -> str:
    return ANSI.sub("", text)


def top_is(screen: list[str], heading: str) -> bool:
    """The page shows heading in its first lines (after the blank line above a heading)."""
    return any(line.endswith(heading) for line in screen[:2])


@pytest.fixture
def docs(tmp_path: Path) -> Path:
    (tmp_path / "a.md").write_text(
        "# Page A\n\n"
        + "filler line\n\n" * 40
        + "Go to [page b](b.md) or [b deep](b.md#deep-section) or [top](#page-a).\n"
    )
    (tmp_path / "b.md").write_text("# Page B\n\n" + "b filler\n\n" * 60 + "## Deep section\n\nhere\n")
    return tmp_path


def test_slug_is_github_style():
    assert mdr.slug("Deep section") == "deep-section"
    assert mdr.slug("  What's new? (v2) ") == "whats-new-v2"


@pytest.mark.parametrize("theme", sorted(mdr.THEMES))
def test_every_theme_renders(theme):
    out = plain(mdr.render(mdr.SAMPLE, theme, 60, None))
    assert "Heading one" in out and "alpha" in out and "return x + 1" in out


def test_table_frame_is_never_broken():
    src = "| a | b |\n|---|---|\n| " + "long words " * 30 + "| x |\n"
    lines = plain(mdr.render(src, "nord", 50, None)).splitlines()
    frame = [line.rstrip() for line in lines if line.strip()]
    assert len({len(line) for line in frame}) == 1, "every table line has the same width"


def test_relative_links_become_file_urls(docs):
    page = mdr.layout((docs / "a.md").read_text(), "nord", 80, docs)
    hrefs = [href for href, _ in page.links]
    assert f"file://{(docs / 'b.md').resolve()}" in hrefs
    assert f"file://{(docs / 'b.md').resolve()}#deep-section" in hrefs
    assert "#page-a" in hrefs


def test_json_keeps_text_colours_and_links(docs):
    data = mdr.page_json(mdr.layout((docs / "a.md").read_text(), "gruvbox", 80, docs))
    text = ["".join(run["t"] for run in line) for line in data["lines"]]
    assert any(line.startswith("█ Page A") for line in text)
    heading = next(line for line in data["lines"] if line and line[0]["t"].startswith("█"))
    assert heading[0]["fg"].startswith("#") and heading[0]["b"] == 1
    linked = [run for line in data["lines"] for run in line if "l" in run]
    assert {run["t"] for run in linked} >= {"page b", "b deep", "top"}
    assert data["anchors"]["page-a"] == next(i for i, t in enumerate(text) if "Page A" in t)


def test_terminal_theme_uses_only_the_terminals_named_colours(docs):
    data = mdr.page_json(mdr.layout(mdr.SAMPLE, "terminal", 60, docs))
    colours = {run[k] for line in data["lines"] for run in line for k in ("fg", "bg") if k in run}
    assert colours and not any(c.startswith("#") for c in colours), colours


def test_claude_theme_maps_back_to_claude_theme_keys(docs):
    data = mdr.page_json(mdr.layout(mdr.SAMPLE, "claude", 60, docs))
    colours = {run[k] for line in data["lines"] for run in line for k in ("fg", "bg") if k in run}
    hexes = {c for c in colours if c.startswith("#")}
    assert {"#d77757", "#b1b9f9"} <= hexes
    assert hexes <= set(data["keys"]), "every hex colour has a Claude theme key"


def test_heading_anchors_point_at_their_lines(docs):
    page = mdr.layout((docs / "b.md").read_text(), "nord", 80, docs)
    line = page.anchors["deep-section"]
    assert "Deep section" in page.plain[line]


class Term:
    """mdr in a pseudo-terminal, its screen kept by pyte."""

    def __init__(self, args: list[str], rows: int = 30, cols: int = 100):
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            os.execv(sys.executable, [sys.executable, "-m", "mdr", *args])
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        self.screen = pyte.Screen(cols, rows)
        self.stream = pyte.ByteStream(self.screen)
        self.raw = b""

    def pump(self, secs: float = 1.0) -> None:
        end = time.time() + secs
        while time.time() < end:
            if select.select([self.fd], [], [], 0.05)[0]:
                try:
                    data = os.read(self.fd, 65536)
                except OSError:
                    return
                self.raw += data
                self.stream.feed(data)

    def send(self, keys: bytes, secs: float = 1.0) -> list[str]:
        os.write(self.fd, keys)
        self.pump(secs)
        return [line.rstrip() for line in self.screen.display]

    def close(self) -> bool:
        """Quit with q; True if mdr exited and restored the screen."""
        self.send(b"q", 0.5)
        pid, _ = os.waitpid(self.pid, os.WNOHANG)
        if not pid:
            os.kill(self.pid, signal.SIGKILL)
            os.waitpid(self.pid, 0)
        return bool(pid) and b"\x1b[?1049l" in self.raw[-64:]


@pytest.mark.skipif(sys.platform == "win32", reason="needs a pty")
def test_browser_follows_links_goes_back_and_searches(docs):
    term = Term([str(docs / "a.md")])
    try:
        term.pump(3)
        assert "a.md" in term.screen.display[-1]

        screen = term.send(b"G\t")
        assert "→ b.md" in screen[-1]

        screen = term.send(b"\r")
        assert top_is(screen, "Page B") and "b.md" in screen[-1]

        screen = term.send(b"\x7f")
        assert "a.md" in screen[-1]

        screen = term.send(b"\t\t\r")
        assert any("Deep section" in line for line in screen)

        term.send(b"\x7f")
        screen = term.send(b"/go to\r")
        row = next(i for i, line in enumerate(screen) if "page b" in line)
        col = screen[row].index("page b")
        screen = term.send(f"\x1b[<0;{col + 2};{row + 1}M\x1b[<0;{col + 2};{row + 1}m".encode())
        assert top_is(screen, "Page B"), "a click follows the link"
    finally:
        assert term.close()


def test_short_document_just_prints(tmp_path):
    doc = tmp_path / "short.md"
    doc.write_text("# Hi\n\nshort\n")
    term = Term([str(doc)])
    term.pump(3)
    assert b"\x1b[?1049h" not in term.raw, "no full-screen browser for a short page"
    assert "short" in plain(term.raw.decode())
