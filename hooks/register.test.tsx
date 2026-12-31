// Tests of the Chantier Pane. Nothing sits beneath the plugin in a test: the hooks here
// stand for the engine, so the file system, the process and the session's folder are fakes.
import type { On } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'
import type { Engine } from 'claude-code/testing'

const ROOT = '/work/repo'
const INDEX = `${ROOT}/.agents/changes/STATUS.json`
const BATCH = '4-batch'
const CR_DIR = `${ROOT}/.agents/changes/4-batch/2-actives/01-first`

const PANE = {
  plugin: 'chantier',
  component: 'Pane',
  requestId: 'chantier-pane',
  props: {
    title: 'Chantier Pane',
    isFocused: false,
    bodyColumns: 40,
    placement: 'dock',
    scroll: { offset: 0, bodyRows: 20 },
    view: {},
  },
} as const

const row = (over = {}) => ({
  cr: 'CR-1',
  title: 'First change',
  state: 'working',
  severity: 'yellow',
  step: 'Round',
  label: '🟡 working Round 1/3',
  readiness: null,
  round: 1,
  branch: 'chantier/demo/cr-1',
  pr: null,
  cost_usd: 1.5,
  blocked: null,
  silent_minutes: 2,
  folder: '4-batch/2-actives/01-first',
  ...over,
})

const index = (over = {}) => ({
  schema: 3,
  updated: '2026-11-06T10:00:00Z',
  batches: [
    {
      batch: 'demo',
      folder: BATCH,
      state: 'running',
      spent_usd: 5.07,
      budget_usd: 20,
      asks_unread: 0,
      heartbeat: null,
      orders_pending: 0,
      crs: [row()],
    },
  ],
  active_crs: 1,
  backlog: [],
  merged: [],
  merged_total: 0,
  trashed: [],
  trashed_total: 0,
  ...over,
})

const sheet = (over = {}) => ({
  schema: 3,
  cr: 'CR-1',
  title: 'First change',
  label: '🟡 working Round 1/3',
  readiness: null,
  cost_usd: 1.5,
  now: 'A coder is working.',
  next: 'The long gate.',
  blocked: null,
  pr: null,
  steps: [
    { name: 'Round 1', done: true, verdict: '', note: 'a note' },
    { name: 'Round 1', done: true, verdict: '', note: 'again' },
    { name: 'Shipped', done: false, verdict: '', note: '' },
  ],
  documents: [
    { kind: 'intent', path: '01-intent.md' },
    { kind: 'escape', path: '../../../../../../outside.md' },
  ],
  ...over,
})

/** The engine spells a path as the host does (C:\work\repo on Windows): the fakes compare without the drive. */
const n = (p: string) => p.replace(/\\/g, '/').replace(/^[A-Za-z]:/, '')

/** A file system, a process and a session folder, as the engine would answer them. */
function world(on: On, cwd = ROOT) {
  const files = new Map<string, { text: string; mtime: number }>()
  const dirs = new Map<string, string[]>()
  const calls = { stat: [] as string[], read: [] as string[], run: [] as any[], register: [] as any[], open: 0, close: 0 }
  let gitStdout = `${ROOT}/.git\n`
  let gitExit = 0
  let gitDeny: string | null = null
  // Per folder (the `cwd` of the call): the common dir a `rev-parse` answers, and the answer of `remote get-url origin`.
  const commons = new Map<string, string>()
  const origins = new Map<string, { stdout: string; exitCode: number }>()
  let sessionId = 'sess-1'
  let idDeny: string | null = null
  let isOpen = false
  let mtime = 1
  const put = (path: string, value: unknown) =>
    files.set(n(path), { text: typeof value === 'string' ? value : JSON.stringify(value), mtime: ++mtime })

  on('skill.prompt', (_, e) => ({ text: e.text }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('session.cwd', () => ({ value: cwd }))
  on('session.id', () => (idDeny !== null ? { deny: idDeny } : { value: sessionId }))
  on('process.run', (_, e) => {
    calls.run.push({ argv: e.argv, cwd: n(String(e.init?.cwd)) })
    if (gitDeny !== null) return { deny: gitDeny }
    const at = n(String(e.init?.cwd))
    const reply = (stdout: string, exitCode: number) => ({ value: { exitCode, stdout, stderr: '', isStdoutTruncated: false, isStderrTruncated: false } })
    if (e.argv[1] === 'remote') {
      const o = origins.get(at)
      return o ? reply(o.stdout, o.exitCode) : reply('', 2)
    }
    const common = commons.get(at)
    return common !== undefined ? reply(common, 0) : reply(gitStdout, gitExit)
  })
  on('fs.stat', (_, e) => {
    calls.stat.push(n(e.path))
    const f = files.get(n(e.path))
    if (f) return { value: { kind: 'file', size: f.text.length, mtimeMs: f.mtime, isLink: false } }
    if (dirs.has(n(e.path))) return { value: { kind: 'dir', size: 0, mtimeMs: 1, isLink: false } }
    return { deny: `ENOENT: no such file or directory, stat '${e.path}'` }
  })
  on('fs.read', (_, e) => {
    calls.read.push(n(e.path))
    const f = files.get(n(e.path))
    return f ? { value: f.text } : { deny: `ENOENT: ${e.path}` }
  })
  on('fs.exists', (_, e) => ({ value: files.has(n(e.path)) || dirs.has(n(e.path)) }))
  on('fs.list', (_, e) => ({
    value: (dirs.get(n(e.path)) ?? []).map(name => ({
      name,
      kind: dirs.has(n(e.path) + '/' + name) ? 'dir' : 'file',
      size: 1,
      mtimeMs: 1,
      isLink: false,
    })),
  }))
  on('command.register', (_, e) => {
    calls.register.push(e)
    return { value: { command: 'chantier-pane' } }
  })
  on('ui.open', () => {
    calls.open += 1
    isOpen = true
    return { value: { isPlaced: true } }
  })
  on('ui.close', () => {
    calls.close += 1
    isOpen = false
    return { value: undefined }
  })
  on('ui.panes', () => ({ value: isOpen ? [{ id: 'chantier-pane', title: 'Chantier Pane', isShown: true, isFocused: false, isPlaced: true }] : [] }))

  return {
    calls,
    put,
    dirs,
    git: (stdout: string, exitCode = 0) => {
      gitStdout = stdout
      gitExit = exitCode
    },
    common: (cwd: string, stdout: string) => {
      commons.set(n(cwd), stdout)
    },
    origin: (cwd: string, stdout: string, exitCode = 0) => {
      origins.set(n(cwd), { stdout, exitCode })
    },
    refuseGit: (reason: string) => {
      gitDeny = reason
    },
    setId: (id: string) => {
      sessionId = id
    },
    refuseId: (reason: string) => {
      idDeny = reason
    },
  }
}

const runBoard = ($: Engine) =>
  $.command.run({ command: 'chantier-pane', args: '', origin: { kind: 'plugin', name: 'test' }, presentation: { isFullscreen: false, columns: 80 } })
// Opens the pane with `/chantier-pane` (a shown pane is closed, then opened again), the only way it opens.
const openBoard = async ($: Engine) => {
  if ((await runBoard($)).text === 'Chantier Pane closed.') await runBoard($)
}
const board = ($: Engine) => $.ui.mount({ ...PANE, surface: 'terminal' })
const words = async (ui: any) =>
  [
    ...(await ui.findAll({ type: 'Text' })).map((t: any) => t.text),
    ...(await ui.findAll({ type: 'Button' })).map((b: any) => b.props.label),
    ...(await ui.findAll({ type: 'Markdown' })).map((m: any) => m.props.text),
  ].join('\n')

for (const name of ['chantier', 'chantier:chief-of-staff', 'chantier:site-manager', 'chantier:griller', 'chantier:researcher', 'chantier:status', 'another']) {
  test(`loading the ${name} skill opens no pane and returns its prompt unchanged`, async ($, on) => {
    mock.clock(on)
    const w = world(on)
    w.put(INDEX, index())

    const out = await $.skill.prompt({ skill: name, text: 'THE PROMPT' })
    expect(out.text).toBe('THE PROMPT')
    expect(w.calls.open).toBe(0)
  })
}

test('/chantier-pane opens the pane, then closes it', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index())
  const run = () => $.command.run({ command: 'chantier-pane', args: '', origin: { kind: 'plugin', name: 'test' }, presentation: { isFullscreen: false, columns: 80 } })

  expect((await run()).text).toBe(
    'Chantier Pane opened on the machine running this session; a Remote Control view does not show it.',
  )
  expect(w.calls.open).toBe(1)
  expect((await run()).text).toBe('Chantier Pane closed.')
  expect(w.calls.close).toBe(1)
})

test('the command is registered immediate, to run during a turn', async ($, on) => {
  mock.clock(on)
  const w = world(on)

  await $.session.start({ source: 'startup', cwd: ROOT } as any)
  expect(w.calls.register).toHaveLength(1)
  expect(w.calls.register[0].immediate).toBe(true)
  // the pane is `/chantier-pane`, titled "Chantier Pane"; the older command is not registered
  expect(w.calls.register[0].name).toBe('chantier-pane')
  expect(w.calls.register.map((r: any) => r.name)).not.toContain('chantier-board')
  expect(JSON.stringify(w.calls.register)).not.toContain('CR board')
})

test('a session in a worktree reads the main checkout', async ($, on) => {
  mock.clock(on)
  const w = world(on, '/work/repo.worktrees/cr-1')
  w.git(`${ROOT}/.git\n`)
  w.put(INDEX, index())

  await openBoard($)
  expect(w.calls.run[0].cwd).toBe('/work/repo.worktrees/cr-1')
  expect(w.calls.stat[0]).toBe(INDEX)
})

test('outside a git repository the session folder is the root', async ($, on) => {
  mock.clock(on)
  const w = world(on, '/work/plain')
  w.git('', 128)
  w.put('/work/plain/.agents/changes/STATUS.json', index())

  await openBoard($)
  expect(w.calls.stat[0]).toBe('/work/plain/.agents/changes/STATUS.json')
})

test('a planning surface shows one section per project, each read from its own folder', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.dirs.set(`${ROOT}/projects`, ['demo', 'other'])
  for (const name of ['demo', 'other']) {
    w.dirs.set(`${ROOT}/projects/${name}`, ['changes'])
    w.dirs.set(`${ROOT}/projects/${name}/changes`, [])
  }
  w.put(`${ROOT}/projects/demo/changes/STATUS.json`, index())
  w.put(`${ROOT}/projects/other/changes/STATUS.json`, index({ active_crs: 4 }))

  await openBoard($)
  expect(w.calls.stat).toContain(`${ROOT}/projects/demo/changes/STATUS.json`)
  expect(w.calls.stat).toContain(`${ROOT}/projects/other/changes/STATUS.json`)
  const ui = await board($)
  const text = await words(ui)
  expect(text).toContain('demo')
  expect(text).toContain('other')
  expect(text).toContain('1 live')
  expect(text).toContain('4 live')
  expect(text).toContain(NO_SEAT)
  const links = (await ui.findAll({ type: 'Markdown' })).map((m: any) => m.props.text).join('\n')
  expect(links).toContain(`${ROOT}/projects/demo/changes/4-batch/2-actives/01-first`)
  await ui.unmount()
})
const NO_SEAT = 'No seat names this session: showing every project.'

/** A surface of `demo` and `other`, each with a STATUS.json of its own (1 and 4 live). */
function surface(w: ReturnType<typeof world>) {
  w.dirs.set(`${ROOT}/projects`, ['demo', 'other'])
  for (const name of ['demo', 'other']) {
    w.dirs.set(`${ROOT}/projects/${name}`, ['changes'])
    w.dirs.set(`${ROOT}/projects/${name}/changes`, [])
  }
  w.put(`${ROOT}/projects/demo/changes/STATUS.json`, index())
  w.put(`${ROOT}/projects/other/changes/STATUS.json`, index({ active_crs: 4 }))
}
const SEAT_OF = (name: string) => `${ROOT}/projects/${name}/changes/seat.json`
const BATCH_OF = (name: string) => `${ROOT}/projects/${name}/changes/4-batch/batch.json`

