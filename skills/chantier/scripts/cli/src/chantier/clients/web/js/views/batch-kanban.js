// The Batch page's Kanban: the batch's three folders, `1-pending`, `2-actives` and `3-done`, as three
// columns of the project Kanban's CR cards. Pure and read-only: a card opens its folder, nothing is
// dragged (the folders move by the CLI's lifecycle). A CR whose row has no `stage` among the three
// (cancelled, or moved out by `order drop`) is in no column; the Graph tab still draws it. The board
// is the box that pans sideways and zooms (`ui/pan.js`, `batch-kanban-zoom.js`); its columns scroll
// themselves. A button of the control bar draws the cards very small (`batch-kanban-compact.js`).
//   kanbanBlock(state, rows) returns the panel's markup.
//   kanbanTab is the tab's module: it binds the pan and the columns' scroll shadow (`mount`, `ui/shade.js`)
//   and brings the buttons and the shadows in step (`after`).

import { delegate, html, vars } from '../core/dom.js';
import { t } from '../model/words.js';
import { column } from '../ui/column.js';
import { bindPan, panControls } from '../ui/pan.js';
import { bindShade } from '../ui/shade.js';
import { compactButton, kanbanCompact, toggleKanbanCompact } from './batch-kanban-compact.js';
import { adoptZoom, kanbanZoom, zooming } from './batch-kanban-zoom.js';
import { leaveBar } from './batch-touch.js';
import { crCard } from './kanban-cards.js';

const number = (c) => Number.parseInt(String(c.cr).replace(/\D/g, ''), 10) || 0;
const byNumber = (a, b) => number(a) - number(b);
// The last merged first; a tie or a missing `merged_at` (a done CR) falls back to the CR number.
const byMerged = (a, b) => {
  const [x, y] = [a.merged_at || '', b.merged_at || ''];
  return x === y ? byNumber(a, b) : x < y ? 1 : -1;
};

const COLUMNS = [
  { folder: '1-pending', stage: 'pending', color: 'var(--grey)', sort: byNumber },
  { folder: '2-actives', stage: 'actives', color: 'var(--blue)', sort: byNumber },
  { folder: '3-done', stage: 'done', color: 'var(--ink3)', sort: byMerged },
];

export function kanbanBlock(state, rows) {
  adoptZoom();
  const tiny = kanbanCompact();
  const columns = COLUMNS.map(({ folder, stage, color, sort }) => {
    const cards = rows.filter((c) => c.stage === folder).sort(sort);
    return column({
      key: `bcol-${stage}`,
      name: t(`batch.kanban_${stage}`),
      color,
      count: cards.length,
      sub: t(`batch.kanban_${stage}_sub`),
      body: cards.length
        ? html`${cards.map((c) => crCard(state, c, tiny))}`
        : html`<div class="none">${t('kanban.empty')}</div>`,
    });
  });
  const boxName = t('batch.box_label', { view: t('batch.tab_kanban') });
  return html`<div class="vframe kanban bkanban" data-key="bkanban">${leaveBar()}<div class="vbar">${panControls({ zoom: true, lead: compactButton() })}</div><div class="board" data-scroll="kanban" data-pan-box data-key="bkanban-box" data-vars="${vars({ '--kz': String(kanbanZoom()) })}" tabindex="0" role="group" aria-label="${boxName}">${columns}</div></div>`;
}

let pan = null; // the binding of `ui/pan.js`, while mounted
let shade = null; // the binding of `ui/shade.js`, while mounted

export const kanbanTab = {
  mount(root) {
    pan = bindPan(root, zooming(root));
    shade = bindShade(root);
    const offCompact = delegate(root, 'click', '[data-compact]', toggleKanbanCompact);
    return () => {
      offCompact();
      pan.stop();
      pan = null;
      shade.stop();
      shade = null;
    };
  },
  after: () => {
    pan?.sync();
    shade?.sync(); // a redraw lost the columns' states
  },
};
