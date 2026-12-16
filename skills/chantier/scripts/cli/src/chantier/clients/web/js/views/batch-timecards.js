// The Batch time cards: one paper card per CR, as a punched time card. Each round is one stamped
// line (coder, inspector), then the verifier line, the PR and the cost; the card's own stamps say
// merged, ready or working, and a CR at its third round or more is stamped as reworked. A closed
// batch's cards (`batch.times`) are the same, stamped done, cancelled or abandoned as well; a
// round whose inspector time its archive does not keep says so, and a CR whose start is not
// recorded, or that has no time, says that.
import { html } from '../core/dom.js';
import { hhmm, prNumber, shortDate, title, usd } from '../core/format.js';
import { stampOf } from '../model/batch-marks.js';
import { vstate } from '../model/semantics.js';
import { crKey } from '../model/targets.js';
import { t } from '../model/words.js';
import { card } from '../ui/card.js';
import { opener } from '../ui/open.js';
import { drawNow } from './batch-times.js';

const REWORK_FROM = 3;
const READY = ['ready', 'draft', 'local'];

const stamp = (time, word) =>
  html`<span class="tc-stamp">${time} ▣ ${t(`timecard.${word}`)}</span>`;

// The stamped lines: a time carries its date when the day is not the previous stamp's.
function lines(times) {
  let last = null;
  const at = (iso) => {
    const dated = last && new Date(last).toDateString() !== new Date(iso).toDateString();
    last = iso;
    return dated ? `${shortDate(iso)} ${hhmm(iso)}` : hhmm(iso);
  };
  const rounds = times.rounds.map((r) => {
    const none = r.missing ? t('timecard.insp_none') : '…';
    const insp = r.inspector_at
      ? stamp(at(r.inspector_at), 'insp')
      : html`<span class="tc-stamp">${none}</span>`;
    return html`<div class="tc-line"><b class="tc-r">R${r.n}</b>${stamp(at(r.coder_at), r.study ? 'study' : 'coder')}${insp}</div>`;
  });
  if (!times.verifier_at && !times.verdict_at) return rounds;
  const word = String(times.verdict).toUpperCase() === 'VERIFIED' ? 'verified' : 'unverified';
  const verdict = times.verdict_at ? html`<b class="tc-verdict">${t(`timecard.${word}`)}</b>` : '';
  const when = at(times.verifier_at ?? times.verdict_at);
  return [...rounds, html`<div class="tc-line">${stamp(when, 'verifier')}${verdict}</div>`];
}

// A closed batch's done stamp looks like ready, cancelled and abandoned like working.
const KIND = { merged: 'merged', done: 'ready', cancelled: 'working', abandoned: 'working' };

// The card's stamps: its state's (merged, ready or working; the others have only their badge) and
// the rework one at its own place.
function stamps(c, closed) {
  const state = vstate(c);
  if (closed) {
    const own = KIND[state] ? [{ kind: KIND[state], text: t(`timecard.${state}`) }] : [];
    if (c.round >= REWORK_FROM)
      own.push({ kind: 'rework', text: t('timecard.reworked', { n: c.round }) });
    return own;
  }
  const kind = state === 'merged' ? 'merged' : READY.includes(state) ? 'ready' : state;
  const out = ['merged', 'ready', 'working'].includes(kind)
    ? [{ kind, text: t(`timecard.${kind}`) }]
    : [];
  if (c.round >= REWORK_FROM)
    out.push({ kind: 'rework', text: t('timecard.reworked', { n: c.round }) });
  return out;
}

// The lines a closed CR's card adds when its rounds say nothing: where its time stands.
function closedLines(c, item) {
  if (!item || c.times.rounds.length) return [];
  if (item.startUnknown)
    return [
      html`<div class="tc-line"><span class="tc-stamp">${t('batch.start_unknown')}</span></div>`,
    ];
  if (item.draw === 'none' || item.draw === 'cross')
    return [
      html`<div class="tc-line"><span class="tc-stamp">${t('batch.tl_no_time')}</span></div>`,
    ];
  if (item.start && !item.marks.length)
    return [
      html`<div class="tc-line"><span class="tc-stamp">${stampOf(item.start)}${item.end ? html` – ${stampOf(item.end)}` : ''}</span></div>`,
    ];
  return [];
}

const timecard = (c, items) => {
  const item = items?.get(c.cr);
  const closed = Boolean(items);
  return card({
    variants: ['paper'],
    priority: c.stage,
    attrs: closed
      ? html`data-id="${c.cr}" data-key="tc-open-${c.cr}" tabindex="0"`
      : html`data-id="${c.cr}" ${opener(crKey(c), 'tc-')}`,
    top: html`<span class="tag cr">${c.cr}</span><span class="tc-no">${t('timecard.number', { n: /\d+/.exec(c.cr)?.[0] ?? c.cr })}</span><span class="tc-cap">${t('timecard.title')}</span>`,
    title: title(c.title),
    body: [...lines(c.times), ...(closed ? closedLines(c, item) : [])],
    meta: html`<span>${c.pr ? html`PR ${prNumber(c.pr)}` : t('timecard.no_pr')}</span>`,
    end: html`<span>${t('timecard.rounds', { n: c.round ?? 0 })}</span><span>${usd(c.cost_usd)}</span>`,
    stamps: stamps(c, closed),
  });
};

export function render(state) {
  const draw = drawNow(state);
  if (!draw) return '';
  const note = draw.closed && draw.notes.all ? html`<p class="note">${draw.notes.all}</p>` : '';
  return html`${note}<div class="tcards">${draw.rows.map((c) => timecard(c, draw.items))}</div>`;
}
