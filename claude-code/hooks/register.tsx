import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { PageData, Run, View } from '../types'

const PANE = 'mdr'
// The tool Claude calls; the engine lists it under the plugin's name.
const TOOL = 'mcp__mdr-pane__show'
const POLL_MS = 1500
const MIN_WIDTH = 20
// Columns kept free for the scrollbar the pane draws beside a long page.
const SCROLLBAR = 2
// mdr's themes; the pane starts on `soft` (muted colours on the session's background)
// and keeps the person's pick across sessions.
const THEMES = ['soft', 'terminal', 'claude', 'gruvbox', 'catppuccin', 'tokyonight', 'nord', 'dracula', 'solarized', 'light']
const DEFAULT_THEME = 'soft'
// The session's own background shows through the pane.
const OPEN = { id: PANE, title: 'mdr', backgroundColor: 'transparent' } as const

const EMPTY: View = { path: null, width: 0, version: '', page: null, error: null, history: [], theme: DEFAULT_THEME }
const view = atom({ plugin: 'mdr-pane', key: 'view' } as const, EMPTY, { shape: 'view-3' })

type Dollar = EngineInterface

let busy = false

async function stamp($: Dollar, path: string): Promise<string> {
  const st = await $.fs.stat(path)
  return `${st.version ?? ''}:${st.mtimeMs}:${st.size}`
}

/** Lays the file out with mdr at the pane's width; keeps the old page on failure. */
async function load($: Dollar, path: string, width: number, keep: Partial<View> = {}): Promise<void> {
  if (busy) return
  busy = true
  try {
    const version = await stamp($, path)
    const { theme } = await read($, view)
    const out = await $.process.run(['mdr', '--json', '-t', theme, '-w', String(width), path], { timeoutMs: 20000 })
    if (out.exitCode !== 0) throw new Error(out.stderr.trim().split('\n').pop() || `mdr exited ${out.exitCode}`)
    const page = JSON.parse(out.stdout) as PageData
    await update($, view, v => ({ ...v, ...keep, path, width, version, page, error: null }))
  } catch (err) {
    await update($, view, v => ({ ...v, ...keep, path, width, error: String(err instanceof Error ? err.message : err) }))
  } finally {
    busy = false
  }
}

async function show($: Dollar, path: string, anchor = ''): Promise<void> {
  const v = await read($, view)
  const history = v.path && v.path !== path ? [...v.history, v.path].slice(-50) : v.history
  await load($, path, v.width || 100, { history })
  await $.store.set('last', path)
  await $.ui.open(OPEN)
  // A file opened starts at its top; a link to a heading lands there.
  if (anchor) await reveal($, anchor)
  else await $.ui.scroll({ in: PANE, to: 'start' }).catch(() => undefined)
}

async function reveal($: Dollar, anchor: string): Promise<void> {
  const v = await read($, view)
  const line = v.page?.anchors[decodeURIComponent(anchor).toLowerCase()]
  // A pane not drawn yet has nothing to scroll: the page still shows, from its top.
  if (line !== undefined) await $.ui.scroll({ in: PANE, to: { key: `L${line}` }, block: 'start' }).catch(() => undefined)
}

