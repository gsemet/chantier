// The Batch Timeline: one lane per CR taken, the stack driver and the QA drivers (the lead first),
// one block per step as wide as it lasted, on a time axis that ends at "now", with a curve at each
// start and each return. The lanes are HTML (a button per block) over one SVG for the grid, the
// lead's line and the curves. The geometry is `model/timeline.js`, the lanes
// `batch-timeline-lanes.js`; the data is one description (`model/batch-draw.js`, by
// `batch-times.js`): the live batch's `timeline` (`board/times.py`), or a closed batch's, from its
// record (`batch.times`). A closed batch ends its axis on a "closed" line, has no lead, no curve, no
// "now" and no link, and says above the view where its times come from. A block's place and width go
// through `data-vars`, a lane's colour through its class. Its box pans and zooms (`ui/pan.js`,
// `batch-timeline-zoom.js`), and a drag may start on a block or a head. The hours, the slot lines and
// the lead's lane are one band stuck at the top of the box, which repeats the top of the drawing; the
// runs the user selects (`batch-timeline-pick.js`) are drawn from that list at each render, with a
// tint behind the hours from the run's start line to its end line. A tab's module: `render`, `mount`,
// `after`.
import { $, $$, delegate, html } from '../core/dom.js';
import { update } from '../core/store.js';
import { AIR, groupsOf, scaleOf, ticksOf } from '../model/timeline.js';
import { t } from '../model/words.js';
import { bindCrColumn, crCollapsed, keepColumnTip } from '../ui/cr-column.js';
import { bindPan, panControls } from '../ui/pan.js';
import { laneOf } from './batch-timeline-lane.js';
import { AXIS, LEAD_H, RAIL_Y } from './batch-timeline-lanes.js';
import { lead, leadHead } from './batch-timeline-lead.js';
import {
  choose,
  clearPicked,
  holdFor,
  keepOnly,
  picked,
  setActive,
} from './batch-timeline-pick.js';
import { slotsOf } from './batch-timeline-slots.js';
import { canvasOf } from './batch-timeline-top.js';
import { adoptZoom, settleZoom, zooming, zoomLevel } from './batch-timeline-zoom.js';
import { drawNow } from './batch-times.js';
import { leaveBar } from './batch-touch.js';

const BLOCKISH = '.blk, .mk'; // what the read-out tells of: a block, a dot
let drawn = null; // the scale of the last render, for the zoom's bounds and anchor
let pan = null; // the binding of `ui/pan.js`, while mounted

// ----- the module -----

let stop = null; // the one tab stop: the key of the block or head that holds it
let reading = ''; // the read-out's text, put back after each redraw
let lit = null; // the lane whose curves are lit

// What stands in place of the view when it has no lane: the closed batch's lines, or the plain none.
function nothing(draw) {
  if (!draw.closed) return html`<p class="note">${t('batch.tl_none')}</p>`;
  const record = [...draw.items.values()].some((i) => i.source === 'record');
  const lines = [draw.notes.timeline, record ? t('batch.tl_none') : ''].filter(Boolean);
  return html`${lines.map((line) => html`<p class="note">${line}</p>`)}`;
}

// The state the lanes are drawn from: the scale, the CRs' rows, what the selection holds, and the
// curves and points the lanes add to the SVG.
function contextOf(state, draw, scale, slots) {
  const key = `${state.project}/${state.batchId}`;
  holdFor(key);
  return {
    batch: key,
    picked: new Set(picked()),
    runs: [],
    scale,
    rows: new Map(draw.rows.map((c) => [c.cr, c])),
    slim: crCollapsed(),
    closed: draw.closed,
    offset: slots.height,
    tab: (id) => (id === stop ? 0 : -1),
    curves: [],
    points: [],
  };
}

// What the band holds besides the hours: the slot lines, the lead's lane and its line.
function partsOf(state, draw, scale, ctx, slots) {
  const closed = draw.closed;
  const { rails, chips } = closed
    ? { rails: [], chips: [] }
    : lead(groupsOf(draw.lanes), scale, RAIL_Y + slots.height);
  const leadLane = closed
    ? ''
    : html`<div class="lane lead l0">${leadHead(state.data.batch, scale, scale.start, ctx.slim)}${chips}</div>`;
  const top = AXIS + slots.height + (closed ? 0 : LEAD_H); // the band's height
  return { slots, rails, leadLane, ticks: ticksOf(scale), top };
}

