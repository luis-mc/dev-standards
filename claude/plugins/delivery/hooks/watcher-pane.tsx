import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'

import type { WakeEntry } from '../types'

// The delivery watcher's pane (DS353): the last 5 checks delivery_wake.py wrote to .delivery/state/wake-status.log,
// read every 15 s with no model. Opt-in like the rest of the plugin: nothing happens without a .delivery/ folder.

const PANE = 'delivery-watcher'
const LOG = '.delivery/state/wake-status.log'
const SHOW = 5
const EVERY_MS = 15000

const entries = atom({ plugin: 'luismc-delivery', key: 'entries' } as const, [], { shape: 'entries-1' })
const error = atom({ plugin: 'luismc-delivery', key: 'error' } as const, '')

/** Each status line ("17:35 ok | 3 agents: ...") with the indented news lines that follow it. */
export function parse(text: string): WakeEntry[] {
  const out: WakeEntry[] = []
  for (const raw of text.split('\n')) {
    if (raw.trim() === '') continue
    if (raw.startsWith('  ') && out.length > 0) out[out.length - 1]!.news.push(raw.trim())
    else out.push({ line: raw.trim(), news: [] })
  }
  return out.slice(-SHOW)
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    try {
      await $.fs.stat('.delivery')
    } catch {
      return next(e)
    }
    await $.command.register({ name: 'watcher', description: "Show the delivery watcher's last checks" })
    let lastSeen = ''
    const poll = async () => {
      try {
        const { size } = await $.fs.stat(LOG)
        const offset = Math.max(0, size - 16384)
        const got = parse(await $.fs.read(LOG, { offset, length: size - offset }))
        await update($, entries, () => got)
        await update($, error, () => '')
        const newest = got[got.length - 1]
        const key = newest ? newest.line : ''
        if (lastSeen !== '' && key !== lastSeen && newest && newest.news.length > 0) {
          $.ui.toast(`Watcher: ${newest.news[0]}`, { timeoutMs: 15000 })
        }
        lastSeen = key
      } catch {
        await update($, error, () => `No ${LOG} yet: the watcher has not run here.`)
      }
    }
    void poll()
    $.clock.every(EVERY_MS, () => void poll())
    void $.ui.open({ id: PANE, title: 'Watcher', columns: 50, rows: 8, closeOnEscape: true })
    return next(e)
  })

  on('command.run', { command: 'watcher' }, async $ => {
    await $.ui.open({ id: PANE, title: 'Watcher', columns: 50, rows: 8, closeOnEscape: true })
    return { text: 'Watcher pane opened.' }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text } = $.ui.resolve(e)
    const list = await read($, entries)
    const err = await read($, error)
    return (
      <Box flexDirection="column">
        {err !== '' && <Text dimColor>{err}</Text>}
        {list.length === 0 && err === '' && <Text dimColor>No checks yet.</Text>}
        {list.map(one => (
          <Box flexDirection="column">
            <Text color={one.line.includes(' news: ') ? 'yellow' : 'green'}>{one.line}</Text>
            {one.news.map(n => (
              <Text dimColor>  {n}</Text>
            ))}
          </Box>
        ))}
      </Box>
    )
  })
}
