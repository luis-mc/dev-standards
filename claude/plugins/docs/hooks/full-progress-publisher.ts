import type { EngineInterface, Register } from 'claude-code'

// Full Progress publisher (luismc-docs, ARTIFACTSPEC): publishes the project's Full Progress page with no model turn.
// The session used to spend about 3 tool calls per turn on it (pending --refresh, publish, mark-published), forced by
// the Stop hook. This module does the same steps itself: before the Stop hooks run (classic.Stop), at each turn's end,
// and every 10 minutes. It runs project_artifacts.py with $.process, publishes the file it prints through the
// claude-artifacts MCP server with $.mcp.call, then records it with mark-published. Opt-in: only where docs/docs.json
// exists. Every step is logged to .claude/artifacts-publish/auto-publish.log; a heartbeat file tells the Stop hook
// (hook_stop_artifacts.py) that this module is alive, so the hook asks the model to publish only when it is not (DL463).

const SERVER = 'claude-artifacts'
const LOG_REL = '.claude/artifacts-publish/auto-publish.log'
const EVERY_MS = 600000
const SCRIPT = 'scripts/project_artifacts.py'
const REGISTRY_REL = 'docs/project/registry.json'
const MANIFEST_REL = 'docs/project/manifest.json'
const WATCH_MS = 30000
const ALIVE_REL = '.claude/artifacts-publish/auto-publish.alive'   // touched every watch tick; the Stop hook reads its age (DL463)

type Pending = { key?: string; path?: string; url?: string; reason?: string }

function textOf(r: unknown): string {
  const o = (r ?? {}) as { content?: { type?: string; text?: string }[] }
  if (Array.isArray(o.content)) return o.content.map(c => c.text ?? '').join('\n')
  return JSON.stringify(r)
}

let busy = false
// The registry's last seen time. A publish writes the registry itself (mark-published), so after one it is read again
// and the write is not taken for a change.
let seen = 0
let script = ''
// DL479: every path is resolved against the repo root, so a session in a subfolder makes no stray .claude/ there.
let root = ''
const at = (rel: string) => (root ? `${root}/${rel}` : rel)
let python = ''

async function log($: EngineInterface, line: string) {
  try {
    const stamp = new Date(await $.clock.now()).toISOString().slice(0, 19)
    let old = ''
    try {
      old = await $.fs.read(at(LOG_REL))
    } catch {
      old = ''
    }
    const kept = old.split('\n').filter(Boolean).slice(-199)
    await $.fs.write(at(LOG_REL), [...kept, `${stamp}Z ${line}`].join('\n') + '\n')
  } catch {
    // logging never fails the publish
  }
}

async function py($: EngineInterface, args: string[]) {
  const env = { CLAUDE_ARTIFACTS_TURN_END: '1' }
  if (python) return $.process.run([python, script, ...args], { env, timeoutMs: 120000 })
  for (const exe of ['python3', 'python']) {
    try {
      const r = await $.process.run([exe, script, ...args], { env, timeoutMs: 120000 })
      if (!/Python was not found|WindowsApps/.test(r.stderr)) {
        python = exe
        return r
      }
    } catch {
      // try the next name
    }
  }
  throw new Error('no python on PATH')
}

async function registryTime($: EngineInterface): Promise<number> {
  try {
    const { mtimeMs } = (await $.fs.stat(at(REGISTRY_REL))) as { mtimeMs?: number }
    return Number(mtimeMs ?? 0)
  } catch {
    return 0
  }
}

// The repo root: git's top level from the working folder, else the nearest parent holding docs/project/registry.json or .git.
async function findRoot($: EngineInterface): Promise<string> {
  try {
    const r = await $.process.run(['git', 'rev-parse', '--show-toplevel'], { timeoutMs: 15000 })
    const top = r.stdout.trim().split('\n')[0]?.trim()
    if (r.exitCode === 0 && top) return top.split('\\').join('/')
  } catch {
    // no git: look upward below
  }
  let dir = ''
  for (let i = 0; i < 12; i++) {
    for (const mark of [REGISTRY_REL, '.git']) {
      try {
        await $.fs.stat(`${dir}${mark}`)
        return dir ? dir.replace(/\/$/, '') : ''
      } catch {
        // not here
      }
    }
    dir += '../'
  }
  return ''
}

