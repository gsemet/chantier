// The Batch DAG's routes and ports, pure (see `dag-layout.js`).
import { isMet } from './semantics.js';

const HEAD = 6; // the arrowhead's tail sits this high above the tip: the curve ends under it

const curve = (a, b) => {
  const m = (a[1] + b[1]) / 2;
  return [a, [a[0], m], [b[0], m], b];
};
const line = (a, b) => [
  a,
  [a[0] + (b[0] - a[0]) / 3, a[1] + (b[1] - a[1]) / 3],
  [a[0] + ((b[0] - a[0]) * 2) / 3, a[1] + ((b[1] - a[1]) * 2) / 3],
  b,
];

// The smooth route through the waypoints: a curve in the room between two layers, a straight run
// through a dummy's slot (so the route is as far from the cards beside it as the slot allows).
const route = (points) =>
  points.slice(1).map((p, k) => {
    const q = points[k];
    return p.straight ? line(q, p) : curve(q, p);
  });

const num = (v) => Math.round(v * 100) / 100;
const dOf = (curves) =>
  `M${num(curves[0][0][0])},${num(curves[0][0][1])}${curves
    .map(
      ([, c1, c2, p]) =>
        ` C${num(c1[0])},${num(c1[1])} ${num(c2[0])},${num(c2[1])} ${num(p[0])},${num(p[1])}`,
    )
    .join('')}`;

// The ports: a card's several edges on one side are spread along it, ordered by the x of the next
// stop of each route (a dummy slot or the CR at the other end), then by the other end's id, so
// siblings never cross at their start.
export function ports(pairs, cards, side, hop) {
  const [mine, other] = side === 'out' ? [0, 1] : [1, 0];
  const by = new Map();
  for (const pair of pairs) {
    if (!by.has(pair[mine])) by.set(pair[mine], []);
    by.get(pair[mine]).push(pair);
  }
  const at = new Map();
  for (const [id, list] of by) {
    list.sort((p, q) => hop(p) - hop(q) || (p[other] < q[other] ? -1 : 1));
    list.forEach((pair, k) => {
      const c = cards[id];
      at.set(`${pair[0]}\n${pair[1]}`, c.x + (c.w * (k + 1)) / (list.length + 1));
    });
  }
  return at;
}

// The x of a route's neighbour at `k` in its chain (a negative `k` counts from the end).
const hopOf = (chains, cards, shift, size) => {
  const chainOf = new Map(chains.map((r) => [`${r.a}\n${r.b}`, r.chain]));
  return (k) => (pair) => {
    const ch = chainOf.get(`${pair[0]}\n${pair[1]}`);
    const n = ch[k < 0 ? ch.length + k : k];
    return n.dummy ? n.x + shift : cards[n.id].x + size.w / 2;
  };
};

// The route of one edge: from its port under the waited CR, through the slots, to the head.
function routeOf({ a, b, chain }, ends, cards, ctx) {
  const { shift, size, byId } = ctx;
  const key = `${a}\n${b}`;
  const A = cards[a];
  const B = cards[b];
  const start = [ends.out.get(key), A.y + A.h];
  const tip = [ends.into.get(key), B.y - 1];
  const mids = chain
    .slice(1, -1)
    .flatMap((d) => [
      [d.x + shift, d.y],
      Object.assign([d.x + shift, d.y + size.h], { straight: true }),
    ]);
  // the first point of a dummy's pair is where the curve meets the straight run (it is a curve end)
  const curves = route([start, ...mids, [tip[0], tip[1] - HEAD]]);
  return {
    from: a,
    to: b,
    met: isMet(byId.get(a)),
    d: dOf(curves),
    curves,
    ring: { x: start[0], y: start[1] + 1 },
    head: { x: tip[0], y: tip[1] },
  };
}

// Every edge's route, the ports spread along the sides.
export function routesOf(chains, pairs, cards, ctx) {
  const hop = hopOf(chains, cards, ctx.shift, ctx.size);
  const ends = {
    out: ports(pairs, cards, 'out', hop(1)),
    into: ports(pairs, cards, 'in', hop(-2)),
  };
  return chains.map((r) => routeOf(r, ends, cards, ctx));
}
