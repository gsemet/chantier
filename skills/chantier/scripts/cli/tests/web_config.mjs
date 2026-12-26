// Runs the Configuration page's logic for a Python test (`test_web_config.py`): the client's own
// modules under Node, browser globals stubbed, on a view the board answered, given as JSON on stdin
// with the act to run: `draw` (each host's flows, a role no flow names added), `change`
// ("Everywhere, replace" and the list changes), `save` (a two-file save whose surface write the
// board refuses), `stale` (two-file saves over a file another writer changed), `machines` (the
// environments' rows, a list the board refuses, and their section), `moved` (a list of machines
// another writer changes under the page, a row emptied, a board that fails) or `flight` (the rows
// changed while a Save waits for the board). Prints what it read, as JSON.
import { pathToFileURL } from 'node:url';

const stub = (name, value) =>
  Object.defineProperty(globalThis, name, { value, configurable: true });
stub('matchMedia', () => ({ matches: false, addEventListener() {} }));
stub('localStorage', { getItem: () => null, setItem() {}, removeItem() {} });
stub('document', {
  documentElement: {},
  addEventListener() {},
  querySelector: () => null,
  getElementById: () => null,
});
stub('window', globalThis);
stub('location', { search: '?transport=http', hash: '', pathname: '/' });

const root = `${pathToFileURL(process.argv[2]).href}/`;
const load = (path) => import(new URL(path, root).href);
const { textOf } = await load('js/core/dom.js');
const words = await load('js/model/words.js');
const choices = await load('js/model/choices.js');
const flows = await load('js/views/config-flows.js');
const page = await load('js/views/config-page.js');
const changes = await load('js/views/config-save.js');
const envs = await load('js/views/config-environments.js');
const rows = await load('js/model/environments.js');
words.setLanguage('en');

let input = '';
for await (const chunk of process.stdin) input += chunk;
const { act, view } = JSON.parse(input);
const rowOf = (hostId, role) => view.hosts[hostId].roles.find((r) => r.role === role);

// Each host's cards by flow, and the roles whose card says it starts as a generic agent.
function draw() {
  const out = {};
  for (const [hostId, held] of Object.entries(view.hosts)) {
    const host = { ...held, roles: [...held.roles, { ...rowOf(hostId, 'coder'), role: 'newcomer' }] };
    const drawn = textOf(
      flows.flows({ host, hostId, focus: null, writable: true, pending: new Set(), editorOf: () => '' }),
    );
    const cards = {};
    for (const section of drawn.split('<section class="fsec" data-flow="').slice(1)) {
      cards[section.split('"')[0]] = [...section.matchAll(/data-role-card="([\w-]+)"/g)].map(
        (m) => m[1],
      );
    }
    const generic = [...drawn.matchAll(/data-role-card="([\w-]+)"[\s\S]*?<\/button>/g)]
      .filter((m) => m[0].includes(words.t('config.generic_card')))
      .map((m) => m[1]);
    out[hostId] = { roles: host.roles.map((r) => r.role), cards, generic };
  }
  return out;
}

function change() {
  const every = (hostId, from, to) =>
    Object.fromEntries(
      page.everyChanges(view, hostId, from, to).map((c) => [`${c.role}.${c.key}`, c.value]),
    );
  const offered = textOf(page.everywhere(view, 'claude', {}, true));
  const host = view.hosts.t3code;
  const list = choices.listOf(rowOf('t3code', 'spec-critic'), 'model');
  return {
    offered: [...offered.split('</select>')[0].matchAll(/value="([^"]+)"/g)].map((m) => m[1]),
    claude: every('claude', 'claude-sonnet-5-6', 'newest-opus'),
    t3code: every('t3code', 'gpt-6.2-astra', 'newest-opus'),
    moved: choices.moveUp(list, 1),
    removed: choices.removeAt(list, 1),
    added: choices.putAt(list, list.length, 'gpt-6.1-sol'),
    replaced: choices.replaced(host, list, 'gemini-4-neon', 'gpt-6.1-sol'),
    literal: choices.describe(host, 't3code', 'sol'),
    bare: choices.describe(view.hosts.claude, 'claude', 'sonnet'),
  };
}

