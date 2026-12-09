// The History view's switch, Chronological or By state, and the By state groups. The choice is the
// device's preference `historyView` (`state`; any other value reads as chronological), copied into
// the store so the page redraws; it is not an address key and not a session filter.

import { delegate, html } from '../core/dom.js';
import { pref, setPref, update } from '../core/store.js';
import { t } from '../model/words.js';
import { keyOf } from './history-filter.js';

// By state: the groups, in this order, each headed by the state chip's word (`history.kind.*`),
// the releases by the figure's word.
const GROUPS = ['merged', 'done', 'opened', 'dropped', 'releases'];
const GROUP_WORDS = {
  merged: 'history.kind.merged',
  done: 'history.kind.done',
  opened: 'history.kind.opened',
  dropped: 'history.kind.dropped',
  releases: 'history.releases',
};
const VIEWS = ['chronological', 'state'];

// The view the device chose: `state`, else chronological whatever the preference holds.
export const viewOf = (state) =>
  (state.historyView ?? pref('historyView')) === 'state' ? 'state' : 'chronological';

const viewChip = (value, current) =>
  html`<button type="button" class="lab lbtn${value === current ? ' on' : ''}" aria-pressed="${value === current}" data-hv="${value}" data-key="hv-${value}">${t(`history.view_${value}`)}</button>`;

// The switch, in the head, in the shape of the period chips.
export const viewSwitch = (state) =>
  html`<div class="hchoices hviews" role="group" aria-label="${t('history.view')}">${VIEWS.map((v) => viewChip(v, viewOf(state)))}</div>`;

// By state: the same rows (`row(e)`), after the same filters, under one group per state, in the
// order of time the days give; a group with no event is not drawn.
export function stateBlocks(page, row) {
  const items = page.days.flatMap((day) => day.items);
  return GROUPS.map((kind) => {
    const rows = items.filter((e) => keyOf(e) === kind);
    if (!rows.length) return '';
    return html`<section class="hday hgroup" data-key="hgroup-${kind}"><h3><span>${t(GROUP_WORDS[kind])}</span><span class="hcounts">${rows.length}</span></h3><div class="hrows">${rows.map(row)}</div></section>`;
  });
}

// A click on the switch: kept in the device's preference; the store's update redraws the page.
export const bindView = (root) =>
  delegate(root, 'click', '[data-hv]', (_, el) => {
    const historyView = el.dataset.hv === 'state' ? 'state' : 'chronological';
    setPref('historyView', historyView);
    update({ historyView });
  });
