// The Chantier Pane: a read-only pane over the planning folder's `STATUS.json`: the project's
// `.agents/changes/`, or, in a planning surface, the `projects/<name>/changes/` whose seat or current
// batch names this session, else one section per project.
// With a `planning:` pointer in the project's `AGENTS.md`, it reads that project's folder in the surface
// found above or beside the project's checkout, whose `origin` is the pointer's url.
// It writes nothing and runs no process but `git rev-parse` and `git remote get-url origin`. Besides the
// index it reads the project's `AGENTS.md` (the `planning:` line), the seat and batch records, and the git
// folder's `chantier/board.json`, for the Chantier Web's key (the board's links in the Services section);
// what it reads there is drawn, never written anywhere. See README.md.
import { atom, read, update } from 'claude-code'
import type { EngineInterface as Engine, Register } from 'claude-code'

import type {
  ChantierBatch,
  ChantierIndex,
  ChantierPage,
  ChantierPast,
  ChantierGate,
  ChantierRow,
  ChantierServices,
  ChantierSheet,
} from '../types'

const PANE = 'chantier-pane'
const TITLE = 'Chantier Pane'
const COMMAND = 'chantier-pane'
const ROLE_SKILLS = ['chantier', 'chief-of-staff', 'site-manager', 'griller', 'researcher']
const WHO: Record<string, string> = { 'chief-of-staff': 'the Chief of Staff', 'site-manager': 'the Site Manager', griller: 'the Griller', researcher: 'the Researcher' }
const reloadLine = (role: string) => {
  const known = role in WHO
  return `You are ${known ? `${WHO[role]} in` : 'in'} a chantier session; after this compaction, run ${known ? 'your' : "your role's"} brief again (\`brief ${known ? role : '<role>'}\` through your skill's \`$CHANTIER\` command; the Foreman with \`--epoch <n>\`) and read the file it names whole; the floor, in that brief, holds.`
}
const SCHEMA = 3
const EVERY_MS = 15000
const SILENT_MINUTES = 40
const MAX_DOC_BYTES = 200 * 1024
const INDEX = 'STATUS.json'
const CHANGES = '.agents/changes'

/** One state of a batch's CRs, drawn as a section: its rows, or the batch's merged CRs. */
type Group = { name: string; title: string; rows: ChantierRow[]; merged: ChantierPast[] | null }

/** A planning folder: the project's own (no name), or one project of a planning surface. */
// `pinned`: the project's pointer names it exactly, so no seat or batch record chooses it.
type Base = { name: string | null; dir: string; pinned?: boolean }
type View = {
  dir: string
  name: string | null
  index: ChantierIndex | null
  mtime: number | null
  readAt: number | null
  note: string | null
  fatal: string | null
  missing: string | null
}
const newView = (b: Base): View => ({ dir: b.dir, name: b.name, index: null, mtime: null, readAt: null, note: null, fatal: null, missing: null })

// Change a tag when the shape of its value changes: it declines what an earlier
// version stored, which outlives a reload.
const site = atom({ plugin: 'chantier', key: 'site' } as const, { root: null, common: null, bases: [], error: null, unseated: null, sid: null }, { shape: 'site-6' })
const feed = atom({ plugin: 'chantier', key: 'feed' } as const, { views: [], note: null }, { shape: 'feed-2' })
const pages = atom({ plugin: 'chantier', key: 'pages' } as const, [], { shape: 'pages-1' })
const turned = atom({ plugin: 'chantier', key: 'turned' } as const, [], { shape: 'turned-1' })
// The chantier role skills this session loaded: a compaction of such a session gets the reload message, naming the last one loaded.
const roles = atom({ plugin: 'chantier', key: 'roles' } as const, [], { shape: 'roles-1' })
const checkedAt = atom({ plugin: 'chantier', key: 'checkedAt' } as const, null, { shape: 'checked-1' })
// The agents this session started with a `writes:` line (agent id -> where it may write and runs); it survives a reload.
const workers = atom({ plugin: 'chantier', key: 'workers' } as const, {}, { shape: 'workers-2' })

// ---- paths: plain strings, `/` everywhere, no Node ----

const slash = (p: string) => p.replace(/\\/g, '/')

const isDrive = (s: string) => /^[A-Za-z]:$/.test(s)

function clean(p: string): string {
  const parts: string[] = []
  for (const seg of slash(p).split('/')) {
    if (seg === '' || seg === '.') continue
    if (seg === '..') {
      if (parts.length > 0 && !(parts.length === 1 && isDrive(parts[0] ?? ''))) parts.pop()
      continue
    }
    parts.push(seg)
  }
  return (slash(p).startsWith('/') ? '/' : '') + parts.join('/')
}

const parentOf = (p: string) => clean(p + '/..')

const fold = (p: string) => (/^[A-Za-z]:/.test(p) ? p.toLowerCase() : p)

function isInside(root: string, p: string): boolean {
  const a = fold(clean(p))
  const r = fold(clean(root))
  return a === r || a.startsWith(r.endsWith('/') ? r : r + '/')
}

/** A Git Bash drive path (`/c`, `/c/Users/x`) in its drive form (`c:/`, `c:/Users/x`); any other path as it is. */
const fromGitBash = (p: string) => slash(p).replace(/^\/([A-Za-z])(?:\/(.*))?$/, (_m, d: string, rest?: string) => `${d}:/${rest ?? ''}`)

/** The guard's compare: `isInside`, with a Git Bash drive path read as its drive form when either side is in drive form. */
const guardInside = (folder: string, p: string) =>
  /^[A-Za-z]:/.test(slash(folder)) || /^[A-Za-z]:/.test(slash(p)) ? isInside(fromGitBash(folder), fromGitBash(p)) : isInside(folder, p)

/** `href` resolved from the folder `base`, the `#fragment` and `?query` dropped; null for a URL. */
function resolveFrom(base: string, href: string): string | null {
  if (/^[A-Za-z][A-Za-z0-9+.-]*:(?!\/[^/]|$)/.test(href) && !/^[A-Za-z]:[\\/]/.test(href)) return null
  let rel = (href.split('#')[0] ?? '').split('?')[0] ?? ''
  try {
    rel = decodeURI(rel)
  } catch {
    // keep it as written
  }
  if (rel === '') return null
  const abs = rel.startsWith('/') || rel.startsWith('\\') || /^[A-Za-z]:[\\/]/.test(rel)
  return clean(abs ? rel : base + '/' + rel)
}

const message = (err: unknown) =>
  String((err as { message?: unknown } | null)?.message ?? err)

// ---- small views of the data ----

function money(n: number | null | undefined): string {
  return n === null || n === undefined ? '-' : '$' + n.toFixed(2)
}

/** Minutes as `45 min`, `3 h 20 min` or `2 d 4 h`. */
function span(min: number): string {
  const m = Math.max(0, min)
  if (m < 60) return `${m} min`
  if (m < 1440) return `${Math.floor(m / 60)} h ${m % 60} min`
  return `${Math.floor(m / 1440)} d ${Math.floor((m % 1440) / 60)} h`
}

const COUNT_ORDER = ['merged', 'done', 'ready', 'working', 'blocked', 'queued', 'cancelled']

/** The batch's CRs per state, out of all its CRs: `18 CRs: 15 merged, 1 ready, 2 working`. */
function countsText(b: ChantierBatch): string {
  const counts = b.counts ?? {}
  const names = [...COUNT_ORDER.filter(k => k in counts), ...Object.keys(counts).filter(k => !COUNT_ORDER.includes(k)).sort()]
  const total = b.crs_total ?? names.reduce((n, k) => n + (counts[k] ?? 0), 0)
  return `${total} CRs: ${names.filter(k => (counts[k] ?? 0) > 0).map(k => `${counts[k]} ${k}`).join(', ') || 'none'}`
}

/** The batch's spend as `status` words it (`spent_text`): `unknown` until measured, never a false $0.00; `at least` while calls are not priced. */
function spentText(b: ChantierBatch): string {
  if (b.spent_usd === null) return (b.crs_total ?? b.crs.length) === 0 ? 'none yet' : 'unknown'
  return `${b.unpriced && Object.keys(b.unpriced).length > 0 ? 'at least ' : ''}${money(b.spent_usd)}`
}

/** The mean cost of the batch's merged CRs that have one; null when none is priced. */
function perMerged(b: ChantierBatch): number | null {
  const costs = (b.merged ?? []).flatMap(p => (p.cost_usd === null || p.cost_usd === undefined ? [] : [p.cost_usd]))
  return costs.length === 0 ? null : costs.reduce((a, c) => a + c, 0) / costs.length
}

/** The board's keys, read from the git folder's `chantier/board.json`; both null when it cannot be read or holds none. */
type BoardKeys = { key: string | null; readKey: string | null }