const MATCHES: [string, string, object][] = [
  ['seat session', 'seat', { session: 'sess-1' }],
  ['seat transcript', 'seat', { transcript: 'sess-1' }],
  ['batch foreman', 'batch', { foreman: 'sess-1' }],
  ['batch foreman_transcript', 'batch', { foreman_transcript: 'sess-1' }],
  ['batch foreman_transcripts', 'batch', { foreman_transcripts: ['x', 'sess-1'] }],
  ['batch chief_transcript', 'batch', { chief_transcript: 'sess-1' }],
  ['batch chief_transcripts', 'batch', { chief_transcripts: ['sess-1'] }],
]
for (const [name, file, body] of MATCHES) {
  test(`the session id in ${name} keeps only that project, with no line`, async ($, on) => {
  mock.clock(on)
  const w = world(on)
  surface(w)
  w.put((file === 'seat' ? SEAT_OF : BATCH_OF)('demo'), body)
  w.put(SEAT_OF('other'), { session: 'someone-else' })
  w.put(BATCH_OF('other'), { foreman: 'someone-else' })

  await openBoard($)
  const ui = await board($)
  const text = await words(ui)
  expect(text).toContain('1 live')
  expect(text).not.toContain('4 live')
  expect(text).not.toContain('No seat names')
  expect(w.calls.stat).not.toContain(`${ROOT}/projects/other/changes/STATUS.json`)
  await ui.unmount()
  })
}

test('two projects that name the session are both drawn, with no line', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  surface(w)
  w.put(SEAT_OF('demo'), { session: 'sess-1' })
  w.put(BATCH_OF('other'), { chief_transcripts: ['sess-1'] })

  await openBoard($)
  const ui = await board($)
  const text = await words(ui)
  expect(text).toContain('1 live')
  expect(text).toContain('4 live')
  expect(text).not.toContain('No seat names')
  await ui.unmount()
})

test('a session id that cannot be read shows every project, with the error', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  surface(w)
  w.put(SEAT_OF('demo'), { session: 'sess-1' })
  w.refuseId('session.id is not allowed here')

  await openBoard($)
  const ui = await board($)
  const text = await words(ui)
  expect(text).toContain('4 live')
  expect(text).toContain("This session's id cannot be read (")
  expect(text).toContain('session.id is not allowed here')
  await ui.unmount()
})

test('a single project with no status and no match says it, in the one-line view', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.dirs.set(`${ROOT}/projects`, ['demo'])
  w.dirs.set(`${ROOT}/projects/demo`, ['changes'])
  w.dirs.set(`${ROOT}/projects/demo/changes`, [])

  await openBoard($)
  const ui = await board($)
  const text = await words(ui)
  expect(text).toContain('No chantier status here')
  expect(text).toContain(NO_SEAT)
  await ui.unmount()
})

test('a seat written after opening is followed by the next check, which reads no file that did not change', async ($, on) => {
  const clock = mock.clock(on)
  const w = world(on)
  surface(w)

  await openBoard($)
  let ui = await board($)
  expect(await words(ui)).toContain(NO_SEAT)
  await ui.unmount()

  await clock.advance(15000)
  const reads = w.calls.read.length
  await clock.advance(15000)
  expect(w.calls.read.length).toBe(reads)

  w.put(SEAT_OF('demo'), { session: 'sess-1' })
  await clock.advance(15000)
  ui = await board($)
  const text = await words(ui)
  expect(text).toContain('1 live')
  expect(text).not.toContain('4 live')
  expect(text).not.toContain('No seat names')
  await ui.unmount()
})

test('a periodic check keeps the seated project alone from the id held in the site atom, as after a plugin reload', async ($, on) => {
  const clock = mock.clock(on)
  const w = world(on)
  surface(w)
  w.put(SEAT_OF('demo'), { session: 'sess-1' })

  await openBoard($)
  // The id is held with the site, not in the module: a reload that resets the module loses nothing. Here
  // the session no longer answers, so a check that read it again would show every project.
  w.refuseId('session gone')
  await clock.advance(15000)
  await clock.advance(15000)
  const ui = await board($)
  const text = await words(ui)
  expect(text).toContain('1 live')
  expect(text).not.toContain('4 live')
  expect(text).not.toContain('No seat names')
  expect(text).not.toContain('cannot be read')
  await ui.unmount()
})

test('a session in the project itself reads no seat and draws no line', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index())

  await openBoard($)
  const ui = await board($)
  expect(await words(ui)).not.toContain('No seat names')
  expect(w.calls.stat.filter(p => p.endsWith('/seat.json') || p.endsWith('/batch.json'))).toEqual([])
  await ui.unmount()
})

test('a process that is refused is said in one line, with its error', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.refuseGit('process.run is not allowed here')

  await openBoard($)
  expect(w.calls.stat).toEqual([])
  const ui = await board($)
  expect(await words(ui)).toContain('Cannot look for the main checkout: ')
  expect(await words(ui)).toContain('process.run is not allowed here')
  await ui.unmount()
})

test('a file whose time did not change is not read again; one that changed is', async ($, on) => {
  const clock = mock.clock(on)
  const w = world(on)
  w.put(INDEX, index())

  await openBoard($)
  expect(w.calls.read.filter(p => p === INDEX).length).toBe(1)

  await clock.advance(15000)
  expect(w.calls.stat.filter(p => p === INDEX).length).toBe(2)
  expect(w.calls.read.filter(p => p === INDEX).length).toBe(1)

  w.put(INDEX, index({ active_crs: 7 }))
  await clock.advance(15000)
  expect(w.calls.read.filter(p => p === INDEX).length).toBe(2)
})

test('a closed pane runs no timer', async ($, on) => {
  const clock = mock.clock(on)
  const w = world(on)
  w.put(INDEX, index())
  await openBoard($)
  await $.command.run({ command: 'chantier-pane', args: '', origin: { kind: 'plugin', name: 'test' }, presentation: { isFullscreen: false, columns: 80 } })
  const before = w.calls.stat.length

  await clock.advance(120000)
  expect(w.calls.stat.length).toBe(before)
})

test('without an index the pane says so in one line', async ($, on) => {
  mock.clock(on)
  world(on)

  await openBoard($)
  const ui = await board($)
  expect(await words(ui)).toBe(`No chantier status here: ${INDEX} not found.\nRefresh`)
  await ui.unmount()
})

// ---- the Refresh button and the header's note of the period ----

const REFRESH = { key: 'refresh' }
const reads = (w: ReturnType<typeof world>, path: string) => w.calls.read.filter(p => p === path).length
const stats = (w: ReturnType<typeof world>, path: string) => w.calls.stat.filter(p => p === path).length

test('the header says when the last check ran and the period, not the age of the last change', async ($, on) => {
  const clock = mock.clock(on)
  const w = world(on)
  w.put(INDEX, index())
  await openBoard($)
  const ui = await board($)

  await clock.advance(45000)
  const shown = await words(ui)
  expect(shown).toContain('every 15 s')
  expect(shown).toContain('checked 0s ago')
  expect(shown).not.toMatch(/read \d+s ago/)
  await ui.unmount()
})

test('a press reads an unchanged file again and the age returns to 0', async ($, on) => {
  const clock = mock.clock(on)
  const w = world(on)
  w.put(INDEX, index())
  await openBoard($)
  const ui = await board($)
  expect(reads(w, INDEX)).toBe(1)

  await clock.advance(5000)
  await ui.press(REFRESH)
  expect(reads(w, INDEX)).toBe(2)
  expect(await words(ui)).toContain('checked 0s ago')
  await ui.unmount()
})

test('a press keeps the page shown and the folds, and reads the page again', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index())
  w.put(`${CR_DIR}/STATUS.json`, sheet())
  await openBoard($)
  const ui = await board($)
  await ui.press({ key: 'fold-backlog' })
  await ui.press({ key: REST, link: { href: `file://${CR_DIR}` } })
  expect(reads(w, `${CR_DIR}/STATUS.json`)).toBe(1)

  await ui.press(REFRESH)
  expect(await words(ui)).toContain('| Step | Done | Verdict |')
  expect(reads(w, `${CR_DIR}/STATUS.json`)).toBe(2)

  await ui.press({ key: 'back' })
  expect(await words(ui)).toContain('Waiting for you')
  expect(await label(ui, 'fold-backlog')).toContain('▾')
  await ui.unmount()
})

test('a press keeps a fold turned before it', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index())
  await openBoard($)
  const ui = await board($)
  await ui.press({ key: 'fold-backlog' })
  expect(await label(ui, 'fold-backlog')).toContain('▾')

  await ui.press(REFRESH)
  expect(await label(ui, 'fold-backlog')).toContain('▾')
  await ui.unmount()
})

test('a press finds a planning folder created after opening, without waiting for the timer', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  await openBoard($)
  const ui = await board($)
  expect(await words(ui)).toContain('No chantier status here')

  w.put(INDEX, index())
  await ui.press(REFRESH)
  expect(await words(ui)).toContain('1 live')
  await ui.unmount()
})

test('a press finds a project added to a surface after opening', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  await openBoard($)
  const ui = await board($)
  expect(await words(ui)).toContain('No chantier status here')

  w.dirs.set(`${ROOT}/projects`, ['demo'])
  w.dirs.set(`${ROOT}/projects/demo`, ['changes'])
  w.dirs.set(`${ROOT}/projects/demo/changes`, [])
  w.put(`${ROOT}/projects/demo/changes/STATUS.json`, index({ active_crs: 6 }))
  await ui.press(REFRESH)
  const shown = await words(ui)
  expect(shown).toContain('demo')
  expect(shown).toContain('6 live')
  await ui.unmount()
})

test('the Refresh button is on every view', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index())
  w.put(`${CR_DIR}/STATUS.json`, sheet({ documents: [{ kind: 'intent', path: '01-intent.md' }] }))
  w.put(`${CR_DIR}/01-intent.md`, '# Intent')
  const has = async (ui: any) => (await ui.findAll({ type: 'Button' })).filter((b: any) => b.props.label === 'Refresh').length

  await openBoard($)
  const ui = await board($)
  expect(await has(ui)).toBe(1)
  await ui.press({ key: REST, link: { href: `file://${CR_DIR}` } })
  expect(await has(ui)).toBe(1)
  await ui.press({ key: 'documents', link: { href: `file://${CR_DIR}/01-intent.md` } })
  expect(await has(ui)).toBe(1)
  await ui.unmount()
})

test('the Refresh button is on the one-line view', async ($, on) => {
  mock.clock(on)
  world(on)
  await openBoard($)
  const ui = await board($)
  expect(await words(ui)).toContain('No chantier status here')
  expect(await ui.find({ key: 'refresh' })).toBeDefined()
  await ui.unmount()
})

test('presses start no second timer', async ($, on) => {
  const clock = mock.clock(on)
  const w = world(on)
  w.put(INDEX, index())
  await openBoard($)
  const ui = await board($)
  for (let i = 0; i < 4; i++) await ui.press(REFRESH)

  const before = stats(w, INDEX)
  await clock.advance(15000)
  expect(stats(w, INDEX)).toBe(before + 1)
  await ui.unmount()
})

test('a file that does not parse keeps the last view; another schema is said alone', async ($, on) => {
  const clock = mock.clock(on)
  const w = world(on)
  w.put(INDEX, index())
  await openBoard($)
  const ui = await board($)
  expect(await words(ui)).toContain('First change')

  w.put(INDEX, '{ not json')
  await clock.advance(15000)
  const kept = await words(ui)
  expect(kept).toContain('does not parse')
  expect(kept).toContain('First change')

  w.put(INDEX, index({ schema: 4 }))
  await clock.advance(15000)
  const alone = await words(ui)
  expect(alone).toContain('schema 4')
  expect(alone).not.toContain('First change')
  await ui.unmount()
})

