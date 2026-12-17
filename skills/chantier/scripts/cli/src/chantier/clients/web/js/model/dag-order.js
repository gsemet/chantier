// The Batch DAG's order and placement of the nodes of the layers, pure (see `dag-layout.js`).

// The nodes of the layers: the real CRs in record order, then the dummies, with their links. A link
// goes down one layer only; an edge that does not point down (a cycle, or two CRs of one layer) has
// no chain and is only routed.
export function build(connected, pairs, layer) {
  const nodes = new Map(
    connected.map((c, i) => [
      c.cr,
      { id: c.cr, dummy: false, l: layer.get(c.cr), rank: i, ins: [], outs: [] },
    ]),
  );
  const count = layer.size ? Math.max(...layer.values()) + 1 : 0;
  const L = Array.from({ length: count }, () => []);
  for (const n of nodes.values()) L[n.l].push(n);
  const chains = pairs.map(([a, b]) => {
    const A = nodes.get(a);
    const B = nodes.get(b);
    const chain = [A];
    if (A.l < B.l) {
      for (let l = A.l + 1; l < B.l; l++) {
        const d = { id: `${a}>${b}@${l}`, dummy: true, l, rank: 1e6, ins: [], outs: [] };
        L[l].push(d);
        chain.push(d);
      }
    }
    chain.push(B);
    if (A.l < B.l)
      for (let k = 1; k < chain.length; k++) {
        chain[k - 1].outs.push(chain[k]);
        chain[k].ins.push(chain[k - 1]);
      }
    return { a, b, chain };
  });
  return { L, chains, nodes };
}

// The pairs of links of one gap, as their two ends' order, that cross.
function inversions(links) {
  let total = 0;
  for (const [p, a] of links.entries())
    for (const b of links.slice(p + 1)) if ((a[0] - b[0]) * (a[1] - b[1]) < 0) total++;
  return total;
}

// The crossings between two neighbouring layers, by the order of their nodes.
export function crossings(L) {
  let total = 0;
  for (const layer of L.slice(0, -1))
    total += inversions(layer.flatMap((n) => n.outs.map((m) => [n.o, m.o])));
  return total;
}

const number = (list) => {
  for (const [j, n] of list.entries()) n.o = j;
};
const mean = (n, k) => (n[k].length ? n[k].reduce((s, x) => s + x.o, 0) / n[k].length : n.o);

// One sweep: each layer sorted by the mean place of its neighbours above, then of those below.
function sweep(L) {
  const sorted = (i, k) => {
    L[i].sort((p, q) => mean(p, k) - mean(q, k) || p.o - q.o);
    number(L[i]);
  };
  for (let i = 1; i < L.length; i++) sorted(i, 'ins');
  for (let i = L.length - 2; i >= 0; i--) sorted(i, 'outs');
}

// The order of each layer: record order, then barycentre sweeps down and up; the best seen is kept.
export function order(L, sweeps) {
  for (const layer of L) {
    layer.sort((p, q) => p.rank - q.rank);
    number(layer);
  }
  let best = L.map((l) => [...l]);
  let low = crossings(L);
  for (let it = 0; it < sweeps && low > 0; it++) {
    sweep(L);
    const now = crossings(L);
    if (now < low) {
      low = now;
      best = L.map((l) => [...l]);
    }
  }
  for (const [i, layer] of best.entries()) {
    L[i] = layer;
    number(layer);
  }
}

// Push a layer's nodes to their wanted x, left to right, then back right to left, then again left
// to right, the least room between two kept.
function pack(l, wanted, room) {
  let prev = -Infinity;
  for (const [j, n] of l.entries()) {
    n.x = Math.max(wanted[j], j ? prev + room(l, j) : -Infinity);
    prev = n.x;
  }
  let next = Infinity;
  for (let j = l.length - 1; j >= 0; j--) {
    if (j < l.length - 1) l[j].x = Math.min(l[j].x, next - room(l, j + 1));
    next = l[j].x;
  }
  prev = -Infinity;
  for (const [j, n] of l.entries()) {
    n.x = Math.max(n.x, j ? prev + room(l, j) : -Infinity);
    prev = n.x;
  }
}

const want = (n) => {
  const v = [...n.ins, ...n.outs];
  return v.length ? v.reduce((s, m) => s + m.x, 0) / v.length : n.x;
};

// The x of every node (its centre): each tends to the mean centre of its neighbours, in alternating
// passes, the layer's order and the least gap kept.
export function place(L, size) {
  const w = (n) => (n.dummy ? size.dummy : size.w);
  for (const l of L) {
    let x = 0;
    for (const n of l) {
      n.x = x + w(n) / 2;
      x += w(n) + size.gap;
    }
  }
  const room = (l, j) => w(l[j - 1]) / 2 + w(l[j]) / 2 + size.gap;
  const idx = L.map((_, i) => i);
  for (let it = 0; it < size.passes; it++)
    for (const i of it % 2 ? [...idx].reverse() : idx) pack(L[i], L[i].map(want), room);
}
