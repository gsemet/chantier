// Home, the batch block: its state and mode, the bar of its CRs by state, the four small figures.
import { html, whole } from '../core/dom.js';
import { age, usd } from '../core/format.js';
import { counts, heartbeat, noCrYet, steeringWord } from '../model/semantics.js';
import { pendingShares, sharesOf } from '../model/shares.js';
import { spentAge } from '../model/spend-age.js';
import { reasonOf, surfaceFigure } from '../model/surface-slots.js';
import { t } from '../model/words.js';
import { dot, meter, stateIcon, tag } from '../ui/parts.js';
import { shareTrend } from '../ui/shares.js';

const PARTS = [
  ['merged', 'home.merged'],
  ['done', 'home.done'],
  ['ready', 'home.handed'],
  ['findings', 'home.findings'],
  ['draft', 'home.draft'],
  ['local', 'home.local'],
  ['working', 'home.working'],
  ['blocked', 'home.blocked'],
  ['handover', 'home.handover'],
  ['queued', 'home.queued'],
];

// The batch meter reads in the accent's shades; a blocked CR keeps its state's red, a handed-over
// one takes the amber. A CR done with no PR shares merged's shade, its findings ready share
// ready's.
const SHADES = {
  merged: 'var(--accent-dark)',
  done: 'var(--accent-dark)',
  ready: 'var(--accent)',
  findings: 'var(--accent)',
  draft: 'var(--accent-mid)',
  local: 'var(--accent-light)',
  working: 'var(--ink3)',
  blocked: 'var(--state-blocked)',
  handover: 'var(--state-waits)',
  queued: 'var(--queued-bar)',
};
const colorOf = (state) => SHADES[state];

function bar(batch) {
  const c = counts(batch);
  const parts = PARTS.map(([state]) => ({ n: c[state], color: colorOf(state) }));
  const legend = PARTS.map(
    ([state, word]) => html`<span>${dot(colorOf(state))}${t(word, { n: c[state] })}</span>`,
  );
  return html`${meter(parts, c.total)}<div class="legend">${legend}</div>`;
}

function sign(batch, now) {
  if (noCrYet(batch)) return { text: '—', late: false }; // nothing is due while no CR is held
  const beat = heartbeat(batch, now);
  if (beat.stopped) return { text: t('home.stopped'), late: true };
  if (beat.minutes == null) return { text: '—', late: false };
  return { text: t('time.ago', { age: t('time.min', { n: beat.minutes }) }), late: beat.late };
}

// The two share cells: the figure and its trend; a dash and "not computed yet" while the receipt is
// not computed; none for an older record whose receipt has no shares.
function shareCells(batch) {
  const views = batch.cost_receipt
    ? sharesOf(batch.cost_receipt, batch.cost_trend, batch.steering)
    : pendingShares();
  if (!views) return '';
  return views.map((v) => {
    const sub = v.pending
      ? html`<small class="mut">${t('costs.receipt_pending')}</small>`
      : shareTrend(v.trend);
    return html`<div title="${v.title}"><small>${v.label}</small><b>${v.text}</b>${sub}</div>`;
  });
}

// Under the slots: the surface's figure, and the server's sentence when a slot is held back.
function surfaceCell(batch) {
  const figure = surfaceFigure(batch);
  if (!figure) return '';
  const why = reasonOf(batch);
  return html`<small class="mut">${figure}</small>${why ? html`<small class="mut">${whole(why)}</small>` : ''}`;
}

function figures(batch, now) {
  const beat = sign(batch, now);
  const who = batch.steering === 'direct' ? 'home.sign_cos' : 'home.sign_foreman';
  const none = noCrYet(batch) && batch.spent_usd == null; // no spend to show, so no meter
  const spent = none
    ? ''
    : meter([{ n: batch.spent_usd ?? 0, color: 'var(--accent)' }], batch.budget_usd);
  const old = spentAge(batch, now);
  const figure = none ? t('batch.spent_none_yet') : usd(batch.spent_usd);
  const opened = batch.created ? t('time.ago', { age: age(batch.created, now) }) : '—';
  return html`<div class="mini"><div><small>${t('home.spent')}</small><b>${figure}</b> <span class="mut">/ ${usd(batch.budget_usd)}</span>${spent}${old ? html`<small class="mut">${old}</small>` : ''}</div><div><small>${t('home.slots')}</small><b>${batch.slots?.taken ?? 0}/${batch.slots?.total ?? 0}</b>${surfaceCell(batch)}</div><div><small>${t(who)}</small><b class="${beat.late ? 'late' : ''}">${beat.text}</b></div><div><small>${t('home.opened')}</small><b>${opened}</b></div>${shareCells(batch)}</div>`;
}

export function batchBlock(state) {
  const batch = state.data.batch;
  if (!batch) {
    return html`<section class="block wide"><h2>${t('batch.batch')}</h2><div class="empty">${t('home.no_batch')}</div></section>`;
  }
  const running = batch.state === 'running';
  const head = html`<h2>${batch.id} ${tag('st', html`${stateIcon(running ? 'working' : 'queued')}${batch.state}`)}<span class="sub">${t(`mode.${batch.mode}`)} · ${steeringWord(batch)}</span><button class="more" type="button" data-go="batch">${t('home.see_batch')}</button></h2>`;
  const body = noCrYet(batch) ? html`<p class="note">${t('batch.no_cr_yet')}</p>` : bar(batch);
  return html`<section class="block wide">${head}${body}${figures(batch, state.now)}</section>`;
}
