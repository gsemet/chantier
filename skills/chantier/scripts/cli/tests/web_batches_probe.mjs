// Runs the Batches page's pure and near-pure code under Node for a Python test: the centring
// module, the page's render (columns, order, filter, keys) and the graph's per-column light.
// Prints one JSON object. Browser globals the modules read at import are stubbed; nothing draws.
import { pathToFileURL } from 'node:url';

const stub = (name, value) =>
  Object.defineProperty(globalThis, name, { value, configurable: true });
stub('matchMedia', () => ({ matches: false, addEventListener() {} }));
const stored = new Map();
stub('localStorage', {
  getItem: (k) => stored.get(k) ?? null,
  setItem: (k, v) => stored.set(k, v),
  removeItem: (k) => stored.delete(k),
});
let pageWidth = null; // the `page` container's width, none before the view is there
stub('document', {
  documentElement: {},
  addEventListener() {},
  querySelector: () => null,
  getElementById: (id) => (id === 'view' && pageWidth ? { clientWidth: pageWidth } : null),
});
// `--gfill` is the sheet's mark of a narrow page on the box (`css/views/batch-graph.css`)
stub('getComputedStyle', () => ({
  paddingLeft: '0px',
  paddingRight: '0px',
  getPropertyValue: (name) => (name === '--gfill' && pageWidth <= 760 ? '1' : ''),
}));
let address = '';
stub('history', { state: null, replaceState: (_s, _t, url) => (address = url) });
stub('location', { search: '', hash: '', pathname: '/', origin: 'http://x', href: 'http://x/' });
stub('window', globalThis);

const root = `${pathToFileURL(process.argv[2]).href}/`;
const load = (path) => import(new URL(path, root).href);
const { centreFor, scrollFor, signature, stopsFollowing } = await load('js/model/centring.js');
const { edges, isMet } = await load('js/model/semantics.js');
const { metEdges } = await load('js/model/targets.js');
const { textOf } = await load('js/core/dom.js');
const words = await load('js/model/words.js');
const page = await load('js/views/batches.js');
const graph = await load('js/views/batch-graph.js');
const view = await load('js/views/batch-graph-view.js');

