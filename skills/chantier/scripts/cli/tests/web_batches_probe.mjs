// Runs the Batches page's pure and near-pure code under Node for a Python test: the centring
// module, the page's render (columns, order, filter, keys) and the graph's per-column light.
// Prints one JSON object. Browser globals the modules read at import are stubbed; nothing draws.
import { pathToFileURL } from 'node:url';

const stub = (name, value) =>
  Object.defineProperty(globalThis, name, { value, configurable: true });
stub('matchMedia', () => ({ matches: false, addEventListener() {} }));
stub('localStorage', { getItem: () => null, setItem() {}, removeItem() {} });
stub('document', { documentElement: {}, addEventListener() {}, querySelector: () => null });
stub('location', { search: '', hash: '', pathname: '/', origin: 'http://x', href: 'http://x/' });
stub('window', globalThis);

const root = `${pathToFileURL(process.argv[2]).href}/`;
const load = (path) => import(new URL(path, root).href);
const { targetOf, scrollFor, signature } = await load('js/model/centring.js');
const { textOf } = await load('js/core/dom.js');
const words = await load('js/model/words.js');
const page = await load('js/views/batches.js');
const graph = await load('js/views/batch-graph.js');

const out = {};
out.targets = [
  targetOf({ finished: { top: 0, bottom: 300 }, coming: { top: 340, bottom: 600 } }),
  targetOf({ finished: { top: 0, bottom: 300 } }),
  targetOf({ coming: { top: 40, bottom: 600 } }),
  targetOf({ finished: { top: 0, bottom: 300 }, progress: { top: 320, bottom: 520 }, coming: { top: 540, bottom: 800 } }),
  targetOf({}),
];
out.scrolls = [
  scrollFor(100, 400, 2000), // near the top: stops at 0
  scrollFor(1000, 400, 2000), // free
  scrollFor(1950, 400, 2000), // near the end: stops at content - height
  scrollFor(100, 400, 300), // content fits: 0
];
const row = (cr, state, extra = {}) => ({ cr, state, cost_usd: 1, times: {}, folder: cr, title: cr, ...extra });
const a = [row('CR-1', 'merged'), row('CR-2', 'working'), row('CR-3', 'queued')];
const b = a.map((c) => ({ ...c, cost_usd: 99, age: 12 }));
const c = a.map((x) => (x.cr === 'CR-2' ? { ...x, state: 'merged' } : x));
out.sig = [signature(a), signature(b), signature(c)];

const project = (id, state, extra = {}) => ({
  id,
  merged: 1,
  total: 3,
  spent_usd: 2,
  batch: state ? { id: `batch-${id}`, state } : null,
  ...extra,
});
const mk = (projects) => ({ board: { projects }, project: null, now: '2026-12-12T10:00:00Z' });
words.setLanguage('en');
const text = (projects) => {
  const html = page.render(mk(projects));
  return { text: textOf(html).replace(/<[^>]*>/g, ""), cols: [...textOf(html).matchAll(/data-col="([^"]+)"/g)].map((m) => m[1]) };
};
out.order = text([project('zeta', 'running'), project('alpha', 'paused'), project('mid', null), project('beta', 'closed'), project('gamma', 'running')]);
out.empty = text([project('alpha', null), project('beta', 'closed')]);

// the light is kept per column: the same CR number in two roots
const fakeRoot = (col) => {
  const node = { dataset: { id: 'CR-7' }, marks: [], classList: { toggle(n, on) { node.marks.push([n, on]); } } };
  return {
    node,
    dataset: { col },
    querySelectorAll: (sel) => (sel === '[data-id]' ? [node] : []),
    querySelector: () => null,
  };
};
const rows = [row('CR-7', 'working')];
const [pa, pb] = [fakeRoot('alpha'), fakeRoot('beta')];
graph.forgetLight();
graph.light(pa, rows, 'CR-7');
pa.node.marks.length = 0;
pb.node.marks.length = 0;
graph.relight(pa, rows);
graph.relight(pb, rows);
out.relit = [pa.node.marks.length > 0, pb.node.marks.length > 0];
graph.light(pb, rows, 'CR-7');
graph.light(pa, rows, null);
pa.node.marks.length = 0;
pb.node.marks.length = 0;
graph.relight(pa, rows);
graph.relight(pb, rows);
out.relitAfterClear = [pa.node.marks.length > 0, pb.node.marks.length > 0];

// scoped keys: the same CR in two projects gives distinct keys
const batch = { id: 'b', state: 'running', crs: rows };
const keys = (scope) =>
  [...textOf(graph.graphBlock(rows, batch, '2026-12-12T10:00:00Z', false, scope)).matchAll(/data-key="([^"]+)"/g)].map((m) => m[1]);
out.keys = [keys('alpha:'), keys('beta:')];
process.stdout.write(JSON.stringify(out));
