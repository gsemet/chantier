// The Gantt's arrow origins: each vertical arrow starts with a dot on the row it waits for (drawn by
// `batch-gantt.js`) and, next to it, a pill with that CR's number. When the origin row is out of the
// box's view while some of the arrow is in it, the pill moves along the arrow to the visible end on the
// origin's side, so the arrow always says where it comes from. A pill is HTML over the SVG, placed
// through `--pill-x` and `--pill-y` (never a `style` attribute: the CSP), again at each scroll, zoom
// and redraw. When the arrow's x is off screen sideways, or under the CR column, neither is its pill.
//   placePills(root, routes) draws the pills of the arrows' routes and places them
//   pillAt(route, view, w, h) the place of one pill in the time area's pixels, or null (pure, for the probe)
//   spread(items, view, obstacles) moves the pills that would meet, or meet a label, apart (pure)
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

const SPACE = 2; // the room kept between two pills

const hit = (a, b) =>
  a.x < b.x + b.w &&
  b.x < a.x + a.w &&
  a.y - a.h / 2 < b.y + b.h / 2 &&
  b.y - b.h / 2 < a.y + a.h / 2;

// One pass: the items in `order`, each moved along y (down when dir is 1, up when -1) until it meets
// neither an obstacle nor a pill already placed. Returns the placed items, or the same with `out` set.
function pass(items, obstacles, view, dir) {
  const placed = [];
  let out = false;
  for (const it of items) {
    const me = { ...it };
    for (let n = 0; n <= items.length + obstacles.length; n++) {
      const other = [...obstacles, ...placed].find((o) => hit(me, o));
      if (!other) break;
      me.y = other.y + (dir * (other.h + me.h)) / 2 + dir * SPACE;
    }
    if (me.y - me.h / 2 < view.top || me.y + me.h / 2 > view.bottom) out = true;
    placed.push(me);
  }
  return { placed, out };
}

// `items`: `{ id, x, y, w, h, from }`, the pills' wished places (centre y) and the origin row's y,
// `obstacles`: the rectangles (same form) to keep clear, such as the bars' labels. The pills that meet
// are stacked one below the other (or one above the other, when that is what fits the box) in the
// order of their origin rows; each stays inside the view. Returns `{ id: y }`.
export function spread(items, view, obstacles = []) {
  const down = [...items].sort((a, b) => a.y - b.y || a.from - b.from);
  const up = [...items].sort((a, b) => b.y - a.y || b.from - a.from);
  let r = pass(down, obstacles, view, 1);
  if (r.out) {
    const u = pass(up, obstacles, view, -1);
    if (!u.out) r = u;
  }
  const ys = {};
  for (const it of r.placed) {
    ys[it.id] = Math.min(Math.max(it.y, view.top + it.h / 2), view.bottom - it.h / 2);
  }
  return ys;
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
  const area = $('.gt-area', root)?.getBoundingClientRect();
  const shown = [];
  for (const el of $$('.gt-pill', root)) {
    const route = drawn.find((r) => r.from === el.dataset.from && r.to === el.dataset.to);
    el.hidden = false; // shown to be measured
    const w = el.offsetWidth;
    const h = el.offsetHeight;
    const at = view && route && pillAt(route, view, w, h);
    el.hidden = !at;
    if (at) shown.push({ el, id: shown.length, x: at.x, y: at.y, w, h, from: route.y });
  }
  const obstacles = !area
    ? []
    : $$('.gt-t, .gt-now-t', root).map((e) => {
        const r = e.getBoundingClientRect();
        return {
          x: r.left - area.left,
          y: r.top + r.height / 2 - area.top,
          w: r.width,
          h: r.height,
        };
      });
  const ys = view ? spread(shown, view, obstacles) : {};
  for (const p of shown) setVars(p.el, { '--pill-x': `${p.x}px`, '--pill-y': `${ys[p.id]}px` });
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
