// Renders the Batch Kanban's CR card for a Python test, from cards given as JSON on stdin
// ({ name: { lang, card, tiny } }). Prints { name: html }. Browser globals the modules read at
// import are stubbed; nothing here draws.
import { pathToFileURL } from 'node:url';

const stub = (name, value) =>
  Object.defineProperty(globalThis, name, { value, configurable: true });
stub('matchMedia', () => ({ matches: false, addEventListener() {} }));
stub('localStorage', { getItem: () => null, setItem() {}, removeItem() {} });
stub('document', {
  documentElement: {},
  addEventListener() {},
  querySelector: () => null,
  getElementById: () => null,
});
stub('window', globalThis);

const root = `${pathToFileURL(process.argv[2]).href}/`;
const load = (path) => import(new URL(path, root).href);
const { textOf } = await load('js/core/dom.js');
const words = await load('js/model/words.js');
const { crCard } = await load('js/views/kanban-cards.js');

let input = '';
for await (const chunk of process.stdin) input += chunk;
const out = {};
for (const [name, { lang, card, tiny }] of Object.entries(JSON.parse(input))) {
  words.setLanguage(lang);
  out[name] = textOf(crCard({ data: { batch: {} }, panel: null }, card, tiny));
}
process.stdout.write(JSON.stringify(out));