test('the board, a sheet and a document open and go back; a path leaving the checkout is plain text', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index({ merged: [], merged_total: 0 }))
  w.put(`${CR_DIR}/STATUS.json`, sheet())
  w.put(`${CR_DIR}/01-intent.md`, '# Intent\n\nSee [the spec](03-change-spec.md) and [site](https://example.com).')
  w.put(`${CR_DIR}/03-change-spec.md`, '# Spec')

  await openBoard($)
  const ui = await board($)
  expect(await words(ui)).toContain('Waiting for you')

  await ui.press({ key: REST, link: { href: `file://${CR_DIR}` } })
  const steps = await words(ui)
  expect(steps).toContain('| Step | Done | Verdict |')
  expect(steps).toContain('| Shipped | no | - |')
  expect(steps).not.toContain('a note')
  // The escaping document is plain text in its cell, the other one a link.
  const docs = await ui.find({ key: 'documents' })
  expect(docs?.props.pressableLinks).toEqual([`file://${CR_DIR}/01-intent.md`])
  expect(docs?.props.text).toContain(`[intent](file://${CR_DIR}/01-intent.md) | intent |`)
  expect(docs?.props.text).toContain('| escape | escape |')

  // A link out of the checkout opens nothing on the sheet.
  await ui.press({ key: 'documents', link: { href: 'file:///work/outside.md' } })
  expect(await ui.find({ key: 'documents' })).toBeDefined()

  await ui.press({ key: 'documents', link: { href: `file://${CR_DIR}/01-intent.md` } })
  const doc = await ui.find({ key: 'doc' })
  expect(doc?.props.pressableLinks).toEqual(['03-change-spec.md'])

  await ui.press({ key: 'back' })
  expect(await words(ui)).toContain('Documents')
  await ui.press({ key: 'back' })
  expect(await words(ui)).toContain('Waiting for you')
  await ui.unmount()
})

const REST = `batch-${BATCH}-rest-table`
const batch = (over = {}) => ({ ...index().batches[0]!, ...over })
const label = async (ui: any, key: string) => (await ui.find({ key }))?.props.label as string | undefined

const gate = (over = {}) => ({
  state: 'none',
  head: null,
  waiver: null,
  validated_by: null,
  follow_up: null,
  validates: [],
  text: '-',
  ...over,
})

test('the board has a Long gate column, and the sheet a Long gate line, in the CLI words', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  const covered = gate({ state: 'waived', validated_by: { cr: 'CR-2', pr: null }, text: 'waived → CR-2 (#12)' })
  const top = gate({ state: 'passed', head: 'abc1234', validates: ['CR-1'], text: 'passed abc1234; validates CR-1' })
  w.put(
    INDEX,
    index({ batches: [batch({ crs: [row({ gate: covered }), row({ cr: 'CR-2', title: 'Top change', gate: top })] })] }),
  )
  w.put(`${CR_DIR}/STATUS.json`, sheet({ gate: covered }))

  await openBoard($)
  const ui = await board($)
  const table = await words(ui)
  expect(table).toContain('| CR | Subject | State | Step | PR | Long gate | Cost |')
  expect(table).toContain('waived → CR-2 (#12)')
  expect(table).toContain('passed abc1234; validates CR-1')
  await ui.press({ key: REST, link: { href: `file://${CR_DIR}` } })
  expect(await words(ui)).toContain('Long gate: waived → CR-2 (#12)')
  await ui.unmount()
})

test('a paused batch is folded, with its cost on its title line', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index({ batches: [batch({ state: 'paused' })] }))

  await openBoard($)
  const ui = await board($)
  expect(await label(ui, `fold-batch-${BATCH}`)).toContain('$5.07')
  expect(await words(ui)).not.toContain('Waiting for you')
  await ui.press({ key: `fold-batch-${BATCH}` })
  expect(await words(ui)).toContain('Waiting for you')
  await ui.unmount()
})

for (const [total, empty] of [[0, true], [2, false]] as const) {
  test(`a paused batch with crs_total ${total} ${empty ? 'says' : 'does not say'} no CR yet on its title line`, async ($, on) => {
    mock.clock(on)
    const w = world(on)
    const spent = empty ? { spent_usd: null } : {}
    w.put(INDEX, index({ batches: [batch({ state: 'paused', crs_total: total, crs: [], ...spent })] }))
    await openBoard($)
    const ui = await board($)
    const title = (await label(ui, `fold-batch-${BATCH}`)) as string
    expect(title.includes('none yet')).toBe(empty)
    expect(title.includes('paused, no CR yet')).toBe(empty)
    await ui.press({ key: `fold-batch-${BATCH}` })
    expect(((await words(ui)) as string).includes('No CR yet.')).toBe(empty)
    await ui.unmount()
  })
}

test('a batch title line shows the spend age, says it is unknown, or shows none without a spend', async ($, on) => {
  mock.clock(on, { now: Date.parse('2026-11-06T10:00:00Z') })
  const w = world(on)
  const cases: [object, string[], string[]][] = [
    [{ spent_at: '2026-11-06T09:48:00Z' }, ['12 min old'], ['age unknown']],
    [{}, ['age unknown'], ['min old']],
    [{ spent_usd: null }, [], ['min old', 'age unknown']],
  ]
  for (const [over, has, hasNot] of cases) {
    w.put(INDEX, index({ batches: [batch({ state: 'paused', ...over })] }))
    await openBoard($)
    const ui = await board($)
    const title = (await label(ui, `fold-batch-${BATCH}`)) as string
    for (const x of has) expect(title).toContain(x)
    for (const x of hasNot) expect(title).not.toContain(x)
    await ui.unmount()
  }
})

test('a row draws its severity icon once, in the State column', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index())
  await openBoard($)
  const ui = await board($)
  const all = (await words(ui)) as string
  expect(all.split('🟡').length - 1).toBe(1)
  expect(all).toContain('| 🟡 working Round 1/3 |')
  await ui.unmount()
})

test('a row shows its step in the Step column, a dash with none, and an older file with no phase field', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  const crs = [row({ cr: 'CR-1', phase: 'coder r2' }), row({ cr: 'CR-2', phase: null }), row({ cr: 'CR-3' })]
  w.put(INDEX, index({ batches: [batch({ crs })] }))
  await openBoard($)
  const ui = await board($)
  const shown = (await words(ui)) as string
  expect(shown).toContain('| Step |')
  expect(shown).toContain('| 🟡 working Round 1/3 | coder r2 |')
  expect(shown.split('| 🟡 working Round 1/3 | - |').length - 1).toBe(2)
  await ui.unmount()
})

test('the board shows each label the CLI draws unchanged, one icon per state', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  const labels = [
    '⚪ queued',
    '🟠 queued, waits for CR-1 queued',
    '🟡 working Round 1/3',
    '🟠 blocked Waits 1/3',
    '🔴 blocked Question 1/3',
    '🟢 ready to merge Notify 1/3',
    '🟤 PR in draft, waits for CR-1',
    '🟤 PR in draft, CR-1 does not wait for it: order after CR-1 --add CR-2',
    '🟣 ready locally Notify 1/3',
    '✅ merged',
    '⚪ dropped',
  ]
  const crs = labels.map((label, i) => row({ cr: `CR-${i + 1}`, label, silent_minutes: null }))
  w.put(INDEX, index({ batches: [batch({ crs })] }))
  await openBoard($)
  const ui = await board($)
  const shown = (await words(ui)) as string
  for (const label of labels) expect(shown).toContain(`| ${label} |`)
  await ui.unmount()
})

test('a PR ready to merge or findings ready wait for the user: a draft or a CR ready locally does not', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  const ready = (readiness: string, label: string) => row({ state: 'ready', readiness, label })
  const shownWith = async (r: object) => {
    w.put(INDEX, index({ batches: [batch({ crs: [r] })] }))
    await openBoard($)
    const ui = await board($)
    const shown = (await words(ui)) as string
    await ui.unmount()
    return shown
  }
  expect(await shownWith(ready('ready to merge', '🟢 ready to merge Notify 1/3'))).toContain('Waiting for you (1)')
  expect(await shownWith(ready('PR in draft', '🟤 PR in draft, waits for CR-2'))).toContain('Waiting for you (0)')
  expect(await shownWith(ready('ready locally', '🟣 ready locally Notify 1/3'))).toContain('Waiting for you (0)')
  expect(await shownWith(ready('findings ready', '🔵 findings ready Notify 1/3'))).toContain('Waiting for you (1)')
  // a CR the user gave back is the steering session's to take
  const back = row({ state: 'blocked', label: '🟠 blocked Returned 1/3', blocked: 'returned: order O-3' })
  expect(await shownWith(back)).toContain('Waiting for you (0)')
  // an index with its counts draws the states: findings ready have their own group, never Ready to merge
  w.put(INDEX, index({ batches: [batch({ ...NEW, crs: [ready('findings ready', '🔵 findings ready')] })] }))
  await openBoard($)
  const ui = await board($)
  const grouped = (await words(ui)) as string
  await ui.unmount()
  expect(grouped).toContain('Findings ready (1)')
  expect(grouped).not.toContain('Ready to merge (')
})

test('Backlog, Merged and Trashed are folded and open when pressed', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  const past = (cr: string, state: string) => ({
    cr, title: `${cr} title`, state, batch: 'demo', pr: null, cost_usd: 2, when: '2026-11-01T10:00:00Z', path: `../archives/${cr}`,
  })
  w.put(
    INDEX,
    index({
      backlog: [
        { priority: 'P1', item: 'idea', title: 'An idea', path: '2-backlog/P1/idea', files: 2 },
        { priority: '3-ready', item: 'ready', title: 'A ready item', path: '3-ready/ready', files: 1 },
      ],
      merged: [past('CR-7', 'merged')],
      merged_total: 12,
      trashed: [past('CR-8', 'cancelled')],
      trashed_total: 3,
    }),
  )

  await openBoard($)
  const ui = await board($)
  expect(await label(ui, 'fold-backlog')).toContain('Backlog (2, 1 ready)')
  expect(await label(ui, 'fold-merged')).toContain('Merged (1 of 12)')
  expect(await label(ui, 'fold-trashed')).toContain('Trashed (1 of 3)')
  const closed = await words(ui)
  for (const hidden of ['CR-7 title', 'CR-8 title']) expect(closed).not.toContain(hidden)
  expect(await ui.find({ key: 'backlog-table' })).toBeUndefined()

  await ui.press({ key: 'fold-backlog' })
  expect((await ui.find({ key: 'backlog-table' }))?.props.text).toContain('| P1 |')
  expect((await ui.find({ key: 'backlog-table' }))?.props.text).toContain('| 3-ready |')

  await ui.press({ key: 'fold-merged' })
  await ui.press({ key: 'fold-trashed' })
  const open = await words(ui)
  expect(open).toContain('CR-7 title')
  expect(open).toContain('CR-8 title')
  await ui.press({ key: 'fold-merged' })
  expect(await words(ui)).not.toContain('CR-7 title')
  await ui.unmount()
})

test('a table holds no long text: why a CR is blocked is a fold of its own', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  const blocked = row({ state: 'blocked', label: '🔴 blocked Blocked 2/3', blocked: 'needs a restack' })
  w.put(INDEX, index({ batches: [batch({ crs: [blocked] })] }))
  await openBoard($)
  const ui = await board($)
  const shown = await words(ui)
  expect(shown).toContain('| 🔴 blocked 2/3 |')
  expect(shown).not.toContain('needs a restack')
  await ui.press({ key: `fold-batch-${BATCH}-why` })
  expect(await words(ui)).toContain('needs a restack')
  await ui.unmount()
})

test('a cell escapes backslash and pipe and folds whitespace; a link out of the checkout opens nothing on the board', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index({ batches: [batch({ crs: [row({ title: 'a|b\\c\n  d' })] })] }))
  await openBoard($)
  const ui = await board($)
  expect(await words(ui)).toContain('| a\\|b\\\\c d |')
  await ui.press({ key: REST, link: { href: 'file:///work/outside' } })
  expect(await words(ui)).toContain('Waiting for you')
  await ui.unmount()
})

test('a batch header shows its slots, and nothing when the index has none', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index({ batches: [batch({ slots: { taken: 2, total: 3 } })] }))
  await openBoard($)
  const ui = await board($)
  expect(await words(ui)).toContain('Slots 2/3, 1 free')
  await ui.unmount()

  w.put(INDEX, index({ batches: [batch()] }))
  await openBoard($)
  const old = await board($)
  expect(await words(old)).not.toContain('Slots')
  await old.unmount()
})

test('a batch header ends its slots line with the batch shape, and says unknown when it is null or odd', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  const slots = { taken: 0, total: 3 }
  for (const [mode, word] of [
    ['parallel', 'parallel'],
    ['series', 'series'],
    ['stack', 'stack'],
    [null, 'unknown'],
    ['weird', 'unknown'],
  ] as const) {
    w.put(INDEX, index({ batches: [batch({ slots, mode })] }))
    await openBoard($)
    const ui = await board($)
    expect(await words(ui)).toContain(`Slots 0/3, 3 free · ${word}`)
    await ui.unmount()
  }

  w.put(INDEX, index({ batches: [batch({ mode: 'stack' })] }))
  await openBoard($)
  const alone = await board($)
  expect(await words(alone)).toContain('stack')
  expect(await words(alone)).not.toContain('Slots')
  await alone.unmount()

  w.put(INDEX, index({ batches: [batch({ slots })] }))
  await openBoard($)
  const old = await board($)
  expect(await words(old)).toContain('Slots 0/3, 3 free')
  expect(await words(old)).not.toContain('free ·')
  await old.unmount()
})