export function render(state) {
  const draw = drawNow(state);
  if (!draw) return '';
  adoptZoom();
  const closed = draw.closed;
  const scale = draw.lanes?.length
    ? scaleOf(draw.lanes, draw.pauses, draw.end, zoomLevel(), closed)
    : null;
  drawn = scale;
  if (!scale) return nothing(draw);
  const slots = slotsOf(draw.slots, scale, scale.start);
  const ctx = contextOf(state, draw, scale, slots);
  const lanes = draw.lanes.map((lane, i) => laneOf(lane, i, ctx));
  keepOnly(new Set(ctx.runs.map((r) => r.id)));
  const parts = partsOf(state, draw, scale, ctx, slots);
  const { canvas, stuck } = canvasOf({ scale, ctx, parts, lanes, count: draw.lanes.length });
  const boxName = t('batch.box_label', { view: t('batch.tl_label') });
  const hint = t(closed ? 'batch.tl_hint_closed' : 'batch.tl_hint');
  const jump = closed
    ? ''
    : html`<button type="button" class="tag off tl-jump" data-key="tl-jump" hidden>${t('batch.tl_jump')}</button>`;
  const note =
    closed && draw.notes.timeline ? html`<p class="note">${draw.notes.timeline}</p>` : '';
  return html`${note}<div class="vframe tl" data-key="timeline">${leaveBar()}<div class="vbar"><p class="vline"><span class="readout" data-key="tl-readout" aria-live="polite"></span><span class="vhint" title="${hint}">${hint}</span></p>${panControls({ zoom: true, column: true })}</div><div class="vbody"><div class="tl-scroll" data-scroll="timeline" data-pan-box data-vars="${stuck}" data-key="tl-box" tabindex="0" role="group" aria-label="${boxName}">${canvas}</div>${parts.slots.legend}${jump}</div><div class="gt-tip" role="tooltip" data-key="tl-tip" hidden></div></div>`;
}

// The read-out above the view, on the one line it shares with the hint.
function say(root, text) {
  reading = text;
  const line = $('.readout', root);
  if (line && line.textContent !== text) line.textContent = text;
}

// Light the curves of a lane at full strength and dim the others; `null` puts them back. With a run
// selected the render has lit its own, and hover and focus light nothing more.
function light(root, lane) {
  lit = lane;
  if (picked().length) return;
  for (const svg of $$('.tl-svg', root)) {
    svg.classList.toggle('lighting', lane !== null);
    for (const path of $$('.curve', svg)) path.classList.toggle('lit', path.dataset.lane === lane);
  }
}

// "now →" shows while the "now" line is out of view.
function jumpState(root) {
  const box = $('[data-scroll="timeline"]', root);
  const jump = $('.tl-jump', root);
  if (box && jump) jump.hidden = box.scrollLeft + box.clientWidth >= box.scrollWidth - AIR;
}

function toNow(root) {
  const box = $('[data-scroll="timeline"]', root);
  if (box) box.scrollLeft = box.scrollWidth;
  jumpState(root);
}

const laneIdOf = (el) => el.closest('[data-lane]');
const midOf = (el) => el.getBoundingClientRect().left + el.getBoundingClientRect().width / 2;

// The nearest block or head of the next lane up or down, by the middle of the one focused.
function vertical(navs, current, step) {
  const lanes = [...new Set(navs.map(laneIdOf))];
  const target = lanes[lanes.indexOf(laneIdOf(current)) + step];
  if (!target) return null;
  const here = midOf(current);
  const near = navs.filter((el) => laneIdOf(el) === target);
  return near.reduce((a, b) => (Math.abs(midOf(b) - here) < Math.abs(midOf(a) - here) ? b : a));
}

const STEPS = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -1, ArrowDown: 1 };

// The arrow keys move between the blocks and the lane heads: left and right along the order of the
// page, up and down to the nearest one of the next lane.
function arrows(event, current, root) {
  const step = STEPS[event.key];
  if (!step) return;
  const navs = $$('[data-nav]', root);
  const sideways = event.key === 'ArrowLeft' || event.key === 'ArrowRight';
  const to = sideways ? navs[navs.indexOf(current) + step] : vertical(navs, current, step);
  if (!to) return;
  event.preventDefault();
  to.focus();
}

// The one tab stop: the focused item's, else the first one.
function setStop(root, key) {
  stop = key;
  for (const el of $$('[data-nav]', root)) el.tabIndex = el.dataset.key === key ? 0 : -1;
}

let lastBox = null; // the project and batch whose box was last put on "now"
let alive = false;

// What a click keeps the selection for: a head (it opens the CR), a slot box, a control, a count.
const KEEPS = '.lhead, .slot, .tlc, .tlm, button, a';

