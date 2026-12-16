// The Batch view: four figures, five tabs on the same batch (the Kanban of its three folders, the
// graph of the CRs in bands by state, the Timeline of the agents, the Gantt, the time cards) and the PR column. The mode and the
// legend are in the title row (`batch-head.js`). The tabs are the first line above the central
// view. The graph's arrows are
// measured, so they are drawn in `after` and on a resize. The Kanban, the Timeline and the Gantt
// fill the window's height (`.batch.fill`), their one box panning in itself (`ui/pan.js`); at
// 960px of page and less (`core/page-width.js`) their PR column is a panel above the view, closed until its header is pressed. The Timeline, the Gantt and the time cards are modules
// of their own, imported when their tab is first opened; a tab's module has
// `render(state)`, `mount(root)` (returns a cleanup) and `after(root, state)`.
//   render(state) returns the view's markup; mount(root, state) returns a cleanup;
//   after(root, state) runs after each paint.

import { $, delegate, html, whole } from '../core/dom.js';
import { usd } from '../core/format.js';
import { onPageResize, pageNarrow, WIDE } from '../core/page-width.js';
import { TABS } from '../core/router.js';
import { snapshot, update } from '../core/store.js';
import {
  abandonedOf,
  doneOf,
  mergedOf,
  recordRows,
  shownRecord,
  totalOf,
} from '../model/history.js';
import { counts, noCrYet } from '../model/semantics.js';
import { spentAge } from '../model/spend-age.js';
import { reasonOf, surfaceFigure } from '../model/surface-slots.js';
import { t } from '../model/words.js';
import { bindOpen } from '../ui/open.js';
import { empty, kpi, meter } from '../ui/parts.js';
import { bindLight, drawEdges, graphBlock } from './batch-graph.js';
import { kanbanBlock, kanbanTab } from './batch-kanban.js';
import { pausedBanner } from './batch-paused.js';
import { bindGateLinks } from './batch-pr-card.js';
import { prsBlock, prsPanel } from './batch-prs.js';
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

// The panel of a live batch's Gantt or time cards: the module once loaded, else a short line.
function lazyTab(state) {
  const entry = entryOf(state.batchTab);
  if (entry.module) return entry.module.render(state);
  return html`<p class="note">${t(entry.failed ? 'batch.tab_failed' : 'batch.tab_loading')}</p>`;
}

// "N queued", and the CR the batch would start next when it names one.
const slotsSub = (batch, c) => {
  const next = batch.crs.find((r) => r.next_to_start);
  const queued = t('batch.queued', { n: c.queued });
  const line = whole(next ? t('batch.queued_next', { q: queued, cr: next.cr }) : queued);
  const figure = surfaceFigure(batch);
  const why = reasonOf(batch);
  return figure ? html`${line}<br />${figure}${why ? html`<br />${whole(why)}` : ''}` : line;
};

function figures(batch, now) {
  const old = spentAge(batch, now);
  const c = counts(batch);
  const spent = meter([{ n: batch.spent_usd ?? 0, color: 'var(--accent)' }], batch.budget_usd);
  return html`<div class="bhead">${kpi({ label: t('batch.slots'), value: `${batch.slots?.taken ?? 0}/${batch.slots?.total ?? 0}`, sub: slotsSub(batch, c) })}${kpi({ label: t('batch.working'), value: c.working, sub: t('batch.blocked', { n: c.blocked }) })}${kpi({ label: t('batch.handed_ready'), value: c.ready, sub: t('batch.review_merged', { a: c.review, b: c.merged }) })}${kpi({ label: t('batch.spent'), value: usd(batch.spent_usd), extra: spent, sub: t('batch.of_budget', { budget: usd(batch.budget_usd) }) + (old ? ` · ${old}` : '') })}</div>`;
}

// What the "dropped" figure says under it: the cancelled word, and the abandoned releases and the
// CRs done with no PR apart (neither counted as dropped).
function droppedSub(abandoned, done) {
  const parts = [t('state.cancelled')];
  if (abandoned) parts.push(t('batch.fold_abandoned', { n: abandoned }));
  if (done) parts.push(t('batch.fold_done', { n: done }));
  return parts.join(' · ');
}

// A closed record's figures: merged of the total, the dropped ones, the rounds summed, spent against
// the budget; from the record only.
function recordFigures(rec) {
  const abandoned = abandonedOf(rec);
  const done = doneOf(rec);
  const rounds = (rec.crs ?? []).reduce((n, c) => n + (c.rounds ?? 0), 0);
  const spent = meter([{ n: rec.cost_usd ?? 0, color: 'var(--accent)' }], rec.budget_usd);
  return html`<div class="bhead">${kpi({ label: t('batch.rec_merged'), value: `${mergedOf(rec)}/${totalOf(rec)}`, sub: t('batch.rec_merged_sub', { n: totalOf(rec) }) })}${kpi({ label: t('batch.rec_dropped'), value: totalOf(rec) - mergedOf(rec) - abandoned - done, sub: droppedSub(abandoned, done) })}${kpi({ label: t('batch.rec_rounds'), value: rounds, sub: t('batch.rec_rounds_sub') })}${kpi({ label: t('batch.spent'), value: usd(rec.cost_usd), extra: spent, sub: t('batch.of_budget', { budget: usd(rec.budget_usd) }) })}</div>`;
}