test('a live batch whose Foreman is silent for long says so', async ($, on) => {
  mock.clock(on, { now: Date.parse('2026-11-06T10:00:00Z') })
  const w = world(on)
  w.put(INDEX, index({ batches: [batch({ heartbeat: '2026-11-06T09:10:00Z' })] }))
  await openBoard($)
  const ui = await board($)
  expect(await words(ui)).toContain('Foreman silent for 50 min')
  await ui.unmount()

  w.put(INDEX, index({ batches: [batch({ heartbeat: '2026-11-06T09:55:00Z' })] }))
  await openBoard($)
  const fresh = await board($)
  expect(await words(fresh)).not.toContain('Foreman silent')
  await fresh.unmount()
})

test('an item holding only a sub-folder lists it, and the folder lists its file, which opens', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  const dir = `${ROOT}/.agents/changes/2-backlog/P1/idea`
  w.put(INDEX, index({ backlog: [{ priority: 'P1', item: 'idea', title: 'An idea', path: '2-backlog/P1/idea', files: 1 }] }))
  w.put(`${dir}/intake/request.md`, '# Request')
  w.dirs.set(n(dir), ['intake'])
  w.dirs.set(n(`${dir}/intake`), ['request.md'])

  await openBoard($)
  const ui = await board($)
  await ui.press({ key: 'fold-backlog' })
  await ui.press({ key: 'backlog-table', link: { href: `file://${dir}` } })
  const top = await ui.find({ key: 'files' })
  expect(top?.props.pressableLinks).toEqual([`file://${dir}/intake`])
  expect(top?.props.text).toContain('intake/')
  await ui.press({ key: 'files', link: { href: `file://${dir}/intake` } })
  const inner = await ui.find({ key: 'files' })
  expect(inner?.props.text).toContain('request.md')
  await ui.press({ key: 'files', link: { href: `file://${dir}/intake/request.md` } })
  expect((await ui.find({ key: 'doc' }))?.props.text).toBe('# Request')
  await ui.unmount()
})

test('an inbox or backlog item opens as the list of every file it holds', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  const dir = `${ROOT}/.agents/changes/2-backlog/P1/idea`
  w.put(INDEX, index({ backlog: [{ priority: 'P1', item: 'idea', title: 'An idea', path: '2-backlog/P1/idea', files: 2 }] }))
  w.put(`${dir}/01-intent.md`, '# Intent')
  w.dirs.set(n(dir), ['01-intent.md', 'notes.txt', '02-more.md'])

  await openBoard($)
  const ui = await board($)
  await ui.press({ key: 'fold-backlog' })
  await ui.press({ key: 'backlog-table', link: { href: `file://${dir}` } })
  const files = await ui.find({ key: 'files' })
  expect(files?.props.text).toContain('| File |')
  expect(files?.props.pressableLinks).toEqual([`file://${dir}/01-intent.md`, `file://${dir}/02-more.md`, `file://${dir}/notes.txt`])
  expect(files?.props.text).toContain('notes.txt')
  await ui.press({ key: 'files', link: { href: `file://${dir}/01-intent.md` } })
  expect((await ui.find({ key: 'doc' }))?.props.text).toBe('# Intent')
  await ui.unmount()
})

test('a document over 200 KB or not UTF-8 is not shown, with one line', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index())
  w.put(
    `${CR_DIR}/STATUS.json`,
    sheet({ documents: [{ kind: 'big', path: 'big.md' }, { kind: 'bin', path: 'bin.md' }] }),
  )
  w.put(`${CR_DIR}/big.md`, 'a'.repeat(200 * 1024 + 1))
  w.put(`${CR_DIR}/bin.md`, 'caf\uFFFD')

  await openBoard($)
  const ui = await board($)
  await ui.press({ key: REST, link: { href: `file://${CR_DIR}` } })
  await ui.press({ key: 'documents', link: { href: `file://${CR_DIR}/big.md` } })
  expect(await words(ui)).toContain(`${CR_DIR}/big.md is over 200 KB: not shown.`)
  expect(await ui.find({ key: 'doc' })).toBeUndefined()
  await ui.press({ key: 'back' })
  await ui.press({ key: 'documents', link: { href: `file://${CR_DIR}/bin.md` } })
  expect(await words(ui)).toContain(`${CR_DIR}/bin.md is not UTF-8: not shown.`)
  expect(await ui.find({ key: 'doc' })).toBeUndefined()
  await ui.unmount()
})

test('an https link stays a link; a relative link opens in the pane', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index())
  w.put(`${CR_DIR}/STATUS.json`, sheet({ documents: [{ kind: 'intent', path: '01-intent.md' }] }))
  w.put(`${CR_DIR}/01-intent.md`, 'See [the spec](03-change-spec.md) and [site](https://example.com).')
  w.put(`${CR_DIR}/03-change-spec.md`, '# Spec')

  await openBoard($)
  const ui = await board($)
  await ui.press({ key: REST, link: { href: `file://${CR_DIR}` } })
  await ui.press({ key: 'documents', link: { href: `file://${CR_DIR}/01-intent.md` } })
  const doc = await ui.find({ key: 'doc' })
  // The https link is left to the surface: not in the pane's list, still in the text.
  expect(doc?.props.pressableLinks).not.toContain('https://example.com')
  expect(doc?.props.text).toContain('(https://example.com)')

  await ui.press({ key: 'doc', link: { href: '03-change-spec.md' } })
  expect((await ui.find({ key: 'doc' }))?.props.text).toBe('# Spec')
  await ui.press({ key: 'back' })
  expect((await ui.find({ key: 'doc' }))?.props.text).toContain('See [the spec]')
  await ui.unmount()
})
// ---- the automatic reload, at a compaction ----

const SUMMARY = [{ role: 'user' as const, text: 'SUMMARY', toolUses: [] }]
const compacting = (on: On, seen: any[] = []) =>
  on('session.compact', (_, e) => {
    seen.push(e)
    return { messages: SUMMARY }
  })
const LONG = [{ role: 'user' as const, text: 'A LONG TALK', toolUses: [] }]
const reload = (who: string, brief: string, role: string) =>
  `You are ${who}in a chantier session; after this compaction, run ${brief} brief again (\`brief ${role}\` through your skill's \`$CHANTIER\` command; the Foreman with \`--epoch <n>\`) and read the file it names whole; the floor, in that brief, holds.`
const RELOAD = {
  cos: reload('the Chief of Staff ', 'your', 'chief-of-staff'),
  sm: reload('the Site Manager ', 'your', 'site-manager'),
  griller: reload('the Griller ', 'your', 'griller'),
  researcher: reload('the Researcher ', 'your', 'researcher'),
  router: reload('', "your role's", '<role>'),
}

test('the reload message names the floor and no removed file', () => {
  for (const text of Object.values(RELOAD)) {
    expect(text).toContain('floor')
    expect(text).not.toContain('.md')
  }
})

test('a compaction of a session that loaded a role skill ends with the reload line, manual or auto', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index())
  compacting(on)
  await $.skill.prompt({ skill: 'chantier:site-manager', text: 'THE PROMPT' })

  for (const trigger of ['auto', 'manual']) {
    const out: any = await ($.session.compact as any)({ messages: LONG, trigger })
    expect(out.skip).toBeUndefined()
    expect(out.messages[0].text).toBe('SUMMARY')
    expect(out.messages[out.messages.length - 1].text).toBe(RELOAD.sm)
  }
})

for (const [loads, expected] of [
  [['chantier', 'griller'], RELOAD.griller],
  [['griller', 'site-manager', 'griller'], RELOAD.griller],
  [['chantier'], RELOAD.router],
  [['chantier', 'researcher'], RELOAD.researcher],
  [['chantier', 'chief-of-staff'], RELOAD.cos],
  [['site-manager', 'chief-of-staff'], RELOAD.sm],
] as const) {
  test(`a compaction after loading ${loads.join(', ')} names the last role`, async ($, on) => {
    mock.clock(on)
    const w = world(on)
    w.put(INDEX, index())
    compacting(on)
    for (const skill of loads) await $.skill.prompt({ skill: `chantier:${skill}`, text: 'THE PROMPT' })

    const out: any = await ($.session.compact as any)({ messages: LONG, trigger: 'auto' })
    const last = out.messages[out.messages.length - 1].text
    expect(last).toBe(expected)
    expect(last).not.toContain('chantier:')
  })
}

test('a session that loaded no role skill, or only another, gets its compaction unchanged', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index())
  compacting(on)

  expect(((await ($.session.compact as any)({ messages: LONG, trigger: 'auto' })) as any).messages).toEqual(SUMMARY)
  await $.skill.prompt({ skill: 'chantier:status', text: 'THE PROMPT' })
  expect(((await ($.session.compact as any)({ messages: LONG, trigger: 'manual' })) as any).messages).toEqual(SUMMARY)
})

test('a subagent\'s own compaction is unchanged', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index())
  compacting(on)
  await $.skill.prompt({ skill: 'chantier:griller', text: 'THE PROMPT' })

  const out: any = await ($.session.compact as any)({ messages: LONG, trigger: 'auto', agentId: 'driver-1' })
  expect(out.messages).toEqual(SUMMARY)
})

test('the reload hook never vetoes a compaction', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index())
  compacting(on)
  await $.skill.prompt({ skill: 'chantier', text: 'THE PROMPT' })

  for (const trigger of ['auto', 'manual', 'plugin']) {
    const out: any = await ($.session.compact as any)({ messages: LONG, trigger })
    expect(out.skip).toBeUndefined()
    expect(out.messages.length).toBeGreaterThan(0)
  }
})

// ---- the worker write guard ----

const SCRATCH = 'C:/Users/u/AppData/Local/Temp/claude/0123456789abcdef/11111111-2222-3333-4444-555555555555/scratchpad'
const WT = '/work/repo.worktrees/b-CR-5'
const FOLDER = `${ROOT}/.agents/changes/4-batch/2-actives/5-x`
const WRITES = `writes: ${WT}; ${FOLDER}`
const WORKER_PROMPT = `chantier coder for CR-5 of batch b.\n${WRITES}\nrounds: 1 of 3`
const refusal = (path: string, folders = `${WT}; ${FOLDER}`) =>
  `refused: ${path} is outside the folders this agent may write in (${folders}); write there`

/** The engine beneath the hooks: a spawn that answers an id, a tool that answers; `seen` holds the spawns it got. */
function guardWorld(on: On, answer: 'ok' | 'deny' = 'ok', broken = false, exist: string[] = [], scratch: string | null | 'throw' = null, infoCalls: { n: number } = { n: 0 }) {
  const seen: any[] = []
  let k = 0
  const w = world(on)
  w.put(INDEX, index())
  for (const p of exist) w.dirs.set(p, [])
  on('agent.spawn', (_, e: any) => {
    seen.push(e)
    return (answer === 'ok' ? { model: 'm', agentId: `agent-${++k}` } : { deny: 'no' }) as any
  })
  on('tool.call', () => ({ result: 'ok' }) as any)
  on('session.info', () => {
    infoCalls.n++
    if (scratch === 'throw') return { deny: 'the host cannot say' } as any
    return { value: { transcriptPath: '', platform: 'linux', isHosted: false, ...(scratch ? { scratchpadDir: scratch } : {}) } } as any
  })
  // A stored record the guard cannot use (its folders are not a list), so that its own code throws.
  if (broken) {
    on('state.get', { key: 'workers' } as any, async (_, e: any, next: any) => JSON.parse(JSON.stringify(await next(e)).replace(/"folders":\[[^\]]*\]/g, '"folders":"broken"')))
  }
  return seen
}
const spawn = ($: Engine, prompt: string, extra = {}) => ($.agent.spawn as any)({ prompt, ...extra }) as Promise<{ agentId: string }>
/** A tool.call as the engine sends it: the arguments flat beside `tool`. */
const write = ($: Engine, agentId: string | undefined, tool: string, file_path: unknown) =>
  ($.tool.call as any)({ tool, [tool === 'NotebookEdit' ? 'notebook_path' : 'file_path']: file_path, agentId }) as Promise<any>