// The board's answers: every dry run accepted, the project's write done, the surface's refused.
async function save() {
  stub('fetch', async (path, { body }) => {
    const args = JSON.parse(body);
    const answer = (status, held) => ({ ok: status === 200, status, json: async () => held });
    if (path.endsWith('config.get')) return answer(200, { data: view });
    if (args.dry_run) return answer(200, { data: { ok: true, view } });
    if (args.changes[0].key.startsWith('surface.'))
      return answer(409, { error: 'surface refused' });
    return answer(200, { data: { ok: true, lines: ['project written'] } });
  });
  changes.reset('demo');
  await changes.load();
  await changes.judge(() => [
    { host: 'claude', role: 'coder', key: 'model', value: ['newest-opus'] },
    { key: 'surface.slots', value: 5 },
  ]);
  const held = [changes.draft.pending.length, changes.draft.surface.length];
  await changes.save();
  const { saved, lines, pending, surface } = changes.draft;
  return { held, saved, lines, pending, surface, said: words.t('config.saved_project') };
}

// A board whose two files carry a hash, checked at each write; `move(file)` is another writer's.
async function stale() {
  const sha = { project: view.sha256, surface: view.surface.sha256 };
  const writes = [];
  const move = (file) => (sha[file] += '+');
  const now = () => ({ ...view, sha256: sha.project, surface: { ...view.surface, sha256: sha.surface } });
  stub('fetch', async (path, { body }) => {
    const args = JSON.parse(body);
    const answer = (status, held) => ({ ok: status === 200, status, json: async () => held });
    if (path.endsWith('config.get')) return answer(200, { data: now() });
    const file = args.changes[0].key.startsWith('surface.') ? 'surface' : 'project';
    if (args.base_sha256 !== sha[file]) return answer(409, { error: `${file} moved`, data: { error: `${file} moved`, stale: true } });
    if (args.dry_run) return answer(200, { data: { ok: true, view: now() } });
    writes.push(file);
    move(file);
    return answer(200, { data: { ok: true, lines: [`${file} written`] } });
  });
  const out = {};
  for (const moved of ['surface', 'project', 'both']) {
    changes.reset('demo');
    await changes.load();
    await changes.judge(() => [
      { host: 'claude', role: 'coder', key: 'model', value: ['newest-opus'] },
      { key: 'surface.slots', value: 5 },
    ]);
    for (const file of moved === 'both' ? ['project', 'surface'] : [moved]) move(file);
    writes.length = 0;
    await changes.save();
    const { saved, lines, pending, surface } = changes.draft;
    out[moved] = { saved, lines, pending: pending.length, surface: surface.length, writes: [...writes] };
    await changes.save();
    out[moved].next = [...writes];
  }
  return { ...out, said: words.t('config.saved_project') };
}

// A board that refuses a list with a nameless machine, on its row.
async function machines() {
  const writes = [];
  stub('fetch', async (path, { body }) => {
    const args = JSON.parse(body);
    const answer = (status, held) => ({ ok: status === 200, status, json: async () => held });
    if (path.endsWith('config.get')) return answer(200, { data: view });
    const list = args.changes.find((c) => c.key === 'environments')?.value ?? [];
    const row = list.findIndex((e) => !e.name);
    if (row >= 0) {
      const text = 'no name';
      return answer(409, { error: text, data: { error: text, rows: [{ row, text }] } });
    }
    if (!args.dry_run) writes.push(args.changes);
    return answer(200, { data: { ok: true, lines: ['written'], view } });
  });
  changes.reset('demo');
  await changes.load();
  const ask = () => [{ key: 'environments', value: rows.listValue(changes.rows()) }];
  const lab = { ...rows.blankRow('n1'), name: 'Lab', tags: ' a, b ,', slots: '2', main: true };
  changes.editRows((list) => [...list, lab, rows.blankRow('n2')]);
  await changes.judge(() => [{ key: 'surface.slots', value: 5 }]);
  await changes.judge(ask);
  const accepted = changes.draft.surface.find((c) => c.key === 'environments').value;
  changes.editRows((list) => rows.marked([...list, { ...rows.blankRow('n3'), slots: 'x' }], 'n3', true));
  await changes.judge(ask);
  const { draft } = changes;
  const refused = { rows: draft.refused, held: draft.surface.map((c) => c.key) };
  const shown = changes.shownView();
  const bar = textOf(page.dock(shown, 'claude', true));
  const section = textOf(envs.environments(shown, true));
  await changes.save();
  const off = textOf(envs.environments(shown, false));
  const none = textOf(envs.environments({ ...shown, surface: null }, true));
  await changes.cancel();
  return {
    accepted,
    refused,
    saveOff: /data-save [^>]*disabled/.test(bar),
    said: /class="env-say note bad">no name</.test(section),
    marks: [...section.matchAll(/data-env-rm="(\w+)"/g)].map((m) => m[1]),
    fields: [...off.matchAll(/<(?:input|button)[^>]*>/g)].every((m) => /disabled/.test(m[0])),
    none,
    writes,
    after: { rows: changes.rows(), refused: changes.draft.refused, held: changes.draft.surface },
  };
}