const out = {};
out.centres = [
  centreFor({ mid: 300, top: 40, bottom: 440, scrollTop: 0, max: 1600 }), // free: the band's middle
  centreFor({ mid: 100, top: 40, bottom: 440, scrollTop: 0, max: 1600 }), // near the top: 0
  centreFor({ mid: 900, top: 40, bottom: 440, scrollTop: 1500, max: 1600 }), // near the end: max
  centreFor({ mid: 100, top: 40, bottom: 440, scrollTop: 0, max: -50 }), // nothing to scroll: 0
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
  [...textOf(graph.graphBlock(rows, batch, '2026-12-12T10:00:00Z', { scope })).matchAll(/data-key="([^"]+)"/g)].map((m) => m[1]);
out.keys = [keys('alpha:'), keys('beta:')];

// the view's width ladder and its bands
out.ladders = {
  many: view.ladderOf(false, 2000),
  one: view.ladderOf(true, 2000),
  oneNarrow: view.ladderOf(true, 600),
  manyNarrow: view.ladderOf(false, 100),
};
const l600 = view.ladderOf(true, 600);
out.steps = {
  down: view.stepFrom(l600, 600, -1),
  up: view.stepFrom(l600, 600, 1),
};
// a narrow page of the Batches page: capped at the box, the widest step filling it (`null` in JSON:
// no width chosen), for a box under 400, one between 400 and 540 and one over 540
const fill = (await load('js/model/graph-widths.js')).FILL;
const [phone, between, tablet] = [340, 500, 676].map((box) => view.ladderOf(false, box, true));
out.narrow = {
  ladders: [phone, between, tablet],
  steps: {
    phone: [view.stepFrom(phone, fill, -1), view.stepFrom(phone, fill, 1), view.stepFrom(phone, 124, -1)],
    kept: view.stepFrom(phone, 400, 1), // as wide as the box or wider: it fills, `+` is off
    tablet: [view.stepFrom(tablet, fill, -1), view.stepFrom(tablet, 400, 1), view.stepFrom(tablet, 540, 1)],
  },
  one: view.ladderOf(true, 600, true),
};
// the same through the page's own flow: the width drawn (`width`), the buttons (`steps`), a press
// (`keep`), the browser's kept width and the address's `z=`
const layout = await load('js/views/batch-graph-layout.js');
const state = await load('js/views/batch-graph-state.js');
const store = await load('js/core/store.js');
store.update({ view: 'batches' });
const many = (boxWidth) => {
  const drawnAt = {};
  const nodes = {
    '.gview': { classList: { contains: () => false } },
    '.gbox': { clientWidth: boxWidth },
    '.gcols': { style: { setProperty: (name, value) => (drawnAt[name] = value) } },
  };
  return { drawnAt, querySelector: (sel) => nodes[sel] ?? null };
};
const z = () => new URLSearchParams(address.split('?')[1] ?? '').get('z');
const flow = (page, box) => {
  pageWidth = page;
  stored.clear();
  state.reset();
  address = '';
  const root = many(box);
  const seen = () => {
    layout.width(root);
    const { ladder, want } = layout.steps(root);
    const can = (way) => view.stepFrom(ladder, want, way) !== null;
    return [root.drawnAt['--gw'], can(-1), can(1), z()];
  };
  const press = (way) => {
    const { ladder, want } = layout.steps(root);
    state.keep(false, view.stepFrom(ladder, want, way));
    return seen();
  };
  const choose = (step) => {
    state.keep(false, step);
    return seen();
  };
  return { seen, press, choose };
};
const opened = (page, box) => {
  const f = flow(page, box);
  return [f.seen(), f.press(-1), f.press(1), f.choose(400), f.choose(540)];
};
out.flow = { phone: opened(366, 340), tablet: opened(700, 676), wide: opened(1400, 1360).slice(0, 4) };
// an address's width on a narrow page stays in the address
pageWidth = 700;
stored.clear();
address = '';
store.update({ zoomAsked: '400' });
state.adoptWidth(false);
out.flow.adopted = z();
const grow = [row('CR-1', 'merged'), row('CR-2', 'working'), row('CR-3', 'queued'), row('CR-4', 'queued')];
const bands = (html) => {
  const t = textOf(html);
  return [...t.matchAll(/data-band="(\w+)"/g)].map((m) => m[1]);
};
const live = graph.graphBlock(grow, { id: 'b', state: 'running', crs: grow }, '2026-12-12T10:00:00Z', { scope: 'x:' });
out.liveBands = bands(live);
const bare = [row('CR-1', 'merged')];
out.emptyBands = bands(graph.graphBlock(bare, { id: 'b', state: 'running', crs: bare }, '2026-12-12T10:00:00Z', { scope: 'x:' }));
out.emptyText = textOf(graph.graphBlock(bare, { id: 'b', state: 'running', crs: bare }, '2026-12-12T10:00:00Z', { scope: 'x:' })).replace(/<[^>]*>/g, ' ');
out.closedBands = bands(graph.graphBlock(grow, { id: 'b', state: 'closed', crs: grow }, '2026-12-12T10:00:00Z', { scope: 'x:', recorded: true }));
out.legend = [view.legendStates(grow), view.legendStates(bare)];
// the arrows: met when the origin is merged or done, never for a cancelled or abandoned one
const origin = (state) => ({ ...row('A', state) });
out.met = ['merged', 'done', 'cancelled', 'abandoned', 'working', 'queued'].map((s) => isMet(origin(s)));
const chain = [row('A', 'merged'), row('B', 'working', { after: ['A'] }), row('C', 'queued', { after: ['B', 'A'] })];
out.edges = edges(chain);
out.metEdges = metEdges(chain);
// the arrows drawn: the markup `drawEdges` writes into the layer, read as a browser would read each
// path's class (the value between its quotes)
stub('CSS', { escape: (s) => s });
const rect = (top) => ({ top, bottom: top + 40, left: 0, right: 100, width: 100, height: 40 });
const cards = chain.map((r, i) => ({ dataset: { id: r.cr }, getBoundingClientRect: () => rect(i * 60) }));
const layer = { innerHTML: '', setAttribute() {} };
const plane = {
  scrollWidth: 300,
  scrollHeight: 200,
  clientWidth: 300,
  getBoundingClientRect: () => ({ top: 0, left: 0, right: 300, bottom: 200, width: 300, height: 200 }),
  querySelector: (sel) => cards.find((n) => sel.includes(`"${n.dataset.id}"`)) ?? null,
  querySelectorAll: (sel) => (sel === '.node' ? cards : []),
};
const drawn = {
  dataset: { col: 'arrows' },
  querySelector: (sel) => ({ '.graph': plane, 'svg.edges:not(.top)': layer })[sel] ?? null,
  querySelectorAll: (sel) => (sel === 'svg.edges' ? [layer] : []),
};
graph.drawEdges(drawn, chain);
out.arrows = [...layer.innerHTML.matchAll(/<path class="([^"]*)" data-from="([^"]+)" data-to="([^"]+)"/g)].map(
  (m) => [m[2], m[3], m[1]],
);
out.arrowPaths = (layer.innerHTML.match(/<path /g) ?? []).length;
// the following: a sideways drag that drifts a few pixels stops nothing
const base = { theirs: true, following: true, closed: false };
out.stops = [
  stopsFollowing({ ...base, moved: 3 }),
  stopsFollowing({ ...base, moved: 40 }),
  stopsFollowing({ ...base, moved: 40, theirs: false }),
  stopsFollowing({ ...base, moved: 40, closed: true }),
  stopsFollowing({ ...base, moved: 40, following: false }),
];
process.stdout.write(JSON.stringify(out));
