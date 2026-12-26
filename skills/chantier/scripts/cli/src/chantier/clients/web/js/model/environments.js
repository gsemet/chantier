// The rows of the Configuration page's "Environments" and the list a save asks for: a row holds
// what is typed, the list what the surface root's file holds.

// `was` is the name in the file, null for an added row; `kept` its tags there, one may hold a comma.
export const rowsOf = (list) =>
  (list ?? []).map((held, i) => ({
    id: `e${i}`,
    was: held.name,
    name: held.name,
    tags: (held.tags ?? []).join(', '),
    kept: held.tags ?? [],
    slots: String(held.slots),
    about: held.about ?? '',
    main: held.main ?? false,
  }));

export const blankRow = (id) => ({
  id,
  was: null,
  name: '',
  tags: '',
  kept: [],
  slots: '',
  about: '',
  main: false,
});

// A row as the file's entry, what is empty left out; slots that are not digits stay text, for the
// board's checks to say so.
function entry(row) {
  const typed = row.tags
    .split(',')
    .map((word) => word.trim())
    .filter(Boolean);
  // an untouched field gives the file's own tags back
  const tags = row.tags === row.kept.join(', ') ? row.kept : typed;
  const slots = row.slots.trim();
  const held = {
    name: row.name.trim(),
    tags,
    slots: /^\d+$/.test(slots) ? Number(slots) : slots,
    about: row.about.trim(),
    main: row.main,
  };
  const empty = (value) => value === '' || value === false || value.length === 0;
  return Object.fromEntries(Object.entries(held).filter(([, value]) => !empty(value)));
}

// An added row with nothing in it is not yet a machine: it is not sent. A row of the file emptied
// is, for the board to refuse: only "Remove" takes a machine away.
export const filled = (rows) =>
  rows.filter((row) => row.was !== null || Object.keys(entry(row)).length);

// The list a save asks for, null to remove the key.
export function listValue(rows) {
  const list = filled(rows).map(entry);
  return list.length ? list : null;
}

// One machine runs the Board at most: setting the mark takes it off the others.
export const marked = (rows, id, on) =>
  rows.map((row) => ({ ...row, main: row.id === id ? on : row.main && !on }));

const FIELDS = ['name', 'tags', 'slots', 'about', 'main'];
const differs = (a, b) => FIELDS.some((field) => a[field] !== b[field]);
const named = (rows, name) =>
  rows.find((row) => name !== null && row.was?.toLowerCase() === name.toLowerCase());
let orphans = 0;

// Their row with each field the user changed set again.
function retyped(theirs, old, own) {
  const typed = FIELDS.filter((field) => own[field] !== old[field]).map((f) => [f, own[f]]);
  const kept = own.tags === old.tags ? theirs.kept : own.kept;
  return { ...theirs, ...Object.fromEntries(typed), kept };
}

// Their list with the user's changes: what the user removed is left out, unless the other writer
// changed it.
function theirsWith(before, mine, after) {
  return after.flatMap((theirs) => {
    const old = named(before, theirs.was);
    const own = named(mine, theirs.was);
    if (own) return [retyped(theirs, old, own)];
    return old && !differs(old, theirs) ? [] : [theirs];
  });
}

// What the user added, and what they edited of a machine that is no longer there.
function added(before, mine, after) {
  return mine.flatMap((own) => {
    if (own.was === null) return [own];
    const old = named(before, own.was);
    if (named(after, own.was) || !differs(old, own)) return [];
    return [{ ...own, was: null, main: own.main && !old.main }];
  });
}

// The rows once the list made from `sent` is written: the file holds each under the name sent.
export function filed(rows, sent) {
  const names = new Map(filled(sent).map((row) => [row.id, row.name.trim()]));
  return rows.map((row) => (names.has(row.id) ? { ...row, was: names.get(row.id) } : row));
}

// The rows `mine`, typed over the list `before`, put on the list `list` the file holds now; a mark
// the user set stays the only one. A machine keeps the id its row has on the page, so what is done
// to the row before the next draw still finds it.
export function merged(before, mine, list) {
  const after = list.map((row) => ({ ...row, id: named(mine, row.was)?.id ?? `o${++orphans}` }));
  const out = [...theirsWith(before, mine, after), ...added(before, mine, after)];
  const set = mine.find((own) => own.main && !named(before, own.was)?.main);
  if (!set) return out;
  const row = named(out, set.was) ?? out.find((r) => r.name === set.name);
  return row ? marked(out, row.id, true) : out;
}

// Whether the machine must log in again: names are compared without regard to case.
export function renamed(row) {
  const name = row.name.trim();
  return row.was !== null && name !== '' && name.toLowerCase() !== row.was.toLowerCase();
}