// A board over a file of machines that another writer changes; `down` makes its dry runs fail.
async function moved() {
  const machine = (name, more) => ({ name, tags: [], slots: 1, about: '', main: false, ...more });
  let file = [machine('A', { tags: ['big, fast'] }), machine('B'), machine('C')];
  let sha = view.surface.sha256;
  let down = false;
  const writes = [];
  const now = () => ({ ...view, surface: { ...view.surface, sha256: sha, environments: file } });
  stub('fetch', async (path, { body }) => {
    const args = JSON.parse(body);
    const answer = (status, held) => ({ ok: status === 200, status, json: async () => held });
    if (path.endsWith('config.get')) return answer(200, { data: now() });
    if (down) return answer(500, {});
    const list = args.changes.find((c) => c.key === 'environments')?.value;
    if (list && args.base_sha256 !== sha)
      return answer(409, { error: 'moved', data: { error: 'moved', stale: true } });
    const row = list?.findIndex((e) => !Object.keys(e).length) ?? -1;
    if (row >= 0) {
      const data = { error: 'empty', rows: [{ row, text: 'empty' }] };
      return answer(409, { error: 'empty', data });
    }
    if (!args.dry_run && list) {
      writes.push(list);
      file = list.map((e) => machine(e.name, e));
      sha += '+';
    }
    return answer(200, { data: { ok: true, view: now(), lines: ['written'] } });
  });
  const ask = () => [{ key: 'environments', value: rows.listValue(changes.rows()) }];
  const type = async (name, typed) => {
    changes.editRows((list) => list.map((r) => (r.name === name ? { ...r, ...typed } : r)));
    await changes.judge(ask);
  };
  const names = () => changes.rows().map((r) => r.name);
  const out = {};
  changes.reset('demo');
  await changes.load();
  changes.editRows((list) => list.filter((r) => r.name !== 'B'));
  await type('C', { slots: '2' });
  await changes.judge(() => [{ host: 'claude', role: 'coder', key: 'model', value: ['newest-opus'] }]);
  file = [...file, machine('ByHand')];
  sha += '+';
  await changes.save();
  out.shown = names();
  out.unwritten = writes.length;
  await changes.save();
  out.written = writes.at(-1);
  // a row of the file emptied is refused, not dropped
  await type('C', { name: '', slots: '' });
  out.emptied = { rows: Object.values(changes.draft.refused ?? {}), names: names() };
  await changes.cancel();
  // a failure no row is about: the bar names the list and Save asks again
  down = true;
  await type('C', { slots: '3' });
  const bar = textOf(page.dock(changes.shownView(), 'claude', true));
  out.failed = { named: bar.includes('Environments'), off: /data-save [^>]*disabled/.test(bar) };
  down = false;
  writes.length = 0;
  await changes.save();
  out.retried = writes.map((list) => list.find((e) => e.name === 'C')?.slots);
  return out;
}

// What can be done to the rows, as the page's handlers do it on the ids drawn at the Save click, and
// whether a list of machines shows it. `blank` is "Add" with nothing typed: a row, not yet a change.
const named = (list, name) => list.find((e) => e.name === name);
const set = (id, typed) => (list) => list.map((r) => (r.id === id ? { ...r, ...typed } : r));
const ACTIONS = {
  none: { edits: () => [] },
  type: {
    edits: (id) => [set(id.B, { about: 'typed' })],
    seen: (list) => named(list, 'B')?.about === 'typed',
  },
  remove: {
    edits: (id) => [(list) => list.filter((r) => r.id !== id.C)],
    seen: (list) => !named(list, 'C'),
  },
  mark: {
    edits: (id) => [(list) => rows.marked(list, id.B, true)],
    seen: (list) => named(list, 'B')?.main === true && !named(list, 'A')?.main,
  },
  add: {
    edits: () => [
      (list) => [...list, rows.blankRow('new')],
      set('new', { name: 'Rig', slots: '1' }),
    ],
    seen: (list) => named(list, 'Rig')?.slots === 1,
  },
  blank: { edits: () => [(list) => [...list, rows.blankRow('new')]] },
};

