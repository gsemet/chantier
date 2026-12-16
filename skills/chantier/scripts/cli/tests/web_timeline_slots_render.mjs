// Renders the Timeline's slot lines for a Python test: the shipped module `batch-timeline-slots.js`
// on the scale of the shipped `model/timeline.js`, from fixtures given as JSON on stdin
// ({ name: { lang, start, now, slots } }). Prints { name: { height, rows, legend } } as the HTML the
// module builds. Browser globals are stubbed; the text measure is 6 pixels a character.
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
stub('window', globalThis);

const root = `${pathToFileURL(process.argv[2]).href}/`;
const load = (path) => import(new URL(path, root).href);
const { textOf } = await load('js/core/dom.js');
const words = await load('js/model/words.js');
const { scaleOf } = await load('js/model/timeline.js');
const { slotsOf } = await load('js/views/batch-timeline-slots.js');

let input = '';
for await (const chunk of process.stdin) input += chunk;
const out = {};
for (const [name, { lang = 'en', start, now, slots }] of Object.entries(JSON.parse(input))) {
  words.setLanguage(lang);
  const lanes = [{ unit: 'CR-1', runs: [{ start }] }];
  const scale = scaleOf(lanes, [], now, 1);
  const found = slotsOf(slots, scale, Date.parse(start));
  out[name] = {
    height: found.height,
    rows: textOf(found.rows),
    legend: textOf(found.legend),
  };
}
process.stdout.write(JSON.stringify(out));
