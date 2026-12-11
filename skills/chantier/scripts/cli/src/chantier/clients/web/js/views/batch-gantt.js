// The Batch Gantt: one line per CR on a real time scale, from the batch's start to now. On the left
// a two-line row per CR (its chip, state badge and PR; its title). A CR's bar is split into
// segments, one per period in a state, in the colour of the CR's lane on the Timeline; the open
// segment runs to the "now" line, hatched. A CR that has not started is a cross at the right edge.
// A part of a bar shows the board's tooltip on hover and on a tap. The arrows are the graph's
// (`edges`), vertical. The rows are laid out by the browser; the time area is one SVG drawn after
// paint from their measured places, and again on a resize. Its box pans and zooms (`ui/pan.js`): the
// zoom (`--z`) widens the time area, from the box's width up to four times, and is kept for the page
// load.
import { $, html, setHtml, vars } from '../core/dom.js';
import { hhmm, prNumber, safeUrl, shortDate, title } from '../core/format.js';
import { snapshot, update } from '../core/store.js';
import { edges, vstate } from '../model/semantics.js';
import { crKey } from '../model/targets.js';
import { laneClass } from '../model/timeline.js';
import { t } from '../model/words.js';
import { bindCrColumn, crCollapsed, keepColumnTip } from '../ui/cr-column.js';
import { opener } from '../ui/open.js';
import { bindPan, panControls } from '../ui/pan.js';
import { bindTips, forget, keepTip, say } from './batch-gantt-tip.js';
import { badge, bindLight, marker, relight } from './batch-graph.js';
import { dur } from './batch-timeline-lanes.js';
import { leaveBar } from './batch-touch.js';

const BAR = 16; // the height of a bar, in pixels
const END = 5; // the radius of the end mark and the half size of the cross
const GAP = 3; // the room between two segments of a bar
const HEAD = 22; // the height of the axis labels' band
const LABEL_PX = 56; // the room an axis label needs
const MINUTE = 60000;
const HOUR = 3600000;
const DAY = 24 * HOUR;
const MAX_ZOOM = 4;

let zoom = 1; // 1: the time area fits the box
let pan = null; // the binding of `ui/pan.js`, while mounted

const rowsNow = () => snapshot().data?.batch?.crs ?? [];

// The axis: from the batch's start (its `created`, else its first event; never after a CR's start)
// to the server's instant. `pct(iso)` is an instant's place on it, in [0, 100].
function scaleOf(state) {
  const { batch, events } = state.data;
  const now = Date.parse(state.now);
  const starts = [batch.created ?? events?.[0]?.t, ...batch.crs.map((c) => c.times.started_at)];
  const start = Math.min(now, ...starts.filter(Boolean).map((iso) => Date.parse(iso)));
  const span = Math.max(now - start, MINUTE);
  const pct = (iso) => Math.min(100, Math.max(0, ((Date.parse(iso) - start) / span) * 100));
  return { start, now, pct };
}

// The whole hours of the axis (whole days when it spans more than 48 h), labelled in local time;
// only every few of them when the area is narrow.
function ticksOf({ start, now, pct }, width) {
  const days = now - start > 2 * DAY;
  const at = new Date(start);
  at.setMinutes(0, 0, 0);
  if (days) at.setHours(0);
  const all = [];
  for (;;) {
    if (days) at.setDate(at.getDate() + 1);
    else at.setHours(at.getHours() + 1);
    if (at.getTime() > now) break;
    all.push(at.getTime());
  }
  const every = Math.max(1, Math.ceil(all.length / Math.max(1, Math.floor(width / LABEL_PX))));
  return all.map((ms, i) => ({
    x: pct(new Date(ms).toISOString()),
    label: i % every ? '' : (days ? shortDate : hhmm)(new Date(ms).toISOString()),
  }));
}

// The CR's PR: its number, a link when its address is a web one.
function pr(c) {
  if (!c.pr) return '';
  const url = safeUrl(c.pr);
  return url
    ? html`<a class="gt-pr" href="${url}" target="_blank" rel="noopener" data-key="gantt-pr-${c.cr}">${prNumber(c.pr)}</a>`
    : html`<span class="gt-pr">${prNumber(c.pr)}</span>`;
}

// The left cell, two lines: the CR chip, state badge and PR, then the title; collapsed (`ui/cr-column.js`),
// the chip alone and the title in a tooltip. It opens the CR's folder.
function row(c, slim) {
  const name = title(c.title);
  if (slim)
    return html`<div class="gt-row" data-id="${c.cr}" data-head="${c.cr}" data-cr="${c.cr}" data-tip="${name}" ${opener(crKey(c), 'gantt-')}><span class="tag cr">${c.cr}</span></div>`;
  return html`<div class="gt-row" data-id="${c.cr}" ${opener(crKey(c), 'gantt-')}><div class="gt-head"><span class="tag cr">${c.cr}</span>${badge(c)}${pr(c)}</div><div class="gt-name" title="${name}">${name}</div></div>`;
}

