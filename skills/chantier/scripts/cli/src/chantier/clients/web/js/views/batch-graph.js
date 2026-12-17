// The batch graph of one column: three bands by state, top to bottom: Finished (merged, done,
// cancelled, abandoned), In progress (open, not queued), Coming (queued). Every band is drawn, empty
// or not, with its heading (its word and its count of CRs) and, when empty, a word saying so. Within
// a band a CR comes after the CRs it waits for (its dependency level over all the rows), ties in the
// record's order. An arrow goes from the CR that finishes first to the one that waits for it, every
// declared dependency of the column; one whose first CR is merged or done is dashed and lighter (the
// wait is met), and a ring marks where it starts. Every arrow leaves its CR's right edge, runs in a
// lane beside the column and enters the waiting CR's right edge, so it crosses no card.
// The view (`batch-graph-view.js`) draws the arrows after every paint. A hover (or a focus) lights a CR, what it waits for and what waits for it, and their
// arrows, on the graph and on the Gantt (any element with a `data-id`); the rest is dimmed. A CR that
// changed state in the last ten minutes carries a small burst. One head is drawn per waiting CR, and
// the lit arrows are drawn again in a layer above the cards (`svg.edges.top`).
import { $, $$, delegate, html, setHtml, vars as vars_, whole } from '../core/dom.js';
import { age, slug, title, usd } from '../core/format.js';
import { gateWords } from '../model/gate.js';
import { isOpen, levels, mergedAt, related, roundText, vstate } from '../model/semantics.js';
import { crKey, metEdges } from '../model/targets.js';
import { t } from '../model/words.js';
import { card, cardMark } from '../ui/card.js';
import { icon } from '../ui/icons.js';
import { opener } from '../ui/open.js';
import { heldBack, nextTag, stateIcon } from '../ui/parts.js';

const BURST_MS = 10 * 60 * 1000;

// The badge in a node's top right corner: the state's icon and word, both in the state's colour.
export const badge = (c) =>
  html`<span class="sb ${vstate(c)}" title="${t(`state.${vstate(c)}`)}">${stateIcon(c)}<span class="sbw">${t(`state.${vstate(c)}`)}</span></span>`;

// What a merged CR's band adds: when it merged and, when the record holds it, the long gate.
function mergedBand(c, now) {
  if (c.state !== 'merged') return '';
  const gate = gateWords(c);
  const line = gate ? html`<span class="gate">${t('gate.label')}: ${whole(gate)}</span>` : '';
  return html`<span>${t('prs.merged_ago', { age: age(mergedAt(c), now) })}</span>${line}`;
}

// A CR of a closed record: its folder, title, badge, rounds, cost and "PR"; no opener, no phase.
// The graph's cards are `lite`: on a phone they drop their folder chip and their band but its foot.
const deps = (c) =>
  c.after?.length
    ? html`<span title="${t('batch.waits_for', { list: c.after.join(', ') })}">${icon('dep')} ${c.after.length}</span>`
    : '';
const prMark = (c) => (c.pr ? html`<span>${t('pr.tag')}</span>` : '');

const recordedNode = (c) =>
  card({
    classes: 'node',
    variants: ['compact', 'lite'],
    attrs: html`data-id="${c.cr}" data-key="node-${c.cr}" tabindex="0"`,
    top: html`<span class="tag cr">${c.cr}</span><span class="lbl">${slug(c.folder)}</span>${badge(c)}`,
    title: title(c.title),
    meta: html`${c.round == null ? '' : html`<span>r${c.round}</span>`}${deps(c)}${prMark(c)}`,
    end: usd(c.cost_usd),
  });

// The burst of a CR whose state changed less than ten minutes before the server's instant: computed
// from the record's own time, so a reload or a tab change neither restarts nor clears it. A
// cancelled or abandoned CR has no state colour of its own: it takes the queued one.
function spark(c, now) {
  const at = c.times.state_at;
  if (!(Date.parse(now) - Date.parse(at) < BURST_MS)) return '';
  const tone = isOpen(c) || ['merged', 'done'].includes(c.state) ? vstate(c) : 'queued';
  return html`<span class="spark ${tone}" title="${t('batch.changed_ago', { age: age(at, now) })}">${icon('spark')}</span>`;
}

