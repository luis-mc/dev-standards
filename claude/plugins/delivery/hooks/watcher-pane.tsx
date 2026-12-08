import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'

import type { WakeEntry } from '../types'

// The delivery watcher's pane (DS353): the latest checks, as many as the pane's height holds, delivery_wake.py wrote to .delivery/state/wake-status.log,
// read every 15 s with no model. Opt-in like the rest of the plugin: nothing happens without a .delivery/ folder.

const PANE = 'delivery-watcher'
const LOG = '.delivery/state/wake-status.log'
const KEEP = 300
const EVERY_MS = 15000
const PANE_BG = '#141414' // darker than the chat, so the pane reads as its own column
const OK_GREEN = '#13a10e' // the terminal's own green (Windows Terminal Campbell ANSI 32), as the status line draws it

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
  return out.slice(-KEEP)
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    try {
      await $.fs.stat('.delivery')
    } catch {
      return next(e)
    }
    await $.command.register({ name: 'delivery-watcher', description: "Open or close the delivery watcher's pane" })
    let lastSeen = ''
    const poll = async () => {
      try {
        const { size } = await $.fs.stat(LOG)
        const offset = Math.max(0, size - 65536)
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
    void $.ui.open({ id: PANE, title: 'Watcher', columns: 50, closeOnEscape: true, backgroundColor: PANE_BG })
    return next(e)
  })

  on('command.run', { command: 'delivery-watcher' }, async $ => {
    const open = (await $.ui.panes()).some(p => p.id === PANE)
    if (open) {
      await $.ui.close({ id: PANE })
      return { text: 'Watcher pane closed. /delivery-watcher opens it again.' }
    }
    void $.ui.open({ id: PANE, title: 'Watcher', columns: 50, closeOnEscape: true, backgroundColor: PANE_BG })
    return { text: 'Watcher pane opened. /delivery-watcher or Escape at an empty prompt closes it.' }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text } = $.ui.resolve(e)
    const all = await read($, entries)
    const err = await read($, error)
    // Newest at the bottom; fill the pane's height, counting each news line as a row.
    let room = Math.max(1, (e.viewport?.rows ?? 24) - 2)
    const list: WakeEntry[] = []
    for (let i = all.length - 1; i >= 0 && room > 0; i--) {
      room -= 1 + all[i]!.news.length
      list.unshift(all[i]!)
    }
    return (
      <Box flexDirection="column">
        {err !== '' && <Text dimColor>{err}</Text>}
        {all.length === 0 && err === '' && <Text dimColor>No checks yet.</Text>}
        {list.map(one => (
          <Box flexDirection="column">
            <Text color={one.line.includes(' news: ') ? 'yellow' : OK_GREEN}>{one.line}</Text>
            {one.news.map(n => (
              <Text dimColor>  {n}</Text>
            ))}
          </Box>
        ))}
      </Box>
    )
  })
}