export function render(state) {
  const rows = state.data.batch.crs;
  const hint = t('batch.gantt_hint');
  const boxName = t('batch.box_label', { view: t('batch.tab_gantt') });
  const width = vars({ '--z': String(zoom) });
  const slim = crCollapsed();
  return html`<div class="vframe gt-frame" data-key="gantt-frame">${leaveBar()}<div class="vbar"><p class="vline"><span class="vhint" title="${hint}">${hint}</span></p>${panControls({ zoom: true, column: true })}</div><div class="gscroll" data-scroll="gantt" data-pan-box data-key="gantt-box" tabindex="0" role="group" aria-label="${boxName}"><div class="gt${slim ? ' gt-slim' : ''}" data-key="gantt" data-vars="${width}"><div class="gt-labels" data-pan-stuck><div class="gt-axis"></div>${rows.map((c) => row(c, slim))}</div><div class="gt-area"><svg class="edges gt-svg" aria-hidden="true"></svg></div></div></div><div class="gt-tip" role="tooltip" data-key="gantt-tip" hidden></div></div>`;
}

// The zoom buttons and the wheel: the instant under `clientX` (else at the box's middle, right of
// the labels) stays there.
function zooming(root) {
  const boxOf = () => $('[data-scroll="gantt"]', root);
  return {
    atMin: () => zoom <= 1,
    atMax: () => zoom >= MAX_ZOOM,
    by(factor, clientX) {
      const box = boxOf();
      const area = $('.gt-area', root);
      const next = Math.min(MAX_ZOOM, Math.max(1, zoom * factor));
      if (!box || !area || next === zoom) return;
      const edge = box.getBoundingClientRect().left + box.clientLeft;
      const labels = $('.gt-labels', box).offsetWidth;
      const x = Math.max(clientX ?? edge + box.clientWidth / 2, edge + labels);
      const rect = area.getBoundingClientRect();
      const share = Math.min(1, Math.max(0, (x - rect.left) / rect.width));
      zoom = next;
      update({});
      const redrawn = $('.gt-area', root)?.getBoundingClientRect();
      if (redrawn) boxOf().scrollLeft += redrawn.left + share * redrawn.width - x;
      pan?.sync();
    },
  };
}

// The class of a CR's bar: its lane's on the Timeline; with no lane, the neutral ink.
function colourOf(batch, cr) {
  const i = (batch.timeline?.lanes ?? []).findIndex((lane) => lane.unit === cr);
  return i < 0 ? 'nolane' : laneClass(i);
}

// The arrow's head, and one hatch per colour the bars take.
const defs = (colours) =>
  html`<defs>${marker()}${colours.map((colour) => html`<pattern id="hatch-${colour}" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect class="hatch-bg ${colour}" width="6" height="6"></rect><line class="hatch ${colour}" x1="0" y1="0" x2="0" y2="6"></line></pattern>`)}</defs>`;

// One segment: its CR's colour, tinted, or hatched when it is the open one (then said in the row's
// visible state, so it matches the badge). A gap sets it apart from the next.
function segment(c, i, { scale, cy, width, colour }) {
  const s = c.times.segments[i];
  const open = s.to === null;
  const x = (scale.pct(s.from) * width) / 100;
  const end = open ? width : (scale.pct(s.to) * width) / 100;
  const gap = i < c.times.segments.length - 1 ? GAP : 0;
  const part = `${c.cr}:${i}`;
  const span = t('batch.gantt_span', {
    from: hhmm(s.from),
    to: open ? t('batch.gantt_now') : hhmm(s.to),
  });
  const length = dur((open ? scale.now : Date.parse(s.to)) - Date.parse(s.from));
  const word = t(`state.${open ? vstate(c) : s.state}`);
  say(part, c.cr, word, span, t('batch.gantt_lasted', { d: length }));
  const hatch = open ? html` fill="url(#hatch-${colour})"` : '';
  return html`<rect class="seg ${colour}${open ? ' open' : ''}" data-part="${part}" x="${x}" y="${cy - BAR / 2}" width="${Math.max(end - x - gap, 1)}" height="${BAR}" rx="3"${hatch}></rect>`;
}

function cross(c, width, cy) {
  const part = `${c.cr}:cross`;
  say(part, c.cr, t('batch.gantt_not_started'));
  const left = width - 2 * END;
  return html`<g class="cross" data-part="${part}"><rect x="${left}" y="${cy - END}" width="${2 * END - 2}" height="${2 * END}" fill="none"></rect><line x1="${left}" y1="${cy - END}" x2="${width - 2}" y2="${cy + END}"></line><line x1="${left}" y1="${cy + END}" x2="${width - 2}" y2="${cy - END}"></line></g>`;
}

// The round mark of a finished CR (merged or done green, cancelled or abandoned grey) and its end
// time.
function endMark(c, scale, cy, top) {
  const { ended_at: to } = c.times;
  const part = `${c.cr}:end`;
  say(part, c.cr, t(`state.${c.state}`), t('batch.gantt_ended', { time: hhmm(to) }));
  const kind = ['merged', 'done'].includes(c.state) ? c.state : 'queued';
  return html`<circle class="mark ${kind}" data-part="${part}" cx="${scale.pct(to)}%" cy="${cy}" r="${END}" fill="currentColor"></circle><text class="gt-t" x="${scale.pct(to)}%" y="${top}" text-anchor="end">${hhmm(to)}</text>`;
}

