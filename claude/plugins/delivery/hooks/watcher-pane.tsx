import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { WakeEntry } from '../types'

// The delivery watcher's pane (DS353): the latest checks, as many as the pane's height holds, delivery_wake.py wrote to .delivery/state/wake-status.log,
// read every 15 s with no model. Opt-in like the rest of the plugin: nothing happens without a .delivery/ folder.
//
// Cloud results (DS353): a cloud agent can end with READY or NOT READY only in its final message and push nothing,
// which no git signal sees. Every 5 minutes this module calls the RemoteTrigger tool itself (a plugin's own tool
// call, no model turn, no tokens) for each running cloud agent in .delivery/ledger.json, reads the final result of
// its latest run once the run stops, and writes .delivery/state/cloud-results.json; delivery_wake.py reads that file
// and wakes the session.

const PANE = 'delivery-watcher'
const LOG = '.delivery/state/wake-status.log'
const KEEP = 100 // checks kept: about 8 hours at one check per 5 minutes; the pane draws what its height holds
const EVERY_MS = 15000
const PANE_BG = '#141414' // darker than the chat, so the pane reads as its own column
// Each check starts with ▶ and each news line under it with •, so a wrapped line reads as one item.
const OK_GREEN = '#13a10e' // the terminal's own green (Windows Terminal Campbell ANSI 32), as the status line draws it

const LEDGER = '.delivery/ledger.json'
const CLOUD = '.delivery/state/cloud-results.json'
const CLOUD_EVERY_MS = 300000
const ACTIVE = ['queued', 'running', 'pushed', 'stalled']
const QUIET_MS = 1200000 // 20 min with no run event and no verdict: the run stopped

type CloudResult = { task: string; session: string; at: string; worker: string; verdict: string; text: string }

/** News that needs the owner now: a red CI, a failed pass, an agent that ended with no push, a NOT READY verdict. */
const isBad = (t: string) => /CI red|red:|FAILED|failed|NOT READY|no push|train\.red/i.test(t)

/** The text a tool call answered, whatever shape its result has. */
function textOf(r: unknown): string {
  const o = (r ?? {}) as { text?: unknown; result?: unknown }
  if (typeof o.text === 'string') return o.text
  if (typeof o.result === 'string') return o.result
  return JSON.stringify(o.result ?? o)
}

/** The latest run of a trigger from list_runs: its session id, worker status and last event time. */
export function latestRun(text: string): { session: string; worker: string; at: string } | undefined {
  // Quotes may come escaped (\") when the result was stringified twice.
  const id = /\\?"id\\?"\s*:\s*\\?"(cse_[\w-]+)/.exec(text)
  if (!id) return undefined
  const rest = text.slice(id.index)
  const worker = /\\?"worker_status\\?"\s*:\s*\\?"(\w+)/.exec(rest)
  const at = /\\?"last_event_at\\?"\s*:\s*\\?"([^"\\]+)/.exec(rest)
  return { session: id[1]!, worker: worker ? worker[1]! : '', at: at ? at[1]! : '' }
}

/** The text of the last `result:` line of a run log, and READY / NOT READY when it starts with one. */
export function finalResult(log: string): { verdict: string; text: string } {
  let last = ''
  for (const line of log.split(/\\n|\n/)) {
    const m = /\] result: [^—]*— (.*)$/.exec(line)
    if (m) last = m[1]!
  }
  const v = /^\W*(NOT READY|READY)\b/.exec(last)
  return { verdict: v ? v[1]! : '', text: last.slice(0, 300) }
}

const entries = atom({ plugin: 'luismc-delivery', key: 'entries' } as const, [], { shape: 'entries-1' })
const error = atom({ plugin: 'luismc-delivery', key: 'error' } as const, '')
const note = atom({ plugin: 'luismc-delivery', key: 'note' } as const, '')

