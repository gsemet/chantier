// The Batch's one PR column: the PRs to review, then the drafts (in the order the mode merges
// them). Nothing under the drafts: the merged PRs stay on their CRs' nodes. Above a view that fills a
// narrow window it is a panel, closed until its header, which counts the PRs to review, is pressed. One framed item wherever it is drawn (its header, the PRs to review, then the drafts under
// their own line), capped in height and scrolling in itself (`css/views/batch-prs.css`).
import { html } from '../core/dom.js';
import { prLists, reviewHint } from '../model/semantics.js';
import { t } from '../model/words.js';
import { icon } from '../ui/icons.js';
import { dot } from '../ui/parts.js';
import { prCard } from './batch-pr-card.js';

// A stack reads on a rail: its PRs sit on one another.
const wrap = (batch, cards) =>
  batch.mode === 'stack' ? html`<div class="stackrail">${cards}</div>` : cards;

function reviewColumn(batch) {
  const { review, drafts } = prLists(batch);
  const cards = review.map((c, i) => prCard(c, batch, i, false));
  const list = review.length
    ? html`<div class="hint">${reviewHint(batch)} ${t('prs.click')}</div>${wrap(batch, cards)}`
    : html`<div class="none">${t('prs.nothing')}</div>`;
  const sub = drafts.length
    ? html`<div class="prsub">${t('prs.drafts')} · ${drafts.length}</div>${wrap(
        batch,
        drafts.map((c, i) => prCard(c, batch, i, true)),
      )}`
    : '';
  return html`<div class="prcol" data-key="prcol"><h3>${dot('var(--state-ready)')}${t('prs.review')}<span class="c">${review.length}</span></h3>${list}${sub}</div>`;
}

export const prsBlock = (state) => html`<div class="prs">${reviewColumn(state.data.batch)}</div>`;

export function prsPanel(state, open) {
  const { review } = prLists(state.data.batch);
  const label = t(open ? 'batch.prs_close' : 'batch.prs_open');
  return html`<div class="prpanel${open ? ' open' : ''}" data-key="prpanel"><button type="button" class="prtoggle" data-key="prs-toggle" aria-expanded="${open}" aria-controls="prbody" title="${label}">${icon('chev')}${dot('var(--state-ready)')}<span>${t('prs.review')}</span><span class="c">${review.length}</span></button><div class="prbody" id="prbody" data-key="prbody"${open ? '' : html` hidden`}>${prsBlock(state)}</div></div>`;
}
