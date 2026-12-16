import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { readFileSync, writeFileSync } from 'node:fs'
import { relative, resolve, sep } from 'node:path'
import { fileURLToPath } from 'node:url'
import { ESLint } from 'eslint'

const root = fileURLToPath(new URL('../', import.meta.url))
const baselinePath = new URL('../../docs/development/eslint-baseline.json', import.meta.url)
const version = 1
const sensitive = new Set(['no-new-func', 'no-eval', 'no-implied-eval', 'no-script-url', 'no-dynamic-code-execution'])

// Temporary inventory only. Each exact site may occur at most once, independently
// of the ordinary debt count. See the review status in eslint-baseline.md.
const knownSites = new Set([
  'new Function(rewriteUrls(commonJs, end))()',
  'new Function(rewriteUrls(pageJs, end))()',
])

function digest(value) {
  return createHash('sha256').update(value).digest('hex').slice(0, 32)
}

function key(item) {
  return JSON.stringify([item.path, item.ruleId, item.severity, item.message, item.fingerprint])
}

function totals(entries) {
  const result = { errors: 0, warnings: 0 }
  for (const entry of entries)
    result[entry.severity === 2 ? 'errors' : 'warnings'] += entry.count
  return result
}

// Canonicalize only spacing changes proposed by ESLint, in memory. Otherwise
// fixing a comma can invalidate unrelated findings elsewhere on that line.
function contextLines({ source, messages }) {
  const edits = messages.filter((m) => m.fix && /(?:^|\/)(?:comma-spacing|array-bracket-spacing|key-spacing|object-curly-spacing|space-infix-ops|block-spacing|space-before-blocks|keyword-spacing|semi-spacing|space-before-function-paren)$/u.test(m.ruleId))
    .map((m) => m.fix)
    .sort((a, b) => a.range[0] - b.range[0])
  let cursor = 0
  let normalized = ''
  for (const { range: [start, end], text } of edits) {
    const original = source.slice(start, end)
    if (start < cursor || original.replace(/[ \t]/gu, '') !== text.replace(/[ \t]/gu, ''))
      continue
    normalized += source.slice(cursor, start) + text
    cursor = end
  }
  return (normalized + source.slice(cursor)).split(/\r\n?|\n/u).map((s) => s.trim())
}

export function collect(results, cwd) {
  const entries = new Map()
  const seen = new Set()
  const security = []
  const files = new Set()
  for (const file of results) {
    const path = relative(cwd, file.filePath).split(sep).join('/')
    if (!path || path.startsWith('../') || files.has(path))
      throw new Error(`Invalid or duplicate ESLint path: ${path}`)
    files.add(path)
    if (file.fatalErrorCount || file.errorCount + file.warningCount !== file.messages.length)
      throw new Error(`Invalid ESLint report: ${path} ${file.messages[0]?.message}`)
    if (!file.messages.length)
      continue
    const lines = file.source.split(/\r\n?|\n/u)
    const contexts = contextLines(file)
    for (const m of file.messages) {
      const { ruleId, severity, message, line, column } = m
      const raw = lines[line - 1]
      if (m.fatal || !ruleId || ![1, 2].includes(severity) || raw === undefined || !column)
        throw new Error(`Unmatchable diagnostic: ${path}:${line} ${message}`)
      // Anchor within the source text, never to an absolute line number.
      const end = m.endLine ?? line
      const span = contexts.slice(line - 1, end).join('\n')
      const offset = raw.slice(0, column - 1).replace(/[ \t]/gu, '').length
      const fingerprint = digest(JSON.stringify([span, offset, m.nodeType]))
      const item = { path, ruleId, severity, message, fingerprint }
      const id = key(item)
      if (!entries.has(id))
        entries.set(id, { ...item, count: 0, locations: [] })
      const entry = entries.get(id)
      entry.count++
      entry.locations.push([line, column])

      if (sensitive.has(ruleId.split('/').at(-1))) {
        const site = raw.trim()
        const listed = path === 'src/utils/protoRuntime.ts' && ruleId === 'no-new-func'
          && severity === 2 && knownSites.has(site) && !seen.has(site)
        security.push({ ...item, line, column, status: listed ? 'pending-review' : 'blocked' })
        seen.add(site)
      }
    }
  }
  return { entries, security, files }
}

// Group identical descriptors so the versioned JSON contains no source or machine paths.
export function snapshot(current, commit) {
  const groups = new Map()
  for (const { path, ruleId, severity, message, fingerprint, count } of current.entries.values()) {
    const descriptor = { path, ruleId, severity, message }
    const id = JSON.stringify(descriptor)
    if (!groups.has(id))
      groups.set(id, { ...descriptor, contexts: {} })
    groups.get(id).contexts[fingerprint] = count
  }
  return {
    version,
    generatedAt: new Date().toISOString(),
    eslintVersion: ESLint.version,
    commit,
    ...totals(current.entries.values()),
    groups: [...groups.values()],
  }
}

