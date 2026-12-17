// The top of the Timeline's canvas: the hours, the pauses, the SVG under the lanes, the tint of the
// selected runs and the band that holds the hours, the slot lines and the lead's lane. Pure functions
// of the scale and of what `batch-timeline.js` has drawn of the lanes.
import { html, vars } from '../core/dom.js';
import { hhmm, shortDate } from '../core/format.js';
import { stampOf } from '../model/batch-marks.js';
import { t } from '../model/words.js';
import { AXIS, at, dur, LANE_H, num, pos } from './batch-timeline-lanes.js';

const NOW_PILL = 64; // a tick label closer than this to the "now" line is not written

// The axis labels: a tick on each quarter hour, the day on the first and when it changes.
export function axis(scale, ticks) {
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
function pause(b, scale) {
  const x1 = scale.x(b.a);
  const span = dur(b.b - b.a);
  const clocks = `${at(Date.parse(b.from))} → ${b.to ? at(Date.parse(b.to)) : t('batch.tl_now')}`;
  const words = `${t('batch.tl_paused', { d: span })} · ${clocks}`;
  const stamp = (iso) => (iso ? `${shortDate(iso)} ${at(Date.parse(iso))}` : t('batch.tl_now'));
  const tip = t('batch.tl_pause_tip', { from: stamp(b.from), to: stamp(b.to), d: span });
  return html`<div class="pause${b.fold ? ' fold' : ''}" data-vars="${pos(x1, scale.x(b.b) - x1)}" title="${tip}"><span class="pl">${words}</span></div>`;
}

// The SVG under the lanes: the grid, the "now" line, the lead's line, the curves and their points.
// The band holds a second one, as high as itself, so the lines cross from the band to the lanes.
export function svgOf(scale, ticks, height, rails, ctx) {
  const grid = ticks.map(
    (k) =>
      html`<line class="tick${k.hour ? ' h' : ''}" x1="${num(k.x)}" x2="${num(k.x)}" y1="${AXIS}" y2="${height}"></line>`,
  );
  const now = html`<line class="now${scale.closed ? ' closed' : ''}" x1="${num(scale.xNow)}" x2="${num(scale.xNow)}" y1="22" y2="${height}"></line>`;
  const lighting = ctx.picked.size ? ' lighting' : '';
  return html`<svg class="tl-svg${lighting}" width="${num(scale.width)}" height="${height}" aria-hidden="true">${grid}${now}${rails}${ctx.curves}${ctx.points}</svg>`;
}

// The tint of each selected run behind the hours, from its start line to its end line.
export const tints = (ctx) =>
  ctx.runs
    .filter((r) => ctx.picked.has(r.id))
    .map(
      (r) =>
        html`<i class="tl-hl ${r.color}" data-run="${r.id}" data-vars="${pos(r.x1, Math.max(r.x2 - r.x1, 0))}"></i>`,
    );

// The canvas: the pauses and the SVG under everything, then the band, then the lanes. The band is as
// high as what it holds (`top`); the lanes follow it in the flow, so every y of the SVG stays true.
export function canvasOf({ scale, ctx, parts, lanes, count }) {
  const { slots, leadLane, rails, ticks, top } = parts;
  const pauses = scale.bands.map((b) => pause(b, scale));
  const stuck = vars({ '--h': `${top}px` });
  const band = html`<div class="tl-band" data-vars="${stuck}">${pauses}${tints(ctx)}${svgOf(scale, ticks, top, rails, ctx)}${axis(scale, ticks)}${slots.rows}${leadLane}</div>`;
  const height = top + count * LANE_H;
  const width = vars({ '--w': `${num(scale.width)}px` });
  const canvas = html`<div class="tl-canvas" data-vars="${width}">${pauses}${svgOf(scale, ticks, height, rails, ctx)}${band}${lanes}</div>`;
  return { canvas, stuck };
}
