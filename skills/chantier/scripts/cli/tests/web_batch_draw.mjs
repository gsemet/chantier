// Runs the shipped `model/batch-draw.js` for a Python test: from fixtures given as JSON on stdin
// ({ name: { lang, rec, answer } }, a batch record and its `batch.times` answer) it prints
// { name: summary } of what `closedDraw` gives the Timeline, the Gantt and the time cards. Browser
// globals are stubbed.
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
const words = await load('js/model/words.js');
const { closedDraw } = await load('js/model/batch-draw.js');
const { closedLines } = await load('js/views/batch-timecards.js');
const { textOf } = await load('js/core/dom.js');
const { groupMarks, markWords } = await load('js/model/batch-marks.js');

let input = '';
for await (const chunk of process.stdin) input += chunk;
const out = {};
for (const [name, { lang = 'en', rec, answer }] of Object.entries(JSON.parse(input))) {
  words.setLanguage(lang);
  const draw = closedDraw(rec, answer);
  out[name] = {
    closed: draw.closed,
    end: draw.end,
    origin: draw.origin,
    slots: draw.slots,
    drawable: draw.drawable,
    notes: draw.notes,
    rows: draw.rows.map((r) => r.cr),
    // what a closed card adds under its rounds, by CR
    cardLines: Object.fromEntries(
      draw.rows.map((c) => [c.cr, textOf(closedLines(c, draw.items.get(c.cr)))]),
    ),
    ganttRows: draw.ganttRows.map((r) => r.cr),
    lanes: draw.lanes.map((l) => ({
      unit: l.unit,
      runs: l.runs.length,
      none: Boolean(l.none),
      whole: Boolean(l.whole),
      draw: l.span?.draw ?? null,
    })),
    items: Object.fromEntries(
      [...draw.items].map(([cr, i]) => [
        cr,
        {
          source: i.source,
          draw: i.draw,
          start: i.start,
          end: i.end,
          startUnknown: Boolean(i.startUnknown),
          endNote: Boolean(i.endNote),
          marks: i.marks.map((m) => [m.label, m.after]),
          // two pixels a minute
          grouped: i.marks.length
            ? groupMarks(i.marks, (iso) => Date.parse(iso) / 30000).map((g) => markWords(g).head)
            : [],
        },
      ]),
    ),
  };
}
process.stdout.write(JSON.stringify(out));
