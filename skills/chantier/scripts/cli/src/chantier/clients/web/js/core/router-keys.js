// What the address says, and the page's state, for the Dashboard, History and Help views (`core/router.js`
// reads and writes the address; this module holds the keys of those three views).

export const DASH_TABS = ['productivity', 'spending']; // the Dashboard's tabs, the first is the default
export const DASH_RANGES = ['10', '20', 'all']; // its range of closed batches, the first is the default
export const HISTORY_PERIODS = ['day', 'week', 'month']; // the History view's periods, the first is the default

const ZOOM_TABS = ['timeline', 'gantt', 'kanban', 'graph', 'dag']; // the Batch tabs that zoom

// Whether a place shows a view that zooms: those tabs of the Batch view, and the Batches page.
export const zoomPage = ({ view, tab }) =>
  (view === 'batch' && ZOOM_TABS.includes(tab)) || view === 'batches';

// A `YYYY-MM-DD` that is a real calendar date.
const isDate = (text) => {
  const found = /^(\d{4})-(\d{2})-(\d{2})$/.exec(text ?? '');
  if (!found) return false;
  const [, y, m, d] = found.map(Number);
  const at = new Date(Date.UTC(y, m - 1, d));
  return at.getUTCFullYear() === y && at.getUTCMonth() === m - 1 && at.getUTCDate() === d;
};

// What the address says for the Dashboard, History and Help views (each only on its own view).
export function askedKeys(view, asked, topics) {
  const dash = (key, values) =>
    view === 'dashboard' && values.includes(asked.get(key)) ? asked.get(key) : values[0];
  const hp =
    view === 'history' && HISTORY_PERIODS.includes(asked.get('hp')) ? asked.get('hp') : null;
  const hd = view === 'history' && isDate(asked.get('hd')) ? asked.get('hd') : null;
  const topic = view === 'help' && topics.includes(asked.get('h')) ? asked.get('h') : null;
  return { dt: dash('dt', DASH_TABS), dr: dash('dr', DASH_RANGES), hp, hd, topic };
}

// The Dashboard's, History's and Help's state of a place.
export const viewState = ({ dt, dr, hp, hd, topic }) => ({
  dashTab: dt ?? DASH_TABS[0],
  dashRange: dr ?? DASH_RANGES[0],
  historyPeriod: hp ?? null,
  historyDate: hd ?? null,
  helpTopic: topic ?? null,
});

// The dashboard's tab and range in the address, each only when not the default.
export function dashQuery(place) {
  if (place.view !== 'dashboard') return {};
  return {
    ...(place.dt && place.dt !== DASH_TABS[0] ? { dt: place.dt } : {}),
    ...(place.dr && place.dr !== DASH_RANGES[0] ? { dr: place.dr } : {}),
  };
}

// The History view's keys of an address: each only when not the default (the day, today).
export const historyKeys = (place) => {
  if (place.view !== 'history') return {};
  return {
    ...(place.hp && place.hp !== HISTORY_PERIODS[0] ? { hp: place.hp } : {}),
    ...(place.hd ? { hd: place.hd } : {}),
  };
};

// The Help view's open topic in an address.
export const helpKeys = (place) => (place.view === 'help' && place.topic ? { h: place.topic } : {});

// The PRs view's state and sort in an address.
export const prsKeys = (place) =>
  place.view === 'prs'
    ? { ...(place.st ? { st: place.st } : {}), ...(place.sort ? { sort: place.sort } : {}) }
    : {};

// The zoom of a view that zooms (the Batch's four zooming tabs, the Batches page) in an address.
export const zoomKeys = (place) => (place.z && zoomPage(place) ? { z: place.z } : {});

// What a change of project clears from the store.
export const reset = {
  data: null,
  rev: null,
  now: null,
  fails: 0,
  panel: null,
  menu: false,
  editing: null,
  selection: [],
  labelFilter: [],
  historyOpen: [],
  prs: null,
  dashboard: null,
  prsState: null,
  prsSort: null,
  historyPage: null,
  historyPeriod: null,
  historyDate: null,
  journalOpen: false,
  journal: null,
  pending: [],
};
