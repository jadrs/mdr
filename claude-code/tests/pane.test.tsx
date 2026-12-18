import { expect, test } from 'claude-code/testing'

import { cleanArg } from '../hooks/register'

// mdr --json -w 60 of a small plan: a heading, two links, a table.
const PAGE = {"lines": [[], [{"t": "█ Plan", "fg": "#d4a37f", "b": 1}], [{"t": "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "fg": "#d4a37f", "b": 1}], [], [{"t": "See "}, {"t": "b", "fg": "#7d828a", "l": "file:///private/tmp/mdr-demo/b.md"}, {"t": " and "}, {"t": "web", "fg": "#7d828a", "l": "https://example.com"}, {"t": "."}], [], [{"t": "╭───┬───╮", "fg": "#5a5f66"}], [{"t": "│", "fg": "#5a5f66"}, {"t": " a ", "fg": "#9fb4c7", "b": 1}, {"t": "│", "fg": "#5a5f66"}, {"t": " b ", "fg": "#9fb4c7", "b": 1}, {"t": "│", "fg": "#5a5f66"}], [{"t": "├───┼───┤", "fg": "#5a5f66"}], [{"t": "│", "fg": "#5a5f66"}, {"t": " 1 "}, {"t": "│", "fg": "#5a5f66"}, {"t": " 2 "}, {"t": "│", "fg": "#5a5f66"}], [{"t": "╰───┴───╯", "fg": "#5a5f66"}]], "links": [{"href": "file:///private/tmp/mdr-demo/b.md", "spans": [[4, 4, 5]]}, {"href": "https://example.com", "spans": [[4, 10, 13]]}], "anchors": {"plan": 1}, "keys": {"#d77757": "claude", "#b1b9f9": "permission", "#48968c": "planMode", "#af87ff": "merged", "#4782c8": "ide", "#999999": "inactive", "#888888": "promptBorder"}}

const PANE = {
  plugin: 'mdr-pane',
  component: 'Pane',
  requestId: 'mdr',
  props: {
    title: 'mdr',
    isFocused: true,
    bodyColumns: 62,
    placement: 'dock',
    scroll: { offset: 0, bodyRows: 30 },
    view: {},
  },
} as const

const opened: (string | undefined)[] = []
const stored: Record<string, unknown> = {}
const focused: (boolean | undefined)[] = []

function engine(on: any, runs: string[][]) {
  on('command.register', () => ({ value: { command: 'mdr' } }))
  on('tool.register', () => ({ value: { tool: 'mcp__mdr-pane__show' } }))
  on('ui.open', (_: unknown, e: { backgroundColor?: string; focus?: boolean }) => {
    opened.push(e.backgroundColor)
    focused.push(e.focus)
    return { value: { isPlaced: true } }
  })
  on('clock.every', () => ({ value: null }))
  on('store.get', (_: unknown, e: { key: string }) => ({ value: stored[e.key] }))
  on('store.set', (_: unknown, e: { key: string; value: unknown }) => {
    stored[e.key] = e.value
    return { value: { isSet: true } }
  })
  on('ui.scroll', () => ({ value: {} }))
  on('session.start', (_: unknown, e: { cwd: string }) => ({ cwd: e.cwd }))
  on('fs.stat', (_: unknown, e: { path: string }) =>
    e.path.includes('missing')
      ? { deny: 'ENOENT' }
      : { value: { kind: 'file', size: 10, mtimeMs: 1, isLink: false, version: 1, realPath: e.path.startsWith('/') ? e.path : `/work/${e.path}` } },
  )
  on('process.run', (_: unknown, e: { argv: string[] }) => {
    runs.push([...e.argv])
    return { value: { exitCode: 0, stdout: JSON.stringify(PAGE), stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }
  })
  on('tool.call', (_: unknown, e: { tool: string }, next: any) =>
    e.tool.startsWith('mcp__mdr-pane__') ? next(e) : { result: {} },
  )
}

test('an empty pane says how to use it', async ($, on) => {
  engine(on, [])
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect((await ui.find({ type: 'Text', text: /\/mdr/ }))?.text).toMatch(/Use \/mdr/)
  await ui.unmount()
})

test('/mdr draws the file with mdr colours and links', async ($, on) => {
  const runs: string[][] = []
  engine(on, runs)
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await $.command.run({ command: 'mdr', args: '/tmp/plan.md' })
  expect(runs.some(argv => argv[0] === 'mdr' && argv.includes('--json') && argv[argv.indexOf('-t') + 1] === 'soft' && argv.at(-1) === '/tmp/plan.md')).toBe(true)

  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ ...PANE, surface })
    const heading = await ui.find({ type: 'Text', text: /█ Plan/ })
    expect(heading).toBeDefined()
    const link = await ui.find({ type: 'Link', text: /web/ })
    expect(link?.props.href).toBe('https://example.com')
    expect(await ui.find({ type: 'Text', text: /plan\.md/ })).toBeDefined()
    await ui.unmount()
  }
  // Drawing at the pane's width (62 body columns) lays the page out again at 60, not the terminal's width.
  await new Promise(r => setTimeout(r, 20))
  expect(opened.length > 0 && opened.every(bg => bg === 'transparent')).toBe(true)
  expect(runs.some(argv => argv.includes('-w') && argv[argv.indexOf('-w') + 1] === '60')).toBe(true)
})

test('Reload, the links menu and Back work by press and select', async ($, on) => {
  const runs: string[][] = []
  engine(on, runs)
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await $.command.run({ command: 'mdr', args: '/tmp/plan.md' })
  const last = () => runs.filter(argv => argv[0] === 'mdr').at(-1)?.at(-1)

  let ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  const before = runs.length
  await ui.press({ key: 'reload' })
  expect(runs.length).toBeGreaterThan(before)
  expect(last()).toBe('/tmp/plan.md')

  const menu = await ui.find({ key: 'links' })
  const options = (menu?.props.options ?? []) as { value: string; label: string }[]
  expect(options.map(o => o.label)).toEqual([expect.stringMatching(/^b → b\.md$/), expect.stringMatching(/^web → https:\/\/example\.com$/)])
  await ui.select({ key: 'links', value: '0' })
  expect(last()).toMatch(/\/b\.md$/)
  await ui.unmount()

  ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect((await ui.find({ key: 'back' }))?.props.label).toBe('Back (1)')
  await ui.press({ key: 'back' })
  expect(last()).toBe('/tmp/plan.md')

  await ui.select({ key: 'theme', value: 'nord' })
  const argv = runs.filter(a => a[0] === 'mdr').at(-1) ?? []
  expect(argv[argv.indexOf('-t') + 1]).toBe('nord')
  expect(stored.theme).toBe('nord')
  await ui.unmount()
})

test('/mdr alone reopens the last file shown', async ($, on) => {
  const runs: string[][] = []
  engine(on, runs)
  stored.last = '/tmp/earlier.md'
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  const out = await $.command.run({ command: 'mdr', args: '' })
  expect(runs.filter(a => a[0] === 'mdr').at(-1)?.at(-1)).toBe('/tmp/earlier.md')
  expect(out.text).toMatch(/earlier\.md/)
})

test('a file typed as a mention, quoted or plain is the same file', () => {
  expect(cleanArg('@"reports/Live imitation.md"')).toBe('reports/Live imitation.md')
  expect(cleanArg("'/tmp/a b.md'")).toBe('/tmp/a b.md')
  expect(cleanArg(' ~/x.md ')).toBe('~/x.md')
})

test('a relative or mentioned file opens from the session folder; a missing one says so', async ($, on) => {
  const runs: string[][] = []
  engine(on, runs)
  await $.session.start({ cwd: '/work', surface: 'terminal', isInteractive: true })
  await $.command.run({ command: 'mdr', args: '@"reports/Live imitation.md"' })
  // The engine resolves it against the session's folder (here the harness's): whole, quotes and @ gone.
  expect(runs.filter(a => a[0] === 'mdr').at(-1)?.at(-1)).toMatch(/^\/.*\/reports\/Live imitation\.md$/)
  const out = await $.command.run({ command: 'mdr', args: 'missing.md' })
  expect(out.text).toMatch(/no such file/)
})

test('a reload takes the default theme unless the person picked one', async ($, on) => {
  const runs: string[][] = []
  engine(on, runs)
  // What the pane kept before the default changed: the old theme.
  let kept = {
    value: { path: '/tmp/plan.md', width: 60, version: '', page: null, error: null, history: [], theme: 'terminal' } as unknown,
    version: 1,
  }
  on('state.get', () => ({ value: kept }))
  on('state.set', (_: unknown, e: { value: unknown }) => {
    kept = { value: e.value, version: kept.version + 1 }
    return { value: { isSet: true, version: kept.version } }
  })
  delete stored.theme
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await $.command.run({ command: 'mdr', args: '/tmp/plan.md' })
  const argv = runs.filter(a => a[0] === 'mdr').at(-1) ?? []
  expect(argv[argv.indexOf('-t') + 1]).toBe('soft')
})


test('Claude shows a file with the show tool, at a heading, without taking the focus', async ($, on) => {
  const runs: string[][] = []
  engine(on, runs)
  focused.length = 0
  const out = await $.tool.call({ tool: 'mcp__mdr-pane__show', path: '/tmp/plan.md', anchor: '#plan' })
  expect(runs.some(argv => argv[0] === 'mdr' && argv.at(-1) === '/tmp/plan.md')).toBe(true)
  expect(JSON.stringify(out)).toMatch(/mdr pane: \/tmp\/plan\.md/)
  expect(typeof (out as { result: unknown }).result).toBe('string')  // the engine refuses an object
  expect(focused.includes(true)).toBe(false)

  const missing = await $.tool.call({ tool: 'mcp__mdr-pane__show', path: 'missing.md' })
  expect(JSON.stringify(missing)).toMatch(/no such file/)
})
