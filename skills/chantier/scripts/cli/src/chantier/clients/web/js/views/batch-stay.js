// What stays in sight on a narrow Batch page's Graph and DAG, and the column head both pages draw.
// There the title, the figures, the tabs, the line of buttons and the head keep their place, and what
// is under the head scrolls in itself (`.gunder`), the page does not. With less than `ROOM` left
// under them (a low window) the page scrolls instead: the title and the figures leave, the buttons
// and the head stick under the page's bar (`data-low` on the main area, which no redraw replaces).
//   columnHead({ project, batch, state, merged, total, spent, open }) is the head's markup.
//   stayed(bar, head, name, under) is a view's two parts, `name` keeping the scroll over a redraw.
//   bindStay() returns its cleanup; `afterStay(root)` runs after each paint.
import { $, html, whole } from '../core/dom.js';
import { usd } from '../core/format.js';
import { href } from '../core/router.js';
import { t } from '../model/words.js';
import { stateGlyph } from '../ui/icons.js';
import { mark } from '../ui/parts.js';

const ROOM = 200; // px under the head, at least: the floor of the other tabs' views
const GLYPH = { running: 'working', paused: 'waits', closed: 'done' };

// The project over the batch, the state's icon and word, the CRs merged of the total and the spend.
// With `open`, its words, the project is a link to its batch (the Batches page); without, plain text.
export function columnHead({ project, batch, state, merged, total, spent, open }) {
  const word = t(`costs.receipt_state_${state}`);
  const figures = `${merged}/${total}`;
  const [, rest = ''] = t('overview.merged', { a: merged, b: total }).split(figures);
  const name = html`${mark(project)}<span class="bpn">${project}</span><span class="bsep"> · </span><span class="bbn">${batch}</span>`;
  const title = open
    ? html`<a class="btitle" href="${href({ project, view: 'batch' })}" data-batch-open="${project}" data-key="bopen-${project}" title="${open}">${name}</a>`
    : html`<div class="btitle">${name}</div>`;
  return html`<header class="bhd">${title}<div class="bfacts"><span class="bst ${state}" title="${word}">${stateGlyph(GLYPH[state])}<span class="bstw">${word}</span></span><span class="bcount"><span class="bfig">${whole(figures)}</span> <span class="bword">${rest.trim()}</span></span><span class="bspend">${usd(spent)}</span></div></header>`;
}

export const stayed = (bar, head, name, under) =>
  html`<div class="gstuck" data-key="gstuck">${bar}${head}</div><div class="gunder" data-key="gunder" data-scroll="${name}">${under}</div>`;

// Is there room left under the head? Its top is read where the page's own scroll does not move it.
function fit() {
  const main = $('.main');
  const under = $('.batch .gunder');
  // in the full page the view is out of the page's flow: keep what the page had
  if (!under || $('.app[data-fullpage]')) return;
  const block = under.getBoundingClientRect().top - main.getBoundingClientRect().top;
  main.toggleAttribute('data-low', main.clientHeight - (block + main.scrollTop) < ROOM);
}

let observer = null; // what may change the room: the window, the bar, the title row, the notice

export function afterStay(root) {
  fit();
  if (!observer) return;
  observer.disconnect();
  if (!$('.gunder', root)) return;
  const around = ['.main', '.main > .head', '.titlerow', '#notice'].map((s) => $(s));
  for (const el of [...around, $('.gstuck', root)]) if (el) observer.observe(el);
}

export function bindStay() {
  if (typeof ResizeObserver !== 'undefined') observer = new ResizeObserver(fit);
  return () => {
    observer?.disconnect();
    observer = null;
    $('.main')?.removeAttribute('data-low');
  };
}
