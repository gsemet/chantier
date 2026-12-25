// What chantier's words mean, in one place. Pure: no DOM, no fetch. Every view reads the meanings
// here and nowhere else (02-answers, "Semantics fixed"). A `batch` is the record's batch, its
// `crs` the rows of the batch; a `c` is one row.
import { t } from './words.js';

const CLOSED = ['merged', 'done', 'cancelled', 'abandoned'];
export const STATE_ORDER = [
  'blocked',
  'handover',
  'working',
  'ready',
  'findings',
  'draft',
  'local',
  'waits',
  'queued',
  'merged',
  'done',
];
export const HEARTBEAT_MARGIN_MIN = 5;
const MINUTE_MS = 60000;

export const isOpen = (c) => Boolean(c) && !CLOSED.includes(c.state);

// An open PR: the CR is open and its PR is not already merged (`pr_merged`: the release PR its
// merge recorded, while the release is still going).
// A CR that ends with no PR (`no_pr`: findings ready, or done) has none, even with one recorded.
export const openPr = (c) => Boolean(c.pr) && !c.pr_merged && !c.no_pr && isOpen(c);
export const isFix = (c) => c.kind === 'fix';
export const isRelease = (c) => c.kind === 'release';
// Outside the order of a stack or a series: a fix of a release that stays, a merged release.
export const isApart = (c) => c.apart ?? isFix(c);
export const crsOf = (batch) => batch?.crs ?? [];
export const byState = (batch, state) => crsOf(batch).filter((c) => c.state === state);

// A handed-back CR shows by the word the record derived: `ready` (ready to merge), `draft` (PR in
// draft; also a record with no word), `local` (ready locally) or `findings` (findings ready: it
// ends with no PR, `no_pr`). A queued CR held by its dependencies shows as "waits"; any other
// keeps its own state.
const READY_STATE = {
  'ready to merge': 'ready',
  'PR in draft': 'draft',
  'ready locally': 'local',
  'findings ready': 'findings',
};
const READY_WORDS = ['ready', 'draft', 'local', 'findings'];
export function vstate(c) {
  if (c.state === 'ready' && c.no_pr) return 'findings';
  if (c.state === 'ready') return READY_STATE[c.readiness] ?? 'draft';
  return c.state === 'queued' && c.waits?.length ? 'waits' : c.state;
}

export const defaultBranch = (batch) => batch?.default_branch || 'main';

// A CR's own round limit, else the batch's `max_rounds`, else none: never a fixed "/3".
export const roundLimit = (c, batch) => c.round_limit || batch?.max_rounds || null;

export function roundText(c, batch) {
  const limit = roundLimit(c, batch);
  return limit ? `${c.round}/${limit}` : String(c.round);
}

// The time a CR counts as merged: `merged_at` when the record has it, else `updated`.
export const mergedAt = (c) => c.merged_at || c.updated || null;

// A CR's place in that order: each release above the CRs it waits for and below the others.
const rankOf = (c) => c.rank ?? c.order ?? 0;

// The stack or the series, bottom first: the open CRs that stand in its order.
export function chain(batch) {
  return crsOf(batch)
    .filter((c) => isOpen(c) && !isApart(c) && !c.no_pr)
    .sort((a, b) => rankOf(a) - rankOf(b));
}

// A CR's open dependencies: the CRs of its `after` that have not ended.
export const openAfter = (c, batch) => {
  const rows = crsOf(batch);
  return (c.after ?? []).map((id) => rows.find((x) => x.cr === id)).filter(isOpen);
};

const lastOpenDependency = (c, batch) => openAfter(c, batch).at(-1) ?? null;

// A CR outside the order says so; in a parallel batch, which has no stack, only a fix does.
const saysOutside = (c, batch) => isApart(c) && (isFix(c) || batch.mode !== 'parallel');

// Where a CR's PR sits: `{ on, text }`, the branch or CR it is based on and the words for it.
export function baseOf(c, batch) {
  const def = defaultBranch(batch);
  if (saysOutside(c, batch)) return { on: def, text: t('base.fix', { branch: def }) };
  const list = chain(batch);
  const place = list.findIndex((x) => x.cr === c.cr);
  const under = place > 0 ? list[place - 1].cr : null;
  if (batch.mode === 'stack' && c.stacked) {
    return under
      ? { on: under, text: t('base.on', { branch: under }) }
      : { on: def, text: t('base.bottom', { branch: def }) };
  }
  if (batch.mode === 'series' && under) return { on: under, text: t('base.series', { cr: under }) };
  const dep = lastOpenDependency(c, batch);
  const base = dep
    ? { on: dep.cr, text: t('base.dependency', { cr: dep.cr }) }
    : { on: def, text: t('base.on', { branch: def }) };
  if (batch.mode === 'stack') base.text += t('base.not_stacked');
  return base;
}

