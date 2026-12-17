// The Timeline's lanes: a lane's head, its blocks, the waits between its runs, and the curves and
// points it adds to the SVG. Pure functions of the description's lanes (`model/batch-draw.js`) and
// its scale; the words are fitted to the width a block has (measured at the board's own font). A
// closed batch has no lead's line, so no curve, and its CRs' names are no links; an old batch's lane
// is one bar with a dot per dated step (`spanParts`).

import { html, vars } from '../core/dom.js';
import { hhmm, title } from '../core/format.js';
import { crKey } from '../model/targets.js';
import { blocksOf, isAgentLane, laneClass, MINUTE, stepsOf } from '../model/timeline.js';
import { t } from '../model/words.js';
import { stateIcon, tag } from '../ui/parts.js';
import { badge } from './batch-graph.js';
import { runId } from './batch-timeline-pick.js';

export const AXIS = 30; // the axis band's height
export const LEAD_H = 52;
export const LANE_H = 62;
export const RAIL_Y = AXIS + 38; // the lead's line, from the canvas top, with no slot line above it
const TRACK_Y = 43; // the middle of a lane's track, from the lane's top
export const HEAD_MAX = 380; // a lane head's widest (the sheet's `max-width`)
export const HEAD_SLIM = 100; // a collapsed head's widest: the square and the chip (`.lhead.slim`)
export const FORK = 10; // a start's curve falls this far before the block
const BLOCK_PAD = 16; // a block's room around its text
const TIGHT_PAD = 6;
const MIN_WAIT_ROOM = 24;
const ICON_ROOM = 36; // a state badge's icon, gap and padding, beside its word
const CURVE_R = 8; // the radius of a curve's bend

export const num = (n) => Math.round(n * 10) / 10;
export const pos = (x, w) =>
  vars({ '--x': `${num(x)}px`, ...(w == null ? {} : { '--w': `${num(w)}px` }) });
const iso = (at) => new Date(at).toISOString();
export const at = (ms) => hhmm(iso(ms));

let canvas = null;
let family = null;

// The width of a text at the board's own font, in pixels.
export function measure(text, size = 12) {
  canvas ??= document.createElement('canvas').getContext('2d');
  family ??= getComputedStyle(document.body).fontFamily;
  canvas.font = `500 ${size}px ${family}`;
  return canvas.measureText(text).width;
}

// The time between two instants: "under 1 min", "36 min", "1 h 44".
export function dur(span) {
  const m = Math.floor(span / MINUTE);
  if (m < 1) return t('batch.tl_under_min');
  if (m < 60) return t('time.min', { n: m });
  return t('batch.tl_hm', { h: Math.floor(m / 60), m: String(m % 60).padStart(2, '0') });
}

// The name of a step: its full form, or its short one.
function stepName(s, short = false) {
  const form = short ? 'short' : 'step';
  if ((s.kind === 'coder' || s.kind === 'study') && s.round == null)
    return t(`batch.tl_${form}_${s.kind}_plain`);
  return t(`batch.tl_${form}_${s.kind}`, { n: s.round });
}

export const laneName = (unit) =>
  unit === 'stack' ? t('batch.tl_stack') : isAgentLane(unit) ? `${t('batch.tl_qa')} ${unit}` : unit;

// ----- blocks -----

// The text a lone block shows, the longest form that fits (the time run so far, for a running one),
// and its form: '' (the full width), 'tight' (the short name) or 'pip' (no text).
function textOf(g, width, span) {
  const [s] = g.steps;
  if (g.pip) return ['', 'pip'];
  const run = s.kind === 'run';
  const full = run ? span : stepName(s);
  const soFar = g.open && !run ? t('batch.tl_so_far', { step: full, d: span }) : '';
  const short = run ? span : stepName(s, true);
  if (soFar && measure(soFar) + BLOCK_PAD <= width) return [soFar, ''];
  if (measure(full) + BLOCK_PAD <= width) return [full, ''];
  if (measure(short) + TIGHT_PAD <= width) return [short, 'tight'];
  return ['', 'pip'];
}

// What the read-out and the tooltip say of a block.
function readOf(g, who, span) {
  if (g.steps.length > 1) {
    const list = g.steps
      .map((k) => t('batch.tl_read_item', { step: stepName(k), at: at(k.start) }))
      .join(', ');
    return t('batch.tl_read_many', { who, list, d: span });
  }
  const [s] = g.steps;
  const read = t('batch.tl_read', {
    who,
    step: s.kind === 'run' ? t('batch.tl_step_run') : stepName(s),
    from: at(g.start),
    to: g.open ? t('batch.tl_now') : at(g.end),
    d: span,
  });
  const note = s.kind === 'run' && !g.open ? ` · ${t('batch.tl_run_note')}` : '';
  return `${read}${s.detail ? ` · ${s.detail}` : ''}${note}`;
}

// What a block or a dot says of its run: which it belongs to, and whether it is selected.
export const runAttrs = (id, picked) =>
  id ? html`data-run="${id}" aria-pressed="${picked.has(id)}"` : '';

