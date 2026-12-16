// The Kanban's zoom: the whole card, text included, from 50 % to 150 %, one level for the three
// columns, kept in the browser (`pref`, `setPref`, key `kanbanZoom`; a storage that throws leaves
// the choice to the page's life, and a stored value out of range is no value: 100 %). The drawing
// reads it through `kanbanZoom()` (`--kz` on the board, `batch.css`).
//   zooming(root) is the zoom of `ui/pan.js`: `by(factor, clientX)`, `atMin()`, `atMax()`; the
//   instant under the pointer, else at the box's middle, stays in place.
import { $ } from '../core/dom.js';
import { pref, setPref, update } from '../core/store.js';

const KEY = 'kanbanZoom';
export const MIN_ZOOM = 0.5;
export const MAX_ZOOM = 1.5;
const EPS = 1e-6;

let page = null; // the level when the storage is off: it lasts until the page is closed

const valid = (n) => Number.isFinite(n) && n >= MIN_ZOOM - EPS && n <= MAX_ZOOM + EPS;

function kept() {
  try {
    const value = pref(KEY);
    if (value !== null && valid(Number(value))) return Number(value);
  } catch {
    // storage is off (a private window): the page's own choice, if any
  }
  return page;
}

export const kanbanZoom = () => kept() ?? 1;

// The level a factor leads to, within its bounds; 100 % is a stop on the way.
function nextZoom(factor) {
  const now = kanbanZoom();
  const next = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, now * factor));
  return Math.round(((now - 1) * (next - 1) < 0 ? 1 : next) * 1000) / 1000;
}

function keep(level) {
  page = level;
  try {
    setPref(KEY, String(level));
  } catch {
    // storage is off or full: the choice lasts until the page is closed
  }
}

export function zooming(root) {
  const boxOf = () => $('[data-scroll="kanban"]', root);
  return {
    atMin: () => kanbanZoom() <= MIN_ZOOM + EPS,
    atMax: () => kanbanZoom() >= MAX_ZOOM - EPS,
    by(factor, clientX) {
      const box = boxOf();
      const before = kanbanZoom();
      const next = nextZoom(factor);
      if (!box || next === before) return;
      const offset =
        clientX === undefined
          ? box.clientWidth / 2
          : clientX - box.getBoundingClientRect().left - box.clientLeft;
      const instant = box.scrollLeft + offset;
      keep(next);
      update({});
      const redrawn = boxOf();
      if (redrawn) redrawn.scrollLeft = (instant * next) / before - offset;
    },
  };
}