const node = (c, batch, now, scope) =>
  card({
    classes: 'node',
    variants: ['compact', 'lite'],
    priority: c.stage,
    attrs: html`data-id="${c.cr}" ${opener(crKey(c), `${scope}node-`)}`,
    top: html`<span class="tag cr">${c.cr}</span>${nextTag(c)}<span class="lbl">${slug(c.folder)}</span>${spark(c, now)}${badge(c)}`,
    title: title(c.title),
    body: html`${c.phase ? html`<div class="np" title="${t('step')}">${c.phase}</div>` : ''}${heldBack(c)}`,
    meta: html`<span>r${roundText(c, batch)}</span>${deps(c)}${prMark(c)}`,
    end: usd(c.cost_usd),
    foot: mergedBand(c, now),
  });

// The three bands, top to bottom: the state's test and the heading's key.
const BANDS = [
  ['finished', (c) => !isOpen(c), 'batch.band_finished'],
  ['progress', (c) => isOpen(c) && c.state !== 'queued', 'batch.band_progress'],
  ['coming', (c) => isOpen(c) && c.state === 'queued', 'batch.band_coming'],
];

// The rows in dependency order: a CR after the CRs it waits for (its level over all the rows), ties
// in the record's order (the sort is stable).
function ordered(rows) {
  const at = new Map();
  for (const [i, col] of levels(rows).entries()) for (const c of col ?? []) at.set(c.cr, i);
  return [...rows].sort((a, b) => at.get(a.cr) - at.get(b.cr));
}

// A band: its heading (the word, then the count unless the column is not loaded), then its CRs, or the
// word that says there are none. `note` is a sentence that takes the In progress band's place (a column
// that is loading or was refused). `min` is the tallest band of its kind over the view's columns.
function band([id, , key], rows, { draw, counted, note, min }) {
  const none =
    id === 'progress' && note ? note : html`<p class="bempty">${t(`batch.none_${id}`)}</p>`;
  const body = rows.length ? rows.map(draw) : none;
  const count = counted ? html`<span class="bandc">${rows.length}</span>` : '';
  const vars = min ? html` data-vars="${vars_({ '--bmin': `${min}px` })}"` : '';
  return html`<section class="band" data-band="${id}"${vars}><div class="gin"><div class="bandh"><span class="bandt">${t(key)}</span>${count}</div><div class="bandb">${body}</div></div></section>`;
}

// The graph of a column: its rows' bands. `recorded` draws a closed record's cards and only the Finished
// band; `scope` prefixes the keys a page that holds several graphs needs unique (the Batches page: the
// project's id); `note` says why the column has no graph (it then counts nothing); `heights` are the
// bands' heights the view measured (the tallest of each kind).
export function graphBlock(rows, batch, now, options = {}) {
  const { recorded = false, scope = '', note = '', heights = {} } = options;
  const draw = recorded ? recordedNode : (c) => node(c, batch, now, scope);
  const all = ordered(rows);
  const shown = recorded ? BANDS.slice(0, 1) : BANDS;
  const bands = shown.map((b) => {
    const mine = recorded ? all : all.filter(b[1]);
    return band(b, mine, { draw, counted: !note, note, min: heights[b[0]] });
  });
  return html`<div class="graph" data-key="${scope}graph"><svg class="edges" aria-hidden="true"></svg>${bands}<svg class="edges top" aria-hidden="true"></svg></div>`;
}

const LANE = 10; // the room between two lanes of arrows, at most
const OUT = 8; // the room between the column's edge and its first lane
const CORNER = 6; // the radius of an arrow's turns

// Where an arrow leaves its CR and where it enters the waiting one, measured from the graph: it
// leaves its CR's right edge, near the top when it points up and near the bottom when it points down
// (so a short arrow between neighbours stays short), and enters the middle of the waiting one's right
// edge, where the head is.
function ends(g, from, to) {
  const a = from.getBoundingClientRect();
  const b = to.getBoundingClientRect();
  const up = b.top + b.height / 2 < a.top + a.height / 2;
  return {
    x1: a.right - g.left,
    y1: (up ? a.top + Math.min(14, a.height / 4) : a.bottom - Math.min(12, a.height / 4)) - g.top,
    x2: b.right - g.left,
    y2: b.top + b.height / 2 - g.top,
  };
}