const readOf = (el) => el.getAttribute('title') ?? '';
const laneKey = (el) => laneIdOf(el)?.dataset.lane ?? null;

// A click on a block selects its run (Ctrl or Cmd adds or removes it), on the background clears.
export function pick(event) {
  const el = event.target.closest(BLOCKISH);
  if (el) {
    if (!el.dataset.run) return;
    choose(el.dataset.run, event.ctrlKey || event.metaKey);
    update({});
  } else if (!event.target.closest(KEEPS)) clearPicked();
}

// Ctrl+Enter or Cmd+Enter on a focused block is a Ctrl or Cmd click on its run (the browser fires
// no click for it); plain Enter and Space keep the button's own click.
export function press(event) {
  if (event.key !== 'Enter' || !(event.ctrlKey || event.metaKey)) return;
  const el = event.target.closest(BLOCKISH);
  if (!el?.dataset.run) return;
  event.preventDefault();
  choose(el.dataset.run, true);
  update({});
}

// The pointer and the keyboard: the read-out, the lit lane, the tab stop, the arrows, "now →".
function bind(root) {
  const focused = () => document.activeElement?.closest?.(BLOCKISH);
  const leave = (event, el) => !el.contains(event.relatedTarget);
  return [
    delegate(root, 'mouseover', BLOCKISH, (_e, el) => say(root, readOf(el))),
    delegate(root, 'mouseover', '[data-lane]', (_e, el) => light(root, laneKey(el))),
    delegate(root, 'mouseout', '[data-lane]', (event, el) => leave(event, el) && light(root, null)),
    delegate(root, 'mouseout', BLOCKISH, (event, el) => {
      if (leave(event, el)) say(root, focused() ? readOf(focused()) : '');
    }),
    delegate(root, 'mouseover', '.slot', (_e, el) => say(root, readOf(el))),
    delegate(root, 'mouseout', '.slot', (event, el) => {
      if (leave(event, el)) say(root, focused() ? readOf(focused()) : '');
    }),
    delegate(root, 'click', `${BLOCKISH}, .slot`, (_e, el) => say(root, readOf(el))),
    delegate(root, 'click', '[data-scroll="timeline"]', (event) => pick(event)),
    delegate(root, 'focusin', '[data-nav]', (_e, el) => {
      setStop(root, el.dataset.key);
      if (el.matches(BLOCKISH)) say(root, readOf(el));
      light(root, laneKey(el));
    }),
    delegate(root, 'focusout', '[data-nav]', (event) => {
      if (!event.relatedTarget?.closest?.('[data-lane]')) light(root, null);
    }),
    delegate(root, 'keydown', '[data-nav]', (event, el) => arrows(event, el, root)),
    delegate(root, 'keydown', BLOCKISH, (event) => press(event)),
    delegate(root, 'click', '.tl-jump', () => toNow(root)),
  ];
}

export function mount(root) {
  alive = true;
  setActive(true);
  const onResize = () => jumpState(root);
  const onScroll = (event) => {
    if (event.target.matches?.('[data-scroll="timeline"]')) jumpState(root);
  };
  const off = [...bind(root), bindCrColumn(root)];
  root.addEventListener('scroll', onScroll, true);
  window.addEventListener('resize', onResize);
  pan = bindPan(
    root,
    zooming(root, () => drawn),
    { grab: true },
  );
  document.fonts?.ready.then(() => alive && update({}));
  return () => {
    alive = false;
    setActive(false);
    lastBox = null;
    pan.stop();
    pan = null;
    root.removeEventListener('scroll', onScroll, true);
    window.removeEventListener('resize', onResize);
    for (const stopListening of off) stopListening();
  };
}

// After each paint: the read-out and the lit lane put back, one tab stop, the view on "now" the
// first time its box is drawn (a live redraw keeps the place), the way back to "now".
export function after(root, state) {
  if (!$('[data-scroll="timeline"]', root)) return;
  say(root, reading);
  light(root, lit);
  const navs = $$('[data-nav]', root);
  if (navs.length && !navs.some((el) => el.tabIndex === 0)) navs[0].tabIndex = 0;
  const id = `${state.project}/${state.batchId}`;
  if (lastBox === id) jumpState(root);
  else {
    lastBox = id;
    if (!drawn?.closed) toNow(root);
  }
  pan?.sync();
  keepColumnTip(root);
  if (settleZoom($('[data-scroll="timeline"]', root), drawn))
    requestAnimationFrame(() => update({}));
}