// The block of a step group: a button, so the keyboard reaches it.
function block(g, who, key, tab, run) {
  const width = Math.max(g.x2 - g.x1 - 2, 4);
  const span = dur(g.end - g.start);
  const many = g.steps.length > 1;
  const [text, form] = many ? [String(g.steps.length), 'pip'] : textOf(g, width, span);
  const label = readOf(g, who, span);
  const cls = `blk${g.open ? ' run' : ''}${form ? ` ${form}` : ''}`;
  return html`<button type="button" class="${cls}" data-key="${key}" data-nav tabindex="${tab(key)}" ${run} data-vars="${pos(g.x1, width)}" title="${label}" aria-label="${label}"><span>${text}</span></button>`;
}

// ----- waits -----

// A state's badge: the icon and the word.
const stateBadge = (state, word) =>
  html`<span class="sb ${state}">${stateIcon(state)}<span class="sbw">${word}</span></span>`;

// How a CR ended: the word and the badge's state (merged green, cancelled or abandoned grey).
const endedBadge = (row) => [t(`state.${row.state}`), row.state === 'merged' ? 'merged' : 'queued'];

// Where a CR's wait ends: the next start, the CR's end, or "now"; `over` when it is over.
function waitEnd(lane, next, scale) {
  const stop = next?.start ?? lane.ended;
  if (!stop) return { until: scale.now, xe: scale.xNow, over: scale.closed };
  const until = Date.parse(stop);
  return { until, xe: scale.x(until) - (next ? FORK : 0), over: true };
}

// The dashed line after a hand-back, with its result badge and how long it lasted, as room allows.
function waitLine(run, end, scale) {
  const xr = scale.x(Date.parse(run.end));
  const gap = end.xe - xr;
  if (gap <= 0) return [];
  const word = t(`state.${run.result}`);
  const since = Date.parse(run.end);
  const tip = t('batch.tl_wait_tip', {
    result: word,
    from: at(since),
    to: end.over ? at(end.until) : t('batch.tl_now'),
    d: dur(end.until - since),
  });
  const out = [html`<div class="wait" data-vars="${pos(xr, gap)}" title="${tip}"></div>`];
  let from = xr + FORK + 8;
  const room = measure(word, 11) + ICON_ROOM;
  if (gap > room + MIN_WAIT_ROOM + FORK) {
    out.push(
      html`<span class="tlm" data-vars="${pos(from)}">${stateBadge(run.result, word)}</span>`,
    );
    from += room + FORK;
  }
  const label = t(end.over ? 'batch.tl_waited' : 'batch.tl_waiting', { d: dur(end.until - since) });
  const free = end.xe - from;
  if (free > measure(label, 11) + MIN_WAIT_ROOM) {
    out.push(html`<span class="wlabel" data-vars="${pos(from + free / 2)}">${label}</span>`);
  }
  return out;
}

// After a CR's return: the wait, and at the CR's end the badge of how it ended.
export function wait({ run, lane, next, scale, row }) {
  const end = waitEnd(lane, next, scale);
  const out = ['ready', 'blocked'].includes(run.result) ? waitLine(run, end, scale) : [];
  if (!next && lane.ended && row) {
    const [word, kind] = endedBadge(row);
    out.push(
      html`<span class="tlm" data-vars="${pos(end.xe + 4)}">${stateBadge(kind, word)}</span>`,
    );
  }
  return out;
}

// A stack driver's or a QA driver's wait between two runs: dashed, no result.
function idle(run, next, scale) {
  const xr = scale.x(Date.parse(run.end));
  const xe = scale.x(Date.parse(next.start)) - FORK;
  if (xe <= xr) return '';
  const tip = t('batch.tl_idle_tip', {
    from: at(Date.parse(run.end)),
    to: at(Date.parse(next.start)),
    d: dur(Date.parse(next.start) - Date.parse(run.end)),
  });
  return html`<div class="wait" data-vars="${pos(xr, xe - xr)}" title="${tip}"></div>`;
}

// ----- the head and the lane -----

// A CR's head: its chip, title and badge; it opens the CR's folder, but in a closed batch it opens
// nothing (the name is no link, only a tab stop). Collapsed, the chip alone.
function crHead({ row, key, tab, slim, closed }, sw) {
  const name = title(row.title);
  const link = closed
    ? html`aria-label="${row.cr} ${name}"`
    : html`role="link" data-open="${crKey(row)}" aria-label="${t('batch.tl_head_open', { cr: row.cr })}"`;
  const stop = html`data-key="${key}" data-nav tabindex="${tab(key)}"`;
  if (slim)
    return html`<span class="lhead slim" ${link} data-head="${key}" data-cr="${row.cr}" data-tip="${name}" ${stop}>${sw}${tag('cr', row.cr)}</span>`;
  return html`<span class="lhead" ${link} ${stop}>${sw}${tag('cr', row.cr)}<span class="nm" title="${name}">${name}</span>${badge(row)}</span>`;
}