// DL477: the pane runs the check and wakes the session, so nothing needs re-arming.
const WAKE_SCRIPT = 'scripts/delivery_wake.py'
const WAKE_EVERY_MS = 300000
const PENDING_MS = 600000 // a submit not answered after 10 minutes no longer blocks the next one
let wakeBusy = false
let pendingSince = 0 // time of the last submit not yet answered by a turn.complete; 0 = none
let wakePython = ''

type WakeEvent = { seq?: number; kind?: string; text?: string }

/** The wake events a read-events run printed, one JSON object per line; other lines are skipped. */
export function parseEvents(out: string): WakeEvent[] {
  const got: WakeEvent[] = []
  for (const l of out.split('\n')) {
    const t = l.trim()
    if (!t.startsWith('{')) continue
    try {
      const o = JSON.parse(t) as WakeEvent
      if (typeof o.seq === 'number') got.push(o)
    } catch {
      // not an event line
    }
  }
  return got
}

/** One prompt for all the events of a cycle. */
export function wakeText(events: WakeEvent[], script: string, session: string): string {
  return events
    .map(
      ev =>
        `delivery wake #${ev.seq}: ${ev.kind ?? 'news'}: ${ev.text ?? ''}. To act on it first run: python3 ${script} claim --seq ${ev.seq} --session ${session}; if it exits 1 another session handles it.`,
    )
    .join('\n')
}

async function wakeRun($: EngineInterface, script: string, args: string[]) {
  const names = wakePython ? [wakePython] : ['python3', 'python']
  for (const exe of names) {
    try {
      const r = await $.process.run([exe, script, ...args], { timeoutMs: 60000 })
      if (!/Python was not found|WindowsApps/.test(r.stderr)) {
        wakePython = exe
        return r
      }
    } catch {
      // try the next name
    }
  }
  throw new Error('no python on PATH')
}

async function repoRoot($: EngineInterface): Promise<string> {
  try {
    const r = await $.process.run(['git', 'rev-parse', '--show-toplevel'], { timeoutMs: 15000 })
    const top = r.stdout.trim().split('\n')[0]?.trim()
    if (r.exitCode === 0 && top) return top.split('\\').join('/')
  } catch {
    // no git: the working folder stands
  }
  return '.'
}

/** One cycle: run --once, read the events this session has not read, submit at most one prompt. Never throws. */
async function wakeCycle($: EngineInterface) {
  if (wakeBusy) return
  wakeBusy = true
  try {
    const script = `${$.plugin.root}/${WAKE_SCRIPT}`
    try {
      await $.fs.stat(script)
    } catch {
      await update($, note, () => `Wake check skipped: ${WAKE_SCRIPT} is missing.`)
      return
    }
    const root = await repoRoot($)
    await wakeRun($, script, ['--root', root, '--once'])
    const session = String(await $.session.id())
    const r = await wakeRun($, script, ['--root', root, '--read-events', '--pane', '--session', session])
    await update($, note, () => '')
    const events = parseEvents(r.stdout)
    if (events.length === 0) return
    const now = await $.clock.now()
    if (pendingSince !== 0 && now - pendingSince < PENDING_MS) return
    await $.prompt.submit({ text: wakeText(events, script, session) })
    pendingSince = now
  } catch (err) {
    try {
      await update($, note, () => `Wake check failed: ${String(err).slice(0, 120)}`)
    } catch {
      // the note is optional
    }
  } finally {
    wakeBusy = false
  }
}

