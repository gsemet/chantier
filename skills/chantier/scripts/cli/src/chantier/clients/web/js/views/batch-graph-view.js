// The Batch graph's view, one for the two pages that show it: the Batches page ("All projects", one
// column per open batch, each with a head) and the Batch page's Graph tab (one column, its head on a
// narrow page only). It owns what they share: the one box that scrolls both ways and holds every column; the three bands
// (Finished, In progress, Coming) drawn at the same height across the columns; the centring on the
// middle of the In progress band, the following of the batch and "Recentre"; the soft shadows; the
// drag, the buttons and the width of the columns; the legend; the hover; and the redraw of the
// arrows. It knows nothing of where the rows come from: a page gives it columns
// `{ id, rows, batch, head, note, scope, recorded }`, and a function that returns them again.
//   graphView(columns, { single, closed, paged, head, under, now }) returns the view's markup: with
//     `head` (a narrow Batch page), the buttons and the head stay and the rest, `under` last, scrolls
//     below them (`batch-stay.js`).
//   bindGraphView(root, columnsNow) wires it and returns its cleanup; `afterGraphView(root)` runs
//     after each paint.
//   The pure rules (`ladderOf`, `stepFrom`, `legendStates`) are exported for the probes; the layout,
//   the centring and the user's scroll are `batch-graph-layout.js`, the state `batch-graph-state.js`.
import { $$, delegate, html, vars } from '../core/dom.js';
import { onPageResize } from '../core/page-width.js';
import { FIRST, indexIn, ladderOf, modeOf, NARROW, stepFrom } from '../model/graph-widths.js';
import { STATE_ORDER, vstate } from '../model/semantics.js';
import { t } from '../model/words.js';
import { bindPan, panControls } from '../ui/pan.js';
import { stateIcon } from '../ui/parts.js';
import { forgetLight, graphBlock, light } from './batch-graph.js';
import {
  bindScroll,
  boxOf,
  centre,
  isSingle,
  later,
  layout,
  setFollowing,
  steps,
  watch,
  width,
} from './batch-graph-layout.js';
import { adoptWidth, keep, reset, v, wanted } from './batch-graph-state.js';
import { stayed } from './batch-stay.js';

export { indexIn, ladderOf, stepFrom };

const ZOOM_STEP = 1.5; // the factor of one press of `+` or `−`: a wheel's factors add up to it

// The states the legend names, in the order of `STATE_ORDER`, then cancelled and abandoned.
export function legendStates(rows) {
  const seen = new Set(rows.map((c) => vstate(c)));
  return [...STATE_ORDER, 'cancelled', 'abandoned'].filter((s) => seen.has(s));
}

// ---- the markup

const word = (key) => t(`batch.graph_${key}`);

export function legend(rows) {
  const arrow = (met) =>
    html`<svg class="lgarr${met ? ' met' : ''}" viewBox="0 0 32 10" aria-hidden="true"><circle cx="3.5" cy="5" r="3" /><path d="M3.5,5 H25"></path><path class="head" d="M24,1 L32,5 L24,9 z"></path></svg>`;
  const states = legendStates(rows);
  return html`<div class="glegend${v.legend ? ' open' : ''}" id="glegend" data-key="glegend"><span class="lgi"><b>A</b>${arrow(false)}<b>B</b> ${t('batch.legend_dep')}</span><span class="lgi">${arrow(true)} ${t('batch.legend_met')}</span>${states.map((s) => html`<span class="lgi">${stateIcon(s)} ${t(`state.${s}`)}</span>`)}</div>`;
}

// Below the box of a narrow page with several projects (the sheet shows it there only): a dot per
// project and the sentence, when some project is out of view (`dots` of the layout), and the button
// that unfolds the legend.
function foot(columns) {
  return html`<div class="gfoot" data-key="gfoot"><span class="gmore" data-key="gmore" hidden><span class="gdots" aria-hidden="true">${columns.map(() => html`<i></i>`)}</span><span class="gswipe">${word('swipe')}</span></span><button type="button" class="tag off glgd" data-legend data-key="glgd" aria-expanded="${v.legend}" aria-controls="glegend">${word('legend')}</button></div>`;
}

function column(c, now, closed) {
  const graph = graphBlock(c.rows, c.batch, now, {
    recorded: c.recorded,
    scope: c.scope ?? '',
    note: c.note ?? '',
    heights: closed ? {} : v.heights,
  });
  return html`<section class="bcol" data-col="${c.id}" data-key="gcol-${c.id}">${c.head ?? ''}${graph}</section>`;
}

function controls(single, closed) {
  const mode = modeOf(single);
  const narrow = wanted(single) === NARROW;
  const lead = single
    ? ''
    : html`<button type="button" class="tag off gnarrow" data-narrow aria-pressed="${narrow}" data-key="vctl-narrow">${word(narrow ? 'wide' : 'narrow')}</button>`;
  const recentre = closed
    ? ''
    : html`<button type="button" class="tag brec" data-recentre data-on="${v.following}" data-key="recentre" title="${t('batches.recentre_tip')}">${t('batches.recentre')}</button>`;
  return html`<div class="vbar" data-mode="${mode}">${recentre}${panControls({ zoom: true, lead, labels: { out: word('narrower'), in: word('wider') } })}</div>`;
}

