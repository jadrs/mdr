/** One run of text with one style, as `mdr --json` writes it. */
export type Run = { t: string; fg?: string; bg?: string; l?: string; b?: 1; i?: 1; u?: 1; d?: 1 }

/** A page laid out by `mdr --json`. */
export type PageData = {
  lines: Run[][]
  links: { href: string; spans: [number, number, number][] }[]
  anchors: Record<string, number>
  /** mdr's Claude-theme colours by the theme key each stands for. */
  keys?: Record<string, string>
}

/** What the pane shows: a file at a width, its page, and the way back. */
export type View = {
  path: string | null
  width: number
  version: string
  page: PageData | null
  error: string | null
  history: string[]
  theme: string
}

declare module 'claude-code' {
  interface PluginState {
    'mdr-pane': { view: Shaped<View> }
  }
}
