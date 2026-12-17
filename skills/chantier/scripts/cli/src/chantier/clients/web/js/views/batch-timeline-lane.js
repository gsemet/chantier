// The Timeline's lanes, one by one: a live batch's (or a closed batch's record's) runs, an old
// closed batch's one bar with a dot per dated step (`spanParts`), or a CR's name with no time.
import { html } from '../core/dom.js';
import { groupMarks, markWords, stampOf } from '../model/batch-marks.js';
import { laneClass } from '../model/timeline.js';
import { t } from '../model/words.js';
import { dur, head, pos, runAttrs, runParts, wait } from './batch-timeline-lanes.js';
import { runId } from './batch-timeline-pick.js';

// A CR the record holds no time for: its name, and the words saying so, at the scale's start.
const noTime = (scale) =>
  html`<span class="tlnone" data-vars="${pos(scale.x(scale.start))}">${t('batch.tl_no_time')}</span>`;

// A dot on a bar: one dated step, or several close together (their count in it); `end` is the CR's.
function dot({ x, label, key, tab, kind = '', count = 1 }) {
  const many = count > 1 ? ' many' : '';
  const text = count > 1 ? String(count) : '';
  return html`<button type="button" class="mk${kind}${many}" data-key="${key}" data-nav tabindex="${tab(key)}" data-vars="${pos(x)}" title="${label}" aria-label="${label}"><span>${text}</span></button>`;
}

// The lane of an old batch's CR (or of the batch itself): one bar, from its first recorded instant to
// its end, a dot per dated step, the end's dot and the badge of how it ended. A CR with an end alone
// has the end's dot only; a step dated past the end sits past it.
function spanParts(lane, i, ctx) {
  const { scale, tab, rows } = ctx;
  const { span } = lane;
  const [run] = lane.runs;
  const who = lane.unit;
  const key = (n) => `tlb-${i}-0-${n}`;
  const ms = Date.parse;
  const parts = [];
  if (span.draw === 'bar') {
    const x1 = scale.x(ms(run.start));
    const width = Math.max(scale.x(ms(run.end)) - x1 - 2, 4);
    const id = runId(ctx.batch, lane.unit, run.start);
    ctx.runs.push({ id, color: laneClass(i), x1, x2: scale.x(ms(run.end)) });
    const label = [
      t('batch.tl_span_tip', {
        who,
        what: t(span.key),
        from: stampOf(run.start),
        to: stampOf(run.end),
        d: dur(ms(run.end) - ms(run.start)),
      }),
      span.endNote ? t('batch.end_unknown') : '',
    ]
      .filter(Boolean)
      .join(' · ');
    parts.push(
      html`<button type="button" class="blk spn" data-key="${key(0)}" data-nav tabindex="${tab(key(0))}" ${runAttrs(id, ctx.picked)} data-vars="${pos(x1, width)}" title="${label}" aria-label="${label}"><span></span></button>`,
    );
  }
  groupMarks(span.marks, (at) => scale.x(ms(at))).forEach((g, n) => {
    const words = markWords(g);
    const label = `${who} · ${words.lines.join(' ; ')}`;
    parts.push(dot({ x: g.x, label, key: key(n + 1), tab, count: g.items.length }));
  });
  if (lane.ended) {
    const row = rows.get(lane.unit);
    const state = row ? t(`state.${row.state}`) : t('state.closed');
    const tip = [
      who,
      state,
      t('batch.gantt_ended', { time: stampOf(lane.ended) }),
      span.startUnknown ? t('batch.start_unknown') : '',
    ]
      .filter(Boolean)
      .join(' · ');
    parts.push(dot({ x: scale.x(ms(lane.ended)), label: tip, key: key(90), tab, kind: ' end' }));
    parts.push(...wait({ run, lane, next: undefined, scale, row }));
  }
  return parts;
}

// One lane, and (in `ctx`) the curves and points it adds to the SVG.
export function laneOf(lane, i, ctx) {
  const { scale, rows, tab, slim, closed } = ctx;
  const row = rows.get(lane.unit);
  const parts = [head({ lane, row, scale, key: `tlh-${i}`, tab, index: i, slim, closed })];
  if (lane.none) parts.push(noTime(scale));
  else if (lane.span) parts.push(...spanParts(lane, i, ctx));
  else for (let n = 0; n < lane.runs.length; n++) parts.push(...runParts(lane, n, i, ctx));
  return html`<div class="lane ${laneClass(i)}" data-lane="${i}">${parts}</div>`;
}
