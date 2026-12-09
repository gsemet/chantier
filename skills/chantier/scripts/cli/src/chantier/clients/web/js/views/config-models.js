// The Models tab's ordered list editor. Each `model` cell, and each `escalation` cell the view
// allows, is the list the page holds for the planning surface's project file, or, when that file
// holds none, the list the weaker layers give (the surface's, else the shipped one; never the code
// repository's, which is stronger). One line per entry: its position, the model, move up, move
// down and remove; under them the host's add control. Every control asks for the role's whole new
// list (`listChange`), which the view judges by a dry run, then writes by Save.

import { html } from '../core/dom.js';
import { t } from '../model/words.js';

const PLANS = {
  pro: 'Pro',
  pro_plus: 'Pro+',
  max: 'Max',
  business: 'Business',
  enterprise: 'Enterprise',
};

// The plans that include a model, from GitHub's table: plans is { pro: true, ... }, or null for
// a model the table does not list.
function plansOf(model) {
  if (!('plans' in model)) return '';
  if (!model.plans) return t('config.no_plans');
  return Object.entries(PLANS)
    .filter(([key]) => model.plans[key] !== false && model.plans[key] != null)
    .map(([key, name]) => (model.plans[key] === true ? name : `${name}: ${model.plans[key]}`))
    .join(', ');
}

export function modelLabel(model) {
  const plans = plansOf(model);
  return `${model.id} (${model.name})${plans ? ` - ${plans}` : ''}`;
}

// What the planning surface's project file holds for a key; a held reset counts as nothing.
export const mine = (row, key) => {
  const held = row[key].layers['surface project'];
  return held === 'reset' ? null : held;
};

const flat = (value) => (value == null ? [] : [value].flat().map(String));

// The list the layers weaker than the project's file give: the surface's, else the shipped one (a
// reset in the surface gives the shipped one). None where neither sets one (the user's own agent).
const WEAKER = ['surface', 'defaults'];
function weaker(row, key) {
  const layers = row[key].layers;
  const layer = WEAKER.find((l) => layers[l] != null && layers[l] !== 'reset');
  return layer ? { list: flat(layers[layer]), layer } : { list: [], layer: null };
}

// Where editing starts: the project file's own list, else the weaker layers' list.
const held = (row, key) => {
  const own = mine(row, key);
  return own == null ? weaker(row, key).list : flat(own);
};

const isParent = (list) => list.length === 1 && list[0].toLowerCase() === 'inherit';

function button(act, i, word, sign, disabled) {
  return html`<button class="btn" type="button" data-list="${act}" data-index="${i}" aria-label="${word}" title="${word}" ${disabled ? 'disabled' : ''}>${sign}</button>`;
}

function entry(model, i, count, off) {
  const n = i + 1;
  const words = (key) => t(key, { model, n });
  return html`<li><span class="pos">${n}</span><span class="mid" title="${model}">${model}</span>${button('up', i, words('config.list.up'), '↑', off || i === 0)}${button('down', i, words('config.list.down'), '↓', off || i === count - 1)}${button('remove', i, words('config.list.remove'), '×', off || count <= 1)}</li>`;
}

// The add control of a host: a select of the catalogue's models not listed (Claude Code), a typed
// identifier (T3 Code), or either (Copilot, which takes any well-formed identifier).
function adder(hostId, host, list, off) {
  const d = off ? 'disabled' : '';
  const pickWord = t('config.list.add_pick');
  const free = host.catalog.filter((m) => !list.includes(m.id));
  const select = html`<select data-list-pick aria-label="${pickWord}" title="${pickWord}" ${d}><option value="" selected>${pickWord}</option>${free.map((m) => html`<option value="${m.id}">${modelLabel(m)}</option>`)}</select>`;
  const hint = t(host.open_models ? 'config.list.add_open' : 'config.list.add_typed');
  const addWord = t('config.list.add');
  const typed = html`<input type="text" data-list-typed aria-label="${hint}" title="${hint}" placeholder="${hint}" ${d} /><button class="btn" type="button" data-list="add" aria-label="${addWord}" title="${addWord}" ${d}>${addWord}</button>`;
  if (host.open_models) return html`<div class="madd">${typed}</div>`;
  if (hostId === 'copilot') return html`<div class="madd">${select}${typed}</div>`;
  return html`<div class="madd">${select}</div>`;
}