// One arrow, from the right edge of a CR to the right edge of the one that waits for it: out to its
// lane beside the column (`x`), along it, and back in, turning with round corners.
function path(from, to, { x1, y1, x2, y2 }, x, met) {
  const s = Math.sign(y2 - y1) || 1;
  const r = Math.max(0, Math.min(CORNER, Math.abs(y2 - y1) / 2, x - Math.max(x1, x2)));
  const d = `M${x1},${y1} H${x - r} Q${x},${y1} ${x},${y1 + s * r} V${y2 - s * r} Q${x},${y2} ${x - r},${y2} H${x2}`;
  // the class is a value inside its quotes: `html` escapes a whole attribute passed as a value
  return html`<path class="${met ? 'met' : ''}" data-from="${from.dataset.id}" data-to="${to.dataset.id}" d="${d}"></path>`;
}

// The ring where an arrow starts, so its end is told from a line that crosses.
const ring = (from, to, { x1, y1 }, met) =>
  html`<circle class="ring${met ? ' met' : ''}" data-from="${from.dataset.id}" data-to="${to.dataset.id}" cx="${x1}" cy="${y1}" r="3.5"></circle>`;

const HEAD = 8; // the head's length and height

// The head of a waiting CR: a triangle whose tip is where its arrows end, the middle of its card's
// right edge, and whose base is 8 px to the right, in the lanes' side.
function head(graph, to) {
  const g = graph.getBoundingClientRect();
  const b = to.getBoundingClientRect();
  const x = b.right - g.left;
  const y = b.top + b.height / 2 - g.top;
  const d = `M${x + HEAD},${y - HEAD / 2} L${x},${y} L${x + HEAD},${y + HEAD / 2} z`;
  return html`<path class="head" data-to="${to.dataset.id}" d="${d}"></path>`;
}

// Each arrow's lane: the shortest arrows nearest the column, and two arrows whose spans overlap
// never in the same lane. Returns the lane's index of each arrow, in the order given.
function lanes(spans) {
  const taken = []; // per lane, the spans it holds
  const out = new Array(spans.length);
  const order = spans
    .map((_s, i) => i)
    .sort((i, j) => spans[i][1] - spans[i][0] - (spans[j][1] - spans[j][0]));
  for (const i of order) {
    const [lo, hi] = spans[i];
    let k = taken.findIndex((held) => held.every(([a, b]) => hi < a || lo > b));
    if (k < 0) k = taken.push([]) - 1;
    taken[k].push(spans[i]);
    out[i] = k;
  }
  return out;
}

export const marker = () =>
  html`<defs><marker id="ar" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="8" markerHeight="8" markerUnits="userSpaceOnUse" orient="auto"><path class="head" d="M0,0 L10,5 L0,10 z"></path></marker></defs>`;

// The CR lit, per root: a root that holds one graph of a page has the one slot; a column of the
// Batches page names its own (`data-col`), so the same CR number in two projects lights in one.
const LIT = new Map();
const slot = (root) => root.dataset?.col ?? '';

// Forget every light (a page that held several graphs is left).
export const forgetLight = () => LIT.clear();

// Light a CR and its neighbours, or clear the light with `null`. The lit arrows and heads are copied
// into the top layer, when the root holds one.
export function light(root, rows, id) {
  if (id) LIT.set(slot(root), id);
  else LIT.delete(slot(root));
  const near = id ? related(rows, id) : null;
  for (const n of $$('[data-id]', root)) {
    cardMark(n, 'dim', Boolean(near) && !near.has(n.dataset.id));
    cardMark(n, 'highlight', Boolean(near) && near.has(n.dataset.id) && n.dataset.id !== id);
  }
  lightEdges(root, id);
}

const mark = (e, id, on) => {
  e.classList.toggle('hl', on);
  e.classList.toggle('dim', Boolean(id) && !on);
};
const touches = (e, id) => Boolean(id) && (e.dataset.from === id || e.dataset.to === id);
// A head is lit when a lit arrow ends at it (the DAG's heads, one per arrow, follow their own).
const headLit = (h, id, ends) =>
  h.dataset.from === undefined ? Boolean(id) && ends.has(h.dataset.to) : touches(h, id);

