// Renders the shipped Timeline for a Python test (`test_web_timeline_render.py`): `render` of
// `js/views/batch-timeline.js` on a live batch of prepared lanes, with the browser's globals stubbed
// (6 pixels a character), and the click rule `pick` on stand-in targets. Prints, as JSON:
//   { band: { <slot lines>: html }, picks: [...], redraw: {...} }.
import { pathToFileURL } from 'node:url';

const stub = (name, value) =>
  Object.defineProperty(globalThis, name, { value, configurable: true });
const canvas = { font: '', measureText: (text) => ({ width: 6 * [...text].length }) };
stub('matchMedia', () => ({ matches: false, addEventListener() {} }));
stub('localStorage', { getItem: () => null, setItem() {}, removeItem() {} });
stub('getComputedStyle', () => ({ fontFamily: 'sans-serif' }));
stub('document', {
  documentElement: {},
  body: {},
  addEventListener() {},
  querySelector: () => null,
  createElement: () => ({ getContext: () => canvas }),
});
stub('window', {
  matchMedia: globalThis.matchMedia,
  addEventListener() {},
  removeEventListener() {},
});

const root = `${pathToFileURL(process.argv[2]).href}/`;
const load = (path) => import(new URL(path, root).href);
const { textOf } = await load('js/core/dom.js');
const words = await load('js/model/words.js');
const view = await load('js/views/batch-timeline.js');
const pick = await load('js/views/batch-timeline-pick.js');
words.setLanguage('en');

const at = (minute) =>
  `2026-12-01T${String(10 + Math.floor(minute / 60)).padStart(2, '0')}:${String(minute % 60).padStart(2, '0')}:00Z`;
const run = (a, b) => ({ start: at(a), end: b == null ? null : at(b), result: 'ready', steps: [] });
const lane = (unit, ...runs) => ({ unit, runs });
// CR-1 has two runs (the second still open), CR-2 one, the stack driver one
const LANES = [
  lane('CR-1', run(5, 40), run(70, null)),
  lane('CR-2', run(10, 50)),
  lane('stack', run(20, 60)),
];
const slot = (n) => [{ from: at(0), to: null, used: 1, total: 4, held_back: false }].slice(0, n);
const rows = ['CR-1', 'CR-2'].map((cr) => ({ cr, title: cr, state: 'working', slug: cr, folder: cr }));

function state(lanes, { batchId = 'batch-1', lines = 0 } = {}) {
  const slots = lines ? { project: slot(1), surface: lines > 1 ? slot(1) : null } : null;
  return {
    project: 'p',
    batchId,
    now: at(120),
    data: {
      events: [],
      batch: { id: 'batch-1', steering: 'foreman', crs: rows, timeline: { lanes, pauses: [], slots } },
    },
  };
}

// a stand-in for a click's target: `closest` knows the kinds the Timeline's rule asks for
const target = (kinds, run = null) => ({
  dataset: run ? { run } : {},
  closest(selector) {
    const hit = selector.split(',').some((s) => kinds.includes(s.trim()));
    return hit ? this : null;
  },
});
const click = (el, mods = {}) => view.pick({ target: el, ctrlKey: false, metaKey: false, ...mods });
const ids = () => pick.picked().map((id) => id.split('|').slice(1).join('@'));
const idOf = (unit, minute) => `p/batch-1|${unit}|${at(minute)}`;
const block = (unit, minute) => target(['.blk'], idOf(unit, minute));
const ground = () => target([]);

const out = { band: {}, picks: [], redraw: {}, prevented: 0 };
for (const lines of [0, 1, 2]) out.band[lines] = textOf(view.render(state(LANES, { lines })));

// the gestures of the table, one after the other on one selection
pick.setActive(true);
view.render(state(LANES));
const step = (name, fn) => {
  fn();
  out.picks.push([name, ids()]);
};
step('click A', () => click(block('CR-1', 5)));
step('click B replaces', () => click(block('CR-2', 10)));
step('click the only one clears', () => click(block('CR-2', 10)));
step('click A', () => click(block('CR-1', 5)));
step('ctrl adds the second run of the lane', () => click(block('CR-1', 70), { ctrlKey: true }));
step('cmd adds another lane', () => click(block('stack', 20), { metaKey: true }));
step('ctrl removes one', () => click(block('CR-1', 5), { ctrlKey: true }));
step('click one of two keeps only it', () => click(block('stack', 20)));
step('a head leaves it', () => click(target(['.lhead'])));
step('a slot leaves it', () => click(target(['.slot'])));
step('a dot with no run leaves it', () => click(target(['.mk'])));
step('background clears', () => click(ground()));
step('ctrl click (Ctrl+Enter)', () => click(block('CR-2', 10), { ctrlKey: true }));
// the keyboard path: a keydown on a focused block, with a stand-in event that records preventDefault
const keys = [];
const press = (el, key, mods = {}) => {
  const event = { target: el, key, ctrlKey: false, metaKey: false, ...mods, preventDefault: () => keys.push(key) };
  view.press(event);
};
step('Ctrl+Enter keydown adds', () => press(block('CR-1', 5), 'Enter', { ctrlKey: true }));
step('Cmd+Enter keydown removes', () => press(block('CR-1', 5), 'Enter', { metaKey: true }));
step('plain Enter keydown leaves it to the click', () => press(block('CR-1', 5), 'Enter'));
step('Space keydown leaves it to the click', () => press(block('CR-1', 5), ' ', { ctrlKey: true }));
step('Ctrl+Enter on a dot with no run leaves it', () => press(target(['.mk']), 'Enter', { ctrlKey: true }));
out.prevented = keys.length;
step('escape clears', () => pick.hasPicked() && pick.clearPicked());

// a redraw keeps the selection, also when a new lane shifts the lanes' numbers; another batch drops it
click(block('CR-1', 70));
click(block('stack', 20), { ctrlKey: true });
const shifted = [lane('CR-0', run(2, 30)), ...LANES];
out.redraw.before = ids();
out.redraw.html = textOf(view.render(state(shifted)));
out.redraw.after = ids();
out.redraw.other = (view.render(state(LANES, { batchId: 'batch-2' })), ids());
pick.setActive(false);
process.stdout.write(JSON.stringify(out));
