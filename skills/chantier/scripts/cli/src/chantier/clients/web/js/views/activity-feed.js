// What feeds the Recent activity card while the Notifications page is shown: the `events` topic of
// the project (of each project on "All projects"), and the record events of the `project` topic (on
// a project, the one `core/refresh.js` holds in the store). What it hears it keeps by scope for the
// tab's life and writes into the store's `activity`; nothing is kept in the browser's storage.
import { ALL } from '../core/router.js';
import { subscribe as onStore, snapshot, update } from '../core/store.js';
import { subscribe } from '../core/transport.js';
import * as model from '../model/activity.js';
import { projectsOf } from '../ui/picker.js';

const WATCHED = 15; // projects watched at most: two subscriptions each, 32 per connection
const boxes = new Map(); // scope -> { view: the store's `activity`, records, batches }

function boxOf(scope) {
  if (!boxes.has(scope)) {
    const view = { scope, lines: [], seen: {}, held: false, unseen: [], watched: [], more: 0 };
    boxes.set(scope, { view, records: {}, batches: {} });
  }
  return boxes.get(scope);
}

const publish = (box) => update({ activity: { ...box.view } });

// New lines show at once, or wait while the reader is scrolled down. Says whether there were any.
function add(box, lines) {
  if (!lines.length) return false;
  const { view } = box;
  const shown = view.held ? view.lines : model.merged(view.lines, lines);
  const waiting = view.held ? model.merged(view.unseen, lines) : view.unseen;
  Object.assign(view, model.capped(shown, waiting));
  return true;
}

function release({ view }) {
  Object.assign(view, model.capped(model.merged(view.lines, view.unseen), []), { held: false });
}

// The reader is `away` from the top of the list, or back at it.
export function hold(scope, away) {
  const box = boxOf(scope);
  if (box.view.held === away) return;
  if (away) box.view.held = true;
  else release(box);
  publish(box);
}

function drop(box, gone) {
  const { view } = box;
  const stays = (line) => !gone(line);
  const before = view.lines.length + view.unseen.length;
  view.lines = view.lines.filter(stays);
  view.unseen = view.unseen.filter(stays);
  return view.lines.length + view.unseen.length < before;
}

// The record lines of a project, forgotten: its batch changed, or it is no longer watched.
function forgetRecords(box, project) {
  delete box.records[project];
  delete box.batches[project];
  return drop(box, (line) => line.project === project && line.event !== undefined);
}

// One value of a project's `project` topic. A closed batch shows no line.
function takeRecords(box, project, data) {
  const batch = data?.batch?.id ?? null;
  const known = project in box.batches && box.batches[project] !== batch;
  const gone = known && forgetRecords(box, project);
  box.batches[project] = batch;
  const events = batch ? (data.events ?? []) : [];
  const added = model.newRecords(box.records[project], events);
  if (events.length) box.records[project] = events;
  const came = add(
    box,
    added.map((e) => model.recordLine(project, e)),
  );
  return came || gone;
}

// The journal of one project, from the last seq seen. `args.after` follows it, so that a link that
// reconnects, which sends the same args again, loses and doubles no line.
function watchJournal(box, project, onFail) {
  const { seen } = box.view;
  const args = { project };
  if (project in seen) args.after = seen[project];
  const heard = (data, rev) => {
    const entries = data.lines ?? [];
    const came = model.after(entries, seen[project] ?? null);
    seen[project] = model.lastSeq(entries, rev, seen[project] ?? null);
    args.after = seen[project];
    const lines = came.map((e) => model.journalLine(project, e));
    if (add(box, lines)) publish(box);
  };
  return subscribe('events', args, heard, onFail);
}

// One project: the record events are the store's, read again at each new value.
function watchProject(box, project) {
  let read = null;
  const follow = (state) => {
    if (state.project !== project || !state.data || state.data === read) return;
    read = state.data;
    if (takeRecords(box, project, read)) publish(box);
  };
  const stops = [onStore(follow), watchJournal(box, project, null)];
  follow(snapshot());
  return () => {
    for (const stop of stops) stop();
  };
}

// Both topics of one project of "All projects"; `refused` runs when the server refuses one.
function watchOne(box, project, refused) {
  const heard = (data) => {
    if (takeRecords(box, project, data)) publish(box);
  };
  const stops = [
    subscribe('project', { project }, heard, refused),
    watchJournal(box, project, refused),
  ];
  return () => {
    for (const stop of stops) stop();
  };
}

// Every project of the board, in its order, `WATCHED` at most; the list is followed as it changes.
function watchAll(box) {
  const stops = new Map(); // project -> what stops its two subscriptions
  const refusals = new Set();
  let listed = null;
  function leave(project) {
    stops.get(project)();
    stops.delete(project);
  }
  function refuse(project) {
    if (!stops.has(project)) return;
    refusals.add(project);
    leave(project);
    forgetRecords(box, project); // so that they all show again if a later mount is accepted
    drop(box, (line) => line.project === project); // its journal lines too
    sync();
    publish(box);
  }
  function sync() {
    const ids = projectsOf(snapshot())
      .map((p) => p.id)
      .filter((id) => !refusals.has(id));
    const watched = ids.slice(0, WATCHED);
    // the ones left first: never two sets of subscriptions at once
    for (const id of [...stops.keys()].filter((x) => !watched.includes(x))) {
      leave(id);
      forgetRecords(box, id);
    }
    for (const id of watched.filter((x) => !stops.has(x))) {
      stops.set(
        id,
        watchOne(box, id, () => refuse(id)),
      );
    }
    Object.assign(box.view, { watched, more: ids.length - watched.length });
  }
  const follow = (state) => {
    const ids = JSON.stringify(projectsOf(state).map((p) => p.id));
    if (ids === listed) return;
    listed = ids;
    sync();
    publish(box);
  };
  const off = onStore(follow);
  follow(snapshot());
  return () => {
    off();
    for (const id of [...stops.keys()]) leave(id);
  };
}

// Start feeding the card of the scope shown. It returns the function that stops every subscription,
// which writes nothing into the store.
export function watchActivity() {
  const scope = snapshot().project;
  const box = boxOf(scope);
  release(box); // the list is drawn from its top
  publish(box);
  return scope === ALL ? watchAll(box) : watchProject(box, scope);
}
