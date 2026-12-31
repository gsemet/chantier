// The Batch view: four figures, six tabs on the same batch (the Kanban of its three folders, the
// graph of the CRs in bands by state (`batch-graph-view.js`, shared with the Batches page), the DAG
// of their waits in layers (`batch-dag.js`), the Timeline of the agents, the Gantt, the time cards) and the PR column. The mode and the
// legend are in the title row (`batch-head.js`). The tabs are the first line above the central
// view. The Graph and DAG tabs, on a wide screen, the Kanban, the Timeline and the Gantt
// fill the window's height (`.batch.fill`), their one box panning in itself (`ui/pan.js`); at
// 960px of page and less (`core/page-width.js`) their PR column is a panel above the view, closed until its header is pressed.
// On a narrow page the Graph and DAG tabs keep the page's top in sight (`.batch.stay`,
// `batch-stay.js`): a column head is drawn, and the PR column is under the drawing. The Timeline, the Gantt and the time cards are modules
// of their own, imported when their tab is first opened; a tab's module has
// `render(state)`, `mount(root)` (returns a cleanup) and `after(root, state)`.
//   render(state) returns the view's markup; mount(root, state) returns a cleanup;
//   after(root, state) runs after each paint.
// A closed batch (its record) has the same tabs: they draw its CRs' times from the record and
// from `batch.times` (`batch-times.js`), asked when the tab opens, with no PR column and no link.

import { $, delegate, html } from '../core/dom.js';
import { onPageResize, pageNarrow, WIDE } from '../core/page-width.js';
import { TABS } from '../core/router.js';
import { snapshot, update } from '../core/store.js';
import { mergedOf, recordRows, shownRecord, totalOf } from '../model/history.js';
import { noCrYet } from '../model/semantics.js';
import { t } from '../model/words.js';
import { bindOpen } from '../ui/open.js';
import { empty } from '../ui/parts.js';
import { afterDag, bindDag, dagView } from './batch-dag.js';
import { figures, recordFigures } from './batch-figures.js';
import { afterGraphView, bindGraphView, graphView } from './batch-graph-view.js';
import { kanbanBlock, kanbanTab } from './batch-kanban.js';
import { pausedBanner } from './batch-paused.js';
import { bindGateLinks } from './batch-pr-card.js';
import { prsBlock, prsPanel } from './batch-prs.js';
import { afterStay, bindStay, columnHead } from './batch-stay.js';
import { forgetFailed, timesState } from './batch-times.js';
import { narrowTouch } from './batch-touch.js';

// The tabs are the one chip in its toggle form: filled when on, outlined grey when off.
const tabBar = (current) =>
  html`<div class="tabs" role="tablist" aria-label="${t('batch.tabs')}">${TABS.map((id) => html`<button type="button" role="tab" id="tab-${id}" class="tag tab${id === current ? '' : ' off'}" aria-selected="${id === current}" aria-controls="tabpanel" tabindex="${id === current ? 0 : -1}" data-tab="${id}" data-key="tab-${id}">${t(`batch.tab_${id}`)}</button>`)}</div>`;

const panelOf = (tab, content) =>
  html`<div role="tabpanel" id="tabpanel" aria-labelledby="tab-${tab}">${content}</div>`;

// The modules of the Gantt and the time cards, each imported on its tab's first opening. An entry
// holds the module once there, or `failed` after a failed import (the next opening tries again).
const LOADERS = {
  timeline: () => import('./batch-timeline.js'),
  gantt: () => import('./batch-gantt.js'),
  cards: () => import('./batch-timecards.js'),
};
const entries = new Map();

function entryOf(tab) {
  if (!entries.has(tab)) {
    const entry = { module: null, failed: false };
    entries.set(tab, entry);
    LOADERS[tab]().then(
      (module) => {
        entry.module = module;
        update({});
      },
      () => {
        entry.failed = true;
        update({});
      },
    );
  }
  return entries.get(tab);
}

// The panel of the Timeline, the Gantt or the time cards: the module once loaded (and, for a closed
// batch, once its `batch.times` answer is there), else a short line.
function lazyTab(state) {
  const entry = entryOf(state.batchTab);
  const times = timesState(state);
  const failed = entry.failed || times?.failed;
  if (entry.module && (!times || times.answer)) return entry.module.render(state);
  return html`<p class="note">${t(failed ? 'batch.tab_failed' : 'batch.tab_loading')}</p>`;
}