/** Each status line ("17:35 ok | 3 agents: ...") with the indented news lines that follow it. */
/** The check line as the pane shows it: the news it lists below are not repeated in it ("2 news: X | ..." -> "2 news | ..."). */
export function shown(one: WakeEntry): string {
  return one.news.length > 0 ? one.line.replace(/^(\S+ \d+ news): [^|]*\|/, '$1 |') : one.line
}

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
    try {
      await $.command.register({ name: 'delivery-watcher', description: "Open or close the delivery watcher's pane" })
    } catch {
      // another copy took the name: the pane still reads the log, so the readers go on
    }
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

    const cloud = async () => {
      try {
        const led = JSON.parse(await $.fs.read(LEDGER)) as { agents?: { task?: string; id?: string; where?: string; state?: string }[] }
        let known: Record<string, CloudResult> = {}
        try {
          known = JSON.parse(await $.fs.read(CLOUD)) as Record<string, CloudResult>
        } catch {
          known = {}
        }
        let changed = false
        for (const a of led.agents ?? []) {
          if (a.where !== 'cloud' || !a.id?.startsWith('trig_') || !ACTIVE.includes(a.state ?? '')) continue
          const run = latestRun(textOf(await $.tool.call({ tool: 'RemoteTrigger', action: 'list_runs', trigger_id: a.id } as never)))
          if (!run || run.worker === 'running') continue
          const had = known[a.id]
          if (had && had.session === run.session && had.at === run.at) continue
          const log = textOf(await $.tool.call({ tool: 'RemoteTrigger', action: 'get_run_log', session_id: run.session } as never))
          const fin = finalResult(log)
          // A cloud agent ends a turn while it waits on its own background job (a gate, a build) and goes on later:
          // that turn's result is not its end. Without READY / NOT READY, tell only after QUIET_MS with no new event.
          const quietFor = (await $.clock.now()) - Date.parse(run.at)
          if (!fin.verdict && !(quietFor >= QUIET_MS)) continue
          known[a.id] = { task: a.task ?? '', session: run.session, at: run.at, worker: run.worker, ...fin }
          changed = true
        }
        // written every cycle: its time tells delivery_wake.py the reader is alive (no CHECK RUN wakes)
        void changed
        await $.fs.write(CLOUD, JSON.stringify(known, null, 1))
      } catch {
        // no ledger, no tool, or a refused call: the git signals still stand
      }
    }
    void cloud()
    $.clock.every(CLOUD_EVERY_MS, () => void cloud())
    void wakeCycle($)
    $.clock.every(WAKE_EVERY_MS, () => void wakeCycle($))
    void $.ui.open({ id: PANE, title: 'Watcher', columns: 50, closeOnEscape: true, backgroundColor: PANE_BG })
    return next(e)
  })

  // A model turn ended: the last wake prompt is answered.
  on('turn.complete', async ($, e, next) => {
    pendingSince = 0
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
    const wakeNote = await read($, note)
    // Newest at the bottom; fill the pane's height. A line longer than the pane wraps, so it counts as the rows it
    // takes; viewport.rows is the whole screen, so keep a few rows for the title and the prompt. Never cut the newest.
    // Words wrap whole, so a row holds less than the full width: count about 85% of it.
    const width = Math.max(10, Math.floor(((e.viewport?.columns ?? 50) - 2) * 0.85))
    const rowsOf = (t: string, indent: number) => Math.max(1, Math.ceil((t.length + indent) / width))
    let room = Math.max(4, (e.viewport?.rows ?? 24) - 12)
    const list: WakeEntry[] = []
    for (let i = all.length - 1; i >= 0; i--) {
      const one = all[i]!
      const need = rowsOf(shown(one), 2) + one.news.reduce((n, t) => n + rowsOf(t, 4), 0)
      if (list.length > 0 && need > room) break
      room -= need
      list.unshift(one)
    }
    return (
      <Box flexDirection="column">
        {err !== '' && <Text dimColor>{err}</Text>}
        {wakeNote !== '' && <Text dimColor>{wakeNote}</Text>}
        {all.length === 0 && err === '' && <Text dimColor>No checks yet.</Text>}
        {list.map(one => (
          <Box flexDirection="column">
            <Text color={one.news.some(isBad) ? 'red' : one.line.includes(' news: ') ? 'yellow' : OK_GREEN}>{'▶ '}{shown(one)}</Text>
            {one.news.map(n => (
              <Text color={isBad(n) ? 'red' : undefined} dimColor={!isBad(n)}>{'  • '}{n}</Text>
            ))}
          </Box>
        ))}
      </Box>
    )
  })
}
