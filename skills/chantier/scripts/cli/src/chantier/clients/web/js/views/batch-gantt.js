// The Batch Gantt: one line per CR on a real time scale, from the batch's start to now (a closed
// batch's: to its close, from its record and `batch.times`, see `model/batch-draw.js`: a bar of one
// segment with marks where the record has steps, an end mark alone, a note where it has no time). On the left
// a two-line row per CR (its chip, state badge and PR; its title). A CR's bar is split into
// segments, one per period in a state, in the colour of the CR's lane on the Timeline; the open
// segment runs to the "now" line, hatched. A CR that has not started is a cross at the right edge.
// A part of a bar shows the board's tooltip on hover and on a tap. The arrows are the graph's
// (`edges`), vertical. The rows are laid out by the browser; the time area is one SVG drawn after
// paint from their measured places, and again on a resize. Its box pans and zooms (`ui/pan.js`): the
// zoom (`--z`) widens the time area, from the box's width up to four times, and is kept for the page
// load.
import { $, html, setHtml, vars } from '../core/dom.js';
import { hhmm, prNumber, safeUrl, title } from '../core/format.js';
import { snapshot, update } from '../core/store.js';
import { groupMarks, markWords } from '../model/batch-marks.js';
import { edges, vstate } from '../model/semantics.js';
import { crKey } from '../model/targets.js';
import { laneClass } from '../model/timeline.js';
import { t } from '../model/words.js';
import { bindCrColumn, crCollapsed, keepColumnTip } from '../ui/cr-column.js';
import { opener } from '../ui/open.js';
import { bindPan, panControls } from '../ui/pan.js';
import { scaleOf, ticksOf } from './batch-gantt-scale.js';
import { bindTips, forget, keepTip, say } from './batch-gantt-tip.js';
import { badge, bindLight, marker, relight } from './batch-graph.js';
import { dur } from './batch-timeline-lanes.js';
import { drawNow } from './batch-times.js';
import { leaveBar } from './batch-touch.js';

const BAR = 16; // the height of a bar, in pixels
const END = 5; // the radius of the end mark and the half size of the cross
const GAP = 3; // the room between two segments of a bar
const LABELS = 76; // the room two time labels (start and end) need on one bar, in px
const HEAD = 22; // the height of the axis labels' band
const MAX_ZOOM = 4;

let zoom = 1; // 1: the time area fits the box
let pan = null; // the binding of `ui/pan.js`, while mounted

const rowsNow = () => drawNow(snapshot())?.rows ?? [];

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
// A closed batch's row opens nothing: it is a tab stop (the keyboard reads it) and no link.
function row(c, slim, closed) {
  const name = title(c.title);
  const open = closed
    ? html`data-key="gantt-open-${c.cr}" tabindex="0"`
    : opener(crKey(c), 'gantt-');
  const state = c.whole ? '' : badge(c);
  if (slim)
    return html`<div class="gt-row" data-id="${c.cr}" data-head="${c.cr}" data-cr="${c.cr}" data-tip="${name}" ${open}><span class="tag cr">${c.cr}</span></div>`;
  return html`<div class="gt-row" data-id="${c.cr}" ${open}><div class="gt-head"><span class="tag cr">${c.cr}</span>${state}${pr(c)}</div><div class="gt-name" title="${name}">${name}</div></div>`;
}

