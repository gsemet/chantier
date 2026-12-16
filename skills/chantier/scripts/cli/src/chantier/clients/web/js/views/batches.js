// The Batches page of "All projects": one column per running or paused batch, over every project of
// the surface, side by side. A column is a head (the project and the batch, a link to that project's
// Batch page; the state; the CRs merged of the total and the spend; "Recentre") over the batch's
// graph (`batch-graph.js`, shared with the Batch page), which scrolls in its own box. A column
// follows its batch: it puts the middle of the In progress band, else the boundary of Finished and
// Coming, at the middle of its box (`model/centring.js`), again when the states of its CRs change,
// until the user scrolls or drags it; "Recentre" follows again. The row scrolls sideways as a whole.
//   render(state) returns the view's markup; mount(root) returns a cleanup; after(root) runs after
//   each paint.
import { $, $$, delegate, html, whole } from '../core/dom.js';
import { usd } from '../core/format.js';
import { onPageResize } from '../core/page-width.js';
import { href } from '../core/router.js';
import { subscribe as onStore, snapshot, update } from '../core/store.js';
import { subscribe } from '../core/transport.js';
import { confirmLeave } from '../edit/markdown-editor.js';
import { dropRecord, dropRecords, keepRecord, recordOf } from '../model/batch-records.js';
import { scrollFor, signature, targetOf } from '../model/centring.js';
import { withLive } from '../model/live.js';
import { noCrYet } from '../model/semantics.js';
import { targetFor } from '../model/targets.js';
import { t } from '../model/words.js';
import { openPanel } from '../panel/panel.js';
import { stateGlyph } from '../ui/icons.js';
import { bindPan, panControls } from '../ui/pan.js';
import { bindDrag } from '../ui/pan-drag.js';
import { empty, mark } from '../ui/parts.js';
import { projectsOf } from '../ui/picker.js';
import { drawEdges, forgetLight, graphBlock, light } from './batch-graph.js';

const OPEN = ['running', 'paused'];
const WATCHED = 20; // columns that subscribe at most: the connection holds 32 subscriptions
const INTENT_MS = 1500; // a scroll this soon after the user's wheel, key, touch or press is theirs
const GLYPH = { running: 'working', paused: 'waits' };

const stops = new Map(); // project id -> what stops its `project` subscription
const failed = new Map(); // project id -> why its subscription gave nothing
const follow = new Map(); // project id -> { sig, suspended, dirty, last }, for the page's life
let pan = null; // the row's pan means (`ui/pan.js`)
let intent = 0; // when the user last wheeled, pressed a key, touched or pressed

const stateOf = (id) => {
  if (!follow.has(id)) follow.set(id, { sig: null, suspended: false, dirty: false, last: 0 });
  return follow.get(id);
};

// The projects with an open batch, in the picker's order (one batch per project today).
const columnsOf = (state) =>
  projectsOf(state).filter((p) => p.batch && OPEN.includes(p.batch.state));

const scrollName = (id) => `col-${id}`;
const boxOf = (root, id) => $(`[data-scroll="${CSS.escape(scrollName(id))}"]`, root);
const rowsOf = (id) => recordOf(id)?.batch?.crs ?? [];

// The body of a column: its graph, or why there is none.
function body(p, state) {
  const batch = recordOf(p.id)?.batch;
  if (!batch) {
    const why = failed.get(p.id) || t('stats.loading');
    return html`<p class="note">${t('batches.no_graph', { why })}</p>`;
  }
  if (noCrYet(batch)) return empty(t('batch.no_cr_yet'));
  return graphBlock(batch.crs, batch, state.now, false, `${p.id}:`);
}

function head(p, suspended) {
  const batch = recordOf(p.id)?.batch;
  const spent = batch?.spent_usd ?? p.spent_usd;
  const word = t(`costs.receipt_state_${p.batch.state}`);
  const glyph = stateGlyph(GLYPH[p.batch.state]);
  const open = t('batches.open', { project: p.id });
  const off = suspended ? '' : html` disabled aria-hidden="true" tabindex="-1"`;
  return html`<header class="bhd"><a class="btitle" href="${href({ project: p.id, view: 'batch' })}" data-batch-open="${p.id}" data-key="bopen-${p.id}" title="${open}">${mark(p.id)}<span>${p.id} · ${p.batch.id}</span></a><button type="button" class="tag brec" data-recentre="${p.id}" data-key="recentre-${p.id}" title="${t('batches.recentre_tip')}"${off}>${t('batches.recentre')}</button><div class="bfacts"><span class="bst ${p.batch.state}">${glyph}${word}</span><span>${whole(t('overview.merged', { a: p.merged, b: p.total }))}</span><span>${usd(spent)}</span></div></header>`;
}

const column = (p, state) =>
  html`<section class="bcol" data-col="${p.id}">${head(p, stateOf(p.id).suspended)}<div class="bbody" data-scroll="${scrollName(p.id)}" data-colbox="${p.id}" tabindex="0" role="region" aria-label="${t('batches.column', { project: p.id, batch: p.batch.id })}">${body(p, state)}</div></section>`;

export function render(state) {
  const columns = columnsOf(state);
  if (!columns.length) return empty(t('batches.none'));
  return html`<div class="batches batch">${panControls()}<div class="brow" data-scroll="batches-row" data-pan-box tabindex="0" role="region" aria-label="${t('batches.row')}">${columns.map((p) => column(p, state))}</div></div>`;
}

// ---- the records: one `project` subscription per column

