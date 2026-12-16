// The Batch Timeline: one lane per CR taken, the stack driver and the QA drivers (the lead first),
// one block per step as wide as it lasted, on a time axis that ends at "now", with a curve at each
// start and each return. The lanes are HTML (a button per block) over one SVG for the grid, the
// lead's line and the curves. The geometry is `model/timeline.js`, the lanes
// `batch-timeline-lanes.js`; the data is one description (`model/batch-draw.js`, by
// `batch-times.js`): the live batch's `timeline` (`board/times.py`), or a closed batch's, from its
// record (`batch.times`). A closed batch ends its axis on a "closed" line, has no lead, no curve, no
// "now" and no link, and says above the view where its times come from. A block's place and width go
// through `data-vars`, a lane's colour through its class. Its box pans and zooms (`ui/pan.js`,
// `batch-timeline-zoom.js`). A tab's module: `render`, `mount`, `after`.
import { $, $$, delegate, html, vars } from '../core/dom.js';
import { hhmm, shortDate } from '../core/format.js';
import { update } from '../core/store.js';
import { stampOf } from '../model/batch-marks.js';
import { AIR, groupsOf, scaleOf, ticksOf } from '../model/timeline.js';
import { t } from '../model/words.js';
import { bindCrColumn, crCollapsed, keepColumnTip } from '../ui/cr-column.js';
import { bindPan, panControls } from '../ui/pan.js';
import { laneOf } from './batch-timeline-lane.js';
import { AXIS, at, dur, LANE_H, LEAD_H, num, pos, RAIL_Y } from './batch-timeline-lanes.js';
import { lead, leadHead } from './batch-timeline-lead.js';
import { slotsOf } from './batch-timeline-slots.js';
import { zooming, zoomLevel } from './batch-timeline-zoom.js';
import { drawNow } from './batch-times.js';
import { leaveBar } from './batch-touch.js';

const BLOCKISH = '.blk, .mk'; // what the read-out tells of: a block, a dot
const NOW_PILL = 64; // a tick label closer than this to the "now" line is not written
let drawn = null; // the scale of the last render, for the zoom's bounds and anchor
let pan = null; // the binding of `ui/pan.js`, while mounted

// ----- the axis, the pauses -----

// The axis labels: a tick on each quarter hour, the day on the first and when it changes.
function axis(scale, ticks) {
  let day = null;
  const labels = ticks.map((k) => {
    if (scale.xNow - k.x < NOW_PILL) return '';
    const stamp = new Date(k.at).toISOString();
    const date = shortDate(stamp);
    const text = date === day ? hhmm(stamp) : `${date} · ${hhmm(stamp)}`;
    day = date;
    return html`<span class="tk${k.hour ? ' h' : ''}" data-vars="${pos(k.x)}">${text}</span>`;
  });
  const time = scale.closed ? stampOf(new Date(scale.now).toISOString()) : at(scale.now);
  const word = t(scale.closed ? 'batch.tl_closed_at' : 'batch.tl_now_at', { time });
  const pill = html`<span class="tk nowp${scale.closed ? ' closed' : ''}" data-vars="${pos(scale.xNow)}">${word}</span>`;
  return html`<div class="axis">${labels}${pill}</div>`;
}

// A recorded pause: a hatched band across the lanes, folded to a fixed width when over 30 minutes.
function band(b, scale) {
  const x1 = scale.x(b.a);
  const span = dur(b.b - b.a);
  const clocks = `${at(Date.parse(b.from))} → ${b.to ? at(Date.parse(b.to)) : t('batch.tl_now')}`;
  const words = `${t('batch.tl_paused', { d: span })} · ${clocks}`;
  const stamp = (iso) => (iso ? `${shortDate(iso)} ${at(Date.parse(iso))}` : t('batch.tl_now'));
  const tip = t('batch.tl_pause_tip', { from: stamp(b.from), to: stamp(b.to), d: span });
  return html`<div class="pause${b.fold ? ' fold' : ''}" data-vars="${pos(x1, scale.x(b.b) - x1)}" title="${tip}"><span class="pl">${words}</span></div>`;
}

// ----- the module -----

let stop = null; // the one tab stop: the key of the block or head that holds it
let reading = ''; // the read-out's text, put back after each redraw
let lit = null; // the lane whose curves are lit

// The SVG under the lanes: the grid, the "now" line, the lead's line, the curves and their points.
function svgOf(scale, ticks, height, rails, ctx) {
  const grid = ticks.map(
    (k) =>
      html`<line class="tick${k.hour ? ' h' : ''}" x1="${num(k.x)}" x2="${num(k.x)}" y1="${AXIS}" y2="${height}"></line>`,
  );
  const now = html`<line class="now${scale.closed ? ' closed' : ''}" x1="${num(scale.xNow)}" x2="${num(scale.xNow)}" y1="22" y2="${height}"></line>`;
  return html`<svg class="tl-svg" width="${num(scale.width)}" height="${height}" aria-hidden="true">${grid}${now}${rails}${ctx.curves}${ctx.points}</svg>`;
}

