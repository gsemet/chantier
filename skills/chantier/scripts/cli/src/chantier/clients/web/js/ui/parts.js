// The small pieces every view draws the same way: tags, meters, figures, the empty state, marks.
import { html, whole as noBreak, vars } from '../core/dom.js';
import { markOf, percent } from '../core/format.js';
import { vstate } from '../model/semantics.js';
import { t } from '../model/words.js';
import { stateGlyph } from './icons.js';

// A tag: `kind` is a CSS class of components.css (working, blocked, ready, waits, queued...).
export const tag = (kind, text, { badge = false } = {}) =>
  html`<span class="tag ${kind}${badge ? ' badge' : ''}">${text}</span>`;

// The priority chip, the one of every card that has a priority: `bucket` is `inbox`, P1 to P4,
// 3-ready or, for a CR of the batch, its batch folder (1-pending, 2-actives, 3-done). `button` draws it as a toggle (`on`: filled, else the `off` look); `attrs`
// is the toggle's markup of attributes; `also`, more classes (a lite card's, from card.js).
export const priorityChip = (bucket, { button = false, on = true, attrs = '', also = '' } = {}) => {
  const name = bucket === 'inbox' ? t('priority.inbox') : bucket;
  if (!button) return tag(`pri-${bucket}${also}`, name);
  return html`<button type="button" class="tag pri-${bucket}${on ? '' : ' off'}" aria-pressed="${on}" ${attrs}>${name}</button>`;
};

// A state's small icon, in the state's colour: `s` is a state's name or a CR.
export const stateIcon = (s) => {
  const name = typeof s === 'string' ? s : vstate(s);
  return html`<span class="si ${name}">${stateGlyph(name)}</span>`;
};

// The tag of a CR's state: its icon and its word in grey ink. A queued CR held by its
// dependencies reads "waits".
export const stateTag = (c, opts) =>
  tag(`st ${vstate(c)}`, html`${stateIcon(c)}${t(`state.${vstate(c)}`)}`, opts);

// The tag of the CR the batch would start next, in the queued grey; nothing for another.
// The sentence on the CR the surface holds back, as the server gives it.
export const heldBack = (c) =>
  c.held_back ? html`<div class="np">${noBreak(c.held_back)}</div>` : '';

export const nextTag = (c) => (c.next_to_start ? tag('queued', t('card.next')) : '');

// "release" or "fix" for a CR of that kind, else nothing.
export const kindTag = (c) =>
  c.kind ? tag(`kind-${c.kind}`, t(`kind.${c.kind}`), { badge: true }) : '';

// A stacked bar: `parts` are `{ n, color }` with a token for the colour, `whole` the full width.
export function meter(parts, whole) {
  const bars = parts
    .filter((p) => p.n > 0)
    .map(
      (p) =>
        html`<i data-vars="${vars({ '--w': `${percent(p.n, whole)}%`, '--c': p.color })}"></i>`,
    );
  return html`<div class="meter">${bars}</div>`;
}

const TONES = { go: 'ready', hot: 'blocked' };

// A figure with its label and sub-line: `tone` is calm, go or hot (go and hot carry a state
// icon before the label); `go` the view a click opens; `extra` is markup under the figure.
export function kpi({ tone = '', label, value, sub = '', go = null, extra = '', tip = '' }) {
  const attrs = go ? html` data-go="${go}" role="link" tabindex="0"` : '';
  const mark = TONES[tone] ? stateIcon(TONES[tone]) : '';
  const tipAttr = tip ? html` title="${tip}"` : '';
  return html`<div class="kpi ${tone}"${attrs}${tipAttr}><span class="l">${mark}${label}</span><b>${value}</b>${extra}<span class="sub">${sub}</span></div>`;
}

// Findings ready, done and handover have no colour of their own: they take working's, merged's and
// waits'.
const STATE_COLOR = {
  ...Object.fromEntries(
    ['working', 'queued', 'waits', 'blocked', 'ready', 'draft', 'local', 'merged'].map((s) => [
      s,
      `var(--state-${s})`,
    ]),
  ),
  findings: 'var(--state-working)',
  done: 'var(--state-merged)',
  handover: 'var(--state-waits)',
};

// The token colour of a state, by its name or by a CR.
export const stateColor = (s) =>
  STATE_COLOR[typeof s === 'string' ? s : vstate(s)] ?? 'var(--state-queued)';

// What a view shows when it has nothing to show.
export const empty = (text) => html`<div class="empty">${text}</div>`;

// A project's coloured square with its first letter.
export const mark = (id) =>
  html`<span class="mark" data-mark="${markOf(id)}">${(id[0] ?? '?').toUpperCase()}</span>`;

// A small dot in a token colour.
export const dot = (color) => html`<span class="dot" data-vars="${vars({ '--c': color })}"></span>`;

// The blue dot of a project whose batch runs.
export const live = () => html`<span class="live" title="${t('project.running')}"></span>`;
