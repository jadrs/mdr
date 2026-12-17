# mdr

A pretty markdown reader for the terminal, built on [rich](https://github.com/Textualize/rich).

- **Tables that hold together:** rounded frames, striped rows, long cells wrap inside their column, column alignment kept.
- **One consistent palette** per theme: headings, emphasis, inline code, links, bullets and code blocks.
- **Left-aligned headings** with a bar marker and a rule under the top two levels.
- **A link browser** for long documents: follow links with Tab + Enter or a mouse click, go back with Backspace.
  Relative links to other markdown files open inside mdr, `#heading` anchors jump to the heading, and web links
  open in your browser.

## Install

```sh
uv tool install git+https://github.com/jadrs/mdr
# or, from a clone
uv tool install -e .
```

`pipx install git+https://github.com/jadrs/mdr` works too. It needs Python 3.11+ and a terminal with true
colour (iTerm2, WezTerm, Kitty, Ghostty, recent Terminal.app...). It runs on macOS and Linux.

## Use

```sh
mdr README.md            # browse (short pages just print)
cat notes.md | mdr       # from stdin
mdr -P doc.md            # always print, no browser
mdr -t nord doc.md       # pick a theme
mdr --themes             # show a sample in every theme
mdr -w 100 doc.md        # text width (default: terminal, max 120)
```

Set a default theme with `export MDR_THEME=tokyonight`. Themes: `gruvbox` (default), `catppuccin`, `tokyonight`,
`nord`, `dracula`, `solarized`, `light`.

### Browser keys

| Key | Action |
|---|---|
| `↑` `↓` / `j` `k`, mouse wheel | scroll |
| `space` / `b`, `d` / `u` | page down / up, half page |
| `g` / `G` | top / bottom |
| `Tab` / `Shift-Tab` | select next / previous link (the bar shows its target) |
| `Enter` or click | follow the link |
| `Backspace` / `h` / `←` | back |
| `/`, then `n` / `N` | search, next / previous match |
| `Esc` | clear the selection |
| `q` | quit |

The browser takes the mouse, so plain drag-select is off while it is open: in iTerm2 hold `Option` while dragging
(in most other terminals, `Shift`).

## Develop

```sh
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

## Licence

GPL-3.0-or-later, see [LICENSE](LICENSE).