// What stands in place of the view when it has no lane: the closed batch's lines, or the plain none.
function nothing(draw) {
  if (!draw.closed) return html`<p class="note">${t('batch.tl_none')}</p>`;
  const record = [...draw.items.values()].some((i) => i.source === 'record');
  const lines = [draw.notes.timeline, record ? t('batch.tl_none') : ''].filter(Boolean);
  return html`${lines.map((line) => html`<p class="note">${line}</p>`)}`;
}

export function render(state) {
  const draw = drawNow(state);
  if (!draw) return '';
  const closed = draw.closed;
  const scale = draw.lanes?.length
    ? scaleOf(draw.lanes, draw.pauses, draw.end, zoomLevel(), closed)
    : null;
  drawn = scale;
  if (!scale) return nothing(draw);
  const rows = new Map(draw.rows.map((c) => [c.cr, c]));
  const slim = crCollapsed();
  const first = scale.start;
  const slots = slotsOf(draw.slots, scale, first);
  const ctx = {
    scale,
    rows,
    slim,
    closed,
    offset: slots.height,
    tab: (key) => (key === stop ? 0 : -1),
    curves: [],
    points: [],
  };
  const lanes = draw.lanes.map((lane, i) => laneOf(lane, i, ctx));
  const leadH = closed ? 0 : LEAD_H;
  const { rails, chips } = closed
    ? { rails: [], chips: [] }
    : lead(groupsOf(draw.lanes), scale, RAIL_Y + slots.height);
  const ticks = ticksOf(scale);
  const height = AXIS + slots.height + leadH + draw.lanes.length * LANE_H;
  const leadLane = closed
    ? ''
    : html`<div class="lane lead l0">${leadHead(state.data.batch, scale, first, slim)}${chips}</div>`;
  const width = vars({ '--w': `${num(scale.width)}px` });
  const label = t('batch.tl_label');
  const bands = scale.bands.map((b) => band(b, scale));
  const canvas = html`<div class="tl-canvas" data-vars="${width}">${bands}${svgOf(scale, ticks, height, rails, ctx)}${axis(scale, ticks)}${slots.rows}${leadLane}${lanes}</div>`;
  const boxName = t('batch.box_label', { view: label });
  const hint = t(closed ? 'batch.tl_hint_closed' : 'batch.tl_hint');
  const jump = closed
    ? ''
    : html`<button type="button" class="tag off tl-jump" data-key="tl-jump" hidden>${t('batch.tl_jump')}</button>`;
  const note =
    closed && draw.notes.timeline ? html`<p class="note">${draw.notes.timeline}</p>` : '';
  return html`${note}<div class="vframe tl" data-key="timeline">${leaveBar()}<div class="vbar"><p class="vline"><span class="readout" data-key="tl-readout" aria-live="polite"></span><span class="vhint" title="${hint}">${hint}</span></p>${panControls({ zoom: true, column: true })}</div><div class="vbody"><div class="tl-scroll" data-scroll="timeline" data-pan-box data-key="tl-box" tabindex="0" role="group" aria-label="${boxName}">${canvas}</div>${slots.legend}${jump}</div><div class="gt-tip" role="tooltip" data-key="tl-tip" hidden></div></div>`;
}

// The read-out above the view, on the one line it shares with the hint.
function say(root, text) {
  reading = text;
  const line = $('.readout', root);
  if (line && line.textContent !== text) line.textContent = text;
}

// Light the curves of a lane at full strength and dim the others; `null` puts them back.
function light(root, lane) {
  lit = lane;
  const svg = $('.tl-svg', root);
  if (!svg) return;
  svg.classList.toggle('lighting', lane !== null);
  for (const path of $$('.curve', svg)) path.classList.toggle('lit', path.dataset.lane === lane);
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

const readOf = (el) => el.getAttribute('title') ?? '';
const laneKey = (el) => laneIdOf(el)?.dataset.lane ?? null;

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
    delegate(root, 'focusin', '[data-nav]', (_e, el) => {
      setStop(root, el.dataset.key);
      if (el.matches(BLOCKISH)) say(root, readOf(el));
      light(root, laneKey(el));
    }),
    delegate(root, 'focusout', '[data-nav]', (event) => {
      if (!event.relatedTarget?.closest?.('[data-lane]')) light(root, null);
    }),
    delegate(root, 'keydown', '[data-nav]', (event, el) => arrows(event, el, root)),
    delegate(root, 'click', '.tl-jump', () => toNow(root)),
  ];
}

export function mount(root) {
  alive = true;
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
  );
  document.fonts?.ready.then(() => alive && update({}));
  return () => {
    alive = false;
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
}
