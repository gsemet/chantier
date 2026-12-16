// The left column of the Timeline (the lane heads) and of the Gantt (the CR rows): one choice, open
// or collapsed, shared by the two views and kept in the browser (`pref`, `setPref`, key `crColumn`;
// a storage that throws leaves the choice to the page's life). With no kept choice the width says:
// collapsed at 760px of window or less (the phone's step, as `defaultTab()` in the store; not the menu's, 1000px), open
// above, followed live. A collapsed head shows the CR's chip alone (a lane with no CR number, its
// colour square alone); the board's tooltip (`.gt-tip`, `role="tooltip"`) names the task: a mouse's
// hover shows it, a touch's first tap shows it and opens nothing, a second tap on the same head
// opens the folder, as does a click or Enter. A head carries `data-head="<id>"` and `data-tip="<what
// the tooltip says>"`, and `data-cr="<CR>"` when it has a CR; it opens through `data-open` (`ui/open.js`).
import { $, delegate, html, setHtml, setVars } from '../core/dom.js';
import { pref, setPref, update } from '../core/store.js';
import { t } from '../model/words.js';

const KEY = 'crColumn';
const PHONE = '(max-width: 760px)';
const HEAD = '[data-head]';
const AWAY = 6; // the room between a head and its tooltip

let page = null; // the choice when the storage is off: it lasts until the page is closed
let touch = false; // the last press was a touch (a click that does not tell its pointer)
let shown = null; // the head the tooltip is on, `{ id, tapped }`
let tapped = null; // the head a touch's first tap showed

function kept() {
  try {
    const value = pref(KEY);
    if (value === 'open' || value === 'collapsed') return value;
  } catch {
    // storage is off (a private window): the page's own choice, if any
  }
  return page;
}

export const crCollapsed = () => {
  const choice = kept();
  return choice ? choice === 'collapsed' : matchMedia(PHONE).matches;
};

export function toggleCrColumn() {
  page = crCollapsed() ? 'open' : 'collapsed';
  try {
    setPref(KEY, page);
  } catch {
    // storage is off or full: the choice lasts until the page is closed
  }
  update({});
}

// The button of the control bar, in the same look as the pan and zoom buttons.
export function columnButton() {
  const collapsed = crCollapsed();
  const label = t(collapsed ? 'batch.col_expand' : 'batch.col_collapse');
  return html`<button type="button" class="tag off" data-column data-key="vctl-column" aria-pressed="${collapsed}" aria-label="${label}" title="${label}">${t('batch.col_glyph')}</button>`;
}

// ----- the tooltip -----

function hide(root) {
  shown = null;
  const tip = $('.gt-tip', root);
  if (tip) tip.hidden = true;
}

const clamp = (value, low, high) => Math.max(low, Math.min(value, high));

// Right of the head, centred on it, inside the box and the window; out of the box, it closes.
function show(root, head, byTap) {
  const tip = $('.gt-tip', root);
  const box = $('[data-pan-box]', root);
  if (!tip || !box || !head.isConnected) return hide(root);
  const at = head.getBoundingClientRect();
  const view = box.getBoundingClientRect();
  const left = Math.max(view.left, 0);
  const right = Math.min(view.right, document.documentElement.clientWidth);
  const top = Math.max(view.top, 0);
  const bottom = Math.min(view.bottom, window.innerHeight);
  if (at.bottom <= top || at.top >= bottom) return hide(root);
  const cr = head.dataset.cr;
  const chip = cr ? html`<span class="tag cr">${cr}</span>` : '';
  setHtml(tip, html`<span class="gt-tip-head">${chip}${head.dataset.tip}</span>`);
  tip.hidden = false;
  shown = { id: head.dataset.head, tapped: byTap };
  const { offsetWidth: w, offsetHeight: h } = tip;
  const x = clamp(at.right + AWAY, left, right - w);
  const y = clamp(at.top + (at.height - h) / 2, top, bottom - h);
  const frame = tip.parentElement.getBoundingClientRect();
  setVars(tip, { '--tip-x': `${x - frame.left}px`, '--tip-y': `${y - frame.top}px` });
}

const headById = (root, id) => $(`${HEAD}[data-head="${CSS.escape(id)}"]`, root);

// After a redraw: the tooltip stays on its head, or closes when the head is gone or the column open.
export function keepColumnTip(root) {
  if (!shown) return;
  const head = crCollapsed() ? headById(root, shown.id) : null;
  if (head) show(root, head, shown.tapped);
  else hide(root);
}

// ----- the bindings of a view -----

// A click made by a finger: the event says it, else the last press did.
const touched = (event) => (event.pointerType ?? (touch ? 'touch' : 'mouse')) === 'touch';

// The button, the width's change, the hover and the taps of a collapsed head. Returns the function
// that removes the listeners.
export function bindCrColumn(root) {
  const headOf = (event) => event.target.closest?.(HEAD);
  const offButton = delegate(root, 'click', '[data-column]', toggleCrColumn);
  const media = matchMedia(PHONE);
  const onWidth = () => update({});
  media.addEventListener('change', onWidth);
  // Touch: the first tap shows the tooltip and opens nothing (the open listener is above the root's
  // bubble, so the capture stops it); a second tap on the same CR goes on to open the folder.
  const onClick = (event) => {
    const head = headOf(event);
    if (!head || !crCollapsed()) return;
    if (!touched(event)) return;
    const id = head.dataset.head;
    if (head.dataset.open && tapped === id) {
      tapped = null;
      hide(root);
      return;
    }
    event.stopPropagation();
    event.preventDefault();
    tapped = id;
    show(root, head, true);
  };
  const onOver = (event) => {
    if (event.pointerType === 'touch' || !crCollapsed()) return;
    const head = headOf(event);
    if (head) show(root, head, false);
    else if (shown && !shown.tapped) hide(root);
  };
  const onLeave = (event) => {
    if (event.pointerType !== 'touch' && shown && !shown.tapped) hide(root);
  };
  const onPress = (event) => {
    touch = event.pointerType === 'touch';
    if (headOf(event)) return;
    tapped = null;
    if (shown?.tapped) hide(root);
  };
  const follow = () => keepColumnTip(root);
  root.addEventListener('click', onClick, true);
  root.addEventListener('pointerover', onOver);
  root.addEventListener('pointerleave', onLeave);
  root.addEventListener('scroll', follow, true);
  document.addEventListener('pointerdown', onPress, true);
  return () => {
    offButton();
    media.removeEventListener('change', onWidth);
    root.removeEventListener('click', onClick, true);
    root.removeEventListener('pointerover', onOver);
    root.removeEventListener('pointerleave', onLeave);
    root.removeEventListener('scroll', follow, true);
    document.removeEventListener('pointerdown', onPress, true);
    shown = null;
    tapped = null;
  };
}
