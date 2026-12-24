// Draws the title row's slot (`js/views/batch-head.js`) under Node for a Python test
// (`test_board_batch_chip.py`), in both languages. Prints one JSON object. Browser globals the
// modules read at import are stubbed; nothing draws.
import { pathToFileURL } from 'node:url';

const stub = (name, value) =>
  Object.defineProperty(globalThis, name, { value, configurable: true });
stub('matchMedia', () => ({ matches: false, addEventListener() {} }));
stub('localStorage', { getItem: () => null, setItem() {}, removeItem() {} });
stub('document', { documentElement: {}, addEventListener() {}, querySelector: () => null });
stub('location', { search: '', hash: '', pathname: '/', origin: 'http://x', href: 'http://x/' });
stub('window', globalThis);

const root = `${pathToFileURL(process.argv[2]).href}/`;
const load = (path) => import(new URL(path, root).href);
const { textOf } = await load('js/core/dom.js');
const { update } = await load('js/core/store.js');
const { setLanguage } = await load('js/model/words.js');
const { batchMode } = await load('js/views/batch-head.js');

const live = (mode, delivery, steering = 'foreman') => ({
  id: 'batch-2', mode, delivery, steering, state: 'running', crs_total: 1, crs: [],
});
const CASES = {
  continuous: live('stack', 'continuous-stack'),
  final: live('stack', 'final'),
  none: live('stack', null),
  unknown: live('stack', 'weekly'),
  series: live('series', 'final'),
  parallel: live('parallel', 'continuous-stack'),
  direct: live('stack', 'final', 'direct'),
};
const closed = { batch: 'batch-1', state: 'closed', mode: 'stack', steering: 'foreman', crs: [] };

// The chip's words, its tooltip and the switch's first word.
function draw(data, batchId = null) {
  update({ data });
  const markup = textOf(batchMode({ project: 'p', view: 'batch', data, batchId }));
  const [, chip, tip] = markup.match(/aria-describedby="mtip">([^<]*)<span[^>]*>([^<]*)</);
  const [, stack] = markup.match(/<span class="ms"><span[^>]*>([^<]*)</);
  return { chip, tip, stack };
}

const out = {};
for (const lang of ['en', 'fr']) {
  setLanguage(lang);
  const rows = Object.entries(CASES).map(([name, batch]) => [name, draw({ batch, history: [] })]);
  out[lang] = {
    ...Object.fromEntries(rows),
    closed: draw({ batch: live('stack', 'final'), history: [closed] }, 'batch-1'),
    gitlab: draw({ forge: 'gitlab', batch: CASES.final, history: [] }),
  };
}
console.log(JSON.stringify(out));