const DEPS_LINE = { archives: 'batch.deps_partial', none: 'batch.deps_none' };

const FILL_TABS = ['kanban', 'timeline', 'gantt'];
const WIDE_TABS = ['graph', 'dag']; // the tabs that fill the window on a wide screen only

// The Batch page on a closed batch: its graph from the record, the Finished band only, with its
// recorded dependencies dashed (a hover still lights a CR's waits); no PR column. Its Kanban is a
// note; its Timeline, Gantt and time cards draw the times its record keeps (`batch.times`), the
// Timeline and the Gantt filling the window's height as live, the Graph too on a wide screen.
function recorded(rec, state) {
  const line = DEPS_LINE[rec.after_source];
  const note = line ? html`<p class="note">${t(line)}</p>` : '';
  const tab = state.batchTab;
  const wide = wideGraph(tab);
  const column = { id: '', rows: recordRows(rec), batch: rec, recorded: true };
  const head =
    stays(tab) &&
    columnHead({
      project: state.project,
      batch: rec.batch,
      state: 'closed',
      merged: mergedOf(rec),
      total: totalOf(rec),
      spent: rec.cost_usd,
    });
  const shape = { closed: true, paged: !wide, head };
  const panel =
    {
      graph: () => graphView([column], { ...shape, single: true, now: state.now }),
      dag: () => dagView(column.rows, shape),
      kanban: () => html`<p class="note">${t('batch.kanban_closed')}</p>`,
    }[tab]?.() ?? lazyTab(state);
  const fill = ['timeline', 'gantt'].includes(tab) || wide;
  return html`<div class="${klassOf(fill, tab)}">${recordFigures(rec)}<div class="bwrap one"><div class="gcol">${note}${tabBar(tab)}${panelOf(tab, panel)}</div></div></div>`;
}
let drawnNarrow = null; // the page's width class at the last draw: a resize redraws only past the step
const narrow = () => pageNarrow(WIDE);
// The Graph and DAG tabs fill the window's height, as the Timeline does, on a wide screen only: on a narrow
// page or a narrow touch screen they are paged, the page's top staying (`batch-stay.js`).
const wideGraph = (tab) => WIDE_TABS.includes(tab) && !narrow() && !narrowTouch().matches;
let prsOpen = false; // the PR panel of the three views, for the page load

// A narrow page's head: what the batch's column shows on the Batches page.
const liveHead = (project, batch) =>
  columnHead({
    project,
    batch: batch.id,
    state: batch.state,
    merged: batch.crs.filter((c) => c.state === 'merged').length,
    total: batch.crs.length,
    spent: batch.spent_usd,
  });

const stays = (tab) => WIDE_TABS.includes(tab) && !wideGraph(tab); // paged, the page's top staying
const klassOf = (fill, tab) => `batch${fill ? ' fill' : ''}${stays(tab) ? ' stay' : ''}`;

// A live batch's Graph and DAG, paged: their head, and on a narrow page the PR column, under the
// drawing and inside the view.
function shapeOf(state, batch) {
  const paged = stays(state.batchTab);
  return {
    paged,
    head: paged && liveHead(state.project, batch),
    under: paged && drawnNarrow ? prsBlock(state) : '',
  };
}

export function render(state) {
  const record = shownRecord(state.data, state.batchId);
  drawnNarrow = narrow();
  if (record) return recorded(record, state);
  const batch = state.data.batch;
  if (!batch) return empty(t('batch.none'));
  if (noCrYet(batch)) {
    return html`<div class="batch">${figures(batch)}${pausedBanner(batch)}${empty(t('batch.no_cr_yet'))}</div>`;
  }
  const tab = state.batchTab;
  const fill = FILL_TABS.includes(state.batchTab) || wideGraph(state.batchTab);
  const above = fill && drawnNarrow;
  const shape = shapeOf(state, batch);
  const panel =
    {
      kanban: () => kanbanBlock(state, batch.crs),
      graph: () =>
        graphView([{ id: '', rows: batch.crs, batch }], {
          ...shape,
          single: true,
          now: state.now,
        }),
      dag: () => dagView(batch.crs, shape),
    }[tab]?.() ?? lazyTab(state);
  const view = html`<div class="gcol">${tabBar(tab)}${above ? prsPanel(state, prsOpen) : ''}${panelOf(tab, panel)}</div>`;
  const aside = above || shape.under ? '' : prsBlock(state);
  return html`<div class="${klassOf(fill, tab)}">${figures(batch, state.now)}${pausedBanner(batch)}<div class="bwrap">${view}${aside}</div></div>`;
}