// A started CR's bar: its segments, its start time at the left end and, once finished, its end.
function bar(c, at) {
  const { scale, cy } = at;
  const { started_at: from, ended_at: to, segments } = c.times;
  const top = cy - BAR / 2 - 4;
  const parts = segments.map((_, i) => segment(c, i, at));
  return html`${parts}<text class="gt-t" x="${scale.pct(from)}%" y="${top}">${hhmm(from)}</text>${to ? endMark(c, scale, cy, top) : ''}`;
}

// The arrow of one dependency: vertical, at the waiting CR's start (the right edge when it has not
// started), from the row it waits for to its own, the head on its bar.
function arrow([from, to], rows, ys, scale, width) {
  const waiting = rows.find((c) => c.cr === to);
  const x = waiting.times.started_at
    ? (scale.pct(waiting.times.started_at) * width) / 100
    : width - 1;
  const down = ys.get(to) > ys.get(from);
  const end = ys.get(to) + (down ? -BAR / 2 - 1 : BAR / 2 + 1);
  return html`<path data-from="${from}" data-to="${to}" d="M${x},${ys.get(from)} L${x},${end}" marker-end="url(#ar)"></path>`;
}

function drawn(root, state) {
  const rows = state.data.batch.crs;
  const area = $('.gt-area', root).getBoundingClientRect();
  const ys = new Map(
    rows.map((c) => {
      const box = $(`.gt-labels [data-id="${CSS.escape(c.cr)}"]`, root).getBoundingClientRect();
      return [c.cr, box.top - area.top + box.height / 2];
    }),
  );
  const scale = scaleOf(state);
  const ticks = ticksOf(scale, area.width);
  const lines = ticks.map(
    (k) =>
      html`<line class="gt-tick" x1="${k.x}%" y1="${HEAD}" x2="${k.x}%" y2="${area.height}"></line><text class="gt-t" x="${k.x}%" y="${HEAD - 8}" text-anchor="middle">${k.label}</text>`,
  );
  const guides = rows.map(
    (c) =>
      html`<line class="gt-tick" x1="0" y1="${ys.get(c.cr)}" x2="100%" y2="${ys.get(c.cr)}"></line>`,
  );
  const colours = new Map(rows.map((c) => [c.cr, colourOf(state.data.batch, c.cr)]));
  forget();
  const bars = rows.map((c) =>
    c.times.started_at
      ? bar(c, { scale, cy: ys.get(c.cr), width: area.width, colour: colours.get(c.cr) })
      : cross(c, area.width, ys.get(c.cr)),
  );
  const now = html`<line class="gt-now" x1="100%" y1="0" x2="100%" y2="${area.height}"></line><text class="gt-now-t" x="100%" y="${HEAD - 8}" text-anchor="end">${t('batch.gantt_now')}</text>`;
  const arrows = edges(rows).map((pair) => arrow(pair, rows, ys, scale, area.width));
  const patterns = defs([...new Set(colours.values())]);
  return { area, markup: html`${patterns}${guides}${lines}${now}${bars}${arrows}` };
}

// The PR link sits in a row that opens the folder: its click and its Enter stay the link's own.
// Returns the function that removes the listeners.
function bindPrLinks(root) {
  const keep = (event) => {
    if (event.type === 'keydown' && event.key !== 'Enter' && event.key !== ' ') return;
    if (event.target.closest?.('a.gt-pr')) event.stopPropagation();
  };
  root.addEventListener('click', keep, true);
  root.addEventListener('keydown', keep, true);
  return () => {
    root.removeEventListener('click', keep, true);
    root.removeEventListener('keydown', keep, true);
  };
}

// Draw the time area for the live batch's rows; the light in force and the tooltip are put back.
export function after(root, state) {
  const svg = $('svg.gt-svg', root);
  if (!svg) return;
  const { area, markup } = drawn(root, state);
  svg.setAttribute('width', area.width);
  svg.setAttribute('height', area.height);
  setHtml(svg, markup);
  relight(root, state.data.batch.crs);
  pan?.sync();
  keepTip(root);
  keepColumnTip(root);
}

// A resize or the font's arrival changes the rows' heights: the area is drawn again, once per frame.
export function mount(root) {
  let frame = 0;
  const onResize = () => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => after(root, snapshot()));
  };
  window.addEventListener('resize', onResize);
  let alive = true;
  document.fonts?.ready.then(() => alive && onResize());
  // the column's hover is heard before the bars' (the tooltip is one element)
  const stops = [bindLight(root, rowsNow), bindCrColumn(root), bindTips(root), bindPrLinks(root)];
  pan = bindPan(root, zooming(root));
  return () => {
    alive = false;
    window.removeEventListener('resize', onResize);
    cancelAnimationFrame(frame);
    for (const stop of stops) stop();
    pan.stop();
    pan = null;
  };
}