const DEPS_LINE = { archives: 'batch.deps_partial', none: 'batch.deps_none' };

// The Batch page on a closed batch: its graph from the record, all its CRs finished, so with no
// arrow (a hover still lights a CR's waits); no PR column. Its record keeps no events, so the Timeline, the Gantt and the time cards show only a note (nothing is imported).
function recorded(rec, state) {
  const line = DEPS_LINE[rec.after_source];
  const note = line ? html`<p class="note">${t(line)}</p>` : '';
  const graph = graphBlock(recordRows(rec), rec, state.now, true);
  const closed = {
    kanban: 'batch.kanban_closed',
    timeline: 'batch.times_none',
    gantt: 'batch.times_none',
    cards: 'batch.times_none',
  };
  const panel =
    state.batchTab === 'graph' ? graph : html`<p class="note">${t(closed[state.batchTab])}</p>`;
  return html`<div class="batch">${recordFigures(rec)}<div class="bwrap one"><div class="gcol">${note}${tabBar(state.batchTab)}${panelOf(state.batchTab, panel)}</div></div></div>`;
}

const FILL_TABS = ['kanban', 'timeline', 'gantt'];
let drawnNarrow = null; // the page's width class at the last draw: a resize redraws only past the step
const narrow = () => pageNarrow(WIDE);
let prsOpen = false; // the PR panel of the three views, for the page load

export function render(state) {
  const record = shownRecord(state.data, state.batchId);
  if (record) return recorded(record, state);
  const batch = state.data.batch;
  if (!batch) return empty(t('batch.none'));
  if (noCrYet(batch)) {
    return html`<div class="batch">${figures(batch)}${pausedBanner(batch)}${empty(t('batch.no_cr_yet'))}</div>`;
  }
  const panel =
    {
      kanban: () => kanbanBlock(state, batch.crs),
      graph: () => graphBlock(batch.crs, batch, state.now),
    }[state.batchTab]?.() ?? lazyTab(state);
  const fill = FILL_TABS.includes(state.batchTab);
  drawnNarrow = narrow();
  const above = fill && drawnNarrow;
  const view = html`<div class="gcol">${tabBar(state.batchTab)}${above ? prsPanel(state, prsOpen) : ''}${panelOf(state.batchTab, panel)}</div>`;
  const aside = above ? '' : prsBlock(state);
  return html`<div class="batch${fill ? ' fill' : ''}">${figures(batch, state.now)}${pausedBanner(batch)}<div class="bwrap">${view}${aside}</div></div>`;
}

// The rows the page draws now: a closed record's, or the live batch's.
function rowsNow() {
  const { data, batchId } = snapshot();
  const record = shownRecord(data, batchId);
  return record ? recordRows(record) : (data?.batch?.crs ?? []);
}

// The one scroll of the graph: the first time it is shown in a page load, the page scrolls so that
// the In progress band is in view, when it is not already; never again (no scroll on a live update,
// a resize, a tab re-entry or another batch), and none when no CR is in progress.
let opened = false;

function openOnProgress(root) {
  if (opened || !$('.graph', root)) return;
  opened = true;
  const band = $('[data-band="progress"]', root);
  if (!band) return;
  const box = band.getBoundingClientRect();
  if (box.top >= viewTop() && box.bottom <= viewBottom()) return;
  band.scrollIntoView({ block: 'start' });
}

// The part of the window the page shows: below the sticky breadcrumb bar, and above the phone's
// fixed bottom bar when it is shown.
function viewTop() {
  const head = $('.main > .head');
  return head ? Math.max(0, head.getBoundingClientRect().bottom) : 0;
}

function viewBottom() {
  const bar = $('.bnav');
  const box = bar?.getBoundingClientRect();
  return box?.height ? Math.min(window.innerHeight, box.top) : window.innerHeight;
}

// The graph tab: the arrows follow the layout, a resize redraws them once per frame, and a hover
// lights a CR.
const graphTab = {
  mount(root) {
    let frame = 0;
    const onResize = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => drawEdges(root, rowsNow()));
    };
    window.addEventListener('resize', onResize);
    // The font changes the nodes' sizes: the arrows are drawn again once it is loaded.
    let alive = true;
    document.fonts?.ready.then(() => alive && onResize());
    const stop = bindLight(root, rowsNow);
    return () => {
      alive = false;
      window.removeEventListener('resize', onResize);
      cancelAnimationFrame(frame);
      stop();
    };
  },
  after: (root) => {
    drawEdges(root, rowsNow());
    openOnProgress(root);
  },
};

// The module of the open tab: the graph, the Kanban, or the Timeline, the Gantt or the time cards
// once loaded; none while one is loading or when a closed record shows only its note.
function tabModule(state) {
  if (state.batchTab === 'graph') return graphTab;
  if (shownRecord(state.data, state.batchId)) return null;
  if (state.batchTab === 'kanban') return kanbanTab;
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
  module?.after?.(root, state);
  if (lastTab !== state.batchTab) {
    lastTab = state.batchTab;
    centerTab($('[role="tab"][aria-selected="true"]', root));
  }
}