// The head of an agent's lane (the stack driver, a QA driver) or of the whole-batch bar.
function plainHead({ lane, index, slim }, sw) {
  if (slim)
    return html`<span class="lhead plain slim" data-head="tlh-${index}" data-tip="${laneName(lane.unit)}" data-key="tlh-${index}">${sw}</span>`;
  if (lane.whole)
    return html`<span class="lhead plain" data-key="tlh-${index}">${sw}<span class="nm">${lane.unit}</span><span class="sub">${t('batch.tl_whole_sub')}</span></span>`;
  const sub = lane.unit === 'stack' ? '' : html`<span class="sub">${lane.unit}</span>`;
  const name = lane.unit === 'stack' ? t('batch.tl_stack') : t('batch.tl_qa');
  return html`<span class="lhead plain" data-key="tlh-${index}">${sw}<span class="nm">${name}</span>${sub}</span>`;
}

// The head of a lane: a square in its colour, then the CR's chip, title and badge, or the agent's name.
export function head(args) {
  const { lane, row, scale, slim } = args;
  const first = scale.x(lane.runs[0] ? Date.parse(lane.runs[0].start) : scale.start);
  const sw = html`<i class="sw"></i>`;
  const body = row && !lane.whole ? crHead(args, sw) : plainHead(args, sw);
  // A head never ends past the canvas: a lane that starts near "now" has its head set back, so it
  // can stay at the left edge to the end of the scroll.
  const left = Math.min(first - 4, scale.width - (slim ? HEAD_SLIM : HEAD_MAX) - 4);
  const gap = vars({ '--w': `${num(Math.max(left, 0))}px` });
  return html`<div class="hrow"><i class="gap" data-vars="${gap}"></i>${body}</div>`;
}

// The curves that leave the lead's line at a start and come back at a return, and their points.
function curves(run, { yc, rail, id, on }, color, i, scale) {
  const xs = scale.x(Date.parse(run.start)) - FORK;
  const lit = on ? ' lit' : '';
  const d = (path) =>
    html`<path class="curve ${color}${lit}" data-lane="${i}" data-run="${id}" d="${path}"></path>`;
  const out = {
    paths: [
      d(
        `M${num(xs)},${rail} L${num(xs)},${yc - CURVE_R} Q${num(xs)},${yc} ${num(xs + FORK - 2)},${yc} L${num(xs + FORK)},${yc}`,
      ),
    ],
    points: [html`<circle class="fork" cx="${num(xs)}" cy="${rail}" r="4"></circle>`],
  };
  if (!run.end) return out;
  const xr = scale.x(Date.parse(run.end)) + FORK;
  out.paths.push(
    d(
      `M${num(xr - FORK - 2)},${yc} Q${num(xr)},${yc} ${num(xr)},${yc - CURVE_R} L${num(xr)},${rail}`,
    ),
  );
  out.points.push(html`<circle class="join ${color}" cx="${num(xr)}" cy="${rail}" r="4"></circle>`);
  return out;
}

// A run's curves and its span on the hour ruler (from its start line to its end line, or to "now"
// when it is open), put in the context; a closed batch has no curve and no fork to add to the span.
function lines(lane, n, i, ctx) {
  const { scale, closed } = ctx;
  const run = lane.runs[n];
  const id = runId(ctx.batch, lane.unit, run.start);
  const fork = closed ? 0 : FORK;
  const x1 = scale.x(Date.parse(run.start)) - fork;
  const x2 = run.end ? scale.x(Date.parse(run.end)) + fork : scale.xNow;
  ctx.runs.push({ id, color: laneClass(i), x1, x2 });
  if (closed) return id;
  const yc = AXIS + ctx.offset + LEAD_H + i * LANE_H + TRACK_Y;
  const on = ctx.picked.has(id);
  const found = curves(run, { yc, rail: RAIL_Y + ctx.offset, id, on }, laneClass(i), i, scale);
  ctx.curves.push(...found.paths);
  ctx.points.push(...found.points);
  return id;
}

// The parts of one run of a lane: its blocks, then the wait or the idle line after it.
export function runParts(lane, n, i, ctx) {
  const { scale, rows, tab } = ctx;
  const run = lane.runs[n];
  const next = lane.runs[n + 1];
  const id = lines(lane, n, i, ctx);
  const who = laneName(lane.unit);
  const groups = blocksOf(stepsOf(lane.unit, run, scale.now), scale);
  const parts = groups.map((g, b) =>
    block(g, who, `tlb-${i}-${n}-${b}`, tab, runAttrs(id, ctx.picked)),
  );
  // The running block's point, on the "now" line.
  for (const g of groups) {
    if (g.open) parts.push(html`<i class="nowdot" data-vars="${pos(g.x2)}"></i>`);
  }
  if (!run.end) return parts;
  if (isAgentLane(lane.unit)) return [...parts, next ? idle(run, next, scale) : ''];
  return [...parts, ...wait({ run, lane, next, scale, row: rows.get(lane.unit) })];
}
