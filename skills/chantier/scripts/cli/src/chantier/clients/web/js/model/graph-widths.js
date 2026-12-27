// The widths of the Batch graph's columns (`views/batch-graph-view.js`): pure, so a probe can run them.

export const NARROW = 124;

// The columns' widths in pixels, from the picture: several projects, one project. The first of the
// "FIRST" is the width a page opens at.
export const WIDTHS = { many: [124, 180, 260, 400, 540], one: [280, 400, 540, 720, 960] };
export const FIRST = { many: 400, one: 720 };
export const KEYS = { many: 'batchGraphWidthMany', one: 'batchGraphWidthOne' };
export const modeOf = (single) => (single ? 'one' : 'many');

// The step "one column fills the box" where no width of the list reaches the box (several projects on a
// narrow page), and what no chosen width means there. It is never kept: choosing it drops the choice.
export const FILL = Infinity;

// The steps a box leaves: with one project, or on a narrow page, a column is never wider than its box,
// so two steps that would draw the same width are one (the largest keeps its name, so a wider box
// shows it again). On a narrow page with several projects the widest step is the box's width.
// `box` is the box's width, none before it is laid out.
export function ladderOf(single, box = 0, narrow = false) {
  const fills = narrow && !single;
  const cap = (single || fills) && box > 0 ? Math.floor(box) : Infinity;
  const out = [];
  for (const step of WIDTHS[modeOf(single)]) {
    const px = Math.min(step, cap);
    if (out.at(-1)?.px === px) out[out.length - 1] = { px, step };
    else out.push({ px, step });
  }
  if (fills && cap < Infinity && out.at(-1).px < cap) out.push({ px: cap, step: FILL });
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
