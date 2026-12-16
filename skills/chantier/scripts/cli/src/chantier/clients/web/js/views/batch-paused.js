import { html } from '../core/dom.js';
import { crsAwaitingUser, hasReadyOrEnded } from '../model/semantics.js';
import { t } from '../model/words.js';

// The banner of a paused batch, under the four figures: bold "batch-N is paused", then, with no CR
// ready to merge or pending and not every CR ended, that no CR is ready, then the CRs that wait for the
// user, each once with its reasons. Markup only, a status line, no button; a running batch has none.
export function pausedBanner(batch) {
  if (batch.state !== 'paused') return '';
  const waits = crsAwaitingUser(batch);
  const names = waits
    .map((w) => `${w.cr} (${w.reasons.map((r) => t(`wait.${r}`)).join(', ')})`)
    .join(', ');
  const idle = hasReadyOrEnded(batch)
    ? ''
    : t(waits.length ? 'batch.paused_none' : 'batch.paused_idle');
  const who = waits.length
    ? t(waits.length === 1 ? 'batch.paused_waits.one' : 'batch.paused_waits', {
        n: waits.length,
        list: names,
      })
    : '';
  const text = [idle, who].filter(Boolean).join(' ');
  return html`<div class="pbanner" role="status" data-key="paused-banner"><b>${t('batch.paused', { batch: batch.id })}</b> ${text}</div>`;
}
