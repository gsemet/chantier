// The Configuration page's changes: held until Save, each judged by a dry run of the whole set
// first. Two files are written: the project's, then (its keys alone) the surface root's, each with
// its own hash.

import { changeConfig, readConfig } from '../api/config.js';
import { flat, listOf, mine } from '../model/choices.js';
import { t } from '../model/words.js';

export const draft = {};

export function reset(project) {
  Object.assign(draft, {
    project,
    base: null, // the view on disk
    shown: null, // the view with the project's pending changes
    pending: [],
    surface: [], // the pending changes of the surface root's file
    surfaceView: null,
    lines: [], // a refusal
    saved: [], // what the last save said
    failed: false,
  });
}

export const shownView = () =>
  draft.surface.length ? { ...draft.shown, surface: draft.surfaceView } : draft.shown;

const isSurface = (change) => change.key.startsWith('surface.');
const same = (a, b) => a.host === b.host && a.role === b.role && a.key === b.key;
const equal = (a, b) => flat(a).join('\n') === flat(b).join('\n');

function unchangedSurface(base, { key, value }) {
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

// After a write or a stale file: the pending changes of a file that did not move stay.
async function reload() {
  const old = draft.base;
  const view = await readConfig(draft.project);
  draft.base = view;
  if (view.sha256 !== old.sha256 || !draft.pending.length) {
    draft.pending = [];
    draft.shown = view;
  }
  if (view.surface?.sha256 !== old.surface?.sha256) draft.surface = [];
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

const send = (surface, changes, dry) =>
  changeConfig(
    draft.project,
    changes,
    surface ? draft.base.surface.sha256 : draft.base.sha256,
    dry,
  );

async function judgeFile(surface, changes) {
  const held = surface ? draft.surface : draft.pending;
  const next = [
    ...held.filter((h) => !changes.some((c) => same(c, h))),
    ...changes.filter((c) => !unchanged(draft.base, c)),
  ];
  if (!next.length) {
    keep(surface, [], null);
    draft.lines = [];
    return;
  }
  const res = await send(surface, next, true);
  if (accepted(res)) {
    keep(surface, next, res.data.view);
    draft.lines = [];
    return;
  }
  draft.lines = [refusalOf(res)];
  if (isStale(res)) {
    keep(surface, [], null);
    await reload();
  }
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

async function write(surface) {
  const res = await send(surface, surface ? draft.surface : draft.pending, false);
  if (accepted(res)) {
    draft.saved.push(...res.data.lines);
    keep(surface, [], null);
    await reload();
    return true;
  }
  draft.lines.push(refusalOf(res));
  if (isStale(res)) {
    keep(surface, [], null);
    await reload();
  }
  return false;
}

export const save = () =>
  enqueue(async () => {
    draft.lines = [];
    draft.saved = [];
    const own = draft.pending.length > 0;
    if (own && !(await write(false))) return;
    if (draft.surface.length && !(await write(true)) && own) {
      draft.saved.push(t('config.saved_project'));
    }
  });

export const cancel = () =>
  enqueue(async () => {
    draft.pending = [];
    draft.surface = [];
    draft.lines = [];
    draft.saved = [];
    await reload();
  });