// DL479 (R5.48): progress_branch.enabled in the manifest, read the way progress_branch.py reads it: true and nothing else.
async function progressOn($: EngineInterface): Promise<boolean> {
  try {
    const m = JSON.parse(await $.fs.read(at(MANIFEST_REL))) as { progress_branch?: { enabled?: unknown } }
    return m?.progress_branch?.enabled === true
  } catch {
    return false
  }
}

// With the progress branch on, the page goes to the progress branch with no model and no claude.ai call (R5.48).
// The Stop hook already asks for no publish when it is on, so there is no mark-published.
async function pushBranch($: EngineInterface, why: string) {
  if (busy || !script) return
  busy = true
  try {
    const r = await py($, ['progress-branch', '--push'])
    seen = await registryTime($)
    await log($, `${why}: progress-branch --push exit ${r.exitCode}${r.exitCode ? ' ' + r.stderr.slice(0, 200) : ''}`)
  } catch (err) {
    await log($, `${why}: progress-branch failed: ${String(err).slice(0, 300)}`)
  } finally {
    busy = false
  }
}

async function publish($: EngineInterface, why: string) {
  if (busy || !script) return
  if (await progressOn($)) return pushBranch($, why)
  busy = true
  try {
    for (let tries = 0; tries < 3; tries++) {
      const r = await py($, ['pending', '--json', '--refresh'])
      const out = r.stdout
      if (/settling/i.test(out) && tries < 2) {
        await $.clock.sleep(25000)
        continue
      }
      const at = out.indexOf('{')
      const data = at >= 0 ? (JSON.parse(out.slice(at)) as { artifacts?: Pending[] }) : {}
      const fp = (data.artifacts ?? []).find(a => a.key === 'full-progress')
      if (!fp || !fp.path || !fp.url) return
      const info = textOf(await $.mcp.call(SERVER, 'get_artifact', { slug: fp.url }))
      const slug = /"slug"\s*:\s*"([^"]+)"/.exec(info)?.[1]
      const version = /"version"\s*:\s*"([^"]+)"/.exec(info)?.[1]
      const read = /"read"\s*:\s*"([^"]+)"/.exec(info)?.[1]
      if (!slug || !version) {
        await log($, `${why}: get_artifact gave no slug/version: ${info.slice(0, 200)}`)
        return
      }
      const args: Record<string, unknown> = { slug, base_version: version, files: [{ as: 'index.html', path: fp.path }] }
      if (read && read !== 'owner') args.shared_live = read
      const res = await $.mcp.call(SERVER, 'publish_files', args)
      const resText = textOf(res)
      if ((res as { isError?: boolean }).isError || !/"version"/.test(resText)) {
        await log($, `${why}: publish refused: ${resText.slice(0, 300)}`)
        return
      }
      const m = await py($, ['mark-published', 'full-progress', '--url', fp.url])
      seen = await registryTime($)
      await log($, `${why}: published ${fp.url} (${fp.reason ?? 'changed'}); mark-published exit ${m.exitCode}`)
      return
    }
  } catch (err) {
    await log($, `${why}: failed: ${String(err).slice(0, 300)}`)
  } finally {
    busy = false
  }
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    root = await findRoot($)
    try {
      await $.fs.stat(at('docs/docs.json'))
    } catch {
      return next(e)
    }
    script = `${$.plugin.root}/${SCRIPT}`
    try {
      await $.fs.stat(script)
    } catch {
      return next(e)
    }
    await log($, `start: script ${script}`)
    void publish($, 'start')
    $.clock.every(EVERY_MS, () => void publish($, 'timer'))
    // A record change publishes within about a minute: the registry's time is checked every 30 s.
    const beat = async () => {
      try {
        await $.fs.write(at(ALIVE_REL), String(await $.clock.now()))
      } catch {
        // no heartbeat: the Stop hook then publishes itself
      }
    }
    void beat()
    $.clock.every(WATCH_MS, async () => {
      void beat()
      try {
        const t = await registryTime($)
        const moved = seen !== 0 && t !== seen
        seen = t
        if (moved && !busy) void publish($, 'change')
      } catch {
        // no registry: the timer still publishes
      }
    })
    return next(e)
  })

  // A Stop hook has 10 s, and a publish (python, settling wait, upload) can take longer: start it and go on.
  on('classic.Stop', async ($, e, next) => {
    void publish($, 'stop').catch(() => undefined)
    return next(e)
  })
}
