// Runs the shipped `panel/panel.js` under Node for `test_board_quiet.py`: from the paths of a
// folder's listing given as JSON on stdin ({ folder, files }) it prints the text of the whole panel
// markup as one string, its path line and its file tree in it. Browser globals are stubbed.
import { pathToFileURL } from 'node:url';

const stub = (name, value) =>
  Object.defineProperty(globalThis, name, { value, configurable: true });
stub('matchMedia', () => ({ matches: false, addEventListener() {} }));
stub('localStorage', { getItem: () => null, setItem() {}, removeItem() {} });
stub('getComputedStyle', () => ({ fontFamily: 'sans-serif' }));
stub('document', { documentElement: {}, body: {}, addEventListener() {}, querySelector: () => null });
stub('window', globalThis);

const root = `${pathToFileURL(process.argv[2]).href}/`;
const load = (path) => import(new URL(path, root).href);
const { panelMarkup } = await load('js/panel/panel.js');
const { entries } = await load('js/panel/tree.js');
const { textOf } = await load('js/core/dom.js');

let input = '';
for await (const chunk of process.stdin) input += chunk;
const { folder, files } = JSON.parse(input);
const row = { cr: 'CR-1', title: 'one', folder, files: 0, state: 'ready', round: 1 };
const state = {
  panel: { kind: 'cr', key: 'c:CR-1', title: 'one', folder, files: 0, row, project: 'p' },
  project: 'p',
  view: 'board',
  data: { batch: { crs: [row] } },
  panelTree: { folder, list: entries(folder, files.map((path) => ({ path, size: 1 }))) },
  panelFile: null,
  editing: null,
};
const shown = String(textOf(panelMarkup(state)));
process.stdout.write(shown);