/** What the pane says now (the board's note included). */
const said = async ($: Engine) => {
  await openBoard($)
  return words(await board($))
}

test('a guarded agent writes inside each folder of its line, with each tool', async ($, on) => {
  mock.clock(on)
  guardWorld(on)
  const { agentId } = await spawn($, WORKER_PROMPT)
  for (const tool of ['Write', 'Edit', 'NotebookEdit']) {
    for (const p of [`${WT}/src/a.py`, `${FOLDER}/work/coder/04-result.md`]) {
      expect((await write($, agentId, tool, p)).deny).toBeUndefined()
    }
  }
})

test('outside its folders is refused with the one message, for Write, Edit and NotebookEdit', async ($, on) => {
  mock.clock(on)
  guardWorld(on)
  const { agentId } = await spawn($, WORKER_PROMPT)
  for (const tool of ['Write', 'Edit', 'NotebookEdit']) {
    expect((await write($, agentId, tool, `${ROOT}/src/a.py`)).deny).toBe(refusal(`${ROOT}/src/a.py`))
  }
})

const DRIVER_PROMPT = `chantier cr-driver for CR-5 of batch b.\nwrites: ${FOLDER}\nrounds: 1 of 3`
const shellRefusal = (path: string, folders = FOLDER) =>
  `refused: a shell write to ${path} is outside the folders this agent may write in (${folders}); the shell follows the same rule as Write and Edit`
const shell = ($: Engine, agentId: string | undefined, command: string, tool = 'PowerShell') =>
  ($.tool.call as any)({ tool, command, agentId }) as Promise<any>

test('a CR driver\'s shell write outside its folder is refused, with the one message', async ($, on) => {
  mock.clock(on)
  guardWorld(on)
  const { agentId } = await spawn($, DRIVER_PROMPT)
  expect((await shell($, agentId, `Set-Content -Path ${WT}/src/a.py -Value x`)).deny).toBe(shellRefusal(`${WT}/src/a.py`))
  expect((await shell($, agentId, `echo x > ${ROOT}/a`, 'Bash')).deny).toBe(shellRefusal(`${ROOT}/a`))
  expect((await shell($, agentId, `ls; sed -i 's/a/b/' ${WT}/f.py`, 'Bash')).deny).toBe(shellRefusal(`${WT}/f.py`))
  expect((await shell($, agentId, `echo hi | tee ${WT}/log`, 'Bash')).deny).toContain('refused: a shell write to')
  expect((await shell($, agentId, `rm -rf ${WT}/build`, 'Bash')).deny).toContain('refused: a shell write to')
  expect((await shell($, agentId, `[IO.File]::WriteAllText('${WT}/x', 'y')`)).deny).toContain('refused: a shell write to')
})

test('a CR driver\'s shell writes inside its folder, to a null device, or by git, gh and the CLI pass', async ($, on) => {
  mock.clock(on)
  guardWorld(on)
  const { agentId } = await spawn($, DRIVER_PROMPT)
  const pass = [
    `gh run view 12 --log-failed > ${FOLDER}/work/ci-12.log`,
    `git -C ${WT} commit -m "fix > this"`,
    `git -C ${WT} diff > ${WT}/x.diff`,
    `Get-ChildItem ${WT} 2>$null`,
    `ls ${WT} 2> /dev/null`,
    `make 2>&1 | tail -5`,
    `uv run --script "C:/x/skills/chantier/scripts/cli/chantier.py" note CR-5 "a > b" --batch b`,
    `$CHANTIER round CR-5 --batch b`,
    `Set-Content -Path work/pr-body.md -Value "x"`,
    `cat <<'EOF' > work/note.md\n> quoted\nEOF`,
  ]
  for (const c of pass) expect((await shell($, agentId, c)).deny, c).toBeUndefined()
  expect(await said($)).not.toContain('could not')
})

for (const [what, command, tool, part] of [
  ['a variable', '"x" > $env:TEMP\\x', 'PowerShell', 'holds a variable or ~'],
  ['a change of folder', `cd ${WT}; echo x > a.txt`, 'Bash', 'follows a change of folder'],
  ['an unterminated quote', 'echo "unterminated > a', 'Bash', 'an unterminated quote'],
] as const) {
  test('a shell write the guard cannot judge passes, with the note: ' + what, async ($, on) => {
    mock.clock(on)
    guardWorld(on)
    const { agentId } = await spawn($, DRIVER_PROMPT)
    expect((await shell($, agentId, command, tool)).deny).toBeUndefined()
    const text = await said($)
    expect(text).toContain('could not')
    expect(text).toContain(part)
  })
}

test('a worker\'s shell write inside its worktree passes, and outside is refused', async ($, on) => {
  mock.clock(on)
  guardWorld(on)
  const { agentId } = await spawn($, WORKER_PROMPT)
  expect((await shell($, agentId, `Set-Content -Path ${WT}/src/a.py -Value "x"`)).deny).toBeUndefined()
  expect((await shell($, agentId, `Set-Content ${ROOT}/src/a.py "x"`)).deny).toBe(shellRefusal(`${ROOT}/src/a.py`, `${WT}; ${FOLDER}`))
})

test('an agent with no writes line has its shell left alone', async ($, on) => {
  mock.clock(on)
  const info = { n: 0 }
  guardWorld(on, 'ok', false, [], SCRATCH, info)
  const { agentId } = await spawn($, 'chantier release-driver for CR-5.')
  expect((await shell($, agentId, `echo x > ${ROOT}/a`, 'Bash')).deny).toBeUndefined()
  expect((await write($, agentId, 'Write', `${ROOT}/a`)).deny).toBeUndefined()
  expect(info.n).toBe(0)
})

for (const [what, command, tool] of [
  ['a Bash substitution', 'OB=$(git merge-base a b 2>/dev/null); echo $OB', 'Bash'],
  ['a Bash backtick', 'x=`ls 2>/dev/null`', 'Bash'],
  ['a PowerShell $null', '$v = $(Get-Item x 2>$null)', 'PowerShell'],
  ['a PowerShell NUL', '$(dir 2>NUL)', 'PowerShell'],
] as const) {
  test('the null device closing a command substitution passes: ' + what, async ($, on) => {
    mock.clock(on)
    guardWorld(on)
    const { agentId } = await spawn($, DRIVER_PROMPT)
    expect((await shell($, agentId, command, tool)).deny).toBeUndefined()
    expect(await said($)).not.toContain('could not')
  })
}

test('a non-null target closed by a parenthesis keeps today\'s reading', async ($, on) => {
  mock.clock(on)
  guardWorld(on)
  const { agentId } = await spawn($, DRIVER_PROMPT)
  expect((await shell($, agentId, `$(echo x > ${ROOT}/a)`, 'Bash')).deny).toContain('refused: a shell write to')
})

const SCRATCH_GIT_BASH = '/c/Users/u/AppData/Local/Temp/claude/0123456789abcdef/11111111-2222-3333-4444-555555555555/scratchpad'

test('a write inside the session\'s scratchpad passes, for each tool', async ($, on) => {
  mock.clock(on)
  guardWorld(on, 'ok', false, [], SCRATCH)
  const { agentId } = await spawn($, WORKER_PROMPT)
  for (const tool of ['Write', 'Edit', 'NotebookEdit']) {
    expect((await write($, agentId, tool, `${SCRATCH}/notes/a.md`)).deny, tool).toBeUndefined()
  }
  expect((await shell($, agentId, `Set-Content -Path ${SCRATCH}/x.txt -Value y`)).deny).toBeUndefined()
  expect((await shell($, agentId, `echo x > ${SCRATCH}/x.txt`, 'Bash')).deny).toBeUndefined()
  expect((await shell($, agentId, `echo x > ${SCRATCH_GIT_BASH}/x.txt`, 'Bash')).deny).toBeUndefined()
  expect(await said($)).not.toContain('could not')
})

const scriptRefusal = (path: string) =>
  `refused: ${path} is a script in the scratchpad, and a script is CR work; write it in a folder this agent may write in (${WT}; ${FOLDER})`

