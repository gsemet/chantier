// The Batch DAG's layout, pure (no DOM, no fetch): a batch's rows in, the places out (DESIGN.md "The
// Batch DAG"). The method is a layered drawing: the CRs with no wait at all go in a strip at the top;
// the others sit in layers (one below the deepest CR they wait for, `levels()`), an edge that spans
// layers runs through a dummy slot in each layer it crosses, the layers are ordered by barycentre
// sweeps (the order with the fewest crossings seen is kept), each card then moves toward the mean
// centre of its neighbours with the order and the gaps kept, and each edge is a smooth curve from the
// bottom of the CR that finishes first to the top of the CR that waits.
//   layoutDag(rows, size) returns
//     { width, height, strip: { ids, rows, y, height, line } | null, crossings, layers: [[id]], cards, edges }
//   `cards` is { [id]: { id, x, y, w, h, layer } } (`layer` is -1 in the strip, x and y the top-left
//   corner), `edges` are { from, to, met, d, curves, ring: {x, y}, head: {x, y} } where `curves` is
//   the route as cubic segments [[x, y] ×4] and `d` its SVG path; `head` is the arrow tip.
//   stripOrder(rows) is the order of the strip (finished, then in progress, then coming).
import { build, crossings, order, place } from './dag-order.js';
import { routesOf } from './dag-route.js';
import { edges as edgesOf, isOpen, levels, vstate } from './semantics.js';

export const SIZE = {
  w: 144, // a card
  h: 78,
  gap: 20, // the least room between two cards of a layer
  dummy: 14, // a dummy slot's width
  vgap: 64, // the room between two layers, edges run in it
  stripGap: 14, // the room between the rows of the strip
  stripPad: 16, // the room between the strip and its dashed line
  lineGap: 30, // the room between the dashed line and the first layer
  perRow: 8, // the strip's cards by row, at most
  sweeps: 12,
  passes: 40,
};

const GROUPS = [
  (c) => !isOpen(c), // finished: merged, done, cancelled, abandoned
  (c) => isOpen(c) && !['queued', 'waits'].includes(vstate(c)), // in progress
  (c) => isOpen(c) && ['queued', 'waits'].includes(vstate(c)), // coming
];

// The strip's order: the finished CRs first, then those in progress, then the coming ones, each group
// in the batch's record order.
export const stripOrder = (rows) => GROUPS.flatMap((is) => rows.filter(is));

// The edges of the batch, once each, with no self wait.
function pairsOf(rows) {
  const seen = new Set();
  return edgesOf(rows).filter(([a, b]) => {
    const key = `${a}\n${b}`;
    if (a === b || seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

// Each connected CR's layer: its level, the empty levels (a cycle can leave one) closed up.
function layersOf(connected, rows) {
  const level = new Map();
  for (const [at, col] of levels(rows).entries()) for (const c of col ?? []) level.set(c.cr, at);
  const used = [...new Set(connected.map((c) => level.get(c.cr)))].sort((a, b) => a - b);
  return new Map(connected.map((c) => [c.cr, used.indexOf(level.get(c.cr))]));
}

// The strip: the CRs with no wait, wrapped, each row centred over `width`.
function stripOf(free, width, size) {
  const per = Math.max(
    1,
    Math.min(size.perRow, Math.floor((width + size.gap) / (size.w + size.gap))),
  );
  const rows = [];
  for (let i = 0; i < free.length; i += per) rows.push(free.slice(i, i + per));
  return { per, rows };
}

// The strip's cards and its dashed line, the first layer's top: `{ box, top }`.
function stripFrame(free, width, hasLayers, size, cards) {
  const rowH = size.h + size.stripGap;
  const { rows } = free;
  for (const [i, r] of rows.entries()) {
    const x0 = (width - (r.length * size.w + (r.length - 1) * size.gap)) / 2;
    for (const [k, c] of r.entries())
      cards[c.cr] = {
        id: c.cr,
        x: x0 + k * (size.w + size.gap),
        y: i * rowH,
        w: size.w,
        h: size.h,
        layer: -1,
      };
  }
  const height = rows.length * rowH - size.stripGap;
  const lineY = height + size.stripPad;
  const ids = rows.flat().map((c) => c.cr);
  const box = {
    ids,
    rows: rows.map((r) => r.map((c) => c.cr)),
    y: 0,
    height,
    line: hasLayers ? lineY : null,
  };
  return { box, top: hasLayers ? lineY + size.lineGap : 0 };
}

// The x extent of the layers' nodes: `{ lo, width }`.
function extent(L, size) {
  const nodes = L.flat();
  if (!nodes.length) return { lo: 0, width: 0 };
  const half = (n) => (n.dummy ? size.dummy : size.w) / 2;
  const lo = Math.min(...nodes.map((n) => n.x - half(n)));
  return { lo, width: Math.max(...nodes.map((n) => n.x + half(n))) - lo };
}

const rowWidth = (r, size) => r.length * size.w + (r.length - 1) * size.gap;

// The layers' cards (and the y of every node, the dummies' too).
function putLayers(L, top, shift, size, cards) {
  for (const [i, l] of L.entries())
    for (const n of l) {
      n.y = top + i * (size.h + size.vgap);
      if (!n.dummy) {
        const [x, y, w, h] = [n.x + shift - size.w / 2, n.y, size.w, size.h];
        cards[n.id] = { id: n.id, x, y, w, h, layer: i };
      }
    }
}

export function layoutDag(rows, options = {}) {
  const size = { ...SIZE, ...options };
  const pairs = pairsOf(rows);
  const linked = new Set(pairs.flat());
  const connected = rows.filter((c) => linked.has(c.cr));
  const free = stripOrder(rows.filter((c) => !linked.has(c.cr)));
  const { L, chains } = build(connected, pairs, layersOf(connected, rows));
  order(L, size.sweeps);
  place(L, size);

  const { lo, width: dagWidth } = extent(L, size);
  const fit = Math.max(dagWidth, size.perRow * size.w + (size.perRow - 1) * size.gap);
  const strip = free.length ? stripOf(free, fit, size) : null;
  const width = Math.max(dagWidth, ...(strip ? strip.rows.map((r) => rowWidth(r, size)) : [0]));
  const cards = {};
  const frame = strip ? stripFrame(strip, width, L.length > 0, size, cards) : { box: null, top: 0 };
  const shift = (width - dagWidth) / 2 - lo;
  putLayers(L, frame.top, shift, size, cards);
  const stack = frame.top + L.length * (size.h + size.vgap) - size.vgap;
  const height = L.length ? stack : (frame.box?.height ?? 0);
  const byId = new Map(rows.map((c) => [c.cr, c]));
  return {
    width,
    height,
    strip: frame.box,
    crossings: crossings(L),
    layers: L.map((l) => l.filter((n) => !n.dummy).map((n) => n.id)),
    cards,
    edges: routesOf(chains, pairs, cards, { shift, size, byId }),
  };
}
