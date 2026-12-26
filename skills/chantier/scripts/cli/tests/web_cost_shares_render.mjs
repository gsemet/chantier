// Renders the cost shares of the web client's three places for a Python test: the receipt, the
// Costs page and the Home, from fixture states given as JSON on stdin ({ name: { lang, state,
// page } }). `page` says what the browser offers to "Copy as image": { secure, write }. Prints { name: { receipt, costs, home } } as the HTML each view builds. Browser globals the
// modules read at import are stubbed; nothing here draws.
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
const rec = await load('js/model/receipt.js');
const costs = await load('js/views/costs.js');
const home = await load('js/views/home-batch.js');
const { receipt } = await load('js/views/costs-receipt.js');

let input = '';
for await (const chunk of process.stdin) input += chunk;
const out = {};
for (const [name, { lang = 'en', state, page = {} }] of Object.entries(JSON.parse(input))) {
  words.setLanguage(lang);
  stub('isSecureContext', page.secure);
  stub('navigator', { clipboard: page.write ? { write() {} } : {} });
  stub('ClipboardItem', class {});
  const r = rec.receiptOf(state);
  out[name] = {
    receipt: r ? textOf(receipt(r)) : '',
    costs: textOf(costs.render(state)),
    home: textOf(home.batchBlock(state)),
  };
}
process.stdout.write(JSON.stringify(out));