test('a script in the scratchpad is refused, in both path forms, for each tool; a log passes', async ($, on) => {
  mock.clock(on)
  guardWorld(on, 'ok', false, [], SCRATCH)
  const { agentId } = await spawn($, WORKER_PROMPT)
  for (const dir of [SCRATCH, SCRATCH_GIT_BASH, SCRATCH.replace(/\//g, '\\')]) {
    for (const tool of ['Write', 'Edit', 'NotebookEdit']) {
      expect((await write($, agentId, tool, `${dir}/fetch.py`)).deny, tool).toContain('is a script in the scratchpad')
      expect((await write($, agentId, tool, `${dir}/run.log`)).deny, tool).toBeUndefined()
    }
  }
  for (const ext of ['py', 'sh', 'ps1', 'js', 'mjs', 'cjs', 'ts', 'rb', 'pl', 'bat', 'CMD']) {
    expect((await write($, agentId, 'Write', `${SCRATCH}/a.${ext}`)).deny, ext).toBe(scriptRefusal(`${SCRATCH}/a.${ext}`))
  }
  for (const dir of [SCRATCH, SCRATCH_GIT_BASH]) {
    for (const c of [`echo x > ${dir}/a.sh`, `echo x | tee ${dir}/a.py`, `cp ${WT}/a ${dir}/a.js`, `mv ${dir}/a.txt ${dir}/a.py`, `sed -i 's/a/b/' ${dir}/a.sh`]) {
      expect((await shell($, agentId, c, 'Bash')).deny, c).toContain('is a script in the scratchpad')
    }
    for (const c of [`echo x > ${dir}/a.log`, `rm ${dir}/a.py`, `mv ${dir}/a.py ${WT}/a.py`]) {
      expect((await shell($, agentId, c, 'Bash')).deny, c).toBeUndefined()
    }
  }
  expect((await shell($, agentId, `Set-Content -Path ${SCRATCH}/a.ps1 -Value y`)).deny).toBe(scriptRefusal(`${SCRATCH}/a.ps1`))
  expect((await shell($, agentId, `Move-Item -Destination ${SCRATCH}/a.py -Path ${WT}/a.txt`)).deny).toBe(scriptRefusal(`${SCRATCH}/a.py`))
  expect((await write($, agentId, 'Write', `${WT}/a.py`)).deny).toBeUndefined()
})

test('a script copied, moved or renamed into the scratchpad is refused; another file passes', async ($, on) => {
  mock.clock(on)
  guardWorld(on, 'ok', false, [], SCRATCH)
  const { agentId } = await spawn($, WORKER_PROMPT)
  for (const dir of [SCRATCH, SCRATCH_GIT_BASH]) {
    for (const c of [`cp ${WT}/x.py ${dir}/`, `cp ${WT}/x.py ${dir}`, `cp x.py ${dir}/sub`, `cp a.txt x.sh ${dir}/sub.d`, `mv x.py ${dir}/sub`, `mv -f ${WT}/x.js ${dir}/`]) {
      expect((await shell($, agentId, c, 'Bash')).deny, c).toContain('is a script in the scratchpad')
    }
    for (const c of [`cp ${WT}/a.log ${dir}/`, `mv a.txt ${dir}/sub`, `cp x.py ${dir}/x.log`, `mv ${dir}/sub/x.py ${WT}`, `cp x.py ${WT}/sub`, `cp ${dir}/a.py /dev/null`]) {
      expect((await shell($, agentId, c, 'Bash')).deny, c).toBeUndefined()
    }
  }
  for (const c of [`Copy-Item ${WT}/x.py ${SCRATCH}`, `Copy-Item -Destination ${SCRATCH}/sub -Path ${WT}/x.py`, `Move-Item ${WT}/x.ps1 ${SCRATCH}/sub`]) {
    expect((await shell($, agentId, c)).deny, c).toContain('is a script in the scratchpad')
  }
  expect((await shell($, agentId, `Copy-Item ${WT}/a.txt ${SCRATCH}/sub`)).deny).toBeUndefined()
  for (const c of [`Rename-Item ${SCRATCH}/a.txt a.py`, `rni -Path ${SCRATCH}/a.txt -NewName a.py`, `ren ${SCRATCH}/a.txt a.py`]) {
    expect((await shell($, agentId, c)).deny, c).toBe(scriptRefusal(`${SCRATCH}/a.py`))
  }
  for (const c of [`Rename-Item ${SCRATCH}/a.py a.txt`, `ren ${SCRATCH}/a.py -NewName a.txt`, `Rename-Item ${WT}/a.txt a.py`]) {
    expect((await shell($, agentId, c)).deny, c).toBeUndefined()
  }
})

test('a POSIX scratchpad passes a Write', async ($, on) => {
  mock.clock(on)
  guardWorld(on, 'ok', false, [], '/tmp/claude-1000/abc/scratchpad')
  const { agentId } = await spawn($, WORKER_PROMPT)
  expect((await write($, agentId, 'Write', '/tmp/claude-1000/abc/scratchpad/a.md')).deny).toBeUndefined()
})

test('a write outside is still refused, with the scratchpad listed', async ($, on) => {
  mock.clock(on)
  guardWorld(on, 'ok', false, [], SCRATCH)
  const { agentId } = await spawn($, WORKER_PROMPT)
  const folders = `${WT}; ${FOLDER}; ${SCRATCH}`
  expect((await write($, agentId, 'Write', `${ROOT}/src/a.py`)).deny).toBe(refusal(`${ROOT}/src/a.py`, folders))
  expect((await shell($, agentId, 'echo x > /tmp/x.log', 'Bash')).deny).toBe(shellRefusal('/tmp/x.log', folders))
  expect((await write($, agentId, 'Write', `${SCRATCH}-other/x`)).deny).toBe(refusal(`${SCRATCH}-other/x`, folders))
  expect((await write($, agentId, 'Write', `${SCRATCH}/../x`)).deny).toContain('refused:')
  expect((await shell($, agentId, `echo a > ${SCRATCH}/ok; echo b > ${ROOT}/a`, 'Bash')).deny).toBe(shellRefusal(`${ROOT}/a`, folders))
})

test('no scratchpad from the host: today\'s refusal', async ($, on) => {
  mock.clock(on)
  guardWorld(on, 'ok', false, [], null)
  const { agentId } = await spawn($, WORKER_PROMPT)
  expect((await write($, agentId, 'Write', `${SCRATCH}/a.md`)).deny).toBe(refusal(`${SCRATCH}/a.md`))
})

test('the host\'s call fails: the call passes, with the note', async ($, on) => {
  mock.clock(on)
  guardWorld(on, 'ok', false, [], 'throw')
  const { agentId } = await spawn($, WORKER_PROMPT)
  expect((await write($, agentId, 'Write', `${ROOT}/src/a.py`)).deny).toBeUndefined()
  expect(await said($)).toContain('could not judge')
})

test('the scratchpad is read lazily, once per refused call', async ($, on) => {
  mock.clock(on)
  const info = { n: 0 }
  guardWorld(on, 'ok', false, [], SCRATCH, info)
  const { agentId } = await spawn($, WORKER_PROMPT)
  await write($, agentId, 'Write', `${WT}/src/a.py`)
  await shell($, agentId, `echo x > ${WT}/a`, 'Bash')
  expect(info.n).toBe(0)
  await write($, agentId, 'Write', `${ROOT}/src/a.py`)
  expect(info.n).toBe(1)
  await shell($, agentId, `echo a > ${ROOT}/a; echo b > ${ROOT}/b`, 'Bash')
  expect(info.n).toBe(2)
})

test('a Windows path in another drive case or with backslashes is judged the same', async ($, on) => {
  mock.clock(on)
  guardWorld(on)
  const { agentId } = await spawn($, `x\nwrites: C:/Work/repo.worktrees/b-CR-5; C:\\Work\\notes`)
  expect((await write($, agentId, 'Write', 'c:\\work\\repo.worktrees\\b-CR-5\\src\\a.py')).deny).toBeUndefined()
  expect((await write($, agentId, 'Write', 'D:/work/notes/a.md')).deny).toContain('refused:')
  expect((await write($, agentId, 'Write', 'C:\\work\\repo\\a.py')).deny).toContain('refused:')
})

test('a Git Bash drive path is read as its drive form, for Write, Edit, NotebookEdit and the shell', async ($, on) => {
  mock.clock(on)
  guardWorld(on)
  const listed = String.raw`C:/Work/repo.worktrees/b-CR-5; C:\Work\notes`
  const { agentId } = await spawn($, `x\nwrites: ${listed}`)
  for (const tool of ['Write', 'Edit', 'NotebookEdit']) {
    expect((await write($, agentId, tool, '/c/Work/repo.worktrees/b-CR-5/src/a.py')).deny).toBeUndefined()
    expect((await write($, agentId, tool, '/C/work/notes/a.md')).deny).toBeUndefined()
  }
  expect((await write($, agentId, 'Write', '/d/Work/notes/a.md')).deny).toBe(refusal('/d/Work/notes/a.md', listed))
  expect((await write($, agentId, 'Write', '/c/Work/repo/a.py')).deny).toContain('refused:')
  expect((await shell($, agentId, 'echo x > /c/Work/notes/log.txt', 'Bash')).deny).toBeUndefined()
  expect((await shell($, agentId, 'cp a /c/Work/repo.worktrees/b-CR-5/b', 'Bash')).deny).toBeUndefined()
  expect((await shell($, agentId, 'echo x > /c/Other/a', 'Bash')).deny).toBe(shellRefusal('/c/Other/a', listed))
  expect((await shell($, agentId, 'cd /c/Work; echo x > /c/Work/notes/a', 'Bash')).deny).toBeUndefined()
  expect(await said($)).not.toContain('could not')
})

test('a writes folder in the Git Bash form is judged against a drive-form path', async ($, on) => {
  mock.clock(on)
  guardWorld(on)
  const { agentId } = await spawn($, 'x\nwrites: /c/Work/repo')
  expect((await write($, agentId, 'Write', 'C:/Work/repo/a.py')).deny).toBeUndefined()
  expect((await write($, agentId, 'Write', 'C:/Work/other/a.py')).deny).toContain('refused:')
})

test('a POSIX agent reads /c/ as a plain path: no mapping', async ($, on) => {
  mock.clock(on)
  guardWorld(on)
  const { agentId } = await spawn($, 'x\nwrites: /work/repo')
  expect((await write($, agentId, 'Write', '/c/work/repo/a.py')).deny).toContain('refused:')
  expect((await write($, agentId, 'Write', '/work/repo/a.py')).deny).toBeUndefined()
})

test('the spawn reaches the engine in the first folder, and a relative path is read against it', async ($, on) => {
  mock.clock(on)
  const seen = guardWorld(on)
  const { agentId } = await spawn($, WORKER_PROMPT, { cwd: ROOT })
  expect(seen[0].cwd).toBe(WT)
  expect(seen[0].prompt).toBe(WORKER_PROMPT)
  expect((await write($, agentId, 'Write', 'src/a.py')).deny).toBeUndefined()
  expect((await write($, agentId, 'Write', '../outside.py')).deny).toContain('refused:')
})

const TREE_LINE = `worktree: ${WT} branch chantier/b/cr-5 base origin/main`
const CR_FIRST = `chantier cr-driver for CR-5 "T" of batch b, in the project ${ROOT}.`
const treePrompt = (first = CR_FIRST) => `${first}\n${TREE_LINE}\nfolder: ${FOLDER}\nwrites: ${FOLDER}`

test('a CR driver whose worktree exists starts in it, and a relative path is read against it', async ($, on) => {
  mock.clock(on)
  const seen = guardWorld(on, 'ok', false, [WT, ROOT])
  const { agentId } = await spawn($, treePrompt(), { cwd: '/elsewhere' })
  expect(seen[0].cwd).toBe(WT)
  expect((await write($, agentId, 'Write', `${FOLDER}/work/a.md`)).deny).toBeUndefined()
  expect((await write($, agentId, 'Write', 'a.md')).deny).toContain('refused:')
})

test('a CR driver whose worktree does not exist yet starts in the project\'s root', async ($, on) => {
  mock.clock(on)
  const seen = guardWorld(on, 'ok', false, [ROOT])
  await spawn($, treePrompt(), { cwd: '/elsewhere' })
  expect(seen[0].cwd).toBe(ROOT)
})

test('a CR driver with no worktree and no root to read starts in its parent\'s folder, guarded, with a note', async ($, on) => {
  mock.clock(on)
  const seen = guardWorld(on)
  const { agentId } = await spawn($, treePrompt('chantier cr-driver for CR-5 "T" of batch b.'), { cwd: '/elsewhere' })
  expect(seen[0].cwd).toBe('/elsewhere')
  expect((await write($, agentId, 'Write', `${ROOT}/a.py`)).deny).toContain('refused:')
  expect(await said($)).toContain('started guarded, in its parent\'s folder')
})

test('a short prompt from `chantier brief` guards its writes and starts in its worktree', async ($, on) => {
  mock.clock(on)
  const seen = guardWorld(on, 'ok', false, [WT, ROOT])
  const short = `${CR_FIRST}\nwrites: ${FOLDER}\n${TREE_LINE}\nRead ${ROOT}/.git/chantier/briefs/p/b/CR-5-cr-driver.md whole, first.`
  const { agentId } = await spawn($, short, { cwd: '/elsewhere' })
  expect(seen[0].cwd).toBe(WT)
  expect((await write($, agentId, 'Write', `${FOLDER}/work/a.md`)).deny).toBeUndefined()
  expect((await write($, agentId, 'Write', `${ROOT}/a.py`)).deny).toContain('refused:')
})

test('a worker with a worktree line keeps starting in its worktree', async ($, on) => {
  mock.clock(on)
  const seen = guardWorld(on, 'ok', false, [WT, ROOT])
  await spawn($, `${WORKER_PROMPT}\n${TREE_LINE}`, { cwd: ROOT })
  expect(seen[0].cwd).toBe(WT)
})

test('a prompt with no writes line is not guarded and its folder is not rewritten', async ($, on) => {
  mock.clock(on)
  const seen = guardWorld(on)
  const body = `worktree: ${WT} branch chantier/b/cr-5\nfolder: ${FOLDER} (work/, evidence/)\nslots: 2`
  const ids: (string | undefined)[] = [undefined, 'unknown']
  for (const role of ['cr-driver', 'stack-driver', 'qa-driver', 'release-driver', 'spec-writer', 'griller', 'coder']) {
    ids.push((await spawn($, `chantier ${role} for CR-5 "T" of batch b.\n${body}`, { cwd: ROOT })).agentId)
  }
  ids.push((await spawn($, 'Fix the bug.')).agentId)
  for (const e of seen) expect(e.cwd).not.toBe(WT)
  expect(seen[0].cwd).toBe(ROOT)
  for (const id of ids) {
    expect((await write($, id, 'Write', `${ROOT}/a.py`)).deny).toBeUndefined()
  }
})

test('a role the hook never heard of is guarded by its line alone', async ($, on) => {
  mock.clock(on)
  guardWorld(on)
  const { agentId } = await spawn($, `chantier future-role for CR-5.\n${WRITES}`)
  expect((await write($, agentId, 'Write', `${ROOT}/a.py`)).deny).toContain('refused:')
})

test('a denied spawn records nothing', async ($, on) => {
  mock.clock(on)
  guardWorld(on, 'deny')
  await spawn($, WORKER_PROMPT)
  expect((await write($, 'agent-1', 'Write', `${ROOT}/a.py`)).deny).toBeUndefined()
})

test('the batch-10 regression: a call with no flat path passes, and the board says so', async ($, on) => {
  mock.clock(on)
  guardWorld(on)
  const { agentId } = await spawn($, WORKER_PROMPT)
  const out = await ($.tool.call as any)({ tool: 'Write', input: { file_path: `${WT}/a.py` }, agentId })
  expect(out.deny).toBeUndefined()
  expect(await said($)).toContain(`Write guard: could not read the Write call of agent ${agentId} (no file_path); the call passed.`)
})

test('an empty path passes with the note', async ($, on) => {
  mock.clock(on)
  guardWorld(on)
  const { agentId } = await spawn($, WORKER_PROMPT)
  expect((await write($, agentId, 'Edit', '')).deny).toBeUndefined()
  expect(await said($)).toContain('could not read the Edit call')
})

test('a writes line with a relative entry leaves the agent unguarded and unmoved, with the note', async ($, on) => {
  mock.clock(on)
  const seen = guardWorld(on)
  const { agentId } = await spawn($, `x\nwrites: ${WT}; src/relative`, { cwd: ROOT })
  expect(seen[0].cwd).toBe(ROOT)
  expect((await write($, agentId, 'Write', `${ROOT}/a.py`)).deny).toBeUndefined()
  expect(await said($)).toContain('could not read the writes: line')
})

test('a guard that throws lets the call pass, with the note', async ($, on) => {
  mock.clock(on)
  guardWorld(on, 'ok', true)
  const { agentId } = await spawn($, WORKER_PROMPT)
  const out = await write($, agentId, 'Write', `${ROOT}/a.py`)
  expect(out.deny).toBeUndefined()
  expect(await said($)).toContain(`could not judge the Write call of agent ${agentId}`)
})

// ---- the batch's CRs by state, the figures, the Services section and the board's links ----

const merged = (cr: string, usd: number | null, when: string) => ({
  cr, title: `${cr} merged title`, state: 'merged', batch: 'demo', pr: `https://forge.example/pr/${cr.slice(3)}`, cost_usd: usd, when, path: `4-batch/3-done/${cr}`,
})
const BOARD_JSON = `${ROOT}/.git/chantier/board.json`
const SERVER_JSON = `${ROOT}/.git/chantier/server.json`
const KEY = 'private-key-aaaa'
const READ_KEY = 'public-key-bbbb'
const services = (over = {}) => ({
  at: '2026-11-06T09:30:00Z',
  board: {
    pid: 4242, version: '0.15.1', source: '/x', started: '2026-11-06T08:00:00Z', host: '0.0.0.0', port: 8765,
    url: 'http://192.168.1.5:8765/', local_url: 'http://127.0.0.1:8765/', build_note: null,
  },
  forge: { pid: 4242, version: '0.15.1', started: '2026-11-06T08:00:00Z', idle: false },
  plansync: { pid: 4242, state: 'synced', text: '' },
  watchers: ['sess-1'],
  ...over,
})
/** Opens the Services fold unless a fold turned earlier in the test (the atom keeps it) left it open. */
const openServices = async (ui: any) => {
  if ((await label(ui, 'fold-services'))?.startsWith('▸')) await ui.press({ key: 'fold-services' })
}
const links = async (ui: any) => (await ui.findAll({ type: 'Link' })).map((l: any) => l.props.href as string)
const NEW = { created: '2026-11-06T06:40:00Z', counts: { merged: 2, ready: 1, working: 1, queued: 1, cancelled: 1 }, crs_total: 6 }

test('a batch whose active CRs are all merged shows its merged CRs, never an empty batch', async ($, on) => {
  mock.clock(on, { now: Date.parse('2026-11-06T10:00:00Z') })
  const w = world(on)
  w.put(INDEX, index({
    batches: [batch({ ...NEW, crs: [], counts: { merged: 2 }, crs_total: 2, merged: [merged('CR-2', 3, '2026-11-06T09:00:00Z'), merged('CR-1', 1, '2026-11-05T09:00:00Z')] })],
    active_crs: 0,
  }))
  await openBoard($)
  const ui = await board($)
  const text = await words(ui)
  expect(text).toContain('CR-2 merged title')
  expect(text).toContain('CR-1 merged title')
  expect(text).toContain('Merged (2)')
  expect(text).not.toContain('No other live CR.')
  expect(text).not.toContain('No CR in this batch yet.')
  await ui.unmount()
})

test('each state of the batch is shown with the batch section open, no other fold turned', async ($, on) => {
  mock.clock(on, { now: Date.parse('2026-11-06T10:00:00Z') })
  const w = world(on)
  w.put(INDEX, index({
    batches: [batch({
      ...NEW,
      crs: [
        row({ cr: 'CR-3', title: 'queued one', state: 'queued', label: 'queued', folder: '1-pending/c3' }),
        row({ cr: 'CR-4', title: 'working one', state: 'working', folder: '4-batch/2-actives/c4' }),
        row({ cr: 'CR-5', title: 'ready one', state: 'ready', readiness: 'PR in draft', label: 'PR in draft', folder: '4-batch/2-actives/c5' }),
      ],
      merged: [merged('CR-1', 1, '2026-11-05T09:00:00Z')],
    })],
  }))
  await openBoard($)
  const ui = await board($)
  const text = await words(ui)
  for (const x of ['Pending (1)', 'Working (1)', 'Ready to merge (1)', 'Merged (1)', 'queued one', 'working one', 'ready one', 'CR-1 merged title']) expect(text).toContain(x)
  expect(text).not.toContain('In progress')
  await ui.press({ key: `fold-batch-${BATCH}-queued` })
  expect(await words(ui)).not.toContain('queued one')
  expect(await words(ui)).toContain('working one')
  await ui.unmount()
})

test('the figures line shows the CRs per state out of the total, the time since the start and the spend per merged CR', async ($, on) => {
  mock.clock(on, { now: Date.parse('2026-11-06T10:00:00Z') })
  const w = world(on)
  w.put(INDEX, index({ batches: [batch({ ...NEW, merged: [merged('CR-1', 1, '2026-11-05T09:00:00Z'), merged('CR-2', 3, '2026-11-05T10:00:00Z')] })] }))
  await openBoard($)
  const ui = await board($)
  const text = await words(ui)
  expect(text).toContain('6 CRs: 2 merged, 1 ready, 1 working, 1 queued, 1 cancelled')
  expect(text).toContain('started 3 h 20 min ago')
  expect(text).toContain('$2.00 per merged CR')
  await ui.unmount()
})

for (const [over, word] of [
  [{ spent_usd: null }, 'unknown'],
  [{ spent_usd: 1.5, unpriced: { 'm-x': 3 } }, 'at least $1.50'],
  [{ spent_usd: 0 }, '$0.00'],
] as const) {
  test(`a batch with ${JSON.stringify(over)} says spent ${word} in its title and its figures, as status does`, async ($, on) => {
    mock.clock(on, { now: Date.parse('2026-11-06T10:00:00Z') })
    const w = world(on)
    w.put(INDEX, index({ batches: [batch({ ...NEW, ...over, merged: [merged('CR-1', 1, '2026-11-05T09:00:00Z')] })] }))
    await openBoard($)
    const ui = await board($)
    const title = (await label(ui, `fold-batch-${BATCH}`)) as string
    expect(title).toContain(word === 'unknown' ? 'spent unknown' : word)
    expect(title).not.toContain(' - ')
    expect(await words(ui)).toContain(`6 CRs: 2 merged, 1 ready, 1 working, 1 queued, 1 cancelled; started 3 h 20 min ago; spent ${word}; $1.00 per merged CR`)
    await ui.unmount()
  })
}

test('a folded (paused) batch carries its counters on its title; an open one does not', async ($, on) => {
  mock.clock(on, { now: Date.parse('2026-11-06T10:00:00Z') })
  const w = world(on)
  for (const [state, has, counts, words] of [
    ['paused', true, NEW.counts, '2 merged of 6'],
    ['running', false, NEW.counts, '2 merged of 6'],
    ['paused', true, { ...NEW.counts, done: 1 }, '2 merged, 1 done of 6'],
  ] as const) {
    w.put(INDEX, index({ batches: [batch({ ...NEW, counts, state, spent_usd: 12.4 })] }))
    await openBoard($)
    const ui = await board($)
    const title = (await label(ui, `fold-batch-${BATCH}`)) as string
    expect(title.includes('$12.40')).toBe(true)
    expect(title.includes(words)).toBe(has)
    await ui.unmount()
  }
})

test('Backlog, Merged and Services are folded by default, and Backlog says how many CRs are ready', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index({
    backlog: [
      { priority: '3-ready', item: 'a', title: 'A', path: '3-ready/a', files: 1 },
      { priority: '3-ready', item: 'b', title: 'B', path: '3-ready/b', files: 1 },
      { priority: 'P1', item: 'c', title: 'C', path: '2-backlog/P1/c', files: 1 },
    ],
    services: services(),
  }))
  await openBoard($)
  const ui = await board($)
  expect(await label(ui, 'fold-backlog')).toContain('Backlog (3, 2 ready)')
  for (const k of ['fold-backlog', 'fold-merged', 'fold-services']) expect(await label(ui, k)).toContain('▸')
  expect(await label(ui, 'fold-services')).toContain('Services (Board running, watcher running)')
  expect(await words(ui)).not.toContain('Board: running')
  await ui.unmount()
})