export function graphView(columns, options = {}) {
  const { single = false, closed = false, paged = false, head, under = '', now } = options;
  adoptWidth(single);
  const label = single ? word('box') : t('batches.row');
  const klass = `gview${single ? ' one' : ''}${paged ? ' paged' : ''}${closed ? ' closed' : ''}`;
  const width = v.px || wanted(single);
  const bar = controls(single, closed);
  const drawing = html`<div class="gframe" data-shade="off"><div class="gshade top"></div><div class="gbox" data-scroll="graph-box" data-pan-box tabindex="0" role="region" aria-label="${label}"><div class="gcols" data-vars="${vars({ '--gw': `${width}px` })}">${columns.map((c) => column(c, now, closed))}</div></div><div class="gshade end"></div></div>${single ? '' : foot(columns)}${legend(columns.flatMap((c) => c.rows))}`;
  const body = head
    ? stayed(bar, head, 'graph-under', html`${drawing}${under}`)
    : html`${bar}${drawing}`;
  return html`<div class="${klass}" data-key="gview">${body}</div>`;
}

// ---- the width

function step(root, way, clientX) {
  if (!boxOf(root)) return;
  const { ladder, want } = steps(root);
  const next = stepFrom(ladder, want, way);
  if (next !== null) setWidth(root, next, clientX);
}

// A new width: the column under the pointer (else the one at the middle of the box) keeps its place.
function setWidth(root, stepPx, clientX) {
  const single = isSingle(root);
  const box = boxOf(root);
  if (!box) return;
  const r = box.getBoundingClientRect();
  const x = clientX ?? r.left + box.clientLeft + box.clientWidth / 2;
  const cols = $$('.bcol', root);
  const col = cols.find((c) => c.getBoundingClientRect().right > x) ?? cols.at(-1);
  const before = col?.getBoundingClientRect();
  const frac = before?.width ? (x - before.left) / before.width : 0;
  keep(single, stepPx);
  width(root);
  if (col) {
    const after = col.getBoundingClientRect();
    box.scrollLeft += after.left + frac * after.width - x;
  }
  layout(root, false);
  syncControls(root);
}

function syncControls(root) {
  const single = isSingle(root);
  const on = wanted(single) === NARROW;
  for (const b of $$('[data-narrow]', root)) {
    b.setAttribute('aria-pressed', String(on));
    b.textContent = word(on ? 'wide' : 'narrow');
  }
  v.pan?.sync();
}

const zooming = (root) => ({
  atMin: () => {
    const { ladder, want } = steps(root);
    return indexIn(ladder, want) <= 0;
  },
  atMax: () => {
    const { ladder, want } = steps(root);
    return indexIn(ladder, want) >= ladder.length - 1;
  },
  by(factor, clientX) {
    const now = performance.now();
    if (now - v.accAt > 400) v.acc = 0;
    v.accAt = now;
    const log = Math.log(factor);
    if (log * v.acc < 0) v.acc = 0;
    v.acc += log;
    if (Math.abs(v.acc) < Math.log(ZOOM_STEP) - 1e-9) return;
    const way = v.acc > 0 ? 1 : -1;
    v.acc = 0;
    step(root, way, clientX);
  },
});

function bindHover(root) {
  const lit = (node, id) => {
    const col = node.closest('.bcol');
    const mine = col && v.columns().find((c) => c.id === col.dataset.col);
    if (mine) light(col, mine.rows, id);
  };
  const on = (_e, node) => lit(node, node.dataset.id);
  const off = (event, node) => {
    if (!node.contains(event.relatedTarget)) lit(node, null);
  };
  return [
    delegate(root, 'mouseover', '[data-id]', on),
    delegate(root, 'mouseout', '[data-id]', off),
    delegate(root, 'focusin', '[data-id]', on),
    delegate(root, 'focusout', '[data-id]', off),
  ];
}

export function bindGraphView(root, columnsNow) {
  reset();
  v.root = root;
  v.columns = columnsNow;
  v.pan = bindPan(root, zooming(root));
  v.observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(() => later(root));
  const unscroll = bindScroll(root);
  const onResize = () => later(root);
  window.addEventListener('resize', onResize);
  let alive = true;
  document.fonts?.ready.then(() => alive && later(root));
  const offs = [
    onPageResize(onResize),
    delegate(root, 'click', '[data-recentre]', () => {
      setFollowing(root, true);
      centre(root);
    }),
    delegate(root, 'click', '[data-narrow]', () => {
      const single = isSingle(root);
      setWidth(root, wanted(single) === NARROW ? FIRST[modeOf(single)] : NARROW);
    }),
    delegate(root, 'click', '[data-legend]', (_e, button) => {
      v.legend = !v.legend;
      button.setAttribute('aria-expanded', String(v.legend));
      $$('.glegend', root)[0]?.classList.toggle('open', v.legend);
    }),
    ...bindHover(root),
  ];
  return () => {
    alive = false;
    cancelAnimationFrame(v.frame);
    unscroll();
    window.removeEventListener('resize', onResize);
    for (const off of offs) off();
    v.observer?.disconnect();
    v.pan?.stop();
    forgetLight();
    reset();
  };
}

export function afterGraphView(root) {
  if (v.root !== root || !boxOf(root)) return;
  watch(root);
  layout(root, false);
}
