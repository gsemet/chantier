// The Gantt's tooltip, one element of the board (`.gt-tip`, `role="tooltip"`) in place of the SVG's
// native titles. The drawing says what each part of a bar is about (`say`), and marks the part with
// `data-part`; a mouse or a pen opens the tooltip over it, a tap too. Its place is set through
// `--tip-x` and `--tip-y`, inside the Gantt's box and the window.
import { $, html, setHtml, setVars } from '../core/dom.js';

const AWAY = 6; // the room between a part and its tooltip

let tips = new Map(); // what the tooltip says of each part of the drawn bars
let shown = null; // the part the tooltip is on

// The bars are drawn again: what was said of the old parts goes.
export function forget() {
  tips = new Map();
}

// What the tooltip says of a part: the CR and a word, then the lines given.
export function say(part, cr, word, ...lines) {
  tips.set(
    part,
    html`<span class="gt-tip-head"><span class="tag cr">${cr}</span>${word}</span>${lines.map((line) => html`<span>${line}</span>`)}`,
  );
}

function hide(root) {
  shown = null;
  const tip = $('.gt-tip', root);
  if (tip) tip.hidden = true;
}

const clamp = (value, low, high) => Math.max(low, Math.min(value, high));

// Above the stretch of the part in view, below when there is no room. A part that is gone, or out of
// view, closes the tooltip.
function show(root, part) {
  const tip = $('.gt-tip', root);
  const el = tips.has(part) ? $(`[data-part="${CSS.escape(part)}"]`, root) : null;
  const box = $('[data-scroll="gantt"]', root);
  if (!tip || !el || !box) {
    hide(root);
    return;
  }
  const at = el.getBoundingClientRect();
  const view = box.getBoundingClientRect();
  const left = Math.max(view.left, 0);
  const right = Math.min(view.right, document.documentElement.clientWidth);
  const top = Math.max(view.top, 0);
  const bottom = Math.min(view.bottom, window.innerHeight);
  // The labels stick over the time area's left end.
  const from = Math.max(at.left, $('.gt-labels', box).getBoundingClientRect().right);
  const to = Math.min(at.right, right);
  if (to <= from || at.bottom <= top || at.top >= bottom) {
    hide(root);
    return;
  }
  shown = part;
  setHtml(tip, tips.get(part));
  tip.hidden = false;
  const { offsetWidth: w, offsetHeight: h } = tip;
  const x = clamp((from + to - w) / 2, left, right - w);
  const above = at.top - h - AWAY;
  const y = above >= top ? above : clamp(at.bottom + AWAY, top, bottom - h);
  const frame = tip.parentElement.getBoundingClientRect();
  setVars(tip, { '--tip-x': `${x - frame.left}px`, '--tip-y': `${y - frame.top}px` });
}

// After a redraw: the tooltip stays on the same part, or closes when the part is gone.
export function keepTip(root) {
  if (shown) show(root, shown);
}

// A mouse or a pen opens the tooltip over a part and closes it elsewhere; a tap opens it, and a
// press anywhere else closes it. Returns the function that removes the listeners.
export function bindTips(root) {
  const partOf = (event) => event.target.closest?.('[data-part]')?.dataset.part;
  const over = (event) => {
    if (event.pointerType === 'touch') return;
    const part = partOf(event);
    if (part) show(root, part);
    else if (event.target.closest?.('[data-head]'))
      shown = null; // a collapsed head's tooltip is its own
    else if (shown) hide(root);
  };
  const leave = (event) => {
    if (event.pointerType !== 'touch') hide(root);
  };
  const tap = (event) => {
    const part = partOf(event);
    if (part) show(root, part);
  };
  const away = (event) => {
    if (!partOf(event)) hide(root);
  };
  const follow = () => keepTip(root);
  root.addEventListener('pointerover', over);
  root.addEventListener('pointerleave', leave);
  root.addEventListener('click', tap);
  root.addEventListener('scroll', follow, true);
  document.addEventListener('pointerdown', away);
  return () => {
    root.removeEventListener('pointerover', over);
    root.removeEventListener('pointerleave', leave);
    root.removeEventListener('click', tap);
    root.removeEventListener('scroll', follow, true);
    document.removeEventListener('pointerdown', away);
    shown = null;
    forget();
  };
}
