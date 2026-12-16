// What the Batch graph's view keeps for the page's life (`views/batch-graph-view.js`): one object, emptied
// at each mount, and the width a page wants (kept in the browser, else for the page's life).
import { pref, setPref } from '../core/store.js';
import { FIRST, KEYS, modeOf, WIDTHS } from '../model/graph-widths.js';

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

export function wanted(single) {
  const mode = modeOf(single);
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
  v.wide[mode] = step;
  try {
    setPref(KEYS[mode], String(step));
  } catch {
    // storage is off or full: the choice lasts until the page is closed
  }
}
