// Runs the Batch DAG's layout (`js/model/dag-layout.js`) and its markup (`js/views/batch-dag.js`)
// under Node for a Python test (`test_board_dag.py`). Prints one JSON object. Browser globals the
// modules read at import are stubbed; nothing draws.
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
const { layoutDag, SIZE, stripOrder } = await load('js/model/dag-layout.js');
const { related } = await load('js/model/semantics.js');
const { recordRows } = await load('js/model/history.js');
const { textOf } = await load('js/core/dom.js');
const { dagView } = await load('js/views/batch-dag.js');

// The snapshot of batch-36 the mock draws (work/prototypes/dag-mock.html): 17 CRs, 10 waits.
const SNAP = [
  [634, 'merged'], [637, 'merged'], [641, 'merged'], [644, 'merged'], [646, 'merged'],
  [647, 'queued'], [648, 'queued'], [642, 'merged'], [643, 'merged'], [640, 'merged'],
  [650, 'merged'], [638, 'working'], [645, 'working'], [649, 'queued'], [651, 'queued'],
  [654, 'queued'], [653, 'queued'],
];
const EDGES = [[642, 638], [642, 645], [642, 649], [638, 649], [638, 653], [643, 653], [649, 653], [640, 651], [640, 654], [650, 654]];
const id = (n) => `CR-${n}`;
const row = (cr, state, after = []) => ({
  cr, state, after, folder: `4-batch/2-actives/${cr.slice(3)}-slug-${cr.slice(3)}`, title: `Title of ${cr}`, cost_usd: 1, times: {},
});
const waits = (n) => EDGES.filter(([, b]) => b === n).map(([a]) => id(a));
const rows = SNAP.map(([n, s]) => row(id(n), s, waits(n)));

const box = (c) => ({ x0: c.x, y0: c.y, x1: c.x + c.w, y1: c.y + c.h });
const cubic = (p, t) => {
  const u = 1 - t;
  const k = [u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t];
  return [0, 1].map((i) => k.reduce((s, w, j) => s + w * p[j][i], 0));
};
const sample = (e, n = 24) => e.curves.flatMap((c) => Array.from({ length: n + 1 }, (_, i) => cubic(c, i / n)));
const inside = (b, [x, y]) => x > b.x0 + 0.5 && x < b.x1 - 0.5 && y > b.y0 + 0.5 && y < b.y1 - 0.5;

// How many sampled points of the routes fall inside a card's box (a route touches only its two ends).
function trespass(lay) {
  let n = 0;
  for (const e of lay.edges)
    for (const p of sample(e))
      for (const c of Object.values(lay.cards)) if (inside(box(c), p)) n++;
  return n;
}

// Pairs of routes that cross, by their sampled polylines (two routes may share an end card, not a point).
function crossed(lay) {
  const seg = (a, b, c, d) => {
    const s = (p, q, r) => (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]);
    return s(a, b, c) * s(a, b, d) < 0 && s(c, d, a) * s(c, d, b) < 0;
  };
  const lines = lay.edges.map((e) => sample(e, 40));
  let n = 0;
  for (let i = 0; i < lines.length; i++)
    for (let j = i + 1; j < lines.length; j++) {
      let hit = false;
      for (let a = 1; a < lines[i].length && !hit; a++)
        for (let b = 1; b < lines[j].length && !hit; b++)
          hit = seg(lines[i][a - 1], lines[i][a], lines[j][b - 1], lines[j][b]);
      if (hit) { n++; globalThis.PAIRS = (globalThis.PAIRS ?? []).concat([[lay.edges[i].from, lay.edges[i].to, lay.edges[j].from, lay.edges[j].to].join(" ")]); }
    }
  return n;
}

function overlaps(lay) {
  const worst = { overlap: false, gap: Infinity };
  const rowsOf = [...lay.layers, ...(lay.strip?.rows ?? [])];
  for (const ids of rowsOf) {
    const xs = ids.map((i) => lay.cards[i]).sort((a, b) => a.x - b.x);
    for (let k = 1; k < xs.length; k++) {
      const gap = xs[k].x - (xs[k - 1].x + xs[k - 1].w);
      worst.gap = Math.min(worst.gap, gap);
      if (gap < 0) worst.overlap = true;
    }
  }
  return worst;
}

// The ports of one side of a card: their x, in the order of the other end's x.
function portsOf(lay, id_, side) {
  const mine = side === 'out' ? 'from' : 'to';
  const other = side === 'out' ? 'to' : 'from';
  const list = lay.edges.filter((e) => e[mine] === id_);
  const at = (e) => (side === 'out' ? e.ring.x : e.head.x);
  return list
    .sort((a, b) => lay.cards[a[other]].x - lay.cards[b[other]].x)
    .map((e) => [e[other], Math.round(at(e) * 100) / 100]);
}

