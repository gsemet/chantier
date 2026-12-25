// Runs the zoom in the address (`z=`, `core/router.js`), the views' zoom ranges, the Gantt's arrow-origin
// pill and the full page's buttons under Node, for `test_web_zoom_address.py`. Browser globals the
// modules read at import are stubbed; nothing draws. Prints one JSON object.
import { pathToFileURL } from 'node:url';

const stub = (name, value) =>
  Object.defineProperty(globalThis, name, { value, configurable: true });
const calls = [];
const state = { search: '?p=chantier&v=batch&t=gantt&z=2.5' };
const fake = {
  documentElement: {},
  addEventListener() {},
  querySelector: () => null,
  fullscreenEnabled: true,
};
stub('matchMedia', () => ({ matches: false, addEventListener() {} }));
stub('localStorage', { getItem: () => null, setItem() {}, removeItem() {} });
stub('document', fake);
stub('location', {
  get search() {
    return state.search;
  },
  get hash() {
    return state.hash ?? '';
  },
  href: 'http://x/',
});
stub('history', {
  state: null,
  pushState: (_s, _t, url) => calls.push(['push', url]),
  replaceState: (_s, _t, url) => {
    calls.push(['replace', url]);
    state.search = url;
  },
});
stub('window', globalThis);

const root = `${pathToFileURL(process.argv[2]).href}/`;
const load = (path) => import(new URL(path, root).href);
const router = await load('js/core/router.js');
const store = await load('js/core/store.js');
const { textOf } = await load('js/core/dom.js');
const { within, nearest, parseZoom } = await load('js/model/zoom-address.js');
const { fromAddress } = await load('js/views/batch-kanban-zoom.js');
const { pillAt, spread } = await load('js/views/batch-gantt-pills.js');
const { fullPageButtons } = await load('js/ui/fullpage.js');
const { WIDTHS } = await load('js/model/graph-widths.js');

router.configure(['home', 'batch', 'batches'], ['home'], [], ['home', 'batch']);
const projects = [{ id: 'chantier' }, { id: 'other' }];
const zOf = (search) => router.resolve(projects, search).z;
const out = {};

// resolve: z on each tab that zooms, and the Batches page; not on the others; a non-number is dropped
out.read = Object.fromEntries(
  [
    'v=batch&t=timeline&z=0.5',
    'v=batch&t=gantt&z=2',
    'v=batch&t=kanban&z=70',
    'v=batch&t=graph&z=540',
    'p=*&v=batches&z=260',
    'v=batch&t=cards&z=2',
    'v=prs&z=2',
    'v=batch&t=gantt&z=abc',
    'v=batch&t=gantt&z=',
  ].map((q) => [q, zOf(`?p=chantier&${q}`)]),
);

// href: z written only on those places and only when asked
const place = { project: 'chantier', view: 'batch', batch: null };
out.write = {
  gantt: router.href({ ...place, tab: 'gantt', z: '2' }),
  none: router.href({ ...place, tab: 'gantt', z: null }),
  cards: router.href({ ...place, tab: 'cards', z: '2' }),
  batches: router.href({ project: '*', view: 'batches', z: '260' }),
};

// the ranges
out.ranges = {
  timeline: [within(9, 0.01, 4), within(0, 0.01, 4)],
  gantt: [within(0.2, 1, 4), within(9, 1, 4)],
  kanban: [fromAddress(10), fromAddress(400), fromAddress(70)],
  graph: [nearest(WIDTHS.one, 500), nearest(WIDTHS.many, 9999), nearest(WIDTHS.many, 1)],
  text: [parseZoom('1.5'), parseZoom('x'), parseZoom(null), parseZoom('  ')],
};

// a move drops z: from a page that asked z, go to another tab, and the pushed address has none
store.update({ board: { projects }, project: 'chantier', view: 'batch', batchTab: 'gantt' });
router.go(router.resolve(projects, state.search), { replace: true });
out.asked = store.snapshot().zoomAsked;
out.taken = [router.askedZoom(), router.askedZoom()];
router.setZoom('3');
router.setZoom('3'); // the same address: no second write
router.go({ tab: 'timeline' });
out.calls = [...calls];
// a rewrite in place, as the page's first one, keeps the address's fragment
state.hash = '#limits';
router.go({ view: 'home' }, { replace: true });
out.fragment = calls.at(-1)[1];
router.go({ view: 'batch', tab: 'gantt' });
router.setZoom('2');
out.zoomFragment = calls.at(-1)[1];

// the pill: inside the view, off screen above (stuck to the top), off screen below, sideways, no room right
const view = { top: 100, bottom: 400, left: 50, right: 500 };
const route = (y, end, x = 200) => ({ x, y, end });
out.pills = {
  visible: pillAt(route(200, 350), view, 40, 20),
  above: pillAt(route(20, 350), view, 40, 20),
  below: pillAt(route(600, 300), view, 40, 20),
  gone: pillAt(route(20, 60), view, 40, 20),
  underColumn: pillAt(route(200, 350, 30), view, 40, 20),
  rightEdge: pillAt(route(200, 350, 480), view, 40, 20),
};

// pills that meet are stacked in the order of their origin rows, inside the view, clear of a label
const meet = (n) => Array.from({ length: n }, (_, i) => ({ id: i, x: 200, y: 110, w: 40, h: 20, from: i }));
const crash = (ys, list) =>
  list.some((a, i) =>
    list.slice(i + 1).some((b) => Math.abs(ys[a.id] - ys[b.id]) < 20 && Math.abs(a.x - b.x) < 40),
  );
out.spread = {
  top: spread(meet(6), view),
  bottom: spread(meet(6).map((p) => ({ ...p, y: 390 })), view),
  apart: spread([{ id: 0, x: 200, y: 150, w: 40, h: 20, from: 0 }, { id: 1, x: 300, y: 150, w: 40, h: 20, from: 1 }], view),
  label: spread([{ id: 0, x: 200, y: 150, w: 40, h: 20, from: 0 }], view, [{ x: 190, y: 150, w: 60, h: 14 }]),
};
out.spread.crash = [crash(out.spread.top, meet(6)), crash(out.spread.bottom, meet(6))];
out.spread.inside = [...Object.values(out.spread.top), ...Object.values(out.spread.bottom)].every(
  (y) => y - 10 >= view.top && y + 10 <= view.bottom,
);

// the full page's buttons, and the browser's full screen only where it is offered
const kinds = (markup) => ['data-fullpage', 'data-browserfs'].filter((k) => textOf(markup).includes(k));
const buttons = (fullPage, enabled) => {
  fake.fullscreenEnabled = enabled;
  store.update({ fullPage });
  return kinds(fullPageButtons());
};
out.buttons = {
  normal: buttons(false, true),
  full: buttons(true, true),
  noApi: buttons(true, false),
};
console.log(JSON.stringify(out));
