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

## Claude Code

`mdr-pane` is a [Claude Code](https://claude.com/claude-code) plugin that shows a markdown file in a pane beside
the chat, laid out by mdr: the same headings, framed tables, code colours and themes as in the terminal.

It needs the `mdr` command on your `PATH` (see Install above). Then, at the prompt of a Claude Code terminal session:

```
/plugin install mdr-pane --marketplace jadrs/mdr
```

Answer `y` to add the marketplace, then pick a scope (user: every session). From a shell, the same is
`claude plugin install mdr-pane --marketplace jadrs/mdr`.

### Use

```
/mdr README.md                 # show a file (relative to the session's folder)
/mdr @"docs/My notes.md"       # a file mention works too
/mdr                           # reopen the pane, or the last file shown
```

- **Top row:** **Theme** (switches live and is remembered; `soft` by default), **Reload** (`r`) and **Back** (`b`)
  once you have followed a link. Hotkeys work while the pane has the focus.
- **Links:** a menu of the page's links. A `.md` link opens in the pane, `#heading` jumps to it, anything else
  opens in its usual app. Cmd+click on a link in the page also opens it.
- **Follows edits:** the page refreshes when the file changes, and lays itself out again when the pane is resized.
- **Claude can show files too:** the plugin gives Claude a `show` tool (`mcp__mdr-pane__show`, with `path` and an
  optional heading `anchor`). Ask Claude to show you something in the pane, and it opens there without taking the
  keyboard from you.

The pane docks beside the chat when Claude Code runs fullscreen in a wide enough window; otherwise `/mdr` opens it
on request.

### Develop

```sh
claude --plugin-dir ./claude-code    # a session with the plugin loaded from this folder
claude plugin test ./claude-code     # its tests
claude plugin validate .             # the marketplace file and the plugin
```

The pane runs `mdr --json` (the laid-out page as data: per line, runs of text with their colours and links) and
draws it.

## Develop

```sh
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

## Licence

GPL-3.0-or-later, see [LICENSE](LICENSE).