async function readBoardKeys($: Engine, common: string | null): Promise<BoardKeys> {
  if (common === null) return { key: null, readKey: null }
  const text = (v: unknown) => (typeof v === 'string' && v !== '' ? v : null)
  // `board.json`, or the `server.json` an older build wrote when it is the newer of the two (as the CLI
  // reads it); the other one when the first holds no key.
  const mtimeOf = async (name: string): Promise<number | null> => {
    try {
      return (await $.fs.stat(common + '/chantier/' + name)).mtimeMs
    } catch {
      return null
    }
  }
  const [fresh, older] = await Promise.all([mtimeOf('board.json'), mtimeOf('server.json')])
  const names = older !== null && (fresh === null || older > fresh) ? ['server.json', 'board.json'] : ['board.json', 'server.json']
  for (const name of names) {
    try {
      const d = (await readJson($, common + '/chantier/' + name)) as { key?: unknown; read_key?: unknown } | null
      const key = d === null ? null : text(d.key)
      if (d !== null && key !== null) return { key, readKey: text(d.read_key) }
    } catch {
      // try the next name
    }
  }
  return { key: null, readKey: null }
}

/** The Services fold's one-word states: the Board, and the watcher of the session `sid`. */
function servicesWords(s: ChantierServices, sid: string | null): { board: string; watcher: string } {
  const mine = sid !== null && s.watchers.includes(sid)
  return {
    board: (s.board ?? s.server ?? null) === null ? 'off' : 'running',
    watcher: mine ? 'running' : s.watchers.length > 0 ? 'other session' : 'off',
  }
}

function gauge(spent: number | null, budget: number | null): string {
  if (!budget || budget <= 0) return ''
  if (spent === null) return ''
  const full = Math.max(0, Math.min(10, Math.round((spent / budget) * 10)))
  return '█'.repeat(full) + '░'.repeat(10 - full)
}

const PRIORITIES = ['3-ready', 'inbox', 'P1', 'P2', 'P3', 'P4']
// Waits for the user: a blocked CR, a PR the user can merge, or findings the user accepts (a CR
// handed back with no PR, `order accept`). A PR in draft waits for what is under it, a CR ready
// locally has no PR yet: neither waits for the user, nor does a CR the user gave back.
const FINDINGS = 'findings ready'
const isWaiting = (r: ChantierRow) =>
  (r.state === 'blocked' && !r.blocked?.startsWith('returned:')) ||
  (r.state === 'ready' && (r.readiness === 'ready to merge' || r.readiness === FINDINGS))

// ---- the tables: Markdown, so a surface draws them as it draws a table in a reply ----

const cell = (s: string) => s.replace(/\\/g, '\\\\').replace(/\|/g, '\\|').replace(/\s+/g, ' ').trim()

const table = (head: string[], rows: string[][]) =>
  [head, head.map(() => '---'), ...rows].map(r => `| ${r.map(c => (c === '' ? '-' : c)).join(' | ')} |`).join('\n')

const prCell = (url: string | null) => (url === null ? '-' : `[#${url.split('/').pop()}](${url})`)

/** The label with its repeated word dropped ("blocked Blocked 2/3"), and a long silence. */
function stateCell(r: ChantierRow): string {
  const silent = r.silent_minutes !== null && r.silent_minutes > SILENT_MINUTES ? ` · silent ${r.silent_minutes} min` : ''
  return cell(r.label.replace(/(\p{L}+) \1/iu, '$1') + silent)
}

const fileUrl = (path: string) => 'file://' + (path.startsWith('/') ? '' : '/') + encodeURI(path).replace(/\(/g, '%28').replace(/\)/g, '%29')