function sync(state) {
  const ids = columnsOf(state)
    .map((p) => p.id)
    .slice(0, WATCHED);
  for (const id of [...stops.keys()].filter((x) => !ids.includes(x))) {
    stops.get(id)();
    stops.delete(id);
    dropRecord(id);
    failed.delete(id);
    follow.delete(id);
  }
  for (const id of ids.filter((x) => !stops.has(x))) {
    const heard = (data) => {
      keepRecord(id, withLive(data));
      failed.delete(id);
      update({});
    };
    const refused = (error) => {
      failed.set(id, String(error?.message ?? error ?? ''));
      update({});
    };
    stops.set(id, subscribe('project', { project: id }, heard, refused));
  }
}

// ---- centring

// The bands' extents in the box's content: the cards of Finished and Coming, the whole In progress band.
function layoutOf(box) {
  const at = box.getBoundingClientRect().top - box.scrollTop;
  const extent = (els) =>
    els.length
      ? {
          top: els[0].getBoundingClientRect().top - at,
          bottom: els.at(-1).getBoundingClientRect().bottom - at,
        }
      : null;
  const band = (id) => $(`[data-band="${id}"]`, box);
  const cards = (id) => (band(id) ? $$('.node', band(id)) : []);
  return {
    finished: extent(cards('finished')),
    progress: extent(band('progress') ? [band('progress')] : []),
    coming: extent(cards('coming')),
  };
}

function centre(box, id) {
  const y = targetOf(layoutOf(box));
  if (y != null) box.scrollTop = scrollFor(y, box.clientHeight, box.scrollHeight);
  stateOf(id).last = box.scrollTop;
}

// The user's scroll, a drag or a press of "Recentre" change what a column does; a redraw shows it.
function suspend(id) {
  const s = stateOf(id);
  if (s.suspended) return;
  s.suspended = true;
  update({});
}

function recentre(root, id) {
  const s = stateOf(id);
  s.suspended = false;
  s.dirty = false;
  const box = boxOf(root, id);
  if (box) centre(box, id);
  update({});
}

// Each column: its arrows, and its place when it follows its batch.
function settle(root, { refit = false } = {}) {
  for (const col of $$('.bcol', root)) {
    const id = col.dataset.col;
    const rows = rowsOf(id);
    const box = boxOf(root, id);
    if (!box || !rows.length || !$('.graph', col)) continue;
    drawEdges(col, rows);
    const s = stateOf(id);
    const sig = signature(rows);
    if (!s.suspended && (refit || s.dirty || s.sig !== sig)) {
      centre(box, id);
      s.dirty = false;
    }
    s.sig = sig;
    s.last = box.scrollTop;
  }
}

// ---- the page

function placeOf(root) {
  return (target, key) => {
    const id = key ?? target?.closest('.bcol')?.dataset.col ?? null;
    const column = id == null ? null : boxOf(root, id);
    const y = column && (key != null || column.contains(target)) ? column : null;
    return { x: $('[data-pan-box]', root), y, key: y ? id : null };
  };
}

async function open(event, el) {
  event.preventDefault();
  event.stopPropagation();
  const project = el.closest('.bcol')?.dataset.col;
  const target = targetFor({ data: recordOf(project) }, el.dataset.open);
  if (target && (await confirmLeave())) openPanel({ project }, target);
}

// Hover and focus light a CR in its own column only.
function bindColumnLight(root) {
  const column = (node) => node.closest('.bcol');
  const on = (_e, node) => {
    const col = column(node);
    if (col) light(col, rowsOf(col.dataset.col), node.dataset.id);
  };
  const off = (event, node) => {
    const col = column(node);
    if (col && !node.contains(event.relatedTarget)) light(col, rowsOf(col.dataset.col), null);
  };
  return [
    delegate(root, 'mouseover', '[data-id]', on),
    delegate(root, 'mouseout', '[data-id]', off),
    delegate(root, 'focusin', '[data-id]', on),
    delegate(root, 'focusout', '[data-id]', off),
  ];
}

export function mount(root) {
  follow.clear();
  pan = bindPan(root, null, { drag: false });
  let frame = 0;
  const redo = () => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => settle(root, { refit: true }));
  };
  let alive = true;
  document.fonts?.ready.then(() => alive && redo());
  const touched = () => {
    intent = Date.now();
  };
  const onScroll = (event) => {
    const id = event.target.dataset?.colbox;
    if (!id || Date.now() - intent > INTENT_MS) return;
    if (Math.abs(event.target.scrollTop - stateOf(id).last) > 1) suspend(id);
  };
  const heard = ['wheel', 'keydown', 'pointerdown', 'touchstart', 'touchmove', 'touchend'];
  for (const type of heard) root.addEventListener(type, touched, { capture: true, passive: true });
  root.addEventListener('scroll', onScroll, true);
  window.addEventListener('resize', redo);
  sync(snapshot());
  const offs = [
    onStore(sync),
    onPageResize(redo),
    bindDrag(root, placeOf(root), (boxes) => boxes.key && suspend(boxes.key)),
    delegate(root, 'click', '[data-open]', open),
    delegate(root, 'keydown', '[data-open]', (event, el) => {
      if (event.key === 'Enter' || event.key === ' ') open(event, el);
    }),
    delegate(root, 'click', '[data-recentre]', (_e, el) => recentre(root, el.dataset.recentre)),
    ...bindColumnLight(root),
  ];
  return () => {
    alive = false;
    cancelAnimationFrame(frame);
    for (const type of heard) root.removeEventListener(type, touched, { capture: true });
    root.removeEventListener('scroll', onScroll, true);
    window.removeEventListener('resize', redo);
    for (const off of offs) off();
    pan?.stop();
    pan = null;
    for (const stop of stops.values()) stop();
    stops.clear();
    failed.clear();
    follow.clear();
    dropRecords();
    forgetLight();
  };
}

export function after(root) {
  settle(root);
  pan?.sync();
}
