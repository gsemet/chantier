// The Timeline's slot lines: above the lead's lane and on the same scale, one box per stretch of
// time during which the figures do not change, `used/total` in its middle. "Project slots" is the
// batch's own; "Surface slots" is drawn only when the server gives it (`timeline.slots.surface`,
// null until a surface limit exists). Pure functions of the batch's `timeline.slots` and the
// scale; the server decides the `held_back` and `capped` flags, the page only draws them.
import { html } from '../core/dom.js';
import { t } from '../model/words.js';
import { at, dur, measure, pos } from './batch-timeline-lanes.js';

export const LABEL_H = 16; // a line's label row
export const BOX_H = 26; // a line's boxes row
export const LINE_H = LABEL_H + BOX_H;
const BOX_PAD = 14; // a box's room around its text
const SEP = ' · ';

// The look of a box: idle (nothing used), full (at or above the total), else some free; the
// surface's `capped` stretch is the orange one.
function lookOf(stretch, surface) {
  if (surface && stretch.capped) return 'cap';
  if (!stretch.used) return 'idle';
  if (stretch.total != null && stretch.used >= stretch.total) return 'full';
  return 'some';
}

const figures = (s) => `${s.used}/${s.total ?? '?'}`;

// The words after the figures, if any.
function wordsOf(stretch, surface) {
  if (surface) return stretch.capped ? t('batch.tl_slot_others', { n: stretch.others }) : '';
  return stretch.held_back ? t('batch.tl_slot_held') : '';
}

// The text a box shows, the longest form that fits: figures and words, figures, nothing.
function textOf(figs, words, width) {
  const full = words ? `${figs}${SEP}${words}` : figs;
  if (measure(full, 11) + BOX_PAD <= width) return full;
  if (words && measure(figs, 11) + BOX_PAD <= width) return figs;
  return '';
}

// One box, or nothing when the stretch is out of the view or has no width.
function box(stretch, kind, scale, first) {
  const from = Math.max(Date.parse(stretch.from), first);
  const to = stretch.to == null ? scale.now : Date.parse(stretch.to);
  if (!(to > from)) return '';
  const x1 = scale.x(from);
  const x2 = stretch.to == null ? scale.xNow : scale.x(to);
  const span = x2 - x1;
  if (!(span > 0)) return '';
  const width = Math.min(span, Math.max(span - 2, 1));
  const surface = kind === 'surface';
  const figs = figures(stretch);
  const words = wordsOf(stretch, surface);
  const text = textOf(figs, words, width);
  const unknown = stretch.total == null ? ` · ${t('batch.tl_slot_unknown')}` : '';
  const tip = `${t(`batch.tl_slots_${kind}`)}${SEP}${figs}${words ? SEP + words : ''}${unknown}${SEP}${at(from)} → ${stretch.to == null ? t('batch.tl_now') : at(to)}${SEP}${dur(to - from)}`;
  const cls = `slot ${lookOf(stretch, surface)}`;
  return html`<div class="${cls}" data-vars="${pos(x1, width)}" title="${tip}" role="img" aria-label="${tip}"><span>${text}</span></div>`;
}

function line(list, kind, scale, first) {
  const boxes = list.map((s) => box(s, kind, scale, first));
  return html`<div class="slotline ${kind}" data-slots="${kind}"><span class="slabel">${t(`batch.tl_slots_${kind}`)}</span><div class="sboxes">${boxes}</div></div>`;
}

const LOOKS = [
  ['idle', 'batch.tl_leg_idle'],
  ['some', 'batch.tl_leg_some'],
  ['full', 'batch.tl_leg_full'],
];

function legendOf(withSurface) {
  const looks = withSurface ? [...LOOKS, ['cap', 'batch.tl_leg_cap']] : LOOKS;
  const items = looks.map(([look, key]) => html`<li><i class="lsw ${look}"></i>${t(key)}</li>`);
  return html`<ul class="tl-legend">${items}</ul>`;
}

// The lines really drawn: `rows` (markup, in the canvas's flow after the axis), `height` (the
// pixels they take, which moves the lead, the curves and the lanes down) and the `legend`
// (empty when no line is drawn). A missing or empty `project` list draws no line.
export function slotsOf(slots, scale, first) {
  const project = Array.isArray(slots?.project) && slots.project.length ? slots.project : null;
  const surface =
    project && Array.isArray(slots.surface) && slots.surface.length ? slots.surface : null;
  if (!project) return { rows: '', height: 0, legend: '' };
  const rows = [line(project, 'project', scale, first)];
  if (surface) rows.push(line(surface, 'surface', scale, first));
  return { rows, height: rows.length * LINE_H, legend: legendOf(Boolean(surface)) };
}