// To review: ready to merge, the word the record derives (the PR is out of draft on the forge and
// everything under it is ready to merge too).
export const toReview = (c) => vstate(c) === 'ready';

// A parallel batch: the order the CRs were handed back, then each release, in the order they were
// added, right after the last CR of the list it waits for (at the front with none).
function byHandBack(open) {
  const when = (c) => c.handed_back_at || c.updated || '';
  const found = open.filter((c) => !isRelease(c)).sort((a, b) => when(a).localeCompare(when(b)));
  for (const r of open.filter(isRelease).sort((a, b) => (a.order ?? 0) - (b.order ?? 0))) {
    const waited = new Set(r.after ?? []);
    const at = found.reduce((n, c, i) => (waited.has(c.cr) ? i + 1 : n), 0);
    found.splice(at, 0, r);
  }
  return found;
}

// The open CRs with a PR, in the order their PRs are merged. A stack or a series: the chain, then
// what stands apart from it.
export function mergeOrder(batch) {
  const open = crsOf(batch).filter(openPr);
  if (batch.mode === 'parallel') return byHandBack(open);
  const apart = (c) => Number(isApart(c));
  return open.sort((a, b) => apart(a) - apart(b) || rankOf(a) - rankOf(b));
}

// The two PR lists, each in the order the page reads it (a stack reads from its top PR).
export function prLists(batch) {
  const all = mergeOrder(batch);
  const read = (list) => (batch.mode === 'stack' ? [...list].reverse() : list);
  return {
    review: read(all.filter((c) => toReview(c))),
    drafts: read(all.filter((c) => !toReview(c))),
  };
}

// A PR's place: its number in the stack ("top" on the highest), or its place in the merge order.
export function placeOf(c, batch, index) {
  if (batch.mode === 'stack' && !isApart(c)) {
    const list = chain(batch);
    const k = list.findIndex((x) => x.cr === c.cr);
    return k < 0 ? null : { n: k + 1, top: k === list.length - 1, kind: 'stack' };
  }
  return { n: index + 1, top: false, kind: 'order' };
}

// Why a PR is not to review yet.
export const draftWhy = (c) => (vstate(c) === 'draft' ? t('pr.draft') : t(`state.${vstate(c)}`));

// The CRs in levels: a CR is one level above the highest of its dependencies in the batch; a
// cycle counts as level 0.
export function levels(rows) {
  const found = new Map(rows.map((c) => [c.cr, c]));
  const level = new Map();
  const walking = new Set();
  const of = (id) => {
    if (level.has(id)) return level.get(id);
    if (walking.has(id)) return 0;
    walking.add(id);
    const deps = (found.get(id)?.after ?? []).filter((d) => found.has(d));
    const value = deps.length ? 1 + Math.max(...deps.map(of)) : 0;
    level.set(id, value);
    return value;
  };
  const cols = [];
  for (const c of rows) {
    const at = of(c.cr);
    cols[at] = [...(cols[at] ?? []), c];
  }
  return cols;
}

// A CR, its dependencies and its dependants: what a hover lights.
export function related(rows, id) {
  const ids = new Set([id]);
  for (const c of rows) {
    if (c.cr === id) for (const d of c.after ?? []) ids.add(d);
    if ((c.after ?? []).includes(id)) ids.add(c.cr);
  }
  return ids;
}

// The arrows of the graph and of the Gantt: `[from, to]` for each declared dependency whose row is
// there (`to` waits for `from`). Only `after`, never the stack base.
// A wait is met when the CR it starts from is merged or done; a cancelled or abandoned CR never
// met it, so its arrow stays plain.
export const isMet = (c) => c.state === 'merged' || c.state === 'done';

export function edges(rows) {
  const found = new Set(rows.map((c) => c.cr));
  return rows.flatMap((c) => (c.after ?? []).filter((d) => found.has(d)).map((d) => [d, c.cr]));
}

// A paused batch that never held a CR: opened empty, waiting for its first `order add`.
export const noCrYet = (batch) => batch?.state === 'paused' && batch.crs_total === 0;

