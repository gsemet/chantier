// The Batch DAG's zoom: the whole drawing (cards, gaps, arrows, the strip), from 50 % to 150 %, kept
// in the browser (`pref`, `setPref`, key `dagZoom`; a storage that throws leaves the choice to the
// page's life, and a stored value out of range is no value: 100 %). The address's `z=` (a percentage,
// brought inside the range) wins for the page load, until a zoom by hand: it changes neither the
// stored level nor, at first, the address's. The drawing reads it through `dagZoom()` (`--dz` on the
// stage, `batch-dag.css`); the layout is not computed again.
//   zooming(root) is the zoom of `ui/pan.js`: `by(factor, clientX)`, `atMin()`, `atMax()`; the
//   point under the pointer (else the box's middle) stays in place, down as well as across.
import { $ } from '../core/dom.js';
import { askedZoom, setZoom } from '../core/router.js';
import { pref, setPref, update } from '../core/store.js';
import { within, zoomText } from '../model/zoom-address.js';

const KEY = 'dagZoom';
export const MIN_ZOOM = 0.5;
export const MAX_ZOOM = 1.5;
const EPS = 1e-6;

let page = null; // the level when the storage is off: it lasts until the page is closed
let asked = null; // the level the address asked, until a zoom by hand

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

export const dagZoom = () => asked ?? kept() ?? 1;

// The level of an address's percentage, inside the range.
export const fromAddress = (percent) => within(percent, MIN_ZOOM * 100, MAX_ZOOM * 100) / 100;

const written = (level) => zoomText(Math.round(level * 100), 100);

// The level the address asks for, taken once by the first render of the place.
export function adoptZoom() {
  const n = askedZoom();
  if (n === null) return;
  asked = fromAddress(n);
  setZoom(written(asked));
}

// The level a factor leads to, within its bounds; 100 % is a stop on the way.
function nextZoom(factor) {
  const now = dagZoom();
  const next = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, now * factor));
  return Math.round(((now - 1) * (next - 1) < 0 ? 1 : next) * 1000) / 1000;
}

function keep(level) {
  asked = null;
  page = level;
  setZoom(written(level));
  try {
    setPref(KEY, String(level));
  } catch {
    // storage is off or full: the choice lasts until the page is closed
  }
}

export function zooming(root) {
  const boxOf = () => $('[data-scroll="dag-box"]', root);
  return {
    atMin: () => dagZoom() <= MIN_ZOOM + EPS,
    atMax: () => dagZoom() >= MAX_ZOOM - EPS,
    by(factor, clientX) {
      const box = boxOf();
      const before = dagZoom();
      const next = nextZoom(factor);
      if (!box || next === before) return;
      const at = box.getBoundingClientRect();
      const across =
        clientX === undefined ? box.clientWidth / 2 : clientX - at.left - box.clientLeft;
      const down = box.clientHeight / 2;
      const x = box.scrollLeft + across;
      const y = box.scrollTop + down;
      keep(next);
      update({});
      const redrawn = boxOf();
      if (!redrawn) return;
      redrawn.scrollLeft = (x * next) / before - across;
      redrawn.scrollTop = (y * next) / before - down;
    },
  };
}
