// Where the arrows of the Batch graph run, beside their column (pure; drawn by
// `views/batch-graph.js`).

const LANE = 10; // the room between two lanes of arrows, at most
const OUT = 8; // the room between the column's edge and its first lane
export const HEAD = 8; // an arrowhead's length and height

// Each arrow's lane: the shortest arrows nearest the column, and two arrows whose spans overlap
// never in the same lane. Returns the lane's index of each arrow, in the order given.
export function lanes(spans) {
  const taken = []; // per lane, the spans it holds
  const out = new Array(spans.length);
  const order = spans
    .map((_s, i) => i)
    .sort((i, j) => spans[i][1] - spans[i][0] - (spans[j][1] - spans[j][0]));
  for (const i of order) {
    const [lo, hi] = spans[i];
    let k = taken.findIndex((held) => held.every(([a, b]) => hi < a || lo > b));
    if (k < 0) k = taken.push([]) - 1;
    taken[k].push(spans[i]);
    out[i] = k;
  }
  return out;
}

// An arrowhead's length, `side` being the room beside the cards: shorter on the narrow columns of a
// narrow page, where the lanes then run past it.
export const headFor = (side) =>
  side >= OUT + HEAD ? HEAD : Math.max(2, Math.min(HEAD, Math.floor(side / 2)));

// Where a lane stands, from the cards' right edge, `side` being the room left there: past the
// arrowhead, at least `floor` apart; on the narrow columns of a narrow page, the lanes share the room
// between the shorter arrowhead and the column's edge, so none leaves its column or crosses a head.
export function laneAt(side, count, floor) {
  if (side >= OUT + HEAD) {
    const step = Math.max(floor, Math.min(LANE, (side - OUT - HEAD) / count));
    return (k) => OUT + HEAD + k * step;
  }
  const far = Math.max(0, side - 1);
  const step = count > 1 ? Math.max(0, far - headFor(side) - 1) / (count - 1) : 0;
  return (k) => far - (count - 1 - k) * step;
}
