// The Batches page of "All projects": one column per running or paused batch, over every project of
// the surface, side by side, in the one graph view (`batch-graph-view.js`, shared with the Batch page's
// Graph tab): one box that scrolls both ways, three aligned bands, the centring, "Recentre", the
// legend. What is left here is what belongs to "All projects": which projects have an open batch, the
// `project` subscriptions (at most 20), each column's head, and opening a CR in its own project's panel.
//   render(state) returns the view's markup; mount(root) returns a cleanup; after(root) runs after
//   each paint.
import { delegate, html, whole } from '../core/dom.js';
import { usd } from '../core/format.js';
import { href } from '../core/router.js';
import { subscribe as onStore, snapshot, update } from '../core/store.js';
import { subscribe } from '../core/transport.js';
import { confirmLeave } from '../edit/markdown-editor.js';
import { dropRecord, dropRecords, keepRecord, recordOf } from '../model/batch-records.js';
import { withLive } from '../model/live.js';
import { targetFor } from '../model/targets.js';
import { t } from '../model/words.js';
import { openPanel } from '../panel/panel.js';
import { stateGlyph } from '../ui/icons.js';
import { empty, mark } from '../ui/parts.js';
import { projectsOf } from '../ui/picker.js';
import { afterGraphView, bindGraphView, graphView } from './batch-graph-view.js';

const OPEN = ['running', 'paused'];
const WATCHED = 20; // columns that subscribe at most: the connection holds 32 subscriptions
const GLYPH = { running: 'working', paused: 'waits' };

const stops = new Map(); // project id -> what stops its `project` subscription
const failed = new Map(); // project id -> why its subscription gave nothing
let unbind = null; // the view's cleanup (`batch-graph-view.js`)

// The projects with an open batch, in the picker's order (one batch per project today).
const columnsOf = (state) =>
  projectsOf(state).filter((p) => p.batch && OPEN.includes(p.batch.state));

// A column's head stays in view over its bands: the project over the batch, the state's icon and
// word, the CRs merged of the total, and the spend (which a narrow column does not show).
function head(p) {
  const batch = recordOf(p.id)?.batch;
  const spent = batch?.spent_usd ?? p.spent_usd;
  const word = t(`costs.receipt_state_${p.batch.state}`);
  const glyph = stateGlyph(GLYPH[p.batch.state]);
  const open = t('batches.open', { project: p.id });
  const figures = `${p.merged}/${p.total}`;
  const [, rest = ''] = t('overview.merged', { a: p.merged, b: p.total }).split(figures);
  return html`<header class="bhd"><a class="btitle" href="${href({ project: p.id, view: 'batch' })}" data-batch-open="${p.id}" data-key="bopen-${p.id}" title="${open}">${mark(p.id)}<span class="bpn">${p.id}</span><span class="bsep"> · </span><span class="bbn">${p.batch.id}</span></a><div class="bfacts"><span class="bst ${p.batch.state}" title="${word}">${glyph}<span class="bstw">${word}</span></span><span class="bcount"><span class="bfig">${whole(figures)}</span> <span class="bword">${rest.trim()}</span></span><span class="bspend">${usd(spent)}</span></div></header>`;
}

// What the view draws for a project: its rows, or, while they are not there, the sentence that says
// why (loading, or what the subscription refused), with no counts.
function columnOf(p) {
  const batch = recordOf(p.id)?.batch;
  const note = batch ? '' : t('batches.no_graph', { why: failed.get(p.id) || t('stats.loading') });
  return { id: p.id, rows: batch?.crs ?? [], batch, head: head(p), note, scope: `${p.id}:` };
}

const columnsNow = () => columnsOf(snapshot()).map(columnOf);

export function render(state) {
  const columns = columnsOf(state);
  if (!columns.length) return empty(t('batches.none'));
  return html`<div class="batches batch">${graphView(columns.map(columnOf), { now: state.now })}</div>`;
}

// ---- the records: one `project` subscription per column

function sync(state) {
  const ids = columnsOf(state)
    .map((p) => p.id)
    .slice(0, WATCHED);
  for (const id of [...stops.keys()].filter((x) => !ids.includes(x))) {
    stops.get(id)();
    stops.delete(id);
    dropRecord(id);
    failed.delete(id);
  }
  for (const id of ids.filter((x) => !stops.has(x))) {
    const heard = (data) => {
      keepRecord(id, withLive(data));
      failed.delete(id);
      update({});
    };
    const refused = (error) => {
      failed.set(id, String(error?.message ?? error ?? ''));
      update({});
    };
    stops.set(id, subscribe('project', { project: id }, heard, refused));
  }
}

// ---- the page

async function open(event, el) {
  event.preventDefault();
  event.stopPropagation();
  const project = el.closest('.bcol')?.dataset.col;
  const target = targetFor({ data: recordOf(project) }, el.dataset.open);
  if (target && (await confirmLeave())) openPanel({ project }, target);
}

export function mount(root) {
  unbind = bindGraphView(root, columnsNow);
  sync(snapshot());
  const offs = [
    onStore(sync),
    delegate(root, 'click', '[data-open]', open),
    delegate(root, 'keydown', '[data-open]', (event, el) => {
      if (event.key === 'Enter' || event.key === ' ') open(event, el);
    }),
  ];
  return () => {
    for (const off of offs) off();
    unbind?.();
    unbind = null;
    for (const stop of stops.values()) stop();
    stops.clear();
    failed.clear();
    dropRecords();
  };
}

export function after(root) {
  afterGraphView(root);
}
