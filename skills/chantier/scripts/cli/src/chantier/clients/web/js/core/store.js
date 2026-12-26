// The page's one state, and who listens to it. One object, replaced by patches. With the router,
// this module is the only one that writes the browser's `localStorage`.

// The Batch view's default tab, read from the width: the Graph on a phone (the board's breakpoint,
// 760px or less of window: a page's choice of what to show, not the menu's step, which is 1000px), the Kanban otherwise. The router reads it too (it imports this module).
export const defaultTab = () => (matchMedia('(max-width: 760px)').matches ? 'graph' : 'kanban');

const data = {
  board: null, // the `board` topic: the projects of the surface, one line each
  project: null, // the id of the project shown, or '*' for All projects
  view: 'home',
  helpTopic: null, // Help: the open topic's id (the address's h=), or null
  batchId: null, // Costs and Batch: the batch the navigator chose (its id), or null for the latest
  batchTab: defaultTab(), // Batch: the open tab, `kanban`, `graph`, `timeline`, `gantt` or `cards` (the address's `t=`)
  zoomAsked: null, // the address's z= (text), until the shown view has taken it
  fullPage: false, // a Batch view takes the whole window (never kept in the address)
  browserFs: false, // the browser is in full screen (from the full page)
  data: null, // the `project` topic: the project's record
  rev: null, // the record's revision, as the server names it
  now: null, // the server's instant, from its last answer
  minute: 0, // the server's minute: a new one redraws the ages
  heard: null, // when the page last heard the server, a tick included (device milliseconds)
  mode: 'live', // the connection: 'live' (a WebSocket) or 'http' (the long-poll)
  upgraded: false, // the server speaks another protocol: reload the page
  fails: 0, // failed reconnects or polls in a row
  denied: false, // the board refused the page's key
  menu: false, // the project menu is open
  panelTree: null, // the open panel's listing: { folder, count, list, failed }
  panelFile: null, // the open panel's file: { path, rel, kind, text, sha256, cut, loading, failed }
  panel: null, // the target (kind, key, title, folder, files, row) whose folder is open, else null
  editing: null, // the panel's Markdown editor: { path, original, draft, base, saving, error }
  grillOn: null, // the key of the panel whose Griller discussion replaces the file view, else null
  griller: null, // the open item's `griller` topic: its value and `key`, the panel's key
  plansync: { open: false, busy: false, error: '' }, // the planning sync panel: open, a call running, its error
  prsState: null, // PRs: the state filter ('open', 'draft', 'merged'), null for all
  prsSort: null, // PRs: the sort ('opened', 'activity', 'cr'), null for the batch's order
  prs: null, // PRs: the `prs` topic's last value, kept across a failed read
  dashTab: 'productivity', // Dashboard: the open tab (the address's dt=)
  dashRange: '10', // Dashboard: the range of closed batches (the address's dr=)
  dashboard: null, // Dashboard: the last dashboard.get answer, kept across a failed read
  historyPeriod: null, // History: the period ('week', 'month'), null for the day
  historyDate: null, // History: the date asked (YYYY-MM-DD), null for today
  historyPage: null, // History: the `history` topic's last value, kept across a failed read
  historyView: null, // History: 'chronological' or 'state', read from the device's preference on first use
  copying: false, // Costs: the receipt is being copied as an image
  copyMenu: false, // Costs: the menu under "Copy as image" (the short or the long receipt) is open
  recomputing: false, // Costs: a recompute was asked and its figure has not arrived
  spendBy: 'model', // Costs: the card's switch, by 'model' or by 'role'
  selection: [], // Triage: the slugs selected
  triageFolded: null, // Triage: the rows P1..P4 folded, read from the device's preference on first use
  labelFilter: [], // Triage: the labels that filter the post-its
  historyOffKinds: [], // History: the kinds of event the filter hides (session only)
  historyOffProjects: [], // History, All projects: the projects the filter hides (session only)
  historyOpen: [], // Costs: the earlier batches whose CRs are unfolded
  journalOpen: false, // Triage: the journal panel is open
  journal: null, // the board's journal since the last rescan: { count, entries }
  pending: [], // Triage: the slugs whose write runs (dimmed until the folder answers)
  inboxMarks: {}, // Inbox: the device's hides, { id: { how, until } }
  inboxKinds: ['question', 'approval', 'merge', 'blocked'], // Inbox: the kinds the filter shows (session only)
  inboxTick: 0, // Inbox: a hide ended (device milliseconds), to redraw
  inboxNotifyBlocked: false, // Inbox: this browser refused or failed a notification
  activity: null, // Inbox, Recent activity: the shown scope's { scope, lines, seen: { project: seq }, held, unseen, watched, more }; `held` while the reader is scrolled down, `unseen` the lines that wait then
  activityFilter: '', // Inbox, Recent activity: the filter's text (session only)
};
const listeners = new Set();

export const snapshot = () => data;

export function subscribe(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function update(patch) {
  Object.assign(data, patch);
  for (const listener of listeners) listener(data);
}

// A patch nobody is told of: for a view's cleanup, which runs inside a redraw.
export const forgetState = (patch) => Object.assign(data, patch);

// What the browser keeps between visits.
export const pref = (key) => localStorage.getItem(`chantier.${key}`);

export const setPref = (key, value) => localStorage.setItem(`chantier.${key}`, value);