// How the Save goes: the files with a change pending, the request the action is made during, what
// another writer moved before the click and whether the board refuses the surface's write.
const SAVES = {
  alone: { files: ['surface'], during: 'surface' },
  first: { files: ['project', 'surface'], during: 'project' },
  second: { files: ['project', 'surface'], during: 'surface' },
  secondMoved: { files: ['project', 'surface'], during: 'surface', moved: true },
  stale: { files: ['surface'], during: 'surface', moved: true },
  refused: { files: ['surface'], during: 'surface', refuse: true },
  project: { files: ['project'], during: 'project' },
  projectMoved: { files: ['project'], during: 'project', moved: true },
};

async function flown(how, action) {
  const machine = (name, more) => ({ name, tags: [], slots: 1, about: '', main: false, ...more });
  let list = [machine('A', { main: true }), machine('B'), machine('C')];
  const sha = { project: view.sha256, surface: view.surface.sha256 };
  const now = () => ({
    ...view,
    sha256: sha.project,
    surface: { ...view.surface, sha256: sha.surface, environments: list },
  });
  let during = null;
  let refuse = how.refuse;
  stub('fetch', async (path, { body }) => {
    const args = JSON.parse(body);
    const answer = (status, held) => ({ ok: status === 200, status, json: async () => held });
    if (path.endsWith('config.get')) return answer(200, { data: now() });
    const file = args.changes[0].key.startsWith('surface.') ||
      args.changes[0].key === 'environments' ? 'surface' : 'project';
    if (!args.dry_run && file === how.during) {
      during?.();
      during = null;
    }
    if (args.base_sha256 !== sha[file])
      return answer(409, { error: 'moved', data: { error: 'moved', stale: true } });
    if (args.dry_run) return answer(200, { data: { ok: true, view: now() } });
    if (file === 'surface' && refuse) return answer(409, { error: 'refused' });
    const found = args.changes.find((c) => c.key === 'environments');
    if (found) list = found.value.map((e) => machine(e.name, e));
    sha[file] += '+';
    return answer(200, { data: { ok: true, lines: ['written'] } });
  });
  const ask = () => [{ key: 'environments', value: rows.listValue(changes.rows()) }];
  changes.reset('demo');
  await changes.load();
  const id = Object.fromEntries(changes.rows().map((r) => [r.name, r.id]));
  if (how.files.includes('project'))
    await changes.judge(() => [{ host: 'claude', role: 'coder', key: 'model', value: ['x'] }]);
  if (how.files.includes('surface')) {
    changes.editRows(set(id.A, { slots: '9' }));
    await changes.judge(ask);
  }
  if (how.moved) {
    list = [...list, machine('ByHand')];
    sha.surface += '+';
  }
  const queued = [];
  during = () => {
    for (const edit of action.edits(id)) changes.editRows(edit);
    if (action.edits(id).length) queued.push(changes.judge(ask));
  };
  await changes.save();
  await Promise.all(queued);
  const shown = rows.listValue(changes.rows());
  const held = changes.draft.surface.find((c) => c.key === 'environments')?.value;
  const out = {
    shown,
    held,
    blank: changes.rows().some((r) => !r.name),
    bar: textOf(page.dock(changes.shownView(), 'claude', true)).includes('data-save'),
    other: !how.moved || Boolean(named(changes.rows(), 'ByHand')),
    early: action.seen?.(list) ?? false,
  };
  refuse = false;
  await changes.save();
  return { ...out, file: list };
}

// Every action against every way a Save goes; the lines name what did not survive.
async function flight() {
  const lost = [];
  for (const [save, how] of Object.entries(SAVES)) {
    for (const [name, action] of Object.entries(ACTIONS)) {
      const got = await flown(how, action);
      const say = (ok, what) => ok || lost.push(`${save} ${name}: ${what}`);
      if (action.seen) {
        say(action.seen(got.shown), 'not on screen');
        say(got.held && action.seen(got.held), 'not judged');
        say(got.bar, 'not in the Save bar');
        say(!got.early, 'written before its own Save');
        say(action.seen(got.file), 'not written by the next Save');
      }
      if (name === 'blank') say(got.blank, 'the added row is gone');
      // another writer's machine stays, unless the page dropped its change and shows their list
      if (how.files.length > 1 || action.seen) say(got.other, "another writer's machine is gone");
    }
  }
  return { lost };
}

const acts = { draw, change, save, stale, machines, moved, flight };
process.stdout.write(JSON.stringify(await acts[act]()));