// The rows the graph draws now: a closed record's, or the live batch's.
function rowsNow() {
  const { data, batchId } = snapshot();
  const record = shownRecord(data, batchId);
  return record ? recordRows(record) : (data?.batch?.crs ?? []);
}

// The graph tab: the view (`batch-graph-view.js`) measures, centres and draws its own arrows.
const columnsNow = () => [{ id: '', rows: rowsNow() }];
const graphTab = {
  mount: (root) => bindGraphView(root, columnsNow),
  after: (root) => afterGraphView(root),
};

// The DAG tab: the view (`batch-dag.js`) draws every place from the layout, so only the box, the zoom
// and the light are wired.
const dagTab = {
  mount: (root) => bindDag(root, rowsNow),
  after: (root) => afterDag(root, rowsNow),
};

// The module of the open tab: the graph, the DAG, the Kanban, or the Timeline, the Gantt or the time cards
// once loaded; none while one is loading, or when a closed record's Kanban shows only its note, or
// while a closed batch's `batch.times` answer is not there.
function tabModule(state) {
  if (state.batchTab === 'graph') return graphTab;
  if (state.batchTab === 'dag') return dagTab;
  const closed = shownRecord(state.data, state.batchId);
  if (closed && state.batchTab === 'kanban') return null;
  if (state.batchTab === 'kanban') return kanbanTab;
  if (closed && !timesState(state)?.answer) return null;
  return entries.get(state.batchTab)?.module ?? null;
}

// Left and right move between the tabs: the next tab is clicked, as a pointer would.
function arrows(event, tab) {
  const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
  if (!step) return;
  const next = TABS[(TABS.indexOf(tab.dataset.tab) + step + TABS.length) % TABS.length];
  const button = $(`[data-tab="${next}"]`, tab.parentElement);
  event.preventDefault();
  button?.click();
  button?.focus();
}

// In a bar that scrolls sideways (a phone), the open tab is brought to the middle.
function centerTab(tab) {
  const bar = tab?.parentElement;
  if (!bar) return;
  const gap = tab.getBoundingClientRect().left - bar.getBoundingClientRect().left;
  bar.scrollLeft += gap - (bar.clientWidth - tab.offsetWidth) / 2;
}

let lastTab = null; // the tab last shown, to bring a new one into view in a scrolling bar

let mounted = null; // the module whose `mount` is live
let unmount = null;

export function mount(root) {
  const media = narrowTouch();
  const redraw = () => update({});
  media.addEventListener('change', redraw);
  const off = [
    () => media.removeEventListener('change', redraw),
    onPageResize(() => {
      if (drawnNarrow !== null && narrow() !== drawnNarrow) redraw();
    }),
    bindOpen(root),
    bindGateLinks(root),
    bindStay(),
    delegate(root, 'keydown', '[role="tab"]', arrows),
    delegate(root, 'click', '.prtoggle', () => {
      prsOpen = !prsOpen;
      update({});
    }),
  ];
  return () => {
    unmount?.();
    mounted = null;
    unmount = null;
    for (const stop of off) stop();
  };
}

// A tab change cleans up the previous tab's listeners and mounts the new one's; a tab that failed
// to load is forgotten once left, so its next opening imports it again.
export function after(root, state) {
  const module = tabModule(state);
  if (module !== mounted) {
    unmount?.();
    mounted = module;
    unmount = module?.mount?.(root, state) ?? null;
  }
  for (const [tab, entry] of entries)
    if (entry.failed && tab !== state.batchTab) entries.delete(tab);
  forgetFailed(state);
  afterStay(root); // before the tab's own: the graph centres on what scrolls
  module?.after?.(root, state);
  if (lastTab !== state.batchTab) {
    lastTab = state.batchTab;
    centerTab($('[role="tab"][aria-selected="true"]', root));
  }
}