// The arrows and heads of the base layer take the light; the lit ones are copied into the top layer.
function lightEdges(root, id) {
  const base = 'svg.edges:not(.top)';
  const arrows = $$(`${base} path[data-from]:not(.head)`, root);
  for (const e of $$(`${base} circle[data-from]`, root).concat(arrows)) mark(e, id, touches(e, id));
  const ends = new Set(arrows.filter((e) => e.classList.contains('hl')).map((e) => e.dataset.to));
  for (const h of $$(`${base} path.head[data-to]`, root)) mark(h, id, headLit(h, id, ends));
  const top = $('svg.edges.top', root);
  if (!top) return;
  const on = $$(`${base} .hl[data-from], ${base} path.head.hl`, root);
  top.replaceChildren(...on.map((e) => e.cloneNode(true)));
}

// Put the light in force back after a redraw (the Gantt's).
export function relight(root, rows) {
  if (LIT.has(slot(root))) light(root, rows, LIT.get(slot(root)));
}

// Draw the arrows of every declared dependency among the column's CRs (dashed and lighter when the CR
// they start from is merged or done: the wait is met); the light in force is put back.
export function drawEdges(root, rows) {
  const graph = $('.graph', root);
  const svg = $('svg.edges:not(.top)', root);
  if (!graph || !svg) return;
  const found = (id) => $(`.node[data-id="${CSS.escape(id)}"]`, graph);
  const all = metEdges(rows)
    .map(([a, b, m]) => [found(a), found(b), m])
    .filter(([a, b]) => a && b);
  const pairs = all.map(([a, b]) => [a, b]);
  const met = all.map(([, , m]) => m);
  const targets = [...new Set(pairs.map(([, b]) => b))];
  const layers = $$('svg.edges', root);
  // measured from zero: the layers are children of `.graph` and would otherwise count in its size
  for (const layer of layers) {
    layer.setAttribute('width', 0);
    layer.setAttribute('height', 0);
  }
  for (const layer of layers) {
    layer.setAttribute('width', graph.scrollWidth);
    layer.setAttribute('height', graph.scrollHeight);
  }
  const top = $('svg.edges.top', root);
  if (top) top.replaceChildren();
  // the lanes sit in the room between the column's right edge and the graph's
  const g = graph.getBoundingClientRect();
  const at = pairs.map(([a, b]) => ends(g, a, b));
  const edge = Math.max(
    0,
    ...$$('.node', graph).map((n) => n.getBoundingClientRect().right - g.left),
  );
  const lane = lanes(at.map(({ y1, y2 }) => [Math.min(y1, y2), Math.max(y1, y2)]));
  const count = Math.max(1, ...lane.map((k) => k + 1));
  const room = graph.clientWidth - edge - OUT - HEAD;
  const step = Math.max(2, Math.min(LANE, room / count));
  const x = (k) => edge + OUT + HEAD + k * step;
  setHtml(
    svg,
    html`${pairs.map(([a, b], i) => path(a, b, at[i], x(lane[i]), met[i]))}${targets.map((b) => head(graph, b))}${pairs.map(([a, b], i) => ring(a, b, at[i], met[i]))}`,
  );
  if (LIT.has(slot(root))) light(root, rows, LIT.get(slot(root)));
}

// Hover and focus light a CR; leaving it clears. `rows` is read when the event fires.
export function bindLight(root, rowsNow) {
  const on = (_event, node) => light(root, rowsNow(), node.dataset.id);
  const off = (event, node) => {
    if (!node.contains(event.relatedTarget)) light(root, rowsNow(), null);
  };
  const stops = [
    delegate(root, 'mouseover', '[data-id]', on),
    delegate(root, 'mouseout', '[data-id]', off),
    delegate(root, 'focusin', '[data-id]', on),
    delegate(root, 'focusout', '[data-id]', off),
  ];
  return () => {
    for (const stop of stops) stop();
    LIT.delete(slot(root));
  };
}
