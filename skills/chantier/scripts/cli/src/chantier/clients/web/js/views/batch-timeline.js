// The Batch Timeline: one lane per agent the steering session started (the lead first), one block
// per step as wide as it lasted, on a time axis that ends at "now", with a curve at each start and
// each return. The lanes are HTML (a button per block) over one SVG for the grid, the lead's line
// and the curves. The geometry is `model/timeline.js`, the lanes `batch-timeline-lanes.js`; the data
// is the batch's `timeline` (`board/times.py`). A block's place and width go through `data-vars`, a
// lane's colour through its class. Its box pans and zooms (`ui/pan.js`, `batch-timeline-zoom.js`).
// A tab's module: `render`, `mount`, `after`.
import { $, $$, delegate, html, vars } from '../core/dom.js';
import { hhmm, shortDate } from '../core/format.js';
import { update } from '../core/store.js';
import { steeringWord } from '../model/semantics.js';
import { AIR, groupsOf, scaleOf, ticksOf } from '../model/timeline.js';
import { t } from '../model/words.js';
import { bindCrColumn, crCollapsed, keepColumnTip } from '../ui/cr-column.js';
import { bindPan, panControls } from '../ui/pan.js';
import { tag } from '../ui/parts.js';
import {
  AXIS,
  at,
  dur,
  FORK,
  LANE_H,
  LEAD_H,
  laneOf,
  num,
  pos,
  RAIL_Y,
} from './batch-timeline-lanes.js';
import { slotsOf } from './batch-timeline-slots.js';
import { zooming, zoomLevel } from './batch-timeline-zoom.js';
import { leaveBar } from './batch-touch.js';

const NOW_PILL = 64; // a tick label closer than this to the "now" line is not written
let drawn = null; // the scale of the last render, for the zoom's bounds and anchor
let pan = null; // the binding of `ui/pan.js`, while mounted

// ----- the lead, the axis, the pauses -----

// The count of a group of agents: `returned/started` while it runs, `n/n` once all returned.
function chipOf(g, x2) {
  const open = g.to == null;
  const text = `${open ? g.returned : g.started}/${g.started}`;
  const tip = open
    ? t('batch.tl_count_open', { r: g.returned, n: g.started, from: at(g.from) })
    : t('batch.tl_count_closed', { n: g.started, from: at(g.from), to: at(g.to) });
  const place = open ? vars({ '--r': `${AIR + 12}px` }) : pos(x2 + FORK);
  return html`<span class="tlc${open ? ' open' : ''}" data-vars="${place}" title="${tip}">${tag('', text)}</span>`;
}

// The lead's line: solid while a group runs, dotted between two groups; the count of each group.
function lead(groups, scale, rail) {
  const line = (x1, x2, idle = '') =>
    html`<path class="rail${idle}" d="M${num(x1)},${rail} L${num(x2)},${rail}"></path>`;
  const rails = groups.flatMap((g, i) => {
    const x1 = scale.x(g.from) - FORK;
    const gapLine = i ? [line(scale.x(groups[i - 1].to) + FORK, x1, ' idle')] : [];
    return [...gapLine, line(x1, g.to == null ? scale.xNow : scale.x(g.to) + FORK)];
  });
  const chips = groups.map((g) => chipOf(g, g.to == null ? scale.xNow : scale.x(g.to) + FORK));
  return { rails, chips };
}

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
  const pill = html`<span class="tk nowp" data-vars="${pos(scale.xNow)}">${t('batch.tl_now_at', { time: at(scale.now) })}</span>`;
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

// The lead's head: a swatch and the steering session's name (collapsed, the swatch alone).
function leadHead(batch, scale, first, slim) {
  const gap = vars({ '--w': `${num(Math.max(scale.x(first) - 4, 0))}px` });
  const name = batch.steering === 'direct' ? t('batch.tl_lead_chief') : steeringWord(batch);
  if (slim)
    return html`<div class="hrow"><i class="gap" data-vars="${gap}"></i><span class="lhead plain slim" data-head="tlh-lead" data-tip="${name}" data-key="tlh-lead"><i class="sw"></i></span></div>`;
  return html`<div class="hrow"><i class="gap" data-vars="${gap}"></i><span class="lhead plain" data-key="tlh-lead"><i class="sw"></i><span class="nm">${name}</span></span></div>`;
}

