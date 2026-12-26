// The Costs view: the batch's receipt on the left, and on its right the cards: when the figures
// were computed (the Recompute button), four figures, where the money went (by model or role),
// the batch's CRs by cost, the earlier batches and the last merged CRs. The batch shown is the one
// the navigator chose; by default the running one, else the last closed one.
//   render(state) returns the view's markup; mount(root, state) returns a cleanup.

import { $, $$, delegate, html, setVars } from '../core/dom.js';
import { age } from '../core/format.js';
import { href } from '../core/router.js';
import { forgetState, snapshot, update } from '../core/store.js';
import { recordState } from '../model/history.js';
import { money, receiptOf } from '../model/receipt.js';
import { pendingShares } from '../model/shares.js';
import { t } from '../model/words.js';
import { bindOpen } from '../ui/open.js';
import { empty, kpi, meter } from '../ui/parts.js';
import { shareTrend } from '../ui/shares.js';
import { recomputeCosts, watchCosts } from './costs-action.js';
import { bindHistory, historyBlock } from './costs-history.js';
import { copyReceipt } from './costs-image.js';
import { bindSpendBy, spendCard } from './costs-models.js';
import { lasted, receipt } from './costs-receipt.js';
import { lastMerged, perCr } from './costs-tables.js';

// Whether this page can copy an image: a secure origin, and a browser with the clipboard's `write`.
const canCopy = () =>
  window.isSecureContext &&
  typeof navigator.clipboard?.write === 'function' &&
  typeof ClipboardItem !== 'undefined';

// The 127.0.0.1 address of the same page, when the board gives one.
function localPage(state) {
  const base = state.board?.local_url;
  if (!base) return null;
  const place = { project: state.project, view: state.view, batch: state.batchId };
  return { link: `${base}&${href(place).slice(1)}`, host: new URL(base).host };
}

// The tooltip of the greyed button: a span that wraps it (a disabled button gets no pointer
// events), opened by hover and by focus.
function whyNot(state) {
  if (!window.isSecureContext) {
    const page = localPage(state);
    if (!page) return t('costs.copy_insecure_nolink');
    const [before, after] = t('costs.copy_insecure', { link: '{link}' }).split('{link}');
    return html`${before}<a href="${page.link}">${page.host}</a>${after}`;
  }
  return t('costs.copy_unsupported');
}

// The two versions of the image, in the menu's order.
const copyMenu = () =>
  html`<span class="copy-menu" role="menu" aria-label="${t('costs.copy_image')}">${[
    'short',
    'long',
  ].map(
    (version) =>
      html`<button type="button" role="menuitem" data-copy="${version}" data-key="copy-${version}">${t(`costs.copy_${version}`)}</button>`,
  )}</span>`;

function copyButton(state) {
  const busy = state.copying;
  const label = busy ? t('costs.copying') : t('costs.copy_image');
  if (canCopy()) {
    const open = Boolean(state.copyMenu) && !busy;
    return html`<span class="copywrap"><button class="btn" type="button" data-copy-receipt data-key="copy-receipt" aria-haspopup="menu" aria-expanded="${open}" ${busy ? 'disabled' : ''}>${label}</button>${open ? copyMenu() : ''}</span>`;
  }
  return html`<span class="tipwrap" tabindex="0" data-key="copy-receipt-tip"><button class="btn" type="button" data-copy-receipt data-key="copy-receipt" disabled>${label}</button><span class="tip" role="tooltip">${whyNot(state)}</span></span>`;
}

function ageLine(r, state) {
  if (!r.live) {
    return html`<div class="age"><span>${t('costs.final')}</span>${copyButton(state)}</div>`;
  }
  const busy = r.computing;
  const when = age(state.data.batch.cost_at, state.now);
  const text = when ? t('costs.computed', { age: when }) : t('costs.never');
  const label = busy ? t('costs.recomputing') : t('costs.recompute');
  return html`<div class="age"><span>${text}</span><button class="btn${busy ? '' : ' pri'}" type="button" data-recompute data-key="recompute" ${busy ? 'disabled' : ''}>${label}</button>${copyButton(state)}<span class="note">${t('costs.note')}</span></div>`;
}

// What is outside the budget, in the money words: unknown, a dash, or the amount.
function outsideSub(o) {
  if (o.kind === 'none') return t('costs.outside_sub', { x: '—' });
  const x = o.kind === 'value' ? money(o.usd, o.unpriced) : t('costs.receipt_unknown');
  return t('costs.outside_sub', { x });
}

const REST_MIN = 0.005;
const REST_SUB = { steer: 'costs.rest_steer', agents: 'costs.rest_agents' };

// The two shares, in two tiles above the four figures; a dash while they are not computed, none
// for an older record with no shares.
function shareTiles(r) {
  const views =
    r.figures === 'pending' ? pendingShares() : r.figures === 'figures' ? r.shares : null;
  if (!views) return '';
  const tile = (s) => {
    const sub = s.pending ? t('costs.receipt_pending') : shareTrend(s.trend);
    return kpi({ label: s.label, value: s.text, sub, tip: s.title });
  };
  return html`<div class="kpis shares">${views.map(tile)}</div>`;
}

