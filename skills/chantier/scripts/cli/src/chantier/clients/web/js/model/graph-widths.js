// The widths of the Batch graph's columns (`views/batch-graph-view.js`): pure, so a probe can run them.

export const NARROW = 124;

// The columns' widths in pixels, from the picture: several projects, one project. The first of the
// "FIRST" is the width a page opens at.
export const WIDTHS = { many: [124, 180, 260, 400, 540], one: [280, 400, 540, 720, 960] };
export const FIRST = { many: 400, one: 720 };
export const KEYS = { many: 'batchGraphWidthMany', one: 'batchGraphWidthOne' };
export const modeOf = (single) => (single ? 'one' : 'many');

// The steps a box leaves: with one project a column is never wider than its box, so two steps that
// would draw the same width are one (the largest keeps its name, so a wider box shows it again).
// `box` is the box's width, none before it is laid out.
export function ladderOf(single, box = 0) {
  const cap = box > 0 ? Math.floor(box) : Infinity;
  const out = [];
  for (const step of WIDTHS[modeOf(single)]) {
    const px = single ? Math.min(step, cap) : step;
    if (out.at(-1)?.px === px) out[out.length - 1] = { px, step };
    else out.push({ px, step });
  }
  return out;
}

// The place of the width a page wants in the ladder: the first entry that is at least as wide.
export function indexIn(ladder, wanted) {
  const i = ladder.findIndex((e) => e.step >= wanted);
  return i < 0 ? ladder.length - 1 : i;
}

// The step one press of `way` (+1 wider, -1 narrower) leads to, or null at the end of the ladder.
export function stepFrom(ladder, wanted, way) {
  const next = ladder[indexIn(ladder, wanted) + way];
  return next ? next.step : null;
}
