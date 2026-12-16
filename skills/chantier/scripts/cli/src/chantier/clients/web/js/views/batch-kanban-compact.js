// The Kanban's very small cards: one choice, on or off, for the three columns, kept in the browser
// (`pref`, `setPref`, key `kanbanCompact`, the words `on` and `off`; a storage that throws leaves the
// choice to the page's life, and any other stored value is no value: off). A very small card is
// the `tiny` variant of `ui/card.js` (`css/components/card-tiny.css`), drawn by `kanban-cards.js`.
import { html } from '../core/dom.js';
import { pref, setPref, update } from '../core/store.js';
import { t } from '../model/words.js';

const KEY = 'kanbanCompact';

let page = null; // the choice when the storage is off: it lasts until the page is closed

function kept() {
  try {
    const value = pref(KEY);
    if (value === 'on' || value === 'off') return value;
  } catch {
    // storage is off (a private window): the page's own choice, if any
  }
  return page;
}

export const kanbanCompact = () => kept() === 'on';

export function toggleKanbanCompact() {
  page = kanbanCompact() ? 'off' : 'on';
  try {
    setPref(KEY, page);
  } catch {
    // storage is off or full: the choice lasts until the page is closed
  }
  update({});
}

// The button of the control bar, in the same look as the pan and zoom buttons; its name and tooltip
// say what a press does.
export function compactButton() {
  const on = kanbanCompact();
  const label = t(on ? 'batch.tiny_off' : 'batch.tiny_on');
  return html`<button type="button" class="tag off" data-compact data-key="vctl-compact" aria-pressed="${on}" aria-label="${label}" title="${label}">${t('batch.tiny_glyph')}</button>`;
}
