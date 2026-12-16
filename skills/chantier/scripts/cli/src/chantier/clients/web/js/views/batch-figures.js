// The four figures at the top of the Batch page: a running batch's (slots, working, ready, spent) and
// a closed record's (merged, dropped, rounds, spent).
import { html, whole } from '../core/dom.js';
import { usd } from '../core/format.js';
import { abandonedOf, doneOf, mergedOf, totalOf } from '../model/history.js';
import { counts } from '../model/semantics.js';
import { spentAge } from '../model/spend-age.js';
import { reasonOf, surfaceFigure } from '../model/surface-slots.js';
import { t } from '../model/words.js';
import { kpi, meter } from '../ui/parts.js';

// "N queued", and the CR the batch would start next when it names one.
const slotsSub = (batch, c) => {
  const next = batch.crs.find((r) => r.next_to_start);
  const queued = t('batch.queued', { n: c.queued });
  const line = whole(next ? t('batch.queued_next', { q: queued, cr: next.cr }) : queued);
  const figure = surfaceFigure(batch);
  const why = reasonOf(batch);
  return figure ? html`${line}<br />${figure}${why ? html`<br />${whole(why)}` : ''}` : line;
};

export function figures(batch, now) {
  const old = spentAge(batch, now);
  const c = counts(batch);
  const spent = meter([{ n: batch.spent_usd ?? 0, color: 'var(--accent)' }], batch.budget_usd);
  return html`<div class="bhead">${kpi({ label: t('batch.slots'), value: `${batch.slots?.taken ?? 0}/${batch.slots?.total ?? 0}`, sub: slotsSub(batch, c) })}${kpi({ label: t('batch.working'), value: c.working, sub: t('batch.blocked', { n: c.blocked }) })}${kpi({ label: t('batch.handed_ready'), value: c.ready, sub: t('batch.review_merged', { a: c.review, b: c.merged }) })}${kpi({ label: t('batch.spent'), value: usd(batch.spent_usd), extra: spent, sub: t('batch.of_budget', { budget: usd(batch.budget_usd) }) + (old ? ` · ${old}` : '') })}</div>`;
}

// What the "dropped" figure says under it: the cancelled word, and the abandoned releases and the
// CRs done with no PR apart (neither counted as dropped).
function droppedSub(abandoned, done) {
  const parts = [t('state.cancelled')];
  if (abandoned) parts.push(t('batch.fold_abandoned', { n: abandoned }));
  if (done) parts.push(t('batch.fold_done', { n: done }));
  return parts.join(' · ');
}

// A closed record's figures: merged of the total, the dropped ones, the rounds summed, spent against
// the budget; from the record only.
export function recordFigures(rec) {
  const abandoned = abandonedOf(rec);
  const done = doneOf(rec);
  const rounds = (rec.crs ?? []).reduce((n, c) => n + (c.rounds ?? 0), 0);
  const spent = meter([{ n: rec.cost_usd ?? 0, color: 'var(--accent)' }], rec.budget_usd);
  return html`<div class="bhead">${kpi({ label: t('batch.rec_merged'), value: `${mergedOf(rec)}/${totalOf(rec)}`, sub: t('batch.rec_merged_sub', { n: totalOf(rec) }) })}${kpi({ label: t('batch.rec_dropped'), value: totalOf(rec) - mergedOf(rec) - abandoned - done, sub: droppedSub(abandoned, done) })}${kpi({ label: t('batch.rec_rounds'), value: rounds, sub: t('batch.rec_rounds_sub') })}${kpi({ label: t('batch.spent'), value: usd(rec.cost_usd), extra: spent, sub: t('batch.of_budget', { budget: usd(rec.budget_usd) }) })}</div>`;
}