// The SVG under the lanes: the grid, the "now" line, the lead's line, the curves and their points.
function svgOf(scale, ticks, height, rails, ctx) {
  const grid = ticks.map(
    (k) =>
      html`<line class="tick${k.hour ? ' h' : ''}" x1="${num(k.x)}" x2="${num(k.x)}" y1="${AXIS}" y2="${height}"></line>`,
  );
  const now = html`<line class="now" x1="${num(scale.xNow)}" x2="${num(scale.xNow)}" y1="22" y2="${height}"></line>`;
  return html`<svg class="tl-svg" width="${num(scale.width)}" height="${height}" aria-hidden="true">${grid}${now}${rails}${ctx.curves}${ctx.points}</svg>`;
}

export function render(state) {
  const batch = state.data.batch;
  const tl = batch.timeline;
  const scale = tl ? scaleOf(tl.lanes, tl.pauses, state.now, zoomLevel()) : null;
  drawn = scale;
  if (!scale) return html`<p class="note">${t('batch.tl_none')}</p>`;
  const rows = new Map(batch.crs.map((c) => [c.cr, c]));
  const slim = crCollapsed();
  const first = Date.parse(tl.lanes[0].runs[0].start);
  const slots = slotsOf(tl.slots, scale, first);
  const ctx = {
    scale,
    rows,
    slim,
    offset: slots.height,
    tab: (key) => (key === stop ? 0 : -1),
    curves: [],
    points: [],
  };
  const lanes = tl.lanes.map((lane, i) => laneOf(lane, i, ctx));
  const { rails, chips } = lead(groupsOf(tl.lanes), scale, RAIL_Y + slots.height);
  const ticks = ticksOf(scale);
  const height = AXIS + slots.height + LEAD_H + tl.lanes.length * LANE_H;
  const head = leadHead(batch, scale, first, slim);
  const width = vars({ '--w': `${num(scale.width)}px` });
  const label = t('batch.tl_label');
  const bands = scale.bands.map((b) => band(b, scale));
  const canvas = html`<div class="tl-canvas" data-vars="${width}">${bands}${svgOf(scale, ticks, height, rails, ctx)}${axis(scale, ticks)}${slots.rows}<div class="lane lead l0">${head}${chips}</div>${lanes}</div>`;
  const boxName = t('batch.box_label', { view: label });
  const hint = t('batch.tl_hint');
  return html`<div class="vframe tl" data-key="timeline">${leaveBar()}<div class="vbar"><p class="vline"><span class="readout" data-key="tl-readout" aria-live="polite"></span><span class="vhint" title="${hint}">${hint}</span></p>${panControls({ zoom: true, column: true })}</div><div class="vbody"><div class="tl-scroll" data-scroll="timeline" data-pan-box data-key="tl-box" tabindex="0" role="group" aria-label="${boxName}">${canvas}</div>${slots.legend}<button type="button" class="tag off tl-jump" data-key="tl-jump" hidden>${t('batch.tl_jump')}</button></div><div class="gt-tip" role="tooltip" data-key="tl-tip" hidden></div></div>`;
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
  const focused = () => document.activeElement?.closest?.('.blk');
  const leave = (event, el) => !el.contains(event.relatedTarget);
  return [
    delegate(root, 'mouseover', '.blk', (_e, el) => say(root, readOf(el))),
    delegate(root, 'mouseover', '[data-lane]', (_e, el) => light(root, laneKey(el))),
    delegate(root, 'mouseout', '[data-lane]', (event, el) => leave(event, el) && light(root, null)),
    delegate(root, 'mouseout', '.blk', (event, el) => {
      if (leave(event, el)) say(root, focused() ? readOf(focused()) : '');
    }),
    delegate(root, 'mouseover', '.slot', (_e, el) => say(root, readOf(el))),
    delegate(root, 'mouseout', '.slot', (event, el) => {
      if (leave(event, el)) say(root, focused() ? readOf(focused()) : '');
    }),
    delegate(root, 'click', '.blk, .slot', (_e, el) => say(root, readOf(el))),
    delegate(root, 'focusin', '[data-nav]', (_e, el) => {
      setStop(root, el.dataset.key);
      if (el.matches('.blk')) say(root, readOf(el));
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
    toNow(root);
  }
  pan?.sync();
  keepColumnTip(root);
}
