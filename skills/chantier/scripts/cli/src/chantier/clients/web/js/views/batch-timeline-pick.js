// The Timeline's selection: the runs the user keeps lit, as a list of ids. A run is known by its
// batch, its unit and its start (never by its lane's number: lanes can shift during a batch), so a
// live redraw puts the selection back. It lives for the page load and for the batch shown: it is not
// in the address and not saved. `main.js` clears it on Escape, last, while a Timeline is mounted.
import { update } from '../core/store.js';

let batch = null; // the batch the list belongs to
let list = []; // the ids picked, in the order of the gestures
let active = false; // a Timeline is mounted

export const runId = (key, unit, start) => `${key}|${unit}|${start}`;

export const picked = () => list;

export const setActive = (on) => {
  active = on;
};

// Held for one batch: another batch shown starts from nothing.
export function holdFor(key) {
  if (batch !== key) {
    batch = key;
    list = [];
  }
}

// Forget the ids no run of the drawing carries any more.
export function keepOnly(ids) {
  const found = list.filter((id) => ids.has(id));
  if (found.length !== list.length) list = found;
}

// A click on a run: it replaces the selection, or with `add` joins it or leaves it; a click on the
// only run selected clears it.
export function choose(id, add) {
  const had = list.includes(id);
  if (add) list = had ? list.filter((x) => x !== id) : [...list, id];
  else list = had && list.length === 1 ? [] : [id];
}

export const hasPicked = () => active && list.length > 0;

// Clear the selection and draw again (Escape, a click on the background).
export function clearPicked() {
  if (!list.length) return false;
  list = [];
  update({});
  return true;
}
