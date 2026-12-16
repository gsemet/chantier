// What Triage shows, worked out from the record. Pure: no DOM, no fetch. A column is a folder of the
// backlog (`inbox`, `P1`..`P4`, `3-ready`, the record's own names); a group is the post-its of one
// column that carry the same group name; a label filter keeps the post-its that carry any label.
import { isSpecified, stageOf, tally } from './grill.js';
import { crsAwaitingUser } from './semantics.js';

export const READY = '3-ready';
export const LANES = ['P1', 'P2', 'P3', 'P4'];
export const COLUMNS = ['inbox', ...LANES, READY];
// The last column's top half, "Current batch": a drop target, not a folder. Dropping a CR there marks it.
export const RUNNING = 'running-batch';
export const TARGETS = [...COLUMNS, RUNNING];

// The colour dot of each column (a token).
export const DOTS = {
  inbox: 'var(--grey)',
  backlog: 'var(--brown)',
  [READY]: 'var(--violet)',
};

const LABEL_COLORS = 6;

export const itemsIn = (backlog, column) => backlog?.[column] ?? [];

// The column an item is in, or null: its folder's, marked for the open batch or not.
export const columnOf = (backlog, slug) =>
  COLUMNS.find((c) => itemsIn(backlog, c).some((i) => i.item === slug)) ?? null;

// The CRs marked for the open batch (the inbox and the priority rows), whatever the label filter:
// the lane counts them, it does not draw them.
export const runningItems = (backlog) =>
  COLUMNS.filter((c) => c !== READY).flatMap((c) =>
    itemsIn(backlog, c).filter((i) => i.running_batch),
  );

export const allItems = (backlog) => COLUMNS.flatMap((c) => itemsIn(backlog, c));

export const findItem = (backlog, slug) => allItems(backlog).find((i) => i.item === slug) ?? null;

// The items that carry a group name.
export const membersOf = (backlog, name) => allItems(backlog).filter((i) => i.group === name);

// The labels of the whole project, sorted: a label's colour is its place in this list.
export const labelsOf = (backlog) =>
  [...new Set(allItems(backlog).flatMap((i) => i.labels ?? []))].sort();

export const labelColor = (all, label) => Math.max(0, all.indexOf(label)) % LABEL_COLORS;

// Whether an item shows under a filter: no filter shows everything.
export const passes = (item, filter) =>
  !filter.length || (item.labels ?? []).some((l) => filter.includes(l));

// The items of a column that pass the filter; a marked CR stays in its own column.
export const shownIn = (backlog, column, filter) =>
  itemsIn(backlog, column).filter((i) => passes(i, filter));

// Whether dropping `slug` on `to` writes anything: the one rule of a post-it's drop (move.js) and of a
// group's (groups.js). A marked CR on "Current batch" again, or an unmarked one on its own column,
// writes nothing; a marked CR on its own column is sent (the server clears the mark).
export function dropWrites(backlog, slug, to) {
  const marked = Boolean(findItem(backlog, slug)?.running_batch);
  if (to === RUNNING) return !marked;
  return columnOf(backlog, slug) !== to || marked;
}

// The CRs of the open batch in `1-pending`: the only ones "Current batch" draws.
export const pendingCrs = (batch) => (batch?.crs ?? []).filter((c) => c.stage === '1-pending');

// The four statistics of "Current batch": in development (`2-actives`), finished (`3-done`: merged
// and done), blocked (state `blocked`), waiting for the user (`crsAwaitingUser`). They overlap: a
// blocked CR is also in `2-actives`. `held` is how many CRs the batch's three folders hold.
export function batchStats(batch) {
  const rows = batch?.crs ?? [];
  const at = (stage) => rows.filter((c) => c.stage === stage).length;
  return {
    dev: at('2-actives'),
    done: at('3-done'),
    blocked: rows.filter((c) => c.state === 'blocked').length,
    waits: crsAwaitingUser(batch).length,
    held: at('1-pending') + at('2-actives') + at('3-done'),
  };
}

// The open batch, paused or running: none with no batch or once it is closed.
export const openBatch = (batch) => (batch && batch.state !== 'closed' ? batch : null);

// The groups of a list of items, in the order they first appear, and the items with no group.
export function groupsIn(items) {
  const byName = new Map();
  const loose = [];
  for (const item of items) {
    if (!item.group) loose.push(item);
    else byName.set(item.group, [...(byName.get(item.group) ?? []), item]);
  }
  return { groups: [...byName].map(([name, members]) => ({ name, members })), loose };
}

// Every group name of the project (the default name of a new one counts them).
export const groupNames = (backlog) =>
  new Set(allItems(backlog).flatMap((i) => (i.group ? [i.group] : [])));

// The counts by grill state of a list of items, for a column's header.
export const stateCounts = (items) => tally(items);

// "N specified, M automatable": the foot of 3-ready.
export function readyCounts(items) {
  const auto = items.filter((i) => !isSpecified(i) || stageOf(i) === 'auto').length;
  return { total: items.length, auto, specified: items.length - auto };
}

const sameList = (a, b) => a.length === b.length && a.every((slug, i) => slug === b[i]);

// The next-batch indicator, from the marker the user wrote and the CRs now in 3-ready:
// declared (the marker's list is 3-ready's), changed (it differs, one of its CRs is still there),
// preparing (no marker, or none of its CRs is in 3-ready any more: a batch took them).
export function indicator(marker, ready) {
  const slugs = ready.map((i) => i.item).sort();
  const base = { n: slugs.length, at: marker?.declared_at ?? null };
  if (!marker) return { kind: 'preparing', ...base };
  const listed = [...(marker.crs ?? [])].sort();
  if (sameList(listed, slugs)) return { kind: 'declared', ...base, n: listed.length };
  return { kind: listed.some((s) => slugs.includes(s)) ? 'changed' : 'preparing', ...base };
}

// The slugs the journal names since the last rescan: their post-it carries the "modified" mark.
export const modifiedSlugs = (entries) => new Set((entries ?? []).flatMap((e) => e.items ?? []));
