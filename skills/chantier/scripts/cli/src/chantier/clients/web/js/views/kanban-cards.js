// The card of a CR of the batch, for the Batch page's Kanban tab; it opens its folder.
import { html } from '../core/dom.js';
import { slug, title, usd } from '../core/format.js';
import { roundLimit, roundText, shownWaits, vstate } from '../model/semantics.js';
import { crKey, isOpenKey } from '../model/targets.js';
import { t } from '../model/words.js';
import { card } from '../ui/card.js';
import { icon } from '../ui/icons.js';
import { files, waitsMeta } from '../ui/item-card.js';
import { opener } from '../ui/open.js';
import { heldBack, nextTag, stateIcon } from '../ui/parts.js';

// One bar per round of the CR's limit; the rounds taken are filled with the accent.
function bars(c, batch) {
  const total = roundLimit(c, batch) || Math.max(c.round, 1);
  const cells = Array.from(
    { length: total },
    (_, i) => html`<i class="${i < c.round ? 'on' : ''}"></i>`,
  );
  return html`<div class="bars">${cells}</div>`;
}

// The name of the other machine the CR runs or ran on; nothing for a CR of the Board's machine.
const machine = (name) =>
  name ? html`<span class="machine" title="${t('card.environment', { name })}">${name}</span>` : '';

// The card of a CR of the batch; `tiny` draws it very small: one line, the CR number, the title cut
// by the card's width (its full text is the tooltip) and the state icon.
export function crCard(state, c, tiny = false) {
  const key = crKey(c);
  const batch = state.data.batch;
  if (tiny) {
    return card({
      variants: ['tiny', isOpenKey(state, key) && 'sel'],
      attrs: opener(key),
      top: html`<span class="tag cr">${c.cr}</span><span class="tiny-title" title="${title(c.title)}">${title(c.title)}</span><span class="tiny-state" title="${t(`state.${vstate(c)}`)}">${stateIcon(c)}</span>`,
    });
  }
  const deps = c.after?.length
    ? html`<span>${icon('dep')} ${t('card.deps', { n: c.after.length })}</span>`
    : '';
  const phase = c.phase ? html`<span class="step" title="${t('step')}">${c.phase}</span>` : '';
  return card({
    variants: [isOpenKey(state, key) && 'sel'],
    attrs: opener(key),
    top: html`<span class="tag cr">${c.cr}</span>${nextTag(c)}<span class="lbl">${slug(c.folder)}</span>`,
    title: title(c.title),
    desc: c.description ?? '',
    body: html`${bars(c, batch)}${heldBack(c)}`,
    meta: html`${phase}<span>${t('card.round', { r: roundText(c, batch) })}</span>${files(c.files)}${deps}${waitsMeta(shownWaits(c))}`,
    end: html`<span title="${t(`state.${vstate(c)}`)}">${stateIcon(c)}</span>${usd(c.cost_usd)}${machine(c.environment)}`,
  });
}
