// Renders Triage's last column, its cards and the Batch page's paused banner for a Python test,
// from fixture states given as JSON on stdin ({ name: { lang, state, drops } }). Prints
// { name: { triage, batch, drops } }: the HTML each view builds and, for each `[slug, target]` of
// `drops`, whether the client writes anything (`dropWrites`, the one rule move.js and groups.js
// share). Browser globals the modules read at import are stubbed; nothing here draws.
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

const root = `${pathToFileURL(process.argv[2]).href}/`;
const load = (path) => import(new URL(path, root).href);
const { textOf } = await load('js/core/dom.js');
const words = await load('js/model/words.js');
const store = await load('js/core/store.js');
const model = await load('js/model/triage.js');
const triage = await load('js/views/triage.js');
const batch = await load('js/views/batch.js');

let input = '';
for await (const chunk of process.stdin) input += chunk;
const out = {};
for (const [name, { lang = 'en', state, drops = [] }] of Object.entries(JSON.parse(input))) {
  words.setLanguage(lang);
  store.update({
    labelFilter: [],
    selection: [],
    pending: [],
    batchTab: 'kanban',
    batchId: null,
    project: 'p',
    now: '2026-12-12T10:00:00Z',
    ...state,
  });
  const now = store.snapshot();
  out[name] = {
    triage: textOf(triage.render(now)),
    batch: textOf(batch.render(now)),
    drops: drops.map(([slug, to]) => model.dropWrites(now.data.backlog, slug, to)),
  };
}
process.stdout.write(JSON.stringify(out));
