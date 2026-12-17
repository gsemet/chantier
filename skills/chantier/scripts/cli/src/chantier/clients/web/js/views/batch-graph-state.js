// What the Batch graph's view keeps for the page's life (`views/batch-graph-view.js`): one object, emptied
// at each mount, and the width a page wants (kept in the browser, else for the page's life).
import { askedZoom, setZoom } from '../core/router.js';
import { pref, setPref } from '../core/store.js';
import { FIRST, KEYS, modeOf, WIDTHS } from '../model/graph-widths.js';
import { nearest, zoomText } from '../model/zoom-address.js';

const fresh = () => ({
  root: null,
  columns: () => [],
  following: true,
  sig: null,
  last: 0,
  anchor: null,
  intent: 0,
  heights: {},
  wide: {}, // the width kept when the storage is off, per mode
  px: 0, // the width drawn now
  acc: 0,
  accAt: 0,
  pan: null,
  observer: null,
  watched: [],
  frame: 0,
});

export const v = fresh();
export const reset = () => Object.assign(v, fresh());

const asked = {}; // the width the address asked, per mode, until a zoom by hand (the saved one is left alone)

// The width the address asks for, taken once by the first render of the place: the nearest step.
export function adoptWidth(single) {
  const mode = modeOf(single);
  const n = askedZoom();
  if (n === null) return;
  asked[mode] = nearest(WIDTHS[mode], n);
  setZoom(zoomText(asked[mode], FIRST[mode]));
}

export function wanted(single) {
  const mode = modeOf(single);
  if (asked[mode]) return asked[mode];
  try {
    const n = Number(pref(KEYS[mode]));
    if (WIDTHS[mode].includes(n)) return n;
  } catch {
    // storage is off (a private window): the page's own choice, if any
  }
  return v.wide[mode] ?? FIRST[mode];
}

export function keep(single, step) {
  const mode = modeOf(single);
  delete asked[mode];
  setZoom(zoomText(step, FIRST[mode]));
  v.wide[mode] = step;
  try {
    setPref(KEYS[mode], String(step));
  } catch {
    // storage is off or full: the choice lasts until the page is closed
  }
}
