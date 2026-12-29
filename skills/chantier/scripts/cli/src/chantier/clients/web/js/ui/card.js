// The one card of the board, the only module that writes the class `card` and the `card-*` classes
// (DESIGN.md). Pure: `card(parts)` returns the markup, every page builds its cards with it.
//   as        'div' (default), 'section', 'button' or 'a' (with `href`: it opens in a new tab)
//   classes   page hooks (`pi`, `node`...), `attrs`: markup of attributes (opener, drag, data-*)
//   variants  names of card.css variants: sel, pick-up, picked, drag, pending, dim, highlight,
//             draft, flush, compact, clamp, paper (`card-paper.css`, the Batch time card), lite (the Batch graph's:
//             on a phone its priority chip and its band go, but the band's foot), tiny (the Batch
//             Kanban's very small card, `components/card-tiny.css`), lines (the title takes two lines
//             at most), dag (the Batch DAG's small card, `components/card-dag.css`), role (the
//             Configuration page's role card: with `lead`, a step with no model, or `focus`, its editor open)
//   priority  a bucket or a batch folder: its chip is first in the top row; `picked` puts the check mark after it
//   top       the rest of the top row; `title` (in a `heading` tag when it is one), `labels`,
//             `desc` (shown when given, even empty), `body` (a free block)
//   meta      the band's left items, `end` its right-aligned end, `foot` what follows the end
//   stamps    a paper card's rubber stamps: `{ kind, text }`, kind merged, ready, working or rework
import { html, raw, textOf } from '../core/dom.js';
import { icon } from './icons.js';
import { priorityChip } from './parts.js';

const ELEMENTS = new Set(['div', 'section', 'a', 'button']);
const TITLES = new Set(['div', 'h2', 'h3']);
const given = (markup) => textOf(markup) !== '';

const check = html`<span class="card-check" aria-hidden="true">${icon('check')}</span>`;

// The top row: the priority chip first, then the check mark of a picked card, then the rest.
// A `lite` card's chip, and its band when it has no foot, carry `card-drop`, which its sheet hides on
// a phone; with a foot, the sheet hides there the band's items up to its end, the foot following it.
function topRow({ priority, picked, top, lite }) {
  const chip = priority ? priorityChip(priority, { also: lite ? ' card-drop' : '' }) : '';
  const first = html`${chip}${chip && picked ? check : ''}${top}`;
  return given(first) ? html`<div class="card-top">${first}</div>` : '';
}

function band({ meta, end, foot, lite }) {
  if (!given(html`${meta}${end}${foot}`)) return '';
  const last = given(end) ? html`<span class="card-end">${end}</span>` : '';
  const drop = lite && !given(foot) ? ' card-drop' : '';
  return html`<div class="card-meta${drop}">${meta}${last}${foot}</div>`;
}

const stamp = ({ kind, text }) => html`<span class="card-stamp card-stamp-${kind}">${text}</span>`;

function heading({ title, tag }) {
  if (!given(title)) return '';
  const open = raw(`<${tag} class="card-title" title="`);
  return html`${open}${textOf(title)}${raw('">')}${title}${raw(`</${tag}>`)}`;
}

export function card(parts = {}) {
  const { as = 'div', href = '', classes = '', attrs = '', variants = [] } = parts;
  const { heading: tag = 'div', desc = null, body = '', labels = '' } = parts;
  if (!ELEMENTS.has(as) || !TITLES.has(tag)) throw new Error(`card: ${as}, ${tag}`);
  const names = ['card', ...variants.filter(Boolean).map((v) => `card-${v}`), classes]
    .filter(Boolean)
    .join(' ');
  const link =
    as === 'a'
      ? html` href="${href}" target="_blank" rel="noopener"`
      : as === 'button'
        ? html` type="button"`
        : '';
  const text = desc === null ? '' : html`<div class="card-desc">${desc}</div>`;
  const block = given(body) ? html`<div class="card-body">${body}</div>` : '';
  const lite = variants.includes('lite');
  const inner = html`${topRow({ ...parts, lite })}${heading({ title: parts.title, tag })}${labels}${text}${block}${band({ ...parts, lite })}${(parts.stamps ?? []).map(stamp)}`;
  return html`${raw(`<${as}`)} class="${names}"${link} ${attrs}>${inner}${raw(`</${as}>`)}`;
}

// Put a variant on a card, or take it off: the drag and the light of the Batch graph.
export const cardMark = (element, variant, on = true) =>
  element.classList.toggle(`card-${variant}`, on);
