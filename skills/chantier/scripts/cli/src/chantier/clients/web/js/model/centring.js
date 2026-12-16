// Where a column of the Batches page rests. Pure: the page measures the bands and gives the numbers.
// A band is `{ top, bottom }` in the column's content (the pixels from the top of what scrolls), or
// `null` when the batch has no CR in it.
import { vstate } from './semantics.js';

// What the centring follows: each CR and its state. A cost, an age or a round is not in it, so a live
// update that changes none of the states moves nothing.
export const signature = (rows) => rows.map((c) => `${c.cr}:${vstate(c)}`).join('|');

// The point of the content that goes to the middle of the box:
//   CRs in progress          the middle of the In progress band
//   finished and queued CRs  the boundary between them
//   finished CRs only        the bottom of the last finished CR
//   queued CRs only          the top of the first queued CR
// `finished` and `coming` are the extent of their CRs' cards, not of their headings.
export function targetOf({ finished = null, progress = null, coming = null }) {
  if (progress) return (progress.top + progress.bottom) / 2;
  if (finished && coming) return (finished.bottom + coming.top) / 2;
  if (finished) return finished.bottom;
  if (coming) return coming.top;
  return null;
}

// The scroll that puts `y` at the middle of a box `height` high over `content` of height: it stops
// at the two ends, so no blank space is added to reach an exact middle.
export const scrollFor = (y, height, content) =>
  Math.round(Math.min(Math.max(y - height / 2, 0), Math.max(content - height, 0)));