function figures(r) {
  const gauge = r.budget ? meter([{ n: r.total ?? 0, color: 'var(--accent)' }], r.budget) : '';
  const spentSub = t(`costs.spent_${r.stateName}`, { d: lasted(r.minutes) });
  const budget = r.budget ? money(r.budget) : t('costs.receipt_none');
  const rest = r.rest.usd > REST_MIN ? t(REST_SUB[r.rest.kind] ?? 'costs.rest') : '';
  const avg = r.avg == null ? '—' : money(r.avg);
  return html`<div class="kpis">${kpi({ label: t('costs.spent', { batch: r.id }), value: money(r.total, r.unpriced), sub: spentSub, extra: gauge })}${kpi({ label: t('costs.budget'), value: budget, sub: outsideSub(r.outside) })}${kpi({ label: t('costs.sum'), value: money(r.sum), sub: rest })}${kpi({ label: t('costs.avg'), value: avg, sub: t('costs.avg_sub', { n: r.priced }) })}</div>`;
}

// The Per CR table reads the running batch's rows, or a closed record's entries (merged or
// dropped, with their rounds).
function rowsOf(state, r) {
  if (r.live) return state.data.batch;
  const record = state.data.history.find((x) => x.batch === r.id);
  const crs = record.crs.map((c) => ({
    cr: c.cr,
    title: c.title,
    state: recordState(c.result),
    round: c.rounds,
    cost_usd: c.cost_usd,
  }));
  return { id: r.id, crs };
}

export function render(state) {
  const merged = lastMerged(state.data.merged ?? []);
  const r = receiptOf(state);
  if (!r) {
    return html`<div class="costs">${empty(t('batch.none'))}${historyBlock(state)}${merged}</div>`;
  }
  const side = html`<div class="cside">${ageLine(r, state)}${shareTiles(r)}${figures(r)}${spendCard(r, state)}${perCr(rowsOf(state, r))}${historyBlock(state)}${merged}</div>`;
  return html`<div class="costs"><div class="cwrap">${receipt(r)}${side}</div></div>`;
}

const focusCopy = (root) => $('[data-copy-receipt]', root)?.focus();

// Close the menu with nothing copied, the focus back on its button.
function closeMenu(root) {
  update({ copyMenu: false });
  focusCopy(root);
}

function toggleMenu(root) {
  if (snapshot().copyMenu) return closeMenu(root);
  update({ copyMenu: true });
  $('[data-copy]', root)?.focus();
}

async function copy(root, version) {
  // the menu goes with the redraw: left focused, its entry would hand the focus to another control
  document.activeElement?.blur();
  await copyReceipt(root, version);
  // the focus goes back to the button, unless the user moved it while the copy ran
  if (document.activeElement === document.body) focusCopy(root);
}

// Escape closes the menu and only it (heard before the frame's own Escape, which closes a panel);
// the up and down arrows move between its entries.
function keys(root, event) {
  if (!snapshot().copyMenu) return;
  if (event.key === 'Escape') {
    if ($('dialog[open]')) return;
    event.preventDefault();
    event.stopPropagation();
    closeMenu(root);
    return;
  }
  if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
  if (!event.target.closest('.copywrap')) return;
  const items = $$('[data-copy]', root);
  if (!items.length) return;
  event.preventDefault();
  const at = items.indexOf(document.activeElement);
  const step = event.key === 'ArrowDown' ? 1 : -1;
  items[(at + step + items.length) % items.length].focus();
}

// The menu, and what closes it from outside: a click elsewhere and leaving the page.
function copyHandlers(root) {
  const onKey = (event) => keys(root, event);
  const onClick = (event) => {
    if (snapshot().copyMenu && !event.target.closest('.copywrap')) update({ copyMenu: false });
  };
  document.addEventListener('keydown', onKey, true);
  document.addEventListener('click', onClick);
  return [
    delegate(root, 'click', '[data-copy-receipt]', () => toggleMenu(root)),
    delegate(root, 'click', '[data-copy]', (_, el) => copy(root, el.dataset.copy)),
    () => {
      document.removeEventListener('keydown', onKey, true);
      document.removeEventListener('click', onClick);
      forgetState({ copyMenu: false });
    },
  ];
}

// The menu opens at the button's left edge; where that would pass the page's right edge, it moves
// left.
export function after(root) {
  const menu = $('.copy-menu', root);
  if (!menu) return;
  setVars(menu, { '--shift': '0px' });
  const over = menu.getBoundingClientRect().right - root.getBoundingClientRect().right;
  if (over > 0) setVars(menu, { '--shift': `${-over}px` });
}

export function mount(root) {
  const offs = [
    ...copyHandlers(root),
    bindOpen(root),
    bindHistory(root),
    bindSpendBy(root),
    delegate(root, 'click', '[data-recompute]', () => recomputeCosts()),
    watchCosts(),
  ];
  return () => {
    for (const off of offs) off();
  };
}
