// Runs the Configuration page's logic for a Python test (`test_web_config.py`): the client's own
// modules under Node, browser globals stubbed, on a view the board answered, given as JSON on stdin
// with the act to run: `draw` (each host's flows, a role no flow names added), `change`
// ("Everywhere, replace" and the list changes), `save` (a two-file save whose surface write the
// board refuses) or `stale` (two-file saves over a file another writer changed). Prints what it
// read, as JSON.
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

const acts = { draw, change, save, stale };
process.stdout.write(JSON.stringify(await acts[act]()));
