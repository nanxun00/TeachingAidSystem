import assert from 'node:assert/strict'
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { compare, scan, snapshot } from './eslint-baseline-check.mjs'

const old = 'var oldValue = 1\n'
const warning = 'console.log(1)\n'
const commit = 'a'.repeat(40)

// Real flat config and files in a private fixture, never the application tree.
const suiteDir = mkdtempSync(join(tmpdir(), 'vue-lint-'))
const cases = new Map()
function test(name, run) {
  cases.set(name, run)
}

async function fixture(files) {
  const cwd = mkdtempSync(join(suiteDir, 'case-'))
  const put = (path, source) => {
    mkdirSync(dirname(join(cwd, path)), { recursive: true })
    writeFileSync(join(cwd, path), source)
  }
  put('eslint.config.mjs', `export default [{
    files: ['**/*.js', '**/*.ts'],
    rules: {
      'no-var': 'error', 'no-console': 'warn', 'no-new-func': 'error',
      'no-eval': 'error', 'no-implied-eval': 'error', 'comma-spacing': 'error'
    }
  }]`)
  for (const [path, source] of Object.entries(files))
    put(path, source)
  const baseline = snapshot(await scan(cwd), commit)
  return {
    baseline,
    put,
    remove: (path) => rmSync(join(cwd, path)),
    check: async () => compare(baseline, await scan(cwd)),
  }
}

test('A: historical errors and warnings match', async () => {
  const f = await fixture({ 'a.js': old + warning })
  const report = await f.check()
  assert.deepEqual(report.current, { errors: 1, warnings: 1 })
  assert.equal(report.pass, true)
})

test('B: new error fails', async () => {
  const f = await fixture({})
  f.put('b.js', old)
  const report = await f.check()
  assert.equal(report.new.errors, 1)
  assert.equal(report.pass, false)
})

test('C: fixed error and warning reduce debt', async () => {
  const f = await fixture({ 'a.js': old + warning })
  f.put('a.js', 'const oldValue = 1\n')
  const report = await f.check()
  assert.deepEqual(report.fixed, { errors: 1, warnings: 1 })
  assert.equal(report.pass, true)
})

test('D: deleted source retires its diagnostics', async () => {
  const f = await fixture({ 'a.js': old })
  f.remove('a.js')
  const report = await f.check()
  assert.deepEqual(report.removedPaths, ['a.js'])
  assert.equal(report.fixed.errors, 1)
  assert.equal(report.pass, true)
})

test('E: reordered lines and CRLF do not inflate counts', async () => {
  const f = await fixture({ 'a.js': old + warning })
  f.put('a.js', `\n\n${warning}${old}`.replaceAll('\n', '\r\n'))
  assert.equal((await f.check()).pass, true)
})

test('F: transfer to another file fails at equal totals', async () => {
  const f = await fixture({ 'a.js': old, 'b.js': '' })
  f.put('a.js', '')
  f.put('b.js', old)
  const report = await f.check()
  assert.equal(report.fixed.errors, 1)
  assert.equal(report.new.errors, 1)
  assert.equal(report.pass, false)
})

test('G: a warning alone fails', async () => {
  const f = await fixture({})
  f.put('b.js', warning)
  const report = await f.check()
  assert.deepEqual(report.new, { errors: 0, warnings: 1 })
  assert.equal(report.pass, false)
})

test('H: repeated identical findings consume one allowance each', async () => {
  const f = await fixture({ 'a.js': warning.repeat(2) })
  f.put('a.js', warning.repeat(3))
  const report = await f.check()
  assert.equal(report.new.warnings, 1)
  assert.equal(report.pass, false)
  f.put('a.js', warning)
  assert.equal((await f.check()).fixed.warnings, 1)
})

test('I: dynamic execution fails even inside a matching baseline', async () => {
  const f = await fixture({ 'a.js': 'new Function(code)()\neval(code)\nsetTimeout("fn()", 1)\n' })
  const report = await f.check()
  assert.equal(report.new.errors, 0)
  assert.deepEqual(report.security.map((s) => s.ruleId), ['no-new-func', 'no-eval', 'no-implied-eval'])
  assert.equal(report.pass, false)
})

test('J: new context in the same file cannot offset a fix', async () => {
  const f = await fixture({ 'a.js': old })
  f.put('a.js', 'var different = 1\n')
  const report = await f.check()
  assert.equal(report.fixed.errors, 1)
  assert.equal(report.new.errors, 1)
  assert.equal(report.pass, false)
})

test('K: rename requires explicit review', async () => {
  const f = await fixture({ 'a.js': old })
  f.remove('a.js')
  f.put('renamed.js', old)
  const report = await f.check()
  assert.equal(report.added[0].path, 'renamed.js')
  assert.equal(report.pass, false)
})

test('L: repeated known security site is independently blocked', async () => {
  const path = 'src/utils/protoRuntime.ts'
  const site = 'new Function(rewriteUrls(commonJs, end))()\n'
  const f = await fixture({ [path]: site.repeat(2) })
  const report = await f.check()
  assert.deepEqual(report.security.map((s) => s.status), ['pending-review', 'blocked'])
  assert.equal(report.pass, false)
})

test('M: invalid metadata, counts and parser failures stop the gate', async () => {
  const f = await fixture({ 'a.js': old })
  f.baseline.version++
  await assert.rejects(f.check, /metadata/u)
  f.baseline.version--
  f.baseline.errors++
  await assert.rejects(f.check, /totals/u)
  f.put('a.js', 'const =')
  await assert.rejects(f.check, /Invalid ESLint report/u)
})

test('N: one spacing fix preserves other diagnostics on the same line', async () => {
  const f = await fixture({ 'a.js': 'var a = [1,2,3]\n' })
  f.put('a.js', 'var a = [1, 2,3]\n')
  const report = await f.check()
  assert.equal(report.fixed.errors, 1)
  assert.equal(report.pass, true)
})

test('O: shifting a spacing error to another comma is a new error', async () => {
  const f = await fixture({ 'a.js': 'const a = [1,2, 3]\n' })
  f.put('a.js', 'const a = [1, 2,3]\n')
  const report = await f.check()
  assert.equal(report.new.errors, 1)
  assert.equal(report.pass, false)
})

try {
  for (const [name, run] of cases) {
    await run()
    console.log('PASS', name)
  }
} finally {
  rmSync(suiteDir, { recursive: true, force: true })
}