const out = {};
const lay = layoutDag(rows);
const num = (cr) => Number(cr.slice(3));
out.strip = lay.strip.ids.map(num);
out.layers = lay.layers.map((l) => l.map(num).sort((a, b) => a - b));
out.layerOrder = lay.layers.map((l) => l.map(num));
out.crossings = lay.crossings;
out.routesCrossing = crossed(lay);
out.trespass = trespass(lay);
out.overlap = overlaps(lay);
out.min = { gap: SIZE.gap, w: SIZE.w, h: SIZE.h };
out.cardSize = [...new Set(Object.values(lay.cards).map((c) => `${c.w}x${c.h}`))];
out.edgeCount = lay.edges.length;
out.met = Object.fromEntries(lay.edges.map((e) => [`${num(e.from)}>${num(e.to)}`, e.met]));
out.ports = {
  out642: portsOf(lay, id(642), 'out').map(([o, x]) => [num(o), x]),
  in653: portsOf(lay, id(653), 'in').map(([o, x]) => [num(o), x]),
  in649: portsOf(lay, id(649), 'in').map(([o, x]) => [num(o), x]),
};
out.cardX = Object.fromEntries(Object.entries(lay.cards).map(([k, c]) => [num(k), [c.x, c.y]]));
out.width = lay.width;
out.stripBelowLine = lay.strip.line;
out.layerTop = Math.min(...Object.values(lay.cards).filter((c) => c.layer === 0).map((c) => c.y));

// The strip's order on a record that mixes the groups: a queued CR, a working one, a merged one.
const mixed = [row('CR-1', 'queued'), row('CR-2', 'working'), row('CR-3', 'merged'), row('CR-4', 'cancelled'), row('CR-5', 'queued')];
out.mixedStrip = layoutDag(mixed).strip.ids;
out.mixedOrder = stripOrder(mixed).map((c) => c.cr);
out.mixedNoLayers = layoutDag(mixed).layers;

// A cycle, and a wait for a CR outside the batch: no error, no edge to the missing row.
const cycle = layoutDag([row('CR-1', 'working', ['CR-2']), row('CR-2', 'working', ['CR-1'])]);
out.cycle = { layers: cycle.layers, edges: cycle.edges.map((e) => [e.from, e.to]), cards: Object.keys(cycle.cards) };
const outside = layoutDag([row('CR-1', 'working', ['CR-9']), row('CR-2', 'queued', ['CR-1'])]);
out.outside = { layers: outside.layers, edges: outside.edges.map((e) => [e.from, e.to]), strip: outside.strip };
const lone = layoutDag([row('CR-1', 'working', ['CR-9'])]);
out.lone = { layers: lone.layers, edges: lone.edges.length, strip: lone.strip.ids };
out.empty = layoutDag([]);

// A closed record's rows (the shape of `recordRows`): the same layers.
const record = {
  batch: 'batch-1',
  crs: rows.map((c) => ({ cr: c.cr, title: c.title, result: c.state === 'merged' ? 'merged' : 'cancelled', folder: c.folder, after: c.after })),
};
const rec = recordRows(record);
out.recordLayers = layoutDag(rec).layers.map((l) => l.map(num).sort((a, b) => a - b));
out.recordEdges = layoutDag(rec).edges.length;

// The light: what lighting a CR lights, on the fixture (the cards `related` names, the edges it ends).
const lit = (cr) => ({
  cards: [...related(rows, cr)].map(num).sort((a, b) => a - b),
  edges: lay.edges.filter((e) => e.from === cr || e.to === cr).map((e) => `${num(e.from)}>${num(e.to)}`).sort(),
});
out.light638 = lit(id(638));

// The markup: a card per CR with its data-id, a path, a head and a ring per edge, naming both ends.
const markup = textOf(dagView(rows, {}));
const count = (re) => (markup.match(re) ?? []).length;
out.markup = {
  cards: count(/data-id=&quot;|data-id="/g) - 0,
  paths: count(/<path class="(met)?" data-from=/g),
  heads: count(/<path class="head" data-from=/g),
  rings: count(/<circle class="ring/g),
  top: count(/class="edges top"/g),
  stage: markup.includes('dagstage'),
  open: count(/data-open=/g),
};
out.closedMarkup = (() => {
  const m = textOf(dagView(rec, { closed: true }));
  return { open: (m.match(/data-open=/g) ?? []).length, tabindex: (m.match(/tabindex="0"/g) ?? []).length };
})();
out.pairs = globalThis.PAIRS ?? [];
console.log(JSON.stringify(out));
