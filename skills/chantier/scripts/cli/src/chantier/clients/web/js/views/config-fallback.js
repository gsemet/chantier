// The Configuration view's fallback block, under each host's role table on the Models tab: the
// project's own ordered list of fallback models (`hosts.<host>.fallback` in the planning surface's
// project file) as rows with move up, move down and remove, a control to add a model (a select of
// the host's catalogue, or a free identifier on an open-model host), the weaker layers' list
// greyed, the list in effect with its layer, and a control that takes the key back. Each control
// builds the project's whole new list and sends one change `{host, key: "fallback", value}`
// through the view's `judge`, like the Models tab's other changes; removing the last model sends
// null (an empty list is never written).

import { html } from '../core/dom.js';
import { t } from '../model/words.js';

const PROJECT = 'surface project';
const WEAKER = ['defaults', 'surface'];

// The list the planning surface's project file holds for a host; a held reset counts as none.
export const mineList = (fallback) => {
  const held = fallback?.layers?.[PROJECT];
  return Array.isArray(held) ? held : [];
};

// A model as the host's catalogue names it, else the text as written.
function label(host, text) {
  const found = host.catalog.find((m) => m.id === text);
  return found ? `${found.id} (${found.name})` : text;
}

// A small control: its words as `aria-label` and `title`.
function control(act, index, words, off) {
  return html`<button class="btn" type="button" data-fb-act="${act}" data-fb-index="${index}" aria-label="${words}" title="${words}" ${off ? 'disabled' : ''}>${words}</button>`;
}

function row(host, text, index, count, writable) {
  const off = !writable;
  return html`<li class="frow" data-fb-row="${index}"><span class="pos">${index + 1}.</span><span class="fmodel">${label(host, text)}</span><span class="fctl">${control('up', index, t('config.fallback.up'), off || index === 0)}${control('down', index, t('config.fallback.down'), off || index === count - 1)}${control('remove', index, t('config.fallback.remove'), off)}</span></li>`;
}

// The weaker layers' list (the strongest that sets one), greyed with its layer, and a reset
// wherever a layer holds one, as the role cells show an inherited value.
function inherited(fallback) {
  const layers = fallback.layers;
  const lines = [];
  const set = WEAKER.filter((l) => Array.isArray(layers[l])).pop();
  if (set) lines.push(t('config.inherited_from', { value: layers[set].join(', '), layer: set }));
  for (const [layer, held] of Object.entries(layers))
    if (held === 'reset') lines.push(t('config.reset', { layer }));
  return lines.map((l) => html`<div class="inh">${l}</div>`);
}

function adder(hostId, host, list, writable) {
  const off = writable ? '' : 'disabled';
  if (host.open_models) {
    const words = t('config.fallback.add_button');
    return html`<div class="fadd"><input type="text" data-fb-text="${hostId}" placeholder="${t('config.fallback.add_text')}" aria-label="${t('config.fallback.add_text')}" ${off} /><button class="btn" type="button" data-fb-act="add" data-fb-index="-1" aria-label="${words}" title="${words}" ${off}>${words}</button></div>`;
  }
  const choices = host.catalog
    .filter((m) => !list.includes(m.id))
    .map((m) => html`<option value="${m.id}">${m.id} (${m.name})</option>`);
  const words = t('config.fallback.add');
  return html`<div class="fadd"><select data-fb-add="${hostId}" aria-label="${words}" title="${words}" ${off}><option value="" selected>${words}</option>${choices}</select></div>`;
}

function effect(fallback) {
  if (!fallback.effective.length) return t('config.fallback.none');
  const value = fallback.effective.map((m) => m.id).join(', ');
  return t('config.in_layer', { value, layer: fallback.layer });
}

export function fallbackBlock(hostId, host, writable) {
  const fallback = host.fallback;
  if (!fallback) return '';
  const list = mineList(fallback);
  const rows = list.map((text, i) => row(host, text, i, list.length, writable));
  const words = t('config.fallback.inherit');
  const inherit = Array.isArray(fallback.layers[PROJECT])
    ? html`<button class="btn" type="button" data-fb-act="inherit" data-fb-index="-1" aria-label="${words}" title="${words}" ${writable ? '' : 'disabled'}>${words}</button>`
    : '';
  const over = fallback.overridden_by
    ? html`<div class="over">${t('config.overridden', { path: fallback.overridden_by })}</div>`
    : '';
  return html`<div class="fallback" data-fallback="${hostId}"><h3>${t('config.fallback')}</h3><div class="cap">${t('config.fallback.text')}</div>${inherited(fallback)}${rows.length ? html`<ol class="flist">${rows}</ol>` : ''}${adder(hostId, host, list, writable)}${inherit}<div class="eff">${t('config.effective')} ${effect(fallback)}</div>${over}</div>`;
}

// Two entries swapped in place; true, so a move reads as one condition.
const swap = (list, a, b) => {
  [list[a], list[b]] = [list[b], list[a]];
  return true;
};

// Each control's edit of the project's list in place, when its index allows it; false otherwise.
const EDITS = {
  add: (list, _, text) => {
    const value = (text ?? '').trim();
    if (value) list.push(value);
    return Boolean(value);
  },
  up: (list, i) => i > 0 && i < list.length && swap(list, i - 1, i),
  down: (list, i) => i >= 0 && i < list.length - 1 && swap(list, i, i + 1),
  remove: (list, i) => i >= 0 && i < list.length && list.splice(i, 1).length === 1,
  inherit: (list) => {
    list.length = 0;
    return true;
  },
};

// The change a control asks for: the project's whole new list, or null for the inherited value
// (the last model removed, or "use the inherited value"); null when the control asks nothing.
// Adding to a project with no list of its own starts a list of that model alone.
export function fallbackChange(hostId, fallback, act, index, text) {
  const list = [...mineList(fallback)];
  const edit = Object.hasOwn(EDITS, act) ? EDITS[act] : null;
  if (!edit?.(list, index, text)) return null;
  return { host: hostId, key: 'fallback', value: list.length ? list : null };
}

// The change a control of a host's fallback block asks for, from the view the page holds.
export function fallbackAsked(view, el, act, text) {
  const hostId = el.closest('[data-fallback]')?.dataset.fallback;
  const fallback = view?.hosts[hostId]?.fallback;
  if (!fallback) return null;
  return fallbackChange(hostId, fallback, act, Number(el.dataset.fbIndex ?? -1), text);
}

// After a refused change the add controls of the host's block are emptied.
export function clearFallback(root, hostId) {
  for (const el of root.querySelectorAll(`[data-fb-add="${hostId}"], [data-fb-text="${hostId}"]`))
    el.value = '';
}
