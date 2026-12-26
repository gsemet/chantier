// The Configuration page's changes: held until Save, each judged by a dry run of the whole set
// first. Two files are written: the project's, then (its keys alone) the surface root's, each with
// its own hash. The surface's `environments` are one change, the whole list; the page's rows of it
// are held apart, so a refused list stays as typed and is not saved.

import { changeConfig, readConfig } from '../api/config.js';
import { flat, listOf, mine } from '../model/choices.js';
import { filed, filled, listValue, merged, rowsOf } from '../model/environments.js';
import { t } from '../model/words.js';

export const draft = {};
export const ENVIRONMENTS = 'environments';

export function reset(project) {
  Object.assign(draft, {
    project,
    base: null, // the view on disk
    shown: null, // the view with the project's pending changes
    pending: [],
    surface: [], // the pending changes of the surface root's file
    surfaceView: null,
    rows: null, // the environments as the page's rows, null while they are the file's
    sent: null, // the rows the last list sent to the board was made from
    refused: null, // the refused list's lines by row id, null while it is not refused
    lines: [], // a refusal
    saved: [], // what the last save said
    failed: false,
  });
}

export const shownView = () =>
  draft.surface.length ? { ...draft.shown, surface: draft.surfaceView } : draft.shown;

export const rows = () => draft.rows ?? rowsOf(draft.base.surface?.environments);
export function editRows(edit) {
  draft.rows = edit(rows());
}
const forgetRows = () => Object.assign(draft, { rows: null, refused: null });

const isMachines = (change) => change.key === ENVIRONMENTS;
const isSurface = (change) => change.key.startsWith('surface.') || isMachines(change);
const same = (a, b) => a.host === b.host && a.role === b.role && a.key === b.key;
const equal = (a, b) => flat(a).join('\n') === flat(b).join('\n');

function unchangedSurface(base, { key, value }) {
  if (key === ENVIRONMENTS) {
    const held = listValue(rowsOf(base.surface.environments));
    return JSON.stringify(value) === JSON.stringify(held);
  }
  const held = base.surface[key.split('.')[1]];
  if (value === null) return held.value == null;
  return String(held.value ?? held.effective) === String(value);
}

function unchangedLimit(base, { key, value }) {
  const own = mine(base.limits[key]);
  if (value === null) return own == null;
  return Number(own ?? base.limits[key].effective) === value;
}

// A change that would leave the file as it is on disk.
function unchanged(base, change) {
  if (isSurface(change)) return unchangedSurface(base, change);
  if (!change.host) return unchangedLimit(base, change);
  const { key, value } = change;
  const row = base.hosts[change.host].roles.find((r) => r.role === change.role);
  const own = mine(row[key]);
  if (value === null) return own == null;
  if (key === 'model' || key === 'escalation') return equal(listOf(row, key), value);
  return own === value;
}

// One request at a time, each computed from the view the one before left.
let queue = Promise.resolve();
const enqueue = (work) => {
  const run = queue.then(work);
  queue = run.catch(() => {});
  return run;
};

export async function load() {
  const { project } = draft;
  try {
    const view = await readConfig(project);
    if (draft.project !== project) return;
    draft.base = view;
    draft.shown = view;
    draft.failed = false;
  } catch {
    draft.failed = true;
  }
}

// The surface's file moved while its pending changes are held: rows typed over the old list are put
// on the new one, so a Save never writes over another writer's machines unseen.
function rebase(before, after) {
  if (!draft.rows || JSON.stringify(before) === JSON.stringify(after)) return;
  draft.refused = null;
  if (!before || !after) {
    // the file's list cannot be shown: there is nothing left to put the rows on
    forgetRows();
    draft.surface = draft.surface.filter((h) => !isMachines(h));
    return;
  }
  draft.rows = merged(rowsOf(before), draft.rows, rowsOf(after));
  const value = listValue(draft.rows);
  draft.surface = draft.surface.map((h) => (isMachines(h) ? { ...h, value } : h));
}

// The surface's file moved. `hold`: its pending changes stay, the rows put on the new list. Else
// they were written (`written`: the list sent) or are dropped, and the rows with them, unless
// something was done to them while the board answered: that stays, put on the new list too.
function surfaceMoved(before, after, hold, written) {
  if (!hold) {
    draft.surface = [];
    if (draft.rows === draft.sent) return forgetRows();
  }
  if (written && draft.rows) draft.rows = filed(draft.rows, draft.sent);
  rebase(written ?? before, after);
}

// After a write or a stale file: the pending changes of a file that did not move stay. `hold` (a
// save of both files) keeps the surface's even when its file moved: nothing is dropped unsaid.
async function reload({ hold = false, written } = {}) {
  const old = draft.base;
  const view = await readConfig(draft.project);
  draft.base = view;
  if (view.sha256 !== old.sha256 || !draft.pending.length) {
    draft.pending = [];
    draft.shown = view;
  }
  if (view.surface?.sha256 === old.surface?.sha256) return;
  surfaceMoved(old.surface?.environments, view.surface?.environments, hold, written);
}

const refusalOf = (res) => res.data?.error ?? `the board answered ${res.status}`;
// A stale file is the server's marked refusal; any other refusal (problem lines) is not.
const isStale = (res) => !res.ok && res.status === 409 && res.data?.stale === true;
const accepted = (res) => res.ok && res.data?.ok;

