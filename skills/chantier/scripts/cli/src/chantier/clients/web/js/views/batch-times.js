// What the Timeline, the Gantt and the time cards draw now: the live batch's description, or a closed
// batch's, built from its record and the `batch.times` answer. The answer is asked when one of the
// three tabs of a closed batch opens and kept for the page load; one that failed is forgotten once
// the tab is left, so its next opening asks again.
import { batchTimes } from '../core/api.js';
import { update } from '../core/store.js';
import { closedDraw, liveDraw } from '../model/batch-draw.js';
import { shownRecord } from '../model/history.js';
import { language } from '../model/words.js';

const asked = new Map(); // `<project>/<batch>` -> { answer, failed }
let last = null; // the last closed description, with what it was built from

const keyOf = (state, batch) => `${state.project}/${batch}`;

// The state of the answer for the closed batch shown (asked on the first call); null for a live batch.
export function timesState(state) {
  const rec = shownRecord(state.data, state.batchId);
  if (!rec) return null;
  const key = keyOf(state, rec.batch);
  if (!asked.has(key)) {
    const entry = { answer: null, failed: false };
    asked.set(key, entry);
    batchTimes(state.project, rec.batch).then(
      ({ data }) => {
        entry.answer = data;
        update({});
      },
      () => {
        entry.failed = true;
        update({});
      },
    );
  }
  return asked.get(key);
}

// The description to draw, or null while the closed batch's answer has not come (or failed).
export function drawNow(state) {
  const rec = shownRecord(state.data, state.batchId);
  if (!rec) return state.data?.batch ? liveDraw(state) : null;
  const entry = timesState(state);
  if (!entry?.answer) return null;
  const same = last?.rec === rec && last.answer === entry.answer && last.lang === language();
  if (!same)
    last = { rec, answer: entry.answer, lang: language(), draw: closedDraw(rec, entry.answer) };
  return last.draw;
}

// A request that failed is forgotten once its tab is left.
export function forgetFailed(state) {
  const rec = shownRecord(state.data, state.batchId);
  const here =
    rec && ['timeline', 'gantt', 'cards'].includes(state.batchTab) ? keyOf(state, rec.batch) : null;
  for (const [key, entry] of asked) if (entry.failed && key !== here) asked.delete(key);
}