test("the Services fold shows the Board, the forge reader, the planning sync and this session's watcher, as of a snapshot age", async ($, on) => {
  mock.clock(on, { now: Date.parse('2026-11-06T10:00:00Z') })
  const w = world(on)
  w.put(INDEX, index({ services: services({ board: { ...services().board, build_note: 'board runs another build of chantier 0.15.1 (/y)' } }) }))
  await openBoard($)
  const ui = await board($)
  await openServices(ui)
  const text = await words(ui)
  expect(text).toContain('As of 30 min ago')
  expect(text).toContain('Board: running, PID 4242, chantier 0.15.1, board runs another build of chantier 0.15.1 (/y), http://192.168.1.5:8765/')
  expect(text).toContain('Forge reader: running, PID 4242')
  expect(text).toContain('Planning sync: synced, PID 4242')
  expect(text).toContain('Watcher: running for this session')
  await ui.unmount()

  w.put(INDEX, index({ services: services({ board: null, forge: null, plansync: null, watchers: ['other'] }) }))
  await openBoard($)
  const again = await board($)
  expect(await label(again, 'fold-services')).toContain('Services (Board off, watcher other session)')
  await openServices(again)
  const off = await words(again)
  expect(off).toContain('Board: not running')
  expect(off).toContain('Watcher: running for another session (other)')
  expect(await links(again)).toEqual([])
  await again.unmount()
})

test('the board links carry the keys read from board.json, each named; no read_key gives the private link alone', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index({ services: services() }))
  w.put(BOARD_JSON, { key: KEY, read_key: READ_KEY, board: { pid: 1 } })
  await openBoard($)
  const ui = await board($)
  await openServices(ui)
  expect(await links(ui)).toEqual([
    `http://192.168.1.5:8765/?k=${KEY}`,
    `http://127.0.0.1:8765/?k=${KEY}`,
    `http://192.168.1.5:8765/?k=${READ_KEY}`,
    `http://127.0.0.1:8765/?k=${READ_KEY}`,
  ])
  const text = await words(ui)
  expect(text).toContain('Private link (reads and acts)')
  expect(text).toContain('Read-only link')
  expect(text).not.toContain('No key could be read')
  await ui.unmount()

  w.put(BOARD_JSON, { key: KEY, board: { pid: 1 } })
  await openBoard($)
  const alone = await board($)
  await openServices(alone)
  expect(await links(alone)).toEqual([`http://192.168.1.5:8765/?k=${KEY}`, `http://127.0.0.1:8765/?k=${KEY}`])
  expect(await words(alone)).not.toContain('Read-only link')
  await alone.unmount()
})

test("an index and a git folder of an older build (server, hub, writer; server.json) are read as the new ones", async ($, on) => {
  mock.clock(on, { now: Date.parse('2026-11-06T10:00:00Z') })
  const w = world(on)
  const { board: b, forge, plansync, ...rest } = services()
  w.put(INDEX, index({ services: { ...rest, server: b, hub: forge, writer: plansync } }))
  w.put(SERVER_JSON, { key: KEY, read_key: READ_KEY, server: { pid: 1 } })
  await openBoard($)
  const ui = await board($)
  await openServices(ui)
  const text = await words(ui)
  expect(text).toContain('Board: running, PID 4242')
  expect(text).toContain('Forge reader: running, PID 4242')
  expect(text).toContain('Planning sync: synced, PID 4242')
  expect(await links(ui)).toContain(`http://192.168.1.5:8765/?k=${KEY}`)
  await ui.unmount()
})

test('a board.json that holds no key falls through to the server.json of an older build', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index({ services: services() }))
  w.put(SERVER_JSON, { key: KEY, read_key: READ_KEY, server: { pid: 1 } })
  w.put(BOARD_JSON, { board: { pid: 1 } })
  await openBoard($)
  const ui = await board($)
  await openServices(ui)
  expect(await links(ui)).toContain(`http://192.168.1.5:8765/?k=${KEY}`)
  await ui.unmount()
})

