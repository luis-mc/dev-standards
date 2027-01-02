import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'

// The plugin keeps four state keys, and every one is read somewhere. A key that is written and
// never read costs an awaited write per tool call and grows with the session.
const root = join(import.meta.dirname, '..')
const glue = readFileSync(join(root, 'hooks', 'transcript_folds.tsx'), 'utf8')
const types = readFileSync(join(root, 'types', 'state.d.ts'), 'utf8')
const KEYS = ['diffsFolded', 'commandsFolded', 'tally', 'root']

test('the declared state has exactly the four keys that are read', () => {
  const block = types.slice(types.indexOf("'luismc-transcript-folds': {"))
  const declared = [...block.matchAll(/^\s{6}(\w+):/gm)].map(m => m[1])
  assert.deepEqual(declared, KEYS)
})

test('every key the glue names is one of the four', () => {
  const named = [...glue.matchAll(/key: '(\w+)'/g)].map(m => m[1] as string)
  assert.ok(named.length >= KEYS.length)
  for (const key of named) assert.ok(KEYS.includes(key), `unread state key ${key}`)
})

test('the glue writes no per-call records', () => {
  assert.ok(!/\$\.state\.set\(\s*\{\s*\.\.\./.test(glue), 'a state family is written')
  assert.ok(!/tool_use_id/.test(glue), 'state is keyed by tool_use_id')
})

test('every key is read by the render path or the band', () => {
  for (const atomName of ['diffsFolded', 'commandsFolded', 'tally', 'root']) {
    assert.match(glue, new RegExp(`read\\(\\$, ${atomName}\\)`), `${atomName} is never read`)
  }
})
