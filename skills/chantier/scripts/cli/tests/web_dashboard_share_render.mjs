// Renders the Dashboard's Spending tab for a Python test, from `dashboard.get` answers given as
// JSON on stdin ({ name: { lang, answer } }). Prints { name: html }. The first argument is the web
// client to render. Browser globals the modules read at import are stubbed; nothing here draws.
import { pathToFileURL } from 'node:url';

const stub = (name, value) =>
  Object.defineProperty(globalThis, name, { value, configurable: true });
stub('matchMedia', () => ({ matches: false, addEventListener() {} }));
stub('localStorage', { getItem: () => null, setItem() {}, removeItem() {} });
stub('document', { documentElement: {}, addEventListener() {}, querySelector: () => null });
stub('window', globalThis);

const root = `${pathToFileURL(process.argv[2]).href}/`;
const load = (path) => import(new URL(path, root).href);
const { textOf } = await load('js/core/dom.js');
const words = await load('js/model/words.js');
const { spending } = await load('js/views/dashboard-spend.js');

let input = '';
for await (const chunk of process.stdin) input += chunk;
const out = {};
for (const [name, { lang, answer }] of Object.entries(JSON.parse(input))) {
  words.setLanguage(lang);
  out[name] = textOf(spending(answer, 'model'));
}
process.stdout.write(JSON.stringify(out));