// The CRs and counts the Home and Batch figures need.
export function counts(batch) {
  const n = (state) =>
    crsOf(batch).filter((c) => (READY_WORDS.includes(state) ? vstate(c) : c.state) === state)
      .length;
  const review = crsOf(batch).filter((c) => toReview(c)).length;
  return {
    total: crsOf(batch).length,
    review,
    ...Object.fromEntries(STATE_ORDER.map((s) => [s, n(s)])),
    queued: crsOf(batch).filter((c) => c.state === 'queued').length,
  };
}

// A CR the user gave back (`returned: order O-n`, no wait since): the steering session owes its
// take, so it waits for nobody else.
const givenBack = (c) => Boolean(c.blocked?.startsWith('returned:')) && !c.open_waits?.length;

// "Waiting for you": the blocked CRs, but one given back. The Foreman's unread asks to the Chief of
// Staff are not the user's to answer: they stay in the Batch view.
export const waitingForYou = (batch) =>
  byState(batch, 'blocked').filter((c) => !givenBack(c)).length;

// The CRs that wait for the user, the one rule of the Batch page's paused banner and of the Triage
// lane's fourth counter: the open CRs of the batch with an open wait of type `answer` or `approval`
// (`open_waits`), each once, with its reasons (the types, in the order of its waits). A blocked CR
// with no such wait is not in it (only the "blocked" counter shows it), nor is a handed-over one
// (`shownWaits`). Not `waitingForYou`, which counts the blocked CRs (but one given back) for the
// Home page.
const USER_WAITS = ['answer', 'approval'];

// The open waits a CR shows: a handed-over CR keeps no ask to the user, the user has it.
export const shownWaits = (c) =>
  (c.open_waits ?? []).filter((w) => c.state !== 'handover' || !USER_WAITS.includes(w.type));

export const crsAwaitingUser = (batch) =>
  crsOf(batch)
    .filter(isOpen)
    .map((c) => ({
      cr: c.cr,
      reasons: [...new Set(shownWaits(c).map((w) => w.type))].filter((x) => USER_WAITS.includes(x)),
    }))
    .filter((x) => x.reasons.length);

// A paused batch with a CR ready to merge or pending, or that held CRs of which none is open any
// more: "no CR is ready" would be wrong to say.
export const hasReadyOrEnded = (batch) => {
  const rows = crsOf(batch);
  return (
    rows.some((c) => toReview(c) || c.stage === '1-pending') ||
    (rows.length > 0 && !rows.some(isOpen))
  );
};

// The heartbeat: `stopped`, else the minutes since it, and whether that is late: more than the
// batch's steering wake and a margin.
export function heartbeat(batch, nowIso) {
  if (batch.heartbeat_stopped) return { stopped: true, minutes: null, late: false };
  if (!batch.heartbeat || !nowIso) return { stopped: false, minutes: null, late: false };
  const minutes = Math.max(
    0,
    Math.round((Date.parse(nowIso) - Date.parse(batch.heartbeat)) / MINUTE_MS),
  );
  const wake = batch.steering_wake_min;
  return { stopped: false, minutes, late: wake != null && minutes > wake + HEARTBEAT_MARGIN_MIN };
}

// Who steers: the Foreman, or the Chief of Staff when the batch is direct.
export const steeringWord = (batch) =>
  batch.steering === 'direct' ? t('steering.direct') : t('steering.foreman');

// The mode's words: its name and its sentence. A stack whose record names a delivery takes that
// delivery's name, and its sentence follows the stack's.
const DELIVERIES = ['continuous-stack', 'final'];
export function modeWords({ mode, delivery }) {
  const text = t(`mode.${mode}.text`);
  if (mode !== 'stack' || !DELIVERIES.includes(delivery)) return { name: t(`mode.${mode}`), text };
  return { name: t(`delivery.${delivery}`), text: `${text} ${t(`delivery.${delivery}.text`)}` };
}

// The hint over the PRs to review, by mode and by whether the whole stack is ready to merge.
export function reviewHint(batch) {
  if (batch.mode === 'stack') {
    const whole = chain(batch).length > 0 && chain(batch).every(toReview);
    return t(whole ? 'prs.hint_stack_ok' : 'prs.hint_stack_no');
  }
  if (batch.mode === 'series') return t('prs.hint_series', { branch: defaultBranch(batch) });
  return t('prs.hint_parallel');
}