function fromFileUrl(href: string): string {
  const path = decodeURI(href.replace(/^file:\/\//, ''))
  return clean(/^\/[A-Za-z]:/.test(path) ? path.slice(1) : path)
}

const dirLines = (t: string) => t.replace(/\r/g, '')

// ---- the files ----

// The planning pointer of a project's `AGENTS.md`: `- planning: <url>, projects/<name>`.
const POINTER = /^ *- planning: (\S+), projects\/([^/\s]+) *$/

/** A git url in its normal form: `host/path`, the host lowercased, no trailing `/` or `.git`. */
function normalUrl(url: string): string {
  const u = url.trim().replace(/\/$/, '').replace(/\.git$/, '')
  const web = /^[A-Za-z][A-Za-z0-9+.-]*:\/\/(?:[^@/]*@)?([^/:]+)(?::\d+)?\/(.*)$/.exec(u)
  if (web) return `${(web[1] as string).toLowerCase()}/${web[2] as string}`
  const scp = /^(?:[^@/]+@)?([^:/]+):\/?(.*)$/.exec(u)
  if (scp) return `${(scp[1] as string).toLowerCase()}/${scp[2] as string}`
  return u
}

type Found = { bases: Base[]; surface: string | null; error: string | null }

/** The checkouts that may hold the surface: the ancestors of `root`, nearest first (never the filesystem or a drive's root), then the other folders beside it. */
async function surfaceCandidates($: Engine, root: string): Promise<string[]> {
  const out: string[] = []
  const beside = parentOf(root)
  let up = beside
  while (up !== '' && up !== '/' && !isDrive(up)) {
    out.push(up)
    up = parentOf(up)
  }
  try {
    const entries: { name: string; kind: string }[] = await $.fs.list(beside === '' || isDrive(beside) ? beside + '/' : beside)
    for (const e of entries.filter(x => x.kind === 'dir').sort((a, b) => a.name.localeCompare(b.name))) {
      const dir = clean(beside + '/' + e.name)
      if (fold(dir) !== fold(root)) out.push(dir)
    }
  } catch {
    // no list of the folder beside: the ancestors alone
  }
  return out
}

/** With a pointer: the one checkout of the surface that holds `projects/<name>/changes` and whose origin is `url`. */
async function findSurface($: Engine, root: string, url: string, name: string): Promise<Found> {
  const want = normalUrl(url)
  const matches: string[] = []
  for (const s of await surfaceCandidates($, root)) {
    if (!(await $.fs.exists(`${s}/projects/${name}/changes`))) continue
    try {
      const o = await $.process.run(['git', 'remote', 'get-url', 'origin'], { cwd: s })
      if (o.exitCode === 0 && normalUrl(o.stdout) === want) matches.push(s)
    } catch {
      // a folder whose origin cannot be read is no match
    }
  }
  if (matches.length === 0)
    return {
      bases: [],
      surface: null,
      error: `This project plans in the surface at ${url} (projects/${name}); no checkout of it was found above or beside ${root}: clone it beside the project, or start the session in the surface.`,
    }
  if (matches.length > 1) return { bases: [], surface: null, error: `Several checkouts of the surface at ${url} hold projects/${name}: ${matches.join(', ')}.` }
  const s = matches[0] as string
  return { bases: [{ name, dir: `${s}/projects/${name}/changes`, pinned: true }], surface: s, error: null }
}

// The planning folders for `root`: the surface the project's `AGENTS.md` points to; else its own `.agents/changes/`, else a surface's `projects/<name>/changes/`.
async function findBases($: Engine, root: string): Promise<Found> {
  try {
    const agents = await $.fs.read(root + '/AGENTS.md')
    for (const line of agents.split(/\r?\n/)) {
      const m = POINTER.exec(line)
      if (m) return await findSurface($, root, m[1] as string, m[2] as string)
    }
  } catch {
    // no readable AGENTS.md: no pointer
  }
  const own = { name: null, dir: root + '/' + CHANGES }
  const alone = (bases: Base[]): Found => ({ bases, surface: null, error: null })
  if (await $.fs.exists(own.dir)) return alone([own])
  let entries: { name: string; kind: string }[] = []
  try {
    entries = await $.fs.list(root + '/projects')
  } catch {
    return alone([own])
  }
  const found: Base[] = []
  for (const e of entries.filter(x => x.kind === 'dir').sort((a, b) => a.name.localeCompare(b.name))) {
    const dir = `${root}/projects/${e.name}/changes`
    if (await $.fs.exists(dir)) found.push({ name: e.name, dir })
  }
  return alone(found.length > 0 ? found : [own])
}

// This session's id, read at opening and at Refresh and kept in the site atom (a plugin reload keeps it);
// a refusal is kept, to be said.
type Sid = { id: string | null; error: string | null }

async function readSessionId($: Engine): Promise<Sid> {
  try {
    return { id: String(await $.session.id()), error: null }
  } catch (err) {
    return { id: null, error: message(err) }
  }
}

// What a project's seat and batch record name, by file: read again only when the modification time changed.
const SEAT = 'seat.json'
const BATCH_RECORD = '4-batch/batch.json'
const SEAT_IDS = ['session', 'transcript']
const BATCH_IDS = ['foreman', 'foreman_transcript', 'chief_transcript']
const BATCH_LISTS = ['foreman_transcripts', 'chief_transcripts']
const named = new Map<string, { mtime: number; ids: string[] }>()

function idsIn(data: unknown, fields: string[], lists: string[]): string[] {
  if (data === null || typeof data !== 'object') return []
  const d = data as Record<string, unknown>
  const out: string[] = []
  for (const k of fields) if (typeof d[k] === 'string') out.push(d[k] as string)
  for (const k of lists) {
    const v = d[k]
    if (Array.isArray(v) && v.every(x => typeof x === 'string')) out.push(...(v as string[]))
  }
  return out
}

async function idsOf($: Engine, path: string, fields: string[], lists: string[], force: boolean): Promise<string[]> {
  let mtime: number
  try {
    mtime = (await $.fs.stat(path)).mtimeMs
  } catch {
    named.delete(path)
    return []
  }
  const known = named.get(path)
  if (!force && known && known.mtime === mtime) return known.ids
  let ids: string[] = []
  try {
    ids = idsIn(await readJson($, path), fields, lists)
  } catch {
    // a file that does not parse names nobody
  }
  named.set(path, { mtime, ids })
  return ids
}

/** On a surface, the projects whose seat or current batch names this session (all of them, with the line to say it, when none does). */
async function choose($: Engine, bases: Base[], sid: Sid | null, force: boolean): Promise<{ kept: Base[]; unseated: string | null }> {
  // A pinned base names its project through the pointer: kept as it is, no seat read.
  if (bases.every(b => b.name === null || b.pinned === true)) return { kept: bases, unseated: null }
  if (force) named.clear()
  const mine: Base[] = []
  const id = sid?.id ?? null
  if (id !== null) {
    for (const b of bases) {
      const ids = [
        ...(await idsOf($, b.dir + '/' + SEAT, SEAT_IDS, [], force)),
        ...(await idsOf($, b.dir + '/' + BATCH_RECORD, BATCH_IDS, BATCH_LISTS, force)),
      ]
      if (ids.includes(id)) mine.push(b)
    }
  }
  if (mine.length > 0) return { kept: mine, unseated: null }
  const err = sid?.error ?? null
  return {
    kept: bases,
    unseated: err === null ? 'No seat names this session: showing every project.' : `This session's id cannot be read (${err}): showing every project.`,
  }
}

// `common` is the git common dir `findRoot` found (where `chantier/board.json` is), null outside a repository.
type Site = { root: string | null; common: string | null; bases: Base[]; error: string | null; unseated: string | null; sid: Sid | null }

async function findRoot($: Engine): Promise<{ site: Site; kept: Base[] }> {
  const cwd = slash(await $.session.cwd())
  let out: { exitCode: number; stdout: string }
  try {
    out = await $.process.run(['git', 'rev-parse', '--path-format=absolute', '--git-common-dir'], { cwd })
  } catch (err) {
    return { site: { root: null, common: null, bases: [], error: `Cannot look for the main checkout: ${message(err)}`, unseated: null, sid: null }, kept: [] }
  }
  // Not a repository: the session's folder.
  const common = out.exitCode !== 0 ? null : clean(out.stdout.trim())
  const root = common === null ? clean(cwd) : parentOf(common)
  const found = await findBases($, root)
  if (found.error !== null) return { site: { root: null, common: null, bases: [], error: found.error, unseated: null, sid: null }, kept: [] }
  const bases = found.bases
  let siteRoot = root
  let siteCommon = common
  if (found.surface !== null) {
    siteRoot = found.surface
    try {
      const g = await $.process.run(['git', 'rev-parse', '--path-format=absolute', '--git-common-dir'], { cwd: found.surface })
      siteCommon = g.exitCode === 0 ? clean(g.stdout.trim()) : null
    } catch {
      siteCommon = null
    }
  }
  const sid = await readSessionId($) // also for a project's own folder: the Services section names this session's watcher
  const { kept, unseated } = await choose($, bases, sid, true)
  return { site: { root: siteRoot, common: siteCommon, bases, error: null, unseated, sid }, kept }
}

const isMissing = (err: unknown) => /ENOENT|ENOTDIR|no such file|not found|does not exist/i.test(message(err))

const schemaOf = (d: unknown): unknown => (d !== null && typeof d === 'object' ? (d as { schema?: unknown }).schema : undefined)

async function readJson($: Engine, path: string): Promise<unknown> {
  return JSON.parse(await $.fs.read(path))
}

const setView = ($: Engine, dir: string, patch: Partial<View>) =>
  update($, feed, f => ({ ...f, views: f.views.map((v: View) => (v.dir === dir ? { ...v, ...patch } : v)) }))

/** Reads a planning folder's index again only if its modification time changed, or always when `force`. */
async function checkIndex($: Engine, dir: string, force: boolean): Promise<void> {
  const path = dir + '/' + INDEX
  let mtime: number
  try {
    mtime = (await $.fs.stat(path)).mtimeMs
  } catch (err) {
    if (!isMissing(err)) {
      await setView($, dir, { note: `Cannot read ${path}: ${message(err)}`, missing: null })
      return
    }
    await setView($, dir, { index: null, mtime: null, missing: path, note: null, fatal: null })
    return
  }
  const before = (await read($, feed)).views.find((v: View) => v.dir === dir)
  if (!force && before && mtime === before.mtime && before.missing === null) return
  const now = await $.clock.now()
  let data: unknown
  try {
    data = await readJson($, path)
  } catch (err) {
    await setView($, dir, {
      mtime,
      missing: null,
      note: `${path} does not parse (${message(err)}): showing the last view.`,
    })
    return
  }
  if (schemaOf(data) !== SCHEMA) {
    await setView($, dir, {
      mtime,
      missing: null,
      note: null,
      index: null,
      fatal: `${path} has schema ${String(schemaOf(data))}; this board reads schema ${SCHEMA}.`,
    })
    return
  }
  await setView($, dir, { index: data as ChantierIndex, mtime, readAt: now, note: null, fatal: null, missing: null })
}

async function loadPage($: Engine, kind: ChantierPage['kind'], path: string): Promise<ChantierPage> {
  const page: ChantierPage = { kind, path, mtime: null, sheet: null, names: [], text: null, note: null }
  const st = await $.fs.stat(path)
  page.mtime = st.mtimeMs
  if (kind === 'cr') {
    try {
      const data = await readJson($, path)
      if (schemaOf(data) !== SCHEMA) page.note = `${path} has schema ${String(schemaOf(data))}; this board reads schema ${SCHEMA}.`
      else page.sheet = data as ChantierSheet
    } catch (err) {
      page.note = `${path} does not parse: ${message(err)}`
    }
  } else if (kind === 'items' || kind === 'dir') {
    const entries: { name: string; kind: string }[] = await $.fs.list(path)
    page.names = entries
      .map(e => e.name + (e.kind === 'dir' ? '/' : ''))
      .sort()
  } else {
    if (st.size > MAX_DOC_BYTES) {
      page.note = `${path} is over 200 KB: not shown.`
    } else {
      const text: string = await $.fs.read(path)
      // The engine hands back text, not bytes, so U+FFFD is the only sign of invalid UTF-8; a file that holds a real U+FFFD is misreported.
      if (text.includes('\uFFFD')) page.note = `${path} is not UTF-8: not shown.`
      else page.text = dirLines(text)
    }
  }
  return page
}

/** The top page, read again only if its modification time changed, or always when `force`. */
async function checkPage($: Engine, force: boolean): Promise<void> {
  const all = await read($, pages)
  const top = all[all.length - 1]
  if (!top) return
  let mtime: number
  try {
    mtime = (await $.fs.stat(top.path)).mtimeMs
  } catch (err) {
    await update($, pages, list => list.map((p, i) => (i === list.length - 1 ? { ...p, note: `${top.path}: ${message(err)}` } : p)))
    return
  }
  if (!force && mtime === top.mtime) return
  const fresh = await loadPage($, top.kind, top.path)
  await update($, pages, list => list.map((p, i) => (i === list.length - 1 && p.path === top.path ? fresh : p)))
}

/** The views of `kept`: one still kept keeps its state, a new one starts, a dropped one goes. */
const viewsOf = (kept: Base[], old: View[]): View[] => kept.map((b: Base) => old.find((v: View) => v.dir === b.dir) ?? newView(b))

/** At each periodic check: chooses again among all the projects (the session's id is not read again). Returns the kept projects, or null when the site holds one planning folder. */
async function rechoose($: Engine, where: Site): Promise<Base[] | null> {
  if (!where.bases.some(b => b.name !== null && b.pinned !== true)) return null
  // An id the atom does not hold (never read, or lost) is read again; a known one is not.
  const sid = where.sid ?? (await readSessionId($))
  const { kept, unseated } = await choose($, where.bases, sid, false)
  if (unseated !== where.unseated || sid !== where.sid) await update($, site, s => ({ ...s, unseated, sid }))
  const before = (await read($, feed)).views.map((v: View) => v.dir).join('\n')
  if (before !== kept.map(b => b.dir).join('\n')) await update($, feed, f => ({ ...f, views: viewsOf(kept, f.views) }))
  return kept
}

let timer: { cancel: () => void } | null = null

async function check($: Engine, opts: { force?: boolean } = {}): Promise<void> {
  const force = opts.force === true
  try {
    const where = await read($, site)
    if (where.root === null) return
    const kept = force ? null : await rechoose($, where)
    for (const b of kept ?? (await read($, feed)).views) await checkIndex($, b.dir, force)
    await checkPage($, force)
  } catch (err) {
    await update($, feed, f => ({ ...f, note: `Could not check the files: ${message(err)}` }))
  }
  const now = await $.clock.now()
  await update($, checkedAt, () => now)
}

async function begin($: Engine): Promise<void> {
  const { site: where, kept } = await findRoot($)
  await update($, site, () => where)
  await update($, feed, f => ({ ...f, views: kept.map(newView) }))
  await update($, pages, () => [])
  if (timer === null) timer = $.clock.every(EVERY_MS, () => void check($))
  await check($)
}

/** A press of Refresh: looks for the planning folders again (a view still found keeps its state, a new folder gets one, a lost one drops), then checks at once, reading every file again. The pages, the folds and the timer stay. */
async function refresh($: Engine): Promise<void> {
  const { site: where, kept } = await findRoot($)
  await update($, site, () => where)
  await update($, feed, f => ({ ...f, views: viewsOf(kept, f.views) }))
  await check($, { force: true })
}

function end(): void {
  if (timer !== null) timer.cancel()
  timer = null
}

async function open($: Engine): Promise<boolean> {
  const placed = await $.ui.open({ id: PANE, title: TITLE })
  if (!placed.isPlaced) return false
  await begin($)
  return true
}

// ---- navigation, from the handlers ----

async function guarded($: Engine, work: () => Promise<void>): Promise<void> {
  try {
    await work()
  } catch (err) {
    await update($, feed, f => ({ ...f, note: message(err) }))
  }
}

async function push($: Engine, kind: ChantierPage['kind'], path: string): Promise<void> {
  const page = await loadPage($, kind, path)
  await update($, pages, list => [...list, page])
}

/** A CR's sheet from its folder, or the list of every entry of an inbox or backlog item. */
async function showCr($: Engine, dir: string): Promise<void> {
  const status = dir + '/STATUS.json'
  if (await $.fs.exists(status)) await push($, 'cr', status)
  else await push($, 'items', dir)
}

async function showPath($: Engine, path: string): Promise<void> {
  const st = await $.fs.stat(path)
  await push($, st.kind === 'dir' ? 'dir' : 'doc', path)
}

const back = ($: Engine) => update($, pages, list => list.slice(0, -1))

const flip = ($: Engine, key: string) =>
  update($, turned, list => (list.includes(key) ? list.filter(k => k !== key) : [...list, key]))

// ---- the drawing ----

function minutesSince(iso: string | null, now: number): number | null {
  if (!iso) return null
  const t = Date.parse(iso)
  return Number.isNaN(t) ? null : Math.round((now - t) / 60000)
}

// ---- the worker write guard ----

// An agent whose prompt holds a `writes: <absolute folder>; <absolute folder>` line starts in the
// first folder and may Write, Edit or NotebookEdit only inside the folders named. The hook knows no
// role and no card wording: it reads that one line. A Bash or PowerShell call of such an agent is
// judged too, when it holds a write form the guard can see with a target path (a redirection, tee,
// sed -i, cp, mv, rm, Set-Content...); git, gh, glab and the chantier CLI write by their nature and
// pass. A guard that cannot judge lets the call pass and says so in the board's note: a guard at
// fault must cost nothing. What it cannot see (an interpreter's inline code, a script) is left alone.
// A write inside the session's scratchpad, which the host names through `$.session.info()`, passes
// unless it makes or changes a script file (by extension): a script is CR work. A null device
// closing a command substitution passes too.

type Worker = { folders: string[]; cwd: string }

const isAbsolute = (p: string) => /^([A-Za-z]:)?[\\/]/.test(p)

// ---- the shell forms ----

type Seg = { words: string[]; redirs: string[]; raw: string }

/** A shell call cut into segments (at `;`, `|`, `&&`, `&`, a new line), each with its words and its redirection targets. Throws for a call it cannot cut. */
function splitShell(cmd: string): Seg[] {
  const segs: Seg[] = []
  let words: string[] = []
  let redirs: string[] = []
  let cur: string | null = null
  let start = 0
  let heredoc: string | null = null
  let i = 0
  const pushWord = () => {
    if (cur !== null) words.push(cur)
    cur = null
  }
  const endSeg = (at: number) => {
    pushWord()
    if (words.length > 0 || redirs.length > 0) segs.push({ words, redirs, raw: cmd.slice(start, at) })
    words = []
    redirs = []
    start = at + 1
  }
  const quoted = (q: string): string => {
    // cmd[i] is the opening quote; leaves i on the closing one
    let out = ''
    for (i++; i < cmd.length; i++) {
      const ch = cmd[i] as string
      if (ch === q) return out
      if (q === '"' && (ch === '`' || (ch === '\\' && cmd[i + 1] === '"')) && i + 1 < cmd.length) {
        out += cmd[i + 1] as string
        i++
        continue
      }
      out += ch
    }
    throw new Error('an unterminated quote')
  }
  while (i < cmd.length) {
    const ch = cmd[i] as string
    if (ch === "'" || ch === '"') {
      const hereString = cur === '@' && /^\r?\n/.test(cmd.slice(i + 1, i + 3))
      if (hereString) {
        const end = cmd.indexOf('\n' + ch + '@', i)
        if (end < 0) throw new Error('an unterminated here-string')
        i = end + 2
        cur = '(here-string)'
      } else {
        cur = (cur ?? '') + quoted(ch)
      }
    } else if (ch === '`' && i + 1 < cmd.length) {
      cur = (cur ?? '') + (cmd[i + 1] as string)
      i++
    } else if (ch === ' ' || ch === '\t') {
      pushWord()
    } else if (ch === '\n' || ch === '\r') {
      endSeg(i)
      if (ch === '\n' && heredoc !== null) {
        const delim: string = heredoc
        heredoc = null
        let at = i + 1
        for (;;) {
          if (at >= cmd.length) break
          const nl = cmd.indexOf('\n', at)
          const line = cmd.slice(at, nl < 0 ? cmd.length : nl).trim()
          at = nl < 0 ? cmd.length : nl + 1
          if (line === delim) break
        }
        i = at - 1
        start = at
      }
    } else if (ch === ';' || ch === '|') {
      endSeg(i)
    } else if (ch === '&' && cmd[i + 1] === '&') {
      endSeg(i)
      i++
      start = i + 1
    } else if (ch === '&' && cmd[i + 1] !== '>') {
      if (cur === null && words.length === 0) start = i + 1 // the call operator
      else endSeg(i)
    } else if (ch === '>' || ch === '&') {
      if (ch === '&') i++ // `&>`
      if (cur !== null && /^\d$/.test(cur)) cur = null // the file descriptor
      pushWord()
      i++
      if (cmd[i] === '>') i++
      if (cmd[i] === '&') {
        // `2>&1`: a duplicated descriptor, no file
        i++
        while (i < cmd.length && /[\d-]/.test(cmd[i] as string)) i++
        continue
      }
      if (cmd[i] === '|') i++
      while (cmd[i] === ' ' || cmd[i] === '\t') i++
      let target = ''
      while (i < cmd.length && !/[\s;|&<>]/.test(cmd[i] as string)) {
        const c = cmd[i] as string
        if (c === "'" || c === '"') {
          target += quoted(c)
          i++
        } else {
          target += c
          i++
        }
      }
      if (target === '') throw new Error('a redirection with no target')
      redirs.push(target)
      continue
    } else if (ch === '<') {
      pushWord()
      if (cmd[i + 1] === '<' && cmd[i + 2] === '<') {
        i += 2
      } else if (cmd[i + 1] === '<') {
        const m = /^<<-?\s*(['"]?)([A-Za-z0-9_.-]+)\1/.exec(cmd.slice(i))
        if (m !== null) {
          heredoc = m[2] as string
          i += m[0].length - 1
        }
      }
    } else {
      cur = (cur ?? '') + ch
    }
    i++
  }
  endSeg(cmd.length)
  return segs
}

const NULLS = /^(\$null|\/dev\/null|nul)$/i
const MOVERS = new Set(['cd', 'chdir', 'set-location', 'sl', 'pushd', 'popd'])
const EXEMPT = new Set(['git', 'gh', 'glab'])
const ALL_PATHS = new Set(['rm', 'del', 'erase', 'ri', 'remove-item', 'touch', 'mv', 'move', 'mi', 'move-item', 'truncate'])
const FIRST_PATH = new Set(['set-content', 'sc', 'add-content', 'ac', 'out-file', 'clear-content', 'new-item', 'ni', 'rename-item', 'rni', 'ren'])
const LAST_PATH = new Set(['cp', 'copy', 'cpi', 'copy-item'])
const VALUED = new Set(['-value', '-encoding', '-stream', '-filter', '-include', '-exclude', '-credential', '-itemtype', '-newname', '-name', '-width'])

/** The arguments of a command that are not flags, nor a flag's value; a comma list is cut. */
function plain(args: string[]): string[] {
  const found: string[] = []
  for (let k = 0; k < args.length; k++) {
    const x = args[k] as string
    if (x.startsWith('-') && x.length > 1) {
      if (VALUED.has(x.toLowerCase())) k++
      continue
    }
    found.push(...x.split(',').filter(p => p !== ''))
  }
  return found
}

/** The paths a segment writes, by the forms the guard knows; each is as written. */
function writtenBy(seg: Seg): string[] {
  const out = [...seg.redirs]
  let w = seg.words.slice()
  while (w.length > 0 && /^[A-Za-z_]\w*=/.test(w[0] as string)) w = w.slice(1)
  const name = (w[0] ?? '').replace(/\\/g, '/').split('/').pop()!.toLowerCase().replace(/\.exe$/, '')
  const args = w.slice(1)
  if (name === 'tee') out.push(...plain(args))
  else if (name === 'sed' || name === 'perl') {
    if (args.some(a => /^-[a-z]*i/.test(a) || a.startsWith('--in-place'))) {
      const hasScript = args.some(a => a === '-e' || a === '-f')
      const rest: string[] = []
      for (let k = 0; k < args.length; k++) {
        const a = args[k] as string
        if (a === '-e' || a === '-f') k++
        else if (!a.startsWith('-')) rest.push(a)
      }
      out.push(...(hasScript ? rest : rest.slice(1)))
    }
  } else if (ALL_PATHS.has(name)) out.push(...plain(args).filter(p => name !== 'truncate' || !/^[+<>/%-]?\d+$/.test(p)))
  else if (FIRST_PATH.has(name)) {
    const named = args.findIndex(a => /^-(literal)?path$|^-filepath$/i.test(a))
    const found = plain(args)
    const first = named >= 0 ? (args[named + 1] ?? '') : (found[0] ?? '')
    if (first !== '') out.push(first)
  } else if (LAST_PATH.has(name)) {
    const found = plain(args)
    const dest = args.findIndex(a => /^-destination$/i.test(a))
    const last = dest >= 0 ? (args[dest + 1] ?? '') : (found[found.length - 1] ?? '')
    if (last !== '') out.push(last)
  }
  return out
}

const SCRIPT = /\.(py|sh|ps1|js|mjs|cjs|ts|rb|pl|bat|cmd)$/i
const REMOVERS = new Set(['rm', 'del', 'erase', 'ri', 'remove-item'])
const MOVES = new Set(['mv', 'move', 'mi', 'move-item'])
const RENAMES = new Set(['rename-item', 'rni', 'ren'])

/**
 * What a delete, copy, move or rename does to names: the paths it only takes away (no script is made
 * there), and the script files it makes without writing their path (a rename's new name, a script
 * source copied or moved into a folder, told by a destination with no extension).
 */
function namesOf(name: string, args: string[], written: string[]): { taken: string[]; made: string[] } {
  if (REMOVERS.has(name)) return { taken: written, made: [] }
  const found = plain(args)
  const valueOf = (flag: RegExp) => {
    const at = args.findIndex(a => flag.test(a))
    return at >= 0 ? args[at + 1] : undefined
  }
  if (RENAMES.has(name)) {
    const source = written[0] ?? ''
    const next = valueOf(/^-newname$/i) ?? found[found.indexOf(source) + 1]
    if (next === undefined || /[$%]/.test(source) || source.startsWith('~')) return { taken: written, made: [] }
    return { taken: written, made: [slash(source).replace(/[^/]*$/, '') + next] }
  }
  if (!MOVES.has(name) && !LAST_PATH.has(name)) return { taken: [], made: [] }
  const dest = valueOf(/^-destination$/i) ?? found[found.length - 1] ?? ''
  const sources = found.filter(p => p !== dest)
  const taken = MOVES.has(name) ? sources : []
  const last = slash(dest).replace(/\/+$/, '').split('/').pop()!
  const folder = /[\\/]$/.test(dest) || sources.length > 1 || !/[^.]\.[A-Za-z0-9]+$/.test(last)
  if (!folder || NULLS.test(dest) || /[$%]/.test(dest) || dest.startsWith('~')) return { taken, made: [] }
  const into = slash(dest).replace(/\/+$/, '')
  const made = sources.map(p => slash(p).split('/').pop()!).filter(p => SCRIPT.test(p)).map(p => `${into}/${p}`)
  return { taken, made }
}

/** The one write the call may not make (a refusal), and the targets the guard could not read. A write in `scratch`, the session's scratchpad, passes but a script's (`script`). */
function judgeShell(command: string, cwd: string, folders: string[], scratch: string | null = null): { outside: string | null; script: boolean; unjudged: string[] } {
  let outside: string | null = null
  let script = false
  const unjudged: string[] = []
  let moved = false
  for (const seg of splitShell(command)) {
    let w = seg.words.slice()
    while (w.length > 0 && /^[A-Za-z_]\w*=/.test(w[0] as string)) w = w.slice(1)
    const name = (w[0] ?? '').replace(/\\/g, '/').split('/').pop()!.toLowerCase().replace(/\.exe$/, '')
    if (MOVERS.has(name)) moved = true
    if (EXEMPT.has(name) || /^\$(env:)?chantier$/i.test(w[0] ?? '') || (name === 'uv' && /chantier\.py/.test(seg.raw))) continue
    const targets = writtenBy(seg)
    const names = namesOf(name, w.slice(1), targets.slice(seg.redirs.length))
    const taken = new Set(names.taken)
    targets.push(...names.made)
    for (const m of seg.raw.matchAll(/\[(?:System\.)?IO\.File\]::(?:Write|AppendAll)\w*\s*\(\s*(?:(['"])([^'"]*)\1)?/gi)) {
      if (m[2] === undefined) unjudged.push('a [IO.File] write with a path it cannot read')
      else targets.push(m[2])
    }
    for (const raw of targets) {
      if (NULLS.test(raw.replace(/[)`]+$/, ''))) continue
      const path = slash(raw)
      if (/[$%]/.test(path) || path.startsWith('~')) unjudged.push(`${raw} holds a variable or ~`)
      else if (moved && !isAbsolute(path)) unjudged.push(`${raw} follows a change of folder`)
      else if (outside === null) {
        const abs = isAbsolute(path) ? path : cwd + '/' + path
        if (folders.some(f => guardInside(f, abs))) continue
        const scratched = scratch !== null && guardInside(scratch, abs)
        if (scratched && (!SCRIPT.test(path) || (taken.has(raw) && !seg.redirs.includes(raw)))) continue
        outside = path
        script = scratched
      }
    }
  }
  return { outside, script, unjudged }
}

/** The path field of a guarded tool's call (the arguments sit flat beside `tool`); null for any other tool. */
const pathField = (tool: unknown) =>
  tool === 'Write' || tool === 'Edit' ? 'file_path' : tool === 'NotebookEdit' ? 'notebook_path' : null

/** The folders of the first `writes:` line of a prompt: null for no line, a reason when it cannot be read. */
function writesOf(prompt: unknown): { folders: string[] } | { why: string } | null {
  if (typeof prompt !== 'string') return null
  const m = /^writes:(.*)$/m.exec(prompt)
  if (m === null) return null
  const folders = (m[1] ?? '').split(';').map(s => s.trim()).filter(s => s !== '')
  if (folders.length === 0) return { why: 'no folder named' }
  const relative = folders.find(f => !isAbsolute(f))
  if (relative !== undefined) return { why: `${relative} is not an absolute path` }
  return { folders }
}

/** The absolute folder of the first `worktree: <path> branch <branch>` line of a prompt (a CR Driver's); null for none. */
function worktreeOf(prompt: unknown): string | null {
  if (typeof prompt !== 'string') return null
  const m = /^\s*worktree:\s+(.+?)\s+branch\s/m.exec(prompt)
  const path = m?.[1]
  return path !== undefined && isAbsolute(path) ? path : null
}

/** The project's root a prompt's first line names (`..., in the project <root>.`); null when it cannot be read or is not absolute. */
function rootOf(prompt: unknown): string | null {
  if (typeof prompt !== 'string') return null
  const m = /, in the project (.+)\.\s*$/.exec(prompt.split('\n')[0] ?? '')
  const path = m?.[1]?.trim()
  return path !== undefined && isAbsolute(path) ? path : null
}

/** The board's note: the last one stands. It never throws. */
async function say($: Engine, text: string): Promise<void> {
  try {
    await update($, feed, f => ({ ...f, note: text }))
  } catch {
    // the guard must cost nothing
  }
}

export const register: Register = on => {
  // The record is made once the spawn resolves (a denied spawn leaves none). A resume is left
  // alone: the engine ignores a rewrite there, and the record made at the first start still holds.
  on('agent.spawn', async ($, e, next) => {
    let place: Worker | null = null
    let input = e
    let note: string | null = null
    try {
      if (e.resume === undefined) {
        const found = writesOf(e.prompt)
        if (found !== null && 'why' in found) note = `Write guard: could not read the writes: line of an agent's prompt (${found.why}); the agent started unguarded and unmoved.`
        else if (found !== null) {
          const first = found.folders[0] as string
          const tree = worktreeOf(e.prompt)
          let start: string | null = first
          if (tree !== null) {
            const root = rootOf(e.prompt)
            if (await $.fs.exists(tree)) start = tree
            else if (root !== null && (await $.fs.exists(root))) start = root
            else {
              start = null
              note = `Write guard: the worktree ${tree} does not exist and the project's root could not be read; the agent started guarded, in its parent's folder.`
            }
          }
          if (start !== null) {
            place = { folders: found.folders, cwd: slash(start) }
            input = { ...e, cwd: start }
          } else {
            place = { folders: found.folders, cwd: slash(typeof e.cwd === 'string' ? e.cwd : first) }
          }
        }
      }
    } catch (err) {
      place = null
      input = e
      note = `Write guard: could not read an agent's prompt (${message(err)}); the agent started unguarded and unmoved.`
    }
    if (note !== null) await say($, note)
    const result = await next(input)
    if (place !== null) {
      try {
        const id = (result as { agentId?: unknown } | null)?.agentId
        const worker = place
        if (typeof id === 'string') await update($, workers, (m: Record<string, Worker>) => ({ ...m, [id]: worker }))
      } catch (err) {
        await say($, `Write guard: could not record an agent (${message(err)}); it is unguarded.`)
      }
    }
    return result
  })

  on('tool.call', async ($, e, next) => {
    const id = e.agentId
    const tool = String(e.tool)
    let refusal: string | null = null
    let note: string | null = null
    try {
      const field = pathField(e.tool)
      const shell = e.tool === 'Bash' || e.tool === 'PowerShell'
      const known = (field !== null || shell) && typeof id === 'string' ? ((await read($, workers)) as Record<string, Worker>)[id] : undefined
      // The session's scratchpad, read at most once per call, and only when the call would be refused.
      let scratchRead = false
      let scratch: string | null = null
      const scratchpad = async (): Promise<string | null> => {
        if (!scratchRead) {
          scratchRead = true
          const dir = (await $.session.info()).scratchpadDir
          scratch = typeof dir === 'string' && dir !== '' ? slash(dir) : null
        }
        return scratch
      }
      const listed = (known: Worker) => (scratch === null ? known.folders : [...known.folders, scratch]).join('; ')
      const scriptRefusal = (path: string, known: Worker) =>
        `refused: ${path} is a script in the scratchpad, and a script is CR work; write it in a folder this agent may write in (${known.folders.join('; ')})`
      if (shell && known !== undefined) {
        const command = (e as Record<string, unknown>).command
        if (typeof command !== 'string' || command.trim() === '') {
          note = `Write guard: could not read the ${tool} call of agent ${String(id)} (no command); the call passed.`
        } else {
          let judged: ReturnType<typeof judgeShell> | null = null
          try {
            judged = judgeShell(command, known.cwd, known.folders)
          } catch (err) {
            note = `Write guard: could not read the ${tool} call of agent ${String(id)} (${message(err)}); the call passed.`
          }
          if (judged !== null && judged.outside !== null) {
            const dir = await scratchpad()
            if (dir !== null) judged = judgeShell(command, known.cwd, known.folders, dir)
          }
          if (judged !== null && judged.outside !== null) {
            refusal = judged.script
              ? scriptRefusal(judged.outside, known)
              : `refused: a shell write to ${judged.outside} is outside the folders this agent may write in (${listed(known)}); the shell follows the same rule as Write and Edit`
          } else if (judged !== null && judged.unjudged.length > 0) {
            note = `Write guard: could not judge the ${tool} call of agent ${String(id)} (${judged.unjudged.join('; ')}); the call passed.`
          }
        }
      } else if (field !== null && known !== undefined) {
        const raw = (e as Record<string, unknown>)[field]
        if (typeof raw !== 'string' || raw.trim() === '') {
          note = `Write guard: could not read the ${tool} call of agent ${String(id)} (no ${field}); the call passed.`
        } else {
          const path = slash(raw)
          const abs = isAbsolute(path) ? path : known.cwd + '/' + path
          if (!known.folders.some(f => guardInside(f, abs))) {
            const dir = await scratchpad()
            if (dir === null || !guardInside(dir, abs)) {
              refusal = `refused: ${path} is outside the folders this agent may write in (${listed(known)}); write there`
            } else if (SCRIPT.test(path)) {
              refusal = scriptRefusal(path, known)
            }
          }
        }
      }
    } catch (err) {
      refusal = null
      note = `Write guard: could not judge the ${tool} call of agent ${String(id)} (${message(err)}); the call passed.`
    }
    if (refusal !== null) return { deny: refusal }
    if (note !== null) await say($, note)
    return next(e)
  })

  // A skill load records a chantier role skill (the router, the Chief of Staff, the Site Manager, a Griller, a Researcher) for the
  // reload after a compaction and opens nothing: the pane opens on `/chantier-pane` only. The
  // prompt is returned unchanged.
  on('skill.prompt', async ($, e, next) => {
    const result = await next(e)
    const name = e.skill.split(':').pop() ?? ''
    // a Site Manager that calls the Chief of Staff's skill stays Site Manager: its role is kept
    if (ROLE_SKILLS.includes(name)) await update($, roles, list => (name === 'chief-of-staff' && list.includes('site-manager') ? list : [...list.filter(n => n !== name), name]))
    return result
  })

  // The automatic reload: after a compaction of the main loop (`/compact` or the threshold) of a
  // session that loaded a chantier role skill, one message carries the reload message into the
  // compacted conversation. A subagent's compaction and a plugin's are left alone; it never skips.
  on('session.compact', async ($, e, next) => {
    const result = await next(e)
    if (result.skip !== undefined || e.agentId !== undefined) return result
    if (e.trigger !== 'manual' && e.trigger !== 'auto') return result
    const list = await read($, roles)
    if (list.length === 0) return result
    const role = [...list].reverse().find(n => n !== 'chantier') ?? 'chantier'
    return { ...result, messages: [...result.messages, { role: 'user' as const, text: reloadLine(role), toolUses: [] }] }
  })

  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: COMMAND,
      description: 'Show or hide Chantier Pane',
      immediate: true,
    })
    return next(e)
  })

  // `immediate`: it also runs during a turn, so this hook assumes nothing of the turn's state.
  on('command.run', { command: COMMAND }, async $ => {
    const shown = (await $.ui.panes()).some((p: { id: string }) => p.id === PANE)
    if (shown) {
      end()
      await $.ui.close({ id: PANE })
      return { text: 'Chantier Pane closed.' }
    }
    const isPlaced = await open($)
    // No detection of the view: a Remote Control view is answered as the host is.
    return {
      text: isPlaced
        ? 'Chantier Pane opened on the machine running this session; a Remote Control view does not show it.'
        : 'The Chantier Pane could not be placed here.',
    }
  })

  // A closed pane runs nothing.
  on('ui.close', { id: PANE }, async ($, e, next) => {
    end()
    return next(e)
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text, Button, Link, Markdown } = $.ui.resolve(e)
    const where = await read($, site)
    const f = await read($, feed)
    const stack = await read($, pages)
    const open_ = await read($, turned)
    const checked = await read($, checkedAt)
    const now: number = await $.clock.now()

    const isOpen = (key: string, byDefault: boolean) => byDefault !== open_.includes(key)

    const Fold = (key: string, byDefault: boolean, label: string) => (
      <Button
        key={'fold-' + key}
        plain
        label={(isOpen(key, byDefault) ? '▾ ' : '▸ ') + label}
        onPress={() => void flip($, key)}
      />
    )

    // The Refresh button, at the top right of the pane: a row pushed to the right, `left` (the Back button) at its left.
    const Bar = (left: unknown = null) => (
      <Box key="bar" flexDirection="row" justifyContent={left === null ? 'flex-end' : 'space-between'}>
        {left}
        <Button key="refresh" label="Refresh" onPress={() => void guarded($, () => refresh($))} />
      </Box>
    )
    /** A view of one line of text, the button above it. */
    const Alone = (text: unknown, withLine = false) => (
      <Box flexDirection="column">
        {Bar()}
        {withLine && unseated}
        {text}
      </Box>
    )

    // The no-seat line: the board view only, never over a CR page.
    const unseated = where.unseated === null ? null : <Text key="unseated" dimColor>{where.unseated}</Text>
    if (where.error !== null) return Alone(<Text>{where.error}</Text>)
    if (where.root === null) return Alone(<Text dimColor>Looking for the chantier files...</Text>)
    const views: View[] = f.views
    if (views.length === 1) {
      const only = views[0] as View
      if (only.fatal !== null) return Alone(<Text>{only.fatal}</Text>, true)
      if (only.missing !== null) return Alone(<Text>{`No chantier status here: ${only.missing} not found.`}</Text>, true)
    }

    const root = where.root
    // The board's keys, read again at each drawing (a new key replaces both); only when a server runs.
    const keys: BoardKeys | null = views.some(v => v.index?.services?.board ?? v.index?.services?.server) ? await readBoardKeys($, where.common) : null
    const note = f.note === null ? null : <Text italic>{f.note}</Text>

    // The planning folder and the fold-key prefix of the project being drawn: set before each
    // project's section is built, which runs at once.
    let planning = root + '/' + CHANGES
    let scope = ''
    const crUrl = (dir: string) => fileUrl(clean(planning + '/' + dir))
    const crCell = (dir: string | null, id: string) => (dir === null ? `**${id}**` : `[${cell(id)}](${crUrl(dir)})`)

    /** A table of `file:` links, listed by `urls`; a press on one inside the checkout calls `onOpen`, one outside opens nothing. */
    const Linked = (key: string, text: string, urls: string[], onOpen: (path: string) => Promise<void>) => (
      <Markdown
        key={key}
        text={text}
        pressableLinks={urls}
        onLinkPress={link => {
          const path = fromFileUrl(link.href)
          if (isInside(root, path)) void guarded($, () => onOpen(path))
        }}
      />
    )

    /** A table whose CR links open the CR's sheet; a PR's link keeps the surface's own behaviour. */
    const Table = (key: string, head: string[], rows: string[][], dirs: (string | null)[]) =>
      Linked(key, table(head, rows), dirs.filter(d => d !== null).map(crUrl), dir => showCr($, dir))

    /** A document's name as a link opening it in the pane; plain text when it is outside the checkout. */
    const docCell = (label: string, path: string | null) =>
      path === null || !isInside(root, path) ? cell(label) : `[${cell(label)}](${fileUrl(path)})`

    const Files = (key: string, head: string[], rows: { label: string; path: string | null; more?: string[] }[]) =>
      Linked(
        key,
        table(head, rows.map(r => [docCell(r.label, r.path), ...(r.more ?? [])])),
        rows.flatMap(r => (r.path !== null && isInside(root, r.path) ? [fileUrl(r.path)] : [])),
        p => showPath($, p),
      )

    const CR_COLUMNS = ['CR', 'Subject', 'State', 'Step', 'PR', 'Long gate', 'Cost']
    const PAST_COLUMNS = ['CR', 'Subject', 'State', 'PR', 'Cost']

    /** The long gate's words, as `chantier status` and STATUS.md say them (built by the CLI). */
    const gateCell = (g: ChantierGate | undefined) => cell(g?.text ?? '-')

    const Crs = (key: string, rows: ChantierRow[]) =>
      Table(
        key,
        CR_COLUMNS,
        rows.map(r => [
          crCell(r.folder, r.cr),
          cell(r.title),
          stateCell(r),
          cell(r.phase ?? '-'),
          prCell(r.pr),
          gateCell(r.gate),
          money(r.cost_usd),
        ]),
        rows.map(r => r.folder),
      )

    const Pasts = (key: string, rows: ChantierPast[]) =>
      Table(
        key,
        PAST_COLUMNS,
        rows.map(p => [
          crCell(p.path === '' ? null : p.path, p.cr ?? p.path.split('/').pop() ?? p.path),
          cell(p.title),
          p.state ?? '-',
          prCell(p.pr),
          money(p.cost_usd),
        ]),
        rows.map(p => (p.path === '' ? null : p.path)),
      )

    /** A section: its fold, then what it holds while open. */
    const Section = (key: string, byDefault: boolean, label: string, body: () => unknown) => {
      const id = scope + key
      return (
        <Box key={'section-' + id} flexDirection="column" rowGap={1}>
          {Fold(id, byDefault, label)}
          {isOpen(id, byDefault) && body()}
        </Box>
      )
    }

    const Batch = (b: ChantierBatch) => {
      const noCr = b.state === 'paused' && b.crs_total === 0 // opened with no CR, none joined yet
      const spentWord = spentText(b)
      const spent = spentWord === 'unknown' ? 'spent unknown' : spentWord
      const budget = b.budget_usd === null ? '' : ` / $${+b.budget_usd.toFixed(2)}`
      const waiting = b.crs.filter(isWaiting)
      const rest = b.crs.filter(r => !isWaiting(r))
      const age = minutesSince(b.heartbeat, now)
      const isLive = b.state === 'running' && b.crs.some(r => r.state === 'working')
      const isSilent = isLive && age !== null && age > SILENT_MINUTES
      const key = scope + 'batch-' + b.folder
      const shown = b.state !== 'paused' // a paused batch is folded, its cost still on the title line
      const why = waiting.filter(r => r.blocked !== null)
      const spentAge = minutesSince(b.spent_at ?? null, now)
      // An index with the batch's `counts` or `merged` draws its CRs by state; an older one, as it did.
      const states = b.counts !== undefined || b.merged !== undefined
      const merged = b.merged ?? []
      const groups = ([
        { name: 'queued', title: 'Pending', rows: b.crs.filter(r => r.state === 'queued'), merged: null },
        { name: 'working', title: 'Working', rows: b.crs.filter(r => r.state !== 'queued' && r.state !== 'ready'), merged: null },
        { name: 'ready', title: 'Ready to merge', rows: b.crs.filter(r => r.state === 'ready' && r.readiness !== FINDINGS), merged: null },
        { name: 'findings', title: 'Findings ready', rows: b.crs.filter(r => r.state === 'ready' && r.readiness === FINDINGS), merged: null },
        { name: 'merged', title: 'Merged', rows: [], merged },
      ] as Group[])
        .map(g => ({ ...g, count: g.merged !== null ? g.merged.length : g.rows.length }))
        .filter(g => g.count > 0)
      const started = minutesSince(b.created ?? null, now)
      const mean = perMerged(b)
      // the `figures:` content of `status`, in its words and order (status/figures.py)
      const figures = [
        countsText(b),
        started === null ? null : `started ${span(started)} ago`,
        `spent ${spentWord}`,
        mean === null ? 'no merged CR priced yet' : `${money(mean)} per merged CR`,
      ]
        .filter(x => x !== null)
        .join('; ')
      const spentOld = b.spent_usd == null ? '' : spentAge === null ? ' · age unknown' : ` · ${spentAge} min old`
      // a folded batch says what it holds: its merged CRs (and those done with no PR) out of all it held
      const doneN = b.counts?.done ?? 0
      const held = !shown && !noCr && b.counts !== undefined ? ` · ${b.counts.merged ?? 0} merged${doneN > 0 ? `, ${doneN} done` : ''} of ${b.crs_total ?? 0}` : ''
      return Section(key, shown, `${b.batch}  ${spent}${budget}${noCr ? ' · paused, no CR yet' : ' ' + gauge(b.spent_usd, b.budget_usd)}${spentOld}${held}`, () => noCr ? (
        <Box flexDirection="column" paddingLeft={2}>
          <Text dimColor>No CR yet.</Text>
        </Box>
      ) : (
        <Box flexDirection="column" rowGap={1} paddingLeft={2}>
          {b.asks_unread > 0 && <Text>{`${b.asks_unread} unread ask${b.asks_unread === 1 ? '' : 's'}`}</Text>}
          {(b.slots || b.mode !== undefined) && (
            <Text>
              {[
                b.slots ? `Slots ${b.slots.taken}/${b.slots.total}, ${Math.max(0, b.slots.total - b.slots.taken)} free` : null,
                b.mode !== undefined ? (b.mode === 'stack' || b.mode === 'series' || b.mode === 'parallel' ? b.mode : 'unknown') : null,
              ]
                .filter(x => x !== null)
                .join(' · ')}
            </Text>
          )}
          {isSilent && <Text>{`Foreman silent for ${age} min`}</Text>}
          {Section(key + '-waiting', true, `Waiting for you (${waiting.length})`, () =>
            waiting.length === 0 ? <Text dimColor>Nothing waits for you.</Text> : Crs(key + '-waiting-table', waiting),
          )}
          {why.length > 0 &&
            Section(key + '-why', false, `Why (${why.length})`, () => (
              <Markdown key={key + '-why-text'} text={why.map(r => `- **${r.cr}:** ${r.blocked}`).join('\n')} />
            ))}
          {!states && Section(key + '-rest', true, `In progress (${rest.length})`, () =>
            rest.length === 0 ? <Text dimColor>No other live CR.</Text> : Crs(key + '-rest-table', rest),
          )}
          {states && <Text key={key + '-figures'}>{figures}</Text>}
          {states &&
            groups.map(g =>
              Section(key + '-' + g.name, true, `${g.title} (${g.count})`, () =>
                g.merged !== null ? Pasts(key + '-' + g.name + '-table', g.merged) : Crs(key + '-' + g.name + '-table', g.rows),
              ),
            )}
          {states && groups.length === 0 && <Text dimColor>No CR in this batch yet.</Text>}
        </Box>
      ))
    }

    /** The Services section (folded): the processes of this machine as the CLI saw them when it wrote the index, and the board's links. */
    const Services = (s: ChantierServices) => {
      const mine = where.sid?.id ?? null
      const w = servicesWords(s, mine)
      const ago = minutesSince(s.at, now)
      // The new keys, else the ones an older CLI wrote.
      const board = s.board ?? s.server ?? null
      const forge = s.forge ?? s.hub ?? null
      const plansync = s.plansync ?? s.writer ?? null
      const watcher = mine === null && s.watchers.length > 0 ? `running (this session's id cannot be read: ${s.watchers.join(', ')})` : w.watcher === 'running' ? 'running for this session' : w.watcher === 'other session' ? `running for another session (${s.watchers.join(', ')})` : 'not running'
      const links: { name: string; href: string }[] = []
      if (board !== null) {
        const addresses = [board.url, ...(board.local_url ? [board.local_url] : [])]
        const withKey = (a: string, k: string | null) => (k === null ? a : `${a}?k=${k}`)
        for (const a of addresses) {
          const here = a === board.url ? '' : ' on this machine'
          links.push({ name: `Private link${here} (reads and acts)`, href: withKey(a, keys?.key ?? null) })
        }
        if (keys?.readKey) {
          for (const a of addresses) {
            const here = a === board.url ? '' : ' on this machine'
            links.push({ name: `Read-only link${here}`, href: withKey(a, keys.readKey) })
          }
        }
      }
      return Section('services', false, `Services (Board ${w.board}, watcher ${w.watcher})`, () => (
        <Box flexDirection="column" paddingLeft={2}>
          <Text dimColor>{`As of ${ago === null ? 'an unknown time' : `${span(ago)} ago`} (the CLI's snapshot when it wrote this index).`}</Text>
          <Text>
            {board === null
              ? 'Board: not running'
              : `Board: running, PID ${board.pid}, chantier ${board.version}${board.build_note ? `, ${board.build_note}` : ''}, ${board.url}`}
          </Text>
          <Text>{forge === null ? 'Forge reader: not running' : `Forge reader: running, PID ${forge.pid}, chantier ${forge.version}${forge.idle ? ', idle' : ''}`}</Text>
          <Text>
            {plansync === null ? 'Planning sync: not running' : `Planning sync: ${plansync.state ?? 'running'}, PID ${plansync.pid}${plansync.text ? `, ${plansync.text}` : ''}`}
          </Text>
          <Text>{`Watcher: ${watcher}`}</Text>
          {board !== null && keys !== null && keys.key === null && <Text dimColor>No key could be read from the git folder's chantier/board.json: the links carry none.</Text>}
          {links.map(l => (
            <Box key={'link-' + l.name} flexDirection="row">
              <Text>{l.name + ': '}</Text>
              <Link href={l.href} label={l.href} />
            </Box>
          ))}
        </Box>
      ))
    }

    const back_ = Bar(<Button key="back" label="< Back" onPress={() => void back($)} />)

    // ---- a page above the board ----
    const top = stack[stack.length - 1]
    if (top !== undefined) {
      const base = parentOf(top.path)
      if (top.kind === 'cr' && top.sheet !== null) {
        const s = top.sheet
        return (
          <Box flexDirection="column">
            {back_}
            {note}
            <Text bold>{`${s.cr} ${s.title}`}</Text>
            <Text>{`${s.label}  ${money(s.cost_usd)}`}</Text>
            {s.phase != null && <Text>{`Step: ${s.phase}`}</Text>}
            <Text>{`Long gate: ${s.gate?.text ?? '-'}`}</Text>
            {s.steps.length === 0 ? (
              <Text dimColor>No step yet.</Text>
            ) : (
              <Markdown
                key="steps"
                text={table(['Step', 'Done', 'Verdict'], s.steps.map(x => [cell(x.name), x.done ? 'yes' : 'no', cell(x.verdict ?? '-')]))}
              />
            )}
            <Text>{`Now: ${s.now}`}</Text>
            <Text>{`Next: ${s.next}`}</Text>
            {s.blocked !== null && <Text>{`Blocked: ${s.blocked}`}</Text>}
            {s.pr !== null && <Link href={s.pr.url} label={s.pr.number === null ? 'PR' : `PR #${s.pr.number}`} />}
            <Text bold>Documents</Text>
            {s.documents.length === 0 ? (
              <Text dimColor>No document yet.</Text>
            ) : (
              Files(
                'documents',
                ['Document', 'Kind'],
                s.documents.map(d => ({ label: d.name ?? d.kind, path: resolveFrom(base, d.path), more: [cell(d.kind)] })),
              )
            )}
          </Box>
        )
      }
      if (top.kind === 'items' || top.kind === 'dir') {
        return (
          <Box flexDirection="column">
            {back_}
            {note}
            <Text bold>{top.path.split('/').pop() ?? top.path}</Text>
            {top.names.length === 0 && <Text dimColor>No file here.</Text>}
            {top.names.length > 0 &&
              Files(
                'files',
                ['File'],
                top.names.map(n => ({ label: n, path: resolveFrom(top.path, n) })),
              )}
          </Box>
        )
      }
      if (top.kind === 'doc' && top.text !== null) {
        const links = [...top.text.matchAll(/\]\(([^)\s]+)\)/g)].map(m => m[1] ?? '').filter(h => h !== '' && resolveFrom(base, h) !== null)
        return (
          <Box flexDirection="column">
            {back_}
            {note}
            <Markdown
              key="doc"
              text={top.text}
              pressableLinks={links}
              onLinkPress={link => {
                const target = resolveFrom(base, link.href)
                if (target !== null && isInside(root, target)) void guarded($, () => showPath($, target))
              }}
            />
          </Box>
        )
      }
      return (
        <Box flexDirection="column">
          {back_}
          {note}
          <Text>{top.note ?? 'Nothing to show.'}</Text>
        </Box>
      )
    }

    // ---- the board: one project's planning folder ----
    const Board = (v: View) => {
    planning = v.dir
    scope = v.name === null ? '' : v.name + '|'
    const index = v.index
    if (v.fatal !== null) return <Text key={'view-' + v.dir}>{v.fatal}</Text>
    if (v.missing !== null) return <Text key={'view-' + v.dir}>{`No chantier status here: ${v.missing} not found.`}</Text>
    if (index === null) return <Text key={'view-' + v.dir} dimColor>Reading the status...</Text>
    const waitingCount = index.batches.reduce(
      (n, b) => n + b.crs.filter(isWaiting).length + b.asks_unread,
      0,
    )
    const age = checked === null ? null : Math.max(0, Math.round((now - checked) / 1000))
    const backlog = PRIORITIES.flatMap(pr => index.backlog.filter(r => r.priority === pr))
    const viewNote = v.note === null ? note : <Text italic>{v.note}</Text>
    return (
      <Box key={'view-' + v.dir} flexDirection="column" rowGap={1}>
        {v.name !== null && <Text bold>{v.name}</Text>}
        {typeof index.project_path === 'string' && index.project_path !== '' && (
          <Box flexDirection="column">
            <Text dimColor>{`Project  ${index.project_path}`}</Text>
            {typeof index.plan_path === 'string' && index.plan_path !== '' && (
              <Text dimColor>{`Plan  ${index.plan_path}`}</Text>
            )}
          </Box>
        )}
        <Text bold>
          {`${index.active_crs} live · ${waitingCount} waiting for you · ${age === null ? '' : `checked ${age}s ago, `}every ${EVERY_MS / 1000} s`}
        </Text>
        {viewNote}
        {index.batches.map(Batch)}
        {index.batches.length === 0 && <Text dimColor>No open batch.</Text>}
        {Section('backlog', false, `Backlog (${index.backlog.length}, ${index.backlog.filter(r => r.priority === '3-ready').length} ready)`, () =>
          Table(
            'backlog-table',
            ['Priority', 'Item', 'Title', 'Spec', 'Files'],
            backlog.map(r => [r.priority, crCell(r.path, r.item), cell(r.title), r.spec ?? '-', String(r.files)]),
            backlog.map(r => r.path),
          ),
        )}
        {Section('merged', false, `Merged (${index.merged.length} of ${index.merged_total})`, () =>
          Pasts('merged-table', index.merged),
        )}
        {Section('trashed', false, `Trashed (${index.trashed.length} of ${index.trashed_total})`, () =>
          Pasts('trashed-table', index.trashed),
        )}
        {index.services !== undefined && Services(index.services)}
      </Box>
    )
    }

    if (views.length === 0) return Alone(<Text dimColor>Reading the status...</Text>)
    return (
      <Box flexDirection="column" rowGap={1}>
        {Bar()}
        {unseated}
        {views.length === 1 ? Board(views[0] as View) : (
          <Box flexDirection="column" rowGap={2}>
            {views.map(Board)}
          </Box>
        )}
      </Box>
    )
  })
}