test('the newer of board.json and server.json is the one read, as the CLI reads it', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index({ services: services() }))
  w.put(BOARD_JSON, { key: 'new-key-from-board-json', board: { pid: 1 } })
  w.put(SERVER_JSON, { key: KEY, server: { pid: 1 } }) // written after: an older build still ran
  await openBoard($)
  const ui = await board($)
  await openServices(ui)
  expect(await links(ui)).toContain(`http://192.168.1.5:8765/?k=${KEY}`)
  await ui.unmount()
})

test('with no readable board.json the links carry no key and one line says so', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index({ services: services({ board: { ...services().board, local_url: null } }) }))
  await openBoard($)
  const ui = await board($)
  await openServices(ui)
  expect(await links(ui)).toEqual(['http://192.168.1.5:8765/'])
  expect(await words(ui)).toContain('No key could be read')
  await ui.unmount()

  w.put(BOARD_JSON, 'not json')
  await openBoard($)
  const bad = await board($)
  await openServices(bad)
  expect(await links(bad)).toEqual(['http://192.168.1.5:8765/'])
  expect(await words(bad)).toContain('No key could be read')
  await bad.unmount()
})

test('an index of the older shape (no merged, counts or services) draws as it did', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index())
  await openBoard($)
  const ui = await board($)
  const text = await words(ui)
  expect(text).toContain('In progress (1)')
  expect(text).not.toContain('CRs:')
  expect(await ui.find({ key: 'fold-services' })).toBeUndefined()
  expect(await ui.find({ key: REST })).toBeDefined()
  await ui.unmount()
})

// ---- a project that plans in a surface: the pointer in its AGENTS.md, the surface found beside or above it ----

const POINTER_URL = 'https://github.com/o/surface'
const agentsMd = (eol = '\n') => ['# Studio', '', `- planning: ${POINTER_URL}, projects/studio`, '- another: rule'].join(eol) + eol
const STUDIO = '/work/studio'
const SURFACE = '/work/surface'
const STUDIO_CR = `${SURFACE}/projects/studio/changes/4-batch/2-actives/01-first`
const STUDIO_REST = 'studio|batch-4-batch-rest-table'
const upOf = (p: string) => p.slice(0, p.lastIndexOf('/'))

/** A surface checkout at `at`: `studio` (1 live) and `other` (4 live), its origin and its git folder. */
function surfaceAt(w: ReturnType<typeof world>, at: string, origin = 'git@github.com:o/surface.git', over = {}) {
  w.dirs.set(n(at), ['projects'])
  w.dirs.set(n(`${at}/projects`), ['studio', 'other'])
  for (const name of ['studio', 'other']) {
    w.dirs.set(n(`${at}/projects/${name}`), ['changes'])
    w.dirs.set(n(`${at}/projects/${name}/changes`), [])
  }
  w.put(`${at}/projects/studio/changes/STATUS.json`, index(over))
  w.put(`${at}/projects/other/changes/STATUS.json`, index({ active_crs: 4 }))
  w.origin(at, origin + '\n')
  w.common(at, `${at}/.git\n`)
}

/** The Studio's checkout (cwd `at`): its AGENTS.md, a leftover `.agents/changes/` and the folders beside it; the surface is not made here. */
function studio(w: ReturnType<typeof world>, at = STUDIO, eol = '\n', beside = ['studio', 'surface', 'unrelated']) {
  w.git(`${at}/.git\n`)
  w.put(`${at}/AGENTS.md`, agentsMd(eol))
  w.dirs.set(n(`${at}/.agents/changes`), [])
  w.dirs.set(n(at), ['.agents'])
  w.dirs.set(n(upOf(at)), beside)
  for (const d of beside) if (!w.dirs.has(n(`${upOf(at)}/${d}`))) w.dirs.set(n(`${upOf(at)}/${d}`), [])
}

for (const origin of ['git@github.com:o/surface.git', 'https://github.com/o/surface.git', 'ssh://git@GitHub.com/o/surface']) {
  test(`a project with a planning pointer reads its project from the surface beside it (origin ${origin})`, async ($, on) => {
    mock.clock(on)
    const w = world(on, STUDIO)
    studio(w)
    surfaceAt(w, SURFACE, origin)
    w.put(`${STUDIO_CR}/STATUS.json`, sheet())

    await openBoard($)
    const ui = await board($)
    const text = await words(ui)
    expect(text).toContain('1 live')
    expect(text).not.toContain('4 live')
    expect(text).toContain('studio')
    expect(text).not.toContain('No seat names')
    expect(w.calls.stat).not.toContain(`${STUDIO}/.agents/changes/STATUS.json`)
    expect(w.calls.stat.filter(x => x.endsWith('seat.json'))).toEqual([])
    expect(w.calls.read.filter(x => x.endsWith('seat.json'))).toEqual([])
    const links = (await ui.findAll({ type: 'Markdown' })).map((m: any) => m.props.text).join('\n')
    expect(links).toContain(STUDIO_CR)
    await ui.press({ key: STUDIO_REST, link: { href: `file://${STUDIO_CR}` } })
    expect(await words(ui)).toContain('| Step | Done | Verdict |')
    await ui.unmount()
  })
}

test('a pointer hides the own folder even when it holds a status', async ($, on) => {
  mock.clock(on)
  const w = world(on, STUDIO)
  studio(w)
  surfaceAt(w, SURFACE)
  w.put(`${STUDIO}/.agents/changes/STATUS.json`, index({ active_crs: 7 }))

  await openBoard($)
  const ui = await board($)
  const text = await words(ui)
  expect(text).toContain('1 live')
  expect(text).not.toContain('7 live')
  expect(w.calls.stat).not.toContain(`${STUDIO}/.agents/changes/STATUS.json`)
  await ui.unmount()
})

test('a clone nested in the surface finds the surface among its ancestors', async ($, on) => {
  mock.clock(on)
  const nested = `${SURFACE}/repos/studio`
  const w = world(on, nested)
  studio(w, nested, '\n', ['studio'])
  surfaceAt(w, SURFACE)

  await openBoard($)
  const ui = await board($)
  const text = await words(ui)
  expect(text).toContain('studio')
  expect(text).toContain('1 live')
  expect(text).not.toContain('4 live')
  await ui.unmount()
})

const NO_SURFACE = `This project plans in the surface at ${POINTER_URL} (projects/studio); no checkout of it was found above or beside ${STUDIO}: `

for (const [what, beside] of [
  ['a sibling holding the project but another origin', true],
  ['no candidate at all', false],
] as const) {
  test(`with ${what} the pane says so in one line, draws no board, and a press finds the surface once cloned`, async ($, on) => {
    mock.clock(on)
    const w = world(on, STUDIO)
    studio(w)
    w.put(`${STUDIO}/.agents/changes/STATUS.json`, index({ active_crs: 7 }))
    if (beside) surfaceAt(w, SURFACE, 'https://github.com/o/elsewhere')

    await openBoard($)
    const ui = await board($)
    const text = await words(ui)
    expect(text).toContain(NO_SURFACE)
    expect(text).toContain('clone it beside the project, or start the session in the surface.')
    expect(text).toContain('Refresh')
    expect(text).not.toContain('live')
    expect(w.calls.stat).not.toContain(`${STUDIO}/.agents/changes/STATUS.json`)

    surfaceAt(w, SURFACE)
    await ui.press(REFRESH)
    const shown = await words(ui)
    expect(shown).toContain('1 live')
    expect(shown).not.toContain(NO_SURFACE)
    await ui.unmount()
  })
}

test('two checkouts of the surface are named, and none is picked', async ($, on) => {
  mock.clock(on)
  const w = world(on, STUDIO)
  studio(w, STUDIO, '\n', ['studio', 'surface', 'surface-copy'])
  surfaceAt(w, SURFACE)
  surfaceAt(w, `${SURFACE}-copy`)

  await openBoard($)
  const ui = await board($)
  const text = await words(ui)
  expect(text).toContain(`Several checkouts of the surface at ${POINTER_URL} hold projects/studio: ${SURFACE}, ${SURFACE}-copy.`)
  expect(text).not.toContain('live')
  expect(text).toContain('Refresh')
  await ui.unmount()
})

for (const [what, agents] of [
  ['an AGENTS.md with no planning line', '# Rules\n- planning: https://example.com/x\n- planning rule: none\n'],
  ['no AGENTS.md', null],
] as const) {
  test(`with ${what} the project's own folder is read, and no origin is asked`, async ($, on) => {
    mock.clock(on)
    const w = world(on)
    w.put(INDEX, index())
    if (agents !== null) w.put(`${ROOT}/AGENTS.md`, agents)

    await openBoard($)
    const ui = await board($)
    expect(await words(ui)).toContain('1 live')
    expect(w.calls.stat).toContain(INDEX)
    expect(w.calls.run.filter(c => c.argv[1] === 'remote')).toEqual([])
    await ui.unmount()
  })
}

test("the surface's board keys are read from the surface's git folder", async ($, on) => {
  mock.clock(on)
  const w = world(on, STUDIO)
  studio(w)
  surfaceAt(w, SURFACE, 'git@github.com:o/surface.git', { services: services() })
  w.put(`${SURFACE}/.git/chantier/board.json`, { key: KEY, read_key: READ_KEY, board: { pid: 1 } })

  await openBoard($)
  const ui = await board($)
  await ui.press({ key: 'fold-studio|services' })
  expect(await links(ui)).toContain(`http://192.168.1.5:8765/?k=${KEY}`)
  expect(w.calls.run).toContainEqual({ argv: ['git', 'rev-parse', '--path-format=absolute', '--git-common-dir'], cwd: SURFACE })
  await ui.unmount()
})

test('a Windows drive path and a CRLF pointer line find the same board', async ($, on) => {
  mock.clock(on)
  const w = world(on, 'C:/work/studio')
  studio(w, 'C:/work/studio', '\r\n')
  surfaceAt(w, 'C:/work/surface')

  await openBoard($)
  const ui = await board($)
  const text = await words(ui)
  expect(text).toContain('studio')
  expect(text).toContain('1 live')
  expect(text).not.toContain('4 live')
  await ui.unmount()
})

// ---- where the board is: the project's path, and the plan's when it is not the project ----

const paths = (code: string, plan: string | null) => ({ project_path: code, plan_path: plan })
const PLACES: [string, (w: ReturnType<typeof world>) => [string, string | null][], string][] = [
  [
    "a project's own folder",
    w => {
      w.put(INDEX, index(paths(ROOT, null)))
      return [[ROOT, null]]
    },
    ROOT,
  ],
  [
    'a project with a planning pointer',
    w => {
      studio(w)
      surfaceAt(w, SURFACE, undefined, paths(STUDIO, `${SURFACE}/projects/studio`))
      return [[STUDIO, `${SURFACE}/projects/studio`]]
    },
    STUDIO,
  ],
  [
    'a session in the surface with two projects',
    w => {
      surface(w)
      w.put(`${ROOT}/projects/demo/changes/STATUS.json`, index(paths('/code/demo', `${ROOT}/projects/demo`)))
      w.put(`${ROOT}/projects/other/changes/STATUS.json`, index(paths('/code/other', `${ROOT}/projects/other`)))
      return [
        ['/code/demo', `${ROOT}/projects/demo`],
        ['/code/other', `${ROOT}/projects/other`],
      ]
    },
    ROOT,
  ],
]
for (const [name, place, cwd] of PLACES) {
  test(`the board says the project's path, and the plan's only in a surface: ${name}`, async ($, on) => {
    mock.clock(on)
    const w = world(on, cwd)
    const shown = place(w)

    await openBoard($)
    const ui = await board($)
    const text = await words(ui)
    for (const [code, plan] of shown) {
      expect(text).toContain(`Project  ${code}`)
      if (plan !== null) expect(text).toContain(`Plan  ${plan}`)
    }
    if (shown.every(([, plan]) => plan === null)) expect(text).not.toContain('Plan  ')
    await ui.unmount()
  })
}

test('an index without the paths draws neither line and no error', async ($, on) => {
  mock.clock(on)
  const w = world(on)
  w.put(INDEX, index())

  await openBoard($)
  const ui = await board($)
  const text = await words(ui)
  expect(text).toContain('1 live')
  expect(text).not.toContain('Project  ')
  expect(text).not.toContain('Plan  ')
  await ui.unmount()
})
