// Where the batch graph rests (`views/batch-graph-view.js`). Pure: the view measures and gives the
// numbers. The one target is the middle of the In progress band, full or empty; only the element
// that scrolls (the view's box, or the page) differs.
import { vstate } from './semantics.js';

// What the centring follows: each CR and its state. A cost, an age or a round is not in it, so a live
// update that changes none of the states moves nothing.
export const signature = (rows) => rows.map((c) => `${c.cr}:${vstate(c)}`).join('|');

// The scroll that puts `y` at the middle of a box `height` high over `content` of height: it stops
// at the two ends, so no blank space is added to reach an exact middle.
export const scrollFor = (y, height, content) =>
  Math.round(Math.min(Math.max(y - height / 2, 0), Math.max(content - height, 0)));

// The scroll that puts `mid` (a client y: the middle of the In progress band) at the middle of what is
// visible, between the client y `top` and `bottom` (under the column heads, or between the page's
// sticky bar and its bottom bar), for a scroller now at `scrollTop` that can go as far as `max`.
export const centreFor = ({ mid, top, bottom, scrollTop, max }) =>
  scrollFor(scrollTop + mid - top, bottom - top, Math.max(max, 0) + (bottom - top));

// The scroll nearest to `want`, from 0 to `max`, at which the line under the column heads crosses no
// card: `spans` holds, for each card, the scrolls `[from, to]` between which the line is inside it.
// With no such place, `want`.
export function clearScroll(want, spans, max) {
  const free = (at) => spans.every(([from, to]) => at <= from - 1 || at >= to + 1);
  const places = [
    want,
    ...spans.flatMap(([from, to]) => [Math.floor(from - 1), Math.ceil(to + 1)]),
  ];
  const found = places
    .filter((at) => at >= 0 && at <= Math.max(max, 0) && free(at))
    .sort((a, b) => Math.abs(a - want) - Math.abs(b - want));
  return found[0] ?? want;
}

// A sideways drag drifts a few pixels vertically: only a real vertical move by the user, of at least
// this many pixels, stops the following.
export const MOVE_PX = 8;
export const stopsFollowing = ({ moved, theirs, following, closed }) =>
  Boolean(following && theirs && !closed && moved >= MOVE_PX);