function keep(surface, list, view) {
  if (surface) {
    draft.surface = list;
    draft.surfaceView = view?.surface ?? null;
  } else {
    draft.pending = list;
    draft.shown = view ? { ...view, sha256: draft.base.sha256 } : draft.base;
  }
}

// `sha`: the hash of the file the changes were judged on.
const send = (
  surface,
  changes,
  dry,
  sha = surface ? draft.base.surface.sha256 : draft.base.sha256,
) => changeConfig(draft.project, changes, sha, dry);

// Whether the changes are now held, or the file holds them already.
async function judgeFile(surface, changes) {
  const held = surface ? draft.surface : draft.pending;
  const machines = changes.some(isMachines);
  const sent = machines ? filled(rows()) : []; // a refusal names its entry by its place
  if (machines) {
    draft.refused = null;
    draft.sent = rows();
  }
  const next = [
    ...held.filter((h) => !changes.some((c) => same(c, h))),
    ...changes.filter((c) => !unchanged(draft.base, c)),
  ];
  if (!next.length) {
    keep(surface, [], null);
    draft.lines = [];
    return true;
  }
  const res = await send(surface, next, true);
  if (accepted(res)) {
    keep(surface, next, res.data.view);
    draft.lines = [];
    return true;
  }
  draft.lines = [refusalOf(res)];
  if (isStale(res)) {
    keep(surface, [], null);
    await reload();
  } else if (machines) {
    // the list accepted before must not be written behind the rows now shown; a failure no row
    // is about (the board down, say) leaves Save to ask again
    const found = byRow(res.data?.rows, sent);
    draft.refused = Object.keys(found).length ? found : null;
    keep(
      surface,
      held.filter((h) => !isMachines(h)),
      { surface: draft.surfaceView },
    );
  }
  return false;
}

function byRow(found, sent) {
  const out = {};
  for (const { row, text } of found ?? []) {
    const id = sent[row]?.id;
    if (id) out[id] = [...(out[id] ?? []), text];
  }
  return out;
}

// `ask(view)` gives the changes, computed from the view shown when its turn comes.
export const judge = (ask) =>
  enqueue(async () => {
    const changes = ask(shownView());
    if (!changes.length) return;
    draft.saved = [];
    const own = changes.filter((c) => !isSurface(c));
    const surface = changes.filter(isSurface);
    if (own.length) await judgeFile(false, own);
    if (surface.length) await judgeFile(true, surface);
  });

// `hold`: a save of both files, where a stale surface file keeps its changes pending.
async function write(surface, { sha, hold = false } = {}) {
  const sent = surface ? draft.surface : draft.pending;
  const res = await send(surface, sent, false, sha);
  if (accepted(res)) {
    draft.saved.push(...res.data.lines);
    const list = sent.find(isMachines);
    keep(surface, [], null);
    await reload({ hold: hold && !surface, written: list && (list.value ?? []) });
    return true;
  }
  draft.lines.push(refusalOf(res));
  if (isStale(res)) {
    if (!(surface && hold)) keep(surface, [], null);
    await reload({ hold });
  }
  return false;
}

// The project's file, then the surface's, sent with the hash its changes were judged on: the server
// says when that file moved. What is not written stays pending, judged again on a moved file.
async function saveBoth() {
  const sha = draft.base.surface.sha256;
  const own = await write(false, { hold: true });
  if (own && (await write(true, { sha, hold: true }))) return;
  if (own) draft.saved.push(t('config.saved_project'));
  if (draft.base.surface?.sha256 === sha) return;
  // the project's refusal stopped the save before the surface's was sent: ask it, to say it moved too
  if (!own && draft.surface.length) {
    const res = await send(true, draft.surface, true, sha);
    if (!accepted(res)) draft.lines.push(refusalOf(res));
  }
  const said = draft.lines;
  const shown = draft.surface.map((h) => (isMachines(h) ? { ...h, value: listValue(rows()) } : h));
  await judgeFile(true, shown);
  draft.lines = [...said, ...draft.lines];
}

// The list as the rows have it when no judged change holds it: a redraw can swallow a field's
// change before it is told, and a dry run can fail; null when the rows are held or the file's.
export function unheld() {
  if (!draft.rows) return null;
  const held = draft.surface.find(isMachines);
  const value = listValue(draft.rows);
  const before = held ? held.value : listValue(rowsOf(draft.base.surface.environments));
  if (JSON.stringify(value) === JSON.stringify(before)) return null;
  return { key: ENVIRONMENTS, value };
}

// Save writes the rows as shown, judged first where they are not yet held.
async function catchUp() {
  const change = unheld();
  if (change) return judgeFile(true, [change]);
  draft.sent = draft.rows;
  return true;
}

export const save = () =>
  enqueue(async () => {
    draft.lines = [];
    draft.saved = [];
    if (!(await catchUp()) || draft.refused) return;
    if (draft.pending.length && draft.surface.length) await saveBoth();
    else if (draft.pending.length) await write(false);
    else if (draft.surface.length) await write(true);
  });

export const cancel = () =>
  enqueue(async () => {
    draft.pending = [];
    draft.surface = [];
    draft.lines = [];
    draft.saved = [];
    forgetRows();
    await reload();
  });