// The list in effect, whichever layer gives it (the repository's included), with its layer.
function inEffect(row, key) {
  const ids = (row[key].list ?? []).map((m) => m.id);
  const value = ids.length ? ids.join(', ') : '-';
  const layer = row[key].layer;
  const text = layer ? t('config.in_layer', { value, layer }) : value;
  return html`<div class="eff">${t('config.effective')} ${text}</div>`;
}

function origin(row, key, off) {
  const own = mine(row, key);
  const from = weaker(row, key);
  const lines = [];
  if (own == null && from.layer) lines.push(t('config.list.from', { layer: from.layer }));
  if (own != null && from.layer)
    lines.push(t('config.inherited_from', { value: from.list.join(', '), layer: from.layer }));
  for (const [layer, value] of Object.entries(row[key].layers))
    if (value === 'reset') lines.push(t('config.reset', { layer }));
  const out = lines.map((l) => html`<div class="inh">${l}</div>`);
  if (own != null) {
    const word = t('config.limits.inherit');
    out.push(
      html`<button class="btn" type="button" data-list="inherit" aria-label="${word}" title="${word}" ${off ? 'disabled' : ''}>${word}</button>`,
    );
  }
  return out;
}

// T3 Code's action for the parent's model: the list `inherit`, in place of the whole list.
function parent(hostId, row, key, off) {
  if (hostId !== 't3code' || key !== 'model') return '';
  const own = mine(row, key);
  const word = t('config.list.parent');
  const done = own != null && isParent(flat(own));
  return html`<button class="btn" type="button" data-list="parent" aria-label="${word}" title="${word}" ${off || done ? 'disabled' : ''}>${word}</button>`;
}

export function listCell(hostId, host, row, key, writable) {
  const list = held(row, key);
  const off = !writable;
  const items = list.map((m, i) => entry(m, i, list.length, off));
  const none = list.length ? '' : html`<div class="inh">${t('config.list.none')}</div>`;
  const over = (row.overridden_keys ?? []).includes(key)
    ? html`<div class="over">${t('config.overridden', { path: row.overridden_by })}</div>`
    : '';
  return html`<div class="mcell" data-list-key="${key}"><ol class="medit">${items}</ol>${none}${origin(row, key, off)}<div class="mact">${adder(hostId, host, list, off)}${parent(hostId, row, key, off)}</div>${inEffect(row, key)}${over}</div>`;
}

// The whole new list an action asks for, from the list the page holds; undefined when it asks for
// nothing (an empty pick, the last entry's removal), null for the inherited value.
const swap = (list, a, b) => {
  if (a < 0 || b >= list.length) return undefined;
  const out = [...list];
  [out[a], out[b]] = [out[b], out[a]];
  return out;
};
const append = (list, model) => {
  if (!model) return undefined;
  return isParent(list) ? [model] : [...list, model];
};
const ACTIONS = {
  up: (list, i) => swap(list, i - 1, i),
  down: (list, i) => swap(list, i, i + 1),
  remove: (list, i) => (list.length > 1 ? list.filter((_, at) => at !== i) : undefined),
  inherit: () => null,
  parent: () => ['inherit'],
  add: (list, _, model) => append(list, model),
  pick: (list, _, model) => append(list, model),
};

export function nextList(list, act, i, model) {
  return ACTIONS[act] ? ACTIONS[act](list, i, model) : undefined;
}

// The change a control of a list cell asks for, or null when it asks for nothing.
export function listChange(view, el) {
  const tr = el.closest('tr');
  const cell = el.closest('[data-list-key]');
  const key = cell.dataset.listKey;
  const row = view.hosts[tr.dataset.host]?.roles.find((r) => r.role === tr.dataset.role);
  if (!row) return null;
  const act = el.dataset.list ?? 'pick';
  const typed = cell.querySelector('[data-list-typed]');
  const model = (act === 'pick' ? el.value : (typed?.value ?? '')).trim();
  const value = nextList(held(row, key), act, Number(el.dataset.index), model);
  if (value === undefined) return null;
  return { host: tr.dataset.host, role: tr.dataset.role, key, value };
}

// After a refused change the add controls go back to empty; the list is what the page still holds.
export function clearAdders(root, change) {
  const tr = [...root.querySelectorAll('tr[data-role]')].find(
    (r) => r.dataset.host === change.host && r.dataset.role === change.role,
  );
  const cell = tr?.querySelector(`[data-list-key="${change.key}"]`);
  for (const el of cell?.querySelectorAll('[data-list-typed], [data-list-pick]') ?? [])
    el.value = '';
}
