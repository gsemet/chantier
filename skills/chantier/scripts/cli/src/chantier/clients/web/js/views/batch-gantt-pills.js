// The Gantt's arrow origins: each vertical arrow starts with a dot on the row it waits for (drawn by
// `batch-gantt.js`) and, next to it, a pill with that CR's number. When the origin row is out of the
// box's view while some of the arrow is in it, the pill moves along the arrow to the visible end on the
// origin's side, so the arrow always says where it comes from. A pill is HTML over the SVG, placed
// through `--pill-x` and `--pill-y` (never a `style` attribute: the CSP), again at each scroll, zoom
// and redraw. When the arrow's x is off screen sideways, or under the CR column, neither is its pill.
//   placePills(root, routes) draws the pills of the arrows' routes and places them
//   pillAt(route, view, w, h) the place of one pill in the time area's pixels, or null (pure, for the probe)
import { $, $$, html, setHtml, setVars, whole } from '../core/dom.js';
import { t } from '../model/words.js';

export const DOT = 3; // the radius of the dot, in pixels
const GAP = 6; // the room between the dot and its pill

let drawn = []; // the routes the pills were drawn for

// `view`: the part of the time area the box shows, `{ top, bottom, left, right }`, in its pixels.
export function pillAt({ x, y, end }, view, w, h) {
  if (x < view.left || x > view.right) return null;
  const lo = Math.max(Math.min(y, end), view.top);
  const hi = Math.min(Math.max(y, end), view.bottom);
  if (lo > hi) return null;
  const inside = Math.min(Math.max(y, view.top + h / 2), view.bottom - h / 2);
  const at = Math.min(Math.max(inside, lo), hi);
  const right = x + GAP + w;
  return { x: right <= view.right ? x + GAP : Math.max(view.left, x - GAP - w), y: at };
}

const pill = ({ from, to }) =>
  html`<span class="tag cr gt-pill" data-from="${from}" data-to="${to}" data-key="gantt-pill-${to}-${from}" title="${t('batch.gantt_waits', { cr: to, from })}" hidden>${whole(from)}</span>`;

function viewOf(root) {
  const box = $('[data-scroll="gantt"]', root);
  const area = $('.gt-area', root);
  const labels = $('.gt-labels', root);
  if (!box || !area || !labels) return null;
  const b = box.getBoundingClientRect();
  const a = area.getBoundingClientRect();
  const top = b.top + box.clientTop - a.top;
  const left = b.left + box.clientLeft - a.left;
  return {
    top,
    bottom: top + box.clientHeight,
    left: Math.max(left, labels.getBoundingClientRect().right - a.left),
    right: left + box.clientWidth,
  };
}

function place(root) {
  const view = viewOf(root);
  for (const el of $$('.gt-pill', root)) {
    const route = drawn.find((r) => r.from === el.dataset.from && r.to === el.dataset.to);
    el.hidden = false; // shown to be measured
    const at = view && route && pillAt(route, view, el.offsetWidth, el.offsetHeight);
    el.hidden = !at;
    if (at) setVars(el, { '--pill-x': `${at.x}px`, '--pill-y': `${at.y}px` });
  }
}

export function placePills(root, routes) {
  drawn = routes;
  const host = $('.gt-pills', root);
  if (!host) return;
  setHtml(host, routes.map(pill));
  place(root);
}

// A scroll of the box puts the pills again. Returns the function that stops listening.
export function bindPills(root) {
  const onScroll = (event) => {
    if (event.target.matches?.('[data-scroll="gantt"]')) place(root);
  };
  root.addEventListener('scroll', onScroll, true);
  return () => {
    root.removeEventListener('scroll', onScroll, true);
    drawn = [];
  };
}
