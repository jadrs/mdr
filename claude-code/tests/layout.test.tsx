import { expect, test } from 'claude-code/testing'

// mdr --json -w 48 of a page with every element: emphasis, links, lists, quote, a wrapped table, code.
const PAGE = {"lines": [[], [{"t": "█ Title", "fg": "#fb4934", "b": 1}], [{"t": "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "fg": "#fb4934", "b": 1}], [], [{"t": "Text with "}, {"t": "bold", "fg": "#ebdbb2", "b": 1}, {"t": ", "}, {"t": "italic", "fg": "#ebdbb2", "i": 1}, {"t": ", "}, {"t": "code", "fg": "#fe8019", "bg": "#3c3836"}, {"t": ", a "}, {"t": "web link", "fg": "#928374", "l": "https://example.com"}, {"t": " and a"}], [{"t": "local file", "fg": "#928374", "l": "file:///private/tmp/mdr-demo/plan.md#plan"}, {"t": "."}], [], [{"t": " • ", "fg": "#fe8019", "b": 1}, {"t": "bullet one"}], [{"t": "    • ", "fg": "#fe8019", "b": 1}, {"t": "nested bullet"}], [], [{"t": " 1 ", "fg": "#fe8019", "b": 1}, {"t": "numbered"}], [], [{"t": "▌ a quote", "fg": "#928374", "i": 1}], [], [{"t": "╭────────┬─────────────────────────────┬───────╮", "fg": "#504945"}], [{"t": "│", "fg": "#504945"}, {"t": " Fruit  ", "fg": "#fabd2f", "b": 1}, {"t": "│", "fg": "#504945"}, {"t": " Notes                       ", "fg": "#fabd2f", "b": 1}, {"t": "│", "fg": "#504945"}, {"t": " Stock ", "fg": "#fabd2f", "b": 1}, {"t": "│", "fg": "#504945"}], [{"t": "├────────┼─────────────────────────────┼───────┤", "fg": "#504945"}], [{"t": "│", "fg": "#504945"}, {"t": " Apple  "}, {"t": "│", "fg": "#504945"}, {"t": " crisp, sweet, keeps well in "}, {"t": "│", "fg": "#504945"}, {"t": " 12    "}, {"t": "│", "fg": "#504945"}], [{"t": "│", "fg": "#504945"}, {"t": "        "}, {"t": "│", "fg": "#504945"}, {"t": " a cool place                "}, {"t": "│", "fg": "#504945"}, {"t": "       "}, {"t": "│", "fg": "#504945"}], [{"t": "│", "fg": "#504945"}, {"t": " Banana ", "bg": "#32302f"}, {"t": "│", "fg": "#504945"}, {"t": " ripens fast, best eaten     ", "bg": "#32302f"}, {"t": "│", "fg": "#504945"}, {"t": " 30    ", "bg": "#32302f"}, {"t": "│", "fg": "#504945"}], [{"t": "│", "fg": "#504945"}, {"t": "        ", "bg": "#32302f"}, {"t": "│", "fg": "#504945"}, {"t": " within a few days           ", "bg": "#32302f"}, {"t": "│", "fg": "#504945"}, {"t": "       ", "bg": "#32302f"}, {"t": "│", "fg": "#504945"}], [{"t": "╰────────┴─────────────────────────────┴───────╯", "fg": "#504945"}], [], [{"t": "                                                ", "bg": "#282828"}], [{"t": " ", "bg": "#282828"}, {"t": "def", "fg": "#fb4934", "bg": "#282828"}, {"t": " ", "fg": "#dddddd", "bg": "#282828"}, {"t": "f", "fg": "#8ec07c", "bg": "#282828"}, {"t": "(x):", "fg": "#dddddd", "bg": "#282828"}, {"t": "                                      ", "bg": "#282828"}], [{"t": " ", "bg": "#282828"}, {"t": "    ", "fg": "#dddddd", "bg": "#282828"}, {"t": "return", "fg": "#fb4934", "bg": "#282828"}, {"t": " x + ", "fg": "#dddddd", "bg": "#282828"}, {"t": "1", "fg": "#d3869b", "bg": "#282828"}, {"t": "  ", "fg": "#dddddd", "bg": "#282828"}, {"t": "# a comment that is quite ", "fg": "#928374", "bg": "#282828", "i": 1}, {"t": "   ", "bg": "#282828"}], [{"t": " ", "bg": "#282828"}, {"t": "long and will need to be cut or wrapped", "fg": "#928374", "bg": "#282828", "i": 1}, {"t": "        ", "bg": "#282828"}], [{"t": "                                                ", "bg": "#282828"}]], "links": [{"href": "https://example.com", "spans": [[4, 32, 40]]}, {"href": "file:///private/tmp/mdr-demo/plan.md#plan", "spans": [[5, 0, 10]]}], "anchors": {"title": 1}, "keys": {"#d77757": "claude", "#b1b9f9": "permission", "#48968c": "planMode", "#af87ff": "merged", "#4782c8": "ide", "#999999": "inactive", "#888888": "promptBorder"}}

test('every row is drawn as mdr laid it out: no row wider, no URL added', async ($, on) => {
  on('command.register', () => ({ value: { command: 'mdr' } }))
  on('tool.register', () => ({ value: { tool: 'mcp__mdr-pane__show' } }))
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('clock.every', () => ({ value: null }))
  on('store.get', () => ({ value: undefined }))
  on('store.set', () => ({ value: { isSet: true } }))
  on('session.start', (_: unknown, e: { cwd: string }) => ({ cwd: e.cwd }))
  on('fs.stat', () => ({ value: { kind: 'file', size: 10, mtimeMs: 1, isLink: false, version: 1 } }))
  on('process.run', () => ({
    value: { exitCode: 0, stdout: JSON.stringify(PAGE), stderr: '', isStdoutTruncated: false, isStderrTruncated: false },
  }))
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await $.command.run({ command: 'mdr', args: '/tmp/all.md' })

  const ui = await $.ui.mount({
    plugin: 'mdr-pane',
    component: 'Pane',
    requestId: 'mdr',
    surface: 'terminal',
    props: { title: 'mdr', isFocused: true, bodyColumns: 50, placement: 'dock', scroll: { offset: 0, bodyRows: 60 }, view: {} },
  })
  const want = PAGE.lines.map((line: { t: string }[]) => line.map(r => r.t).join('') || ' ')
  const rows = await Promise.all(want.map((_: string, i: number) => ui.find({ key: `L${i}` })))
  const got = rows.map(row => row?.text ?? '<missing>')
  expect(got).toEqual(want)
  expect(Math.max(...got.map((t: string) => [...t].length))).toBeLessThanOrEqual(48)
  expect((await ui.findAll({ type: 'Link' })).map(l => l.props.href)).toEqual(PAGE.links.map((l: { href: string }) => l.href))
  await ui.unmount()
})