export function render(state) {
  const draw = drawNow(state);
  if (!draw) return '';
  const rows = draw.ganttRows;
  const note = draw.closed && draw.notes.all ? html`<p class="note">${draw.notes.all}</p>` : '';
  const hint = t(draw.closed ? 'batch.gantt_hint_closed' : 'batch.gantt_hint');
  const boxName = t('batch.box_label', { view: t('batch.tab_gantt') });
  const width = vars({ '--z': String(zoom) });
  const slim = crCollapsed();
  return html`${note}<div class="vframe gt-frame" data-key="gantt-frame">${leaveBar()}<div class="vbar"><p class="vline"><span class="vhint" title="${hint}">${hint}</span></p>${panControls({ zoom: true, column: true })}</div><div class="gscroll" data-scroll="gantt" data-pan-box data-key="gantt-box" tabindex="0" role="group" aria-label="${boxName}"><div class="gt${slim ? ' gt-slim' : ''}" data-key="gantt" data-vars="${width}"><div class="gt-labels" data-pan-stuck><div class="gt-axis"></div>${rows.map((c) => row(c, slim, draw.closed))}</div><div class="gt-area"><svg class="edges gt-svg" aria-hidden="true"></svg></div></div></div><div class="gt-tip" role="tooltip" data-key="gantt-tip" hidden></div></div>`;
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
function colourOf(draw, cr) {
  const i = (draw.lanes ?? []).findIndex((lane) => lane.unit === cr);
  return i < 0 ? 'nolane' : laneClass(i);
}

// The arrow's head, and one hatch per colour the bars take.
const defs = (colours) =>
  html`<defs>${marker()}${colours.map((colour) => html`<pattern id="hatch-${colour}" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect class="hatch-bg ${colour}" width="6" height="6"></rect><line class="hatch ${colour}" x1="0" y1="0" x2="0" y2="6"></line></pattern>`)}</defs>`;

// One segment: its CR's colour, tinted, or hatched when it is the open one (then said in the row's
// visible state, so it matches the badge). A gap sets it apart from the next.
function segment(c, i, { scale, cy, width, colour, item }) {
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
  const word = s.span ? t(s.span) : t(`state.${open ? vstate(c) : s.state}`);
  const lines = [span, t('batch.gantt_lasted', { d: length })];
  if (item?.endNote) lines.push(t('batch.end_unknown'));
  say(part, c.cr, word, ...lines);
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
function endMark(c, scale, cy, top, item) {
  const { ended_at: to } = c.times;
  const part = `${c.cr}:end`;
  const lines = [t('batch.gantt_ended', { time: hhmm(to) })];
  if (item?.startUnknown) lines.push(t('batch.start_unknown'));
  say(part, c.cr, c.whole ? t('batch.whole_title') : t(`state.${c.state}`), ...lines);
  const kind = ['merged', 'done'].includes(c.state) ? c.state : 'queued';
  return html`<circle class="mark ${kind}" data-part="${part}" cx="${scale.pct(to)}%" cy="${cy}" r="${END}" fill="currentColor"></circle><text class="gt-t" x="${scale.pct(to)}%" y="${top}" text-anchor="end">${hhmm(to)}</text>`;
}

// A started CR's bar: its segments, its start time at the left end and, once finished, its end.
function bar(c, at) {
  const { scale, cy, item, width } = at;
  const { started_at: from, ended_at: to, segments } = c.times;
  const top = cy - BAR / 2 - 4;
  const parts = segments.map((_, i) => segment(c, i, at));
  // the start time is left out when the end time, right-aligned on the bar's end, would run over it
  const room = to ? ((scale.pct(to) - scale.pct(from)) * width) / 100 : Infinity;
  const start =
    from && room >= LABELS
      ? html`<text class="gt-t" x="${scale.pct(from)}%" y="${top}">${hhmm(from)}</text>`
      : '';
  return html`${parts}${marks(c, at)}${start}${to ? endMark(c, scale, cy, top, item) : ''}`;
}

// The marks of a closed CR's bar (the steps its archive keeps): one dot per place, close ones one.
function marks(c, { scale, cy, width, item, colour }) {
  if (!item?.marks?.length) return '';
  const groups = groupMarks(item.marks, (iso) => (scale.pct(iso) * width) / 100);
  return groups.map((g, i) => {
    const part = `${c.cr}:m${i}`;
    const words = markWords(g);
    say(part, c.cr, words.head, ...words.lines);
    const many = g.items.length > 1 ? ' many' : '';
    return html`<circle class="gt-mk ${colour}${many}" data-part="${part}" cx="${g.x}" cy="${cy}" r="${END - 1}"></circle>`;
  });
}

// A closed CR with no time of its own: its row says so.
function none(cy) {
  return html`<text class="gt-t gt-none" x="6" y="${cy + 4}">${t('batch.tl_no_time')}</text>`;
}

// What a row draws: by how its CR's times are known (a live CR's: its bar, else the cross).
function drawn1(c, at, items) {
  const item = items?.get(c.cr);
  if (!item) return c.times.started_at ? bar(c, at) : cross(c, at.width, at.cy);
  const here = { ...at, item };
  if (item.draw === 'bar') return bar(c, here);
  if (item.draw === 'end') return endMark(c, at.scale, at.cy, at.cy - BAR / 2 - 4, item);
  if (item.draw === 'none') return none(at.cy);
  return cross(c, at.width, at.cy);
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
  const draw = drawNow(state);
  const rows = draw.ganttRows;
  const area = $('.gt-area', root).getBoundingClientRect();
  const ys = new Map(
    rows.map((c) => {
      const box = $(`.gt-labels [data-id="${CSS.escape(c.cr)}"]`, root).getBoundingClientRect();
      return [c.cr, box.top - area.top + box.height / 2];
    }),
  );
  const scale = scaleOf(draw);
  const ticks = ticksOf(scale, area.width);
  const lines = ticks.map(
    (k) =>
      html`<line class="gt-tick" x1="${k.x}%" y1="${HEAD}" x2="${k.x}%" y2="${area.height}"></line><text class="gt-t" x="${k.x}%" y="${HEAD - 8}" text-anchor="middle">${k.label}</text>`,
  );
  const guides = rows.map(
    (c) =>
      html`<line class="gt-tick" x1="0" y1="${ys.get(c.cr)}" x2="100%" y2="${ys.get(c.cr)}"></line>`,
  );
  const colours = new Map(rows.map((c) => [c.cr, colourOf(draw, c.cr)]));
  forget();
  const bars = rows.map((c) =>
    drawn1(
      c,
      { scale, cy: ys.get(c.cr), width: area.width, colour: colours.get(c.cr) },
      draw.items,
    ),
  );
  const word = t(draw.closed ? 'batch.gantt_closed' : 'batch.gantt_now');
  const now = html`<line class="gt-now${draw.closed ? ' closed' : ''}" x1="100%" y1="0" x2="100%" y2="${area.height}"></line><text class="gt-now-t" x="100%" dx="-4" y="${HEAD - 8}" text-anchor="end">${word}</text>`;
  const arrows = (draw.closed ? [] : edges(rows)).map((pair) =>
    arrow(pair, rows, ys, scale, area.width),
  );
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

// Draw the time area for the batch's rows; the light in force and the tooltip are put back.
export function after(root, state) {
  const svg = $('svg.gt-svg', root);
  if (!svg) return;
  const { area, markup } = drawn(root, state);
  svg.setAttribute('width', area.width);
  svg.setAttribute('height', area.height);
  setHtml(svg, markup);
  relight(root, drawNow(state).rows);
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