export function compare(baseline, current) {
  if (baseline.version !== version || baseline.eslintVersion !== ESLint.version
    || !/^[a-f0-9]{40}$/u.test(baseline.commit) || !Number.isFinite(Date.parse(baseline.generatedAt)))
    throw new Error('Invalid baseline metadata or ESLint version mismatch')
  const remaining = new Map()
  for (const { contexts, ...descriptor } of baseline.groups) {
    for (const [fingerprint, count] of Object.entries(contexts)) {
      const item = { ...descriptor, fingerprint, count }
      const id = key(item)
      if (!descriptor.path || !descriptor.ruleId || !descriptor.message || ![1, 2].includes(descriptor.severity)
        || !/^[a-f0-9]{32}$/u.test(fingerprint) || !Number.isSafeInteger(count) || count < 1 || remaining.has(id))
        throw new Error(`Invalid baseline entry: ${id}`)
      remaining.set(id, item)
    }
  }
  const historical = totals(remaining.values())
  if (historical.errors !== baseline.errors || historical.warnings !== baseline.warnings)
    throw new Error('Baseline totals mismatch')

  const added = []
  for (const [id, item] of current.entries) {
    const old = remaining.get(id)
    const matched = Math.min(item.count, old?.count ?? 0)
    if (item.count > matched)
      added.push({ ...item, count: item.count - matched })
    if (old)
      old.count -= matched
  }
  const fixed = [...remaining.values()].filter((item) => item.count > 0)
  const removedPaths = [...new Set(fixed.map((item) => item.path).filter((path) => !current.files.has(path)))]
  return {
    historical,
    current: totals(current.entries.values()),
    new: totals(added),
    fixed: totals(fixed),
    added,
    resolved: fixed,
    removedPaths,
    security: current.security,
    pass: !added.length && !current.security.some((item) => item.status === 'blocked'),
  }
}

export async function scan(cwd) {
  const lint = new ESLint({ cwd })
  const results = await lint.lintFiles(['.'])
  if (!results.length)
    throw new Error('Empty ESLint scan')
  const formatter = await lint.loadFormatter('json')
  return collect(JSON.parse(await formatter.format(results)), cwd)
}

function printReport(report) {
  for (const name of ['historical', 'current', 'fixed', 'new']) {
    const { errors, warnings } = report[name]
    console.log(`${name}: ${errors} errors, ${warnings} warnings`)
  }
  for (const item of report.security)
    console.log(`Security ${item.status}: ${item.path}:${item.line} ${item.ruleId}`)
  for (const item of report.added.slice(0, 30))
    console.log(`New/unmatched x${item.count} ${item.path}:${item.locations[0].join(':')} ${item.ruleId} ${item.message}`)
  console.log(`Result: ${report.pass ? 'PASS' : 'FAIL'}`)
}

async function main() {
  const [option, output, reference, ...extra] = process.argv.slice(2)
  if (!['--report', '--candidate'].includes(option) || !output || extra.length || (option === '--candidate' && reference))
    throw new Error('Usage: node scripts/eslint-baseline-check.mjs --report <file> [parent-frontend] | --candidate <new-file>')
  if (option === '--candidate' && (process.env.CI || process.env.GITHUB_ACTIONS))
    throw new Error('CI cannot generate a baseline')
  // Antfu detects editor terminals and otherwise relaxes unused-import checks.
  // Load the project config with CI semantics for local and hosted scans alike.
  process.env.CI = 'true'
  const current = await scan(root)
  if (option === '--candidate') {
    const commit = execFileSync('git', ['rev-parse', 'HEAD'], { cwd: root, encoding: 'utf8' }).trim()
    const data = snapshot(current, commit)
    writeFileSync(output, `${JSON.stringify(data, null, 2)}\n`, { flag: 'wx' })
    return
  }
  const baseline = JSON.parse(readFileSync(baselinePath, 'utf8'))
  const report = compare(baseline, current)
  // A stale allowance must not cover reintroductions after a fix on main.
  if (reference) {
    const parent = await scan(resolve(reference))
    const delta = compare(snapshot(parent, baseline.commit), current)
    console.log('Compared with parent source')
    printReport(delta)
    report.parent = delta
    report.pass &&= delta.pass
  }
  writeFileSync(output, `${JSON.stringify(report, null, 2)}\n`, { flag: 'wx' })
  console.log('Vue ESLint Baseline Report')
  printReport(report)
  if (!report.pass)
    process.exitCode = 1
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch((error) => {
    console.error(error)
    process.exitCode = 2
  })
}