async function follow($: Dollar, href: string): Promise<void> {
  if (href.startsWith('#')) return reveal($, href.slice(1))
  const m = /^file:\/\/([^#]*)(?:#(.*))?$/.exec(href)
  const file = m?.[1]
  if (file && /\.(md|markdown)$/i.test(file)) return show($, decodeURIComponent(file), m?.[2] ?? '')
  await $.process.run(['open', href])
}

/** Each link's own words, as the page shows them, for the links menu. */
function linkLabels(page: PageData): string[] {
  return page.links.map(link => {
    const words = link.spans
      .map(([line, c0, c1]) => {
        let col = 0
        let text = ''
        for (const run of page.lines[line] ?? []) {
          const chars = [...run.t]
          for (let k = 0; k < chars.length; k++) if (col + k >= c0 && col + k < c1) text += chars[k]
          col += chars.length
        }
        return text.trim()
      })
      .join(' ')
    const where = link.href.startsWith('file://') ? (link.href.split('/').pop() ?? link.href) : link.href
    return `${words} → ${where}`
  })
}

/** A file as typed: `@"path with spaces.md"`, `'x.md'`, `~/x.md` or a plain path. */
export function cleanArg(args: string): string {
  return args
    .trim()
    .replace(/^@/, '')
    .replace(/^(["'])(.*)\1$/, '$2')
    .trim()
}

/** A typed file (`~/`, relative to the session's folder, or whole) shown in the pane. */
async function open(
  $: Dollar,
  arg: string,
  { focus, anchor = '' }: { focus: boolean; anchor?: string },
): Promise<{ isShown: boolean; path: string; text: string }> {
  const home = (await $.process.run(['/bin/sh', '-c', 'printf %s "$HOME"'])).stdout
  const typed = arg.startsWith('~/') ? home + arg.slice(1) : arg
  // $.fs resolves a relative path against the session's folder; mdr needs it whole.
  const found = await $.fs.stat(typed, { resolve: true }).catch(() => undefined)
  if (!found) return { isShown: false, path: typed, text: `mdr: no such file: ${typed}` }
  const path = found.realPath ?? typed
  await show($, path, anchor)
  // `focus` is true or left out: a tool call leaves the keyboard with the person.
  if (focus) await $.ui.open({ ...OPEN, focus: true })
  const after = await read($, view)
  return after.error
    ? { isShown: false, path, text: `mdr: ${after.error}` }
    : { isShown: true, path, text: `mdr pane: ${path}` }
}

async function back($: Dollar): Promise<void> {
  const v = await read($, view)
  const last = v.history[v.history.length - 1]
  if (last) await load($, last, v.width || 100, { history: v.history.slice(0, -1) })
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'mdr', description: 'Show a markdown file in a pane, drawn by mdr' })
    await $.tool.register({
      name: 'show',
      description:
        'Show a markdown file in the mdr pane beside the chat, drawn by mdr (tables, colours, links), ' +
        'and keep it there: the pane redraws whenever the file changes. Use it to show the person a ' +
        'document, table or summary instead of long chat text.',
      inputSchema: {
        type: 'object',
        properties: {
          path: { type: 'string', description: 'The markdown file: absolute, ~/..., or relative to the session folder.' },
          anchor: { type: 'string', description: "Optional: a heading to scroll to, as its anchor ('plan', 'next-steps')." },
        },
        required: ['path'],
      },
      isDeferred: false,
      isReadOnly: true,
      title: 'mdr',
    })
    // The person's pick, else the default: a reload after the default changed takes the new one.
    const kept = await $.store.get('theme')
    const theme = typeof kept === 'string' && THEMES.includes(kept) ? kept : DEFAULT_THEME
    await update($, view, v => ({ ...v, theme, width: 0 }))
    $.clock.every(POLL_MS, () => {
      void (async () => {
        const v = await read($, view)
        if (!v.path || busy) return
        const now = await stamp($, v.path).catch(() => v.version)
        if (now !== v.version) await load($, v.path, v.width || 100)
      })()
    })
    return next(e)
  })

  on('command.run', { command: 'mdr' }, async ($, e) => {
    const arg = cleanArg(e.args)
    const v = await read($, view)
    const last = await $.store.get('last')
    if (!arg && !v.path && typeof last === 'string') {
      await show($, last)
      await $.ui.open({ ...OPEN, focus: true })
      return { text: `mdr pane: ${last}` }
    }
    if (!arg) {
      await $.ui.open({ ...OPEN, focus: true })
      return { text: v.path ? `mdr pane: ${v.path}` : 'mdr pane opened: /mdr <file.md> shows a file.' }
    }
    return { text: (await open($, arg, { focus: true })).text }
  })

  // The same for Claude: a tool it calls to put a file in the pane, without taking the focus.
  on('tool.run', { tool: TOOL }, async ($, e) => {
    // The tool's own arguments sit beside `tool` on the event.
    const input = e as unknown as { path?: unknown; anchor?: unknown }
    const arg = typeof input.path === 'string' ? cleanArg(input.path) : ''
    if (!arg) return { deny: 'mdr: give `path`, a markdown file.' }
    const anchor = typeof input.anchor === 'string' ? input.anchor.replace(/^#/, '') : ''
    const out = await open($, arg, { focus: false, anchor })
    // A registered tool's result is text (or content blocks), not an object.
    return out.isShown ? { result: out.text } : { deny: out.text }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text, Link, Button, Select } = $.ui.resolve(e)
    const v = await read($, view)
    // The pane's own width, not the terminal's (viewport.columns is the whole surface).
    const width = Math.max(MIN_WIDTH, e.props.bodyColumns - SCROLLBAR)
    if (v.path && v.width !== width && !busy) void load($, v.path, width)

    const name = v.path ? v.path.split('/').pop() : 'no file'
    const labels = v.page ? linkLabels(v.page) : []
    const header = (
      <Box flexDirection="column">
        <Box flexDirection="row" justifyContent="space-between" gap={1}>
          <Text bold>{name}</Text>
          <Box flexDirection="row" gap={1}>
            {v.history.length > 0 && (
              <Button key="back" label={`Back (${v.history.length})`} hotkey="b" onPress={() => back($)} />
            )}
            {v.path && <Button key="reload" label="Reload" hotkey="r" onPress={() => load($, v.path ?? '', width)} />}
            <Select
              key="theme"
              label="Theme"
              value={v.theme}
              options={THEMES.map(name => ({ value: name, label: name }))}
              onSelect={async name => {
                await $.store.set('theme', name)
                await update($, view, w => ({ ...w, theme: name }))
                if (v.path) await load($, v.path, width)
              }}
            />
          </Box>
        </Box>
        {labels.length > 0 && (
          <Select
            key="links"
            label="Links"
            options={labels.map((label, k) => ({ value: String(k), label }))}
            onSelect={value => {
              const link = v.page?.links[Number(value)]
              if (link) void follow($, link.href)
            }}
          />
        )}
      </Box>
    )
    if (!v.page) {
      return (
        <Box flexDirection="column">
          {header}
          <Text dimColor>{v.error ?? 'Use /mdr <file.md>.'}</Text>
        </Box>
      )
    }
    const keys = v.page.keys ?? {}
    const paint = (c?: string) => (c === undefined ? undefined : (keys[c] ?? c))
    const drawRun = (run: Run) => (
        <Text
          color={paint(run.fg)}
          backgroundColor={paint(run.bg)}
          bold={run.b === 1}
          italic={run.i === 1}
          underline={run.u === 1 || run.l !== undefined}
          dimColor={run.d === 1}
        >
          {run.l ? <Link href={run.l} label={run.t} /> : run.t}
        </Text>
    )
    return (
      <Box flexDirection="column">
        {header}
        {v.error && <Text color="error">{v.error}</Text>}
        <Box flexDirection="column" overflowY="scroll">
          {v.page.lines.map((runs, i) => (
            <Box key={`L${i}`}>
              <Text wrap="truncate-end">{runs.length === 0 ? ' ' : runs.map(drawRun)}</Text>
            </Box>
          ))}
        </Box>
      </Box>
    )
  })
}
