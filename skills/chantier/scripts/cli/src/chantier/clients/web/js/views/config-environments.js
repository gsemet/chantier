// The Configuration page's "Environments": one row per machine that can run Drivers, in the order
// of the surface root's file, for every project. The rows are the page's own until Save: a refused
// list stays as typed, the server's words on the row they are about.

import { delegate, html } from '../core/dom.js';
import { blankRow, listValue, marked, renamed } from '../model/environments.js';
import { t } from '../model/words.js';
import { draft, ENVIRONMENTS, editRows, rows } from './config-save.js';

let added = 0;

const FIELDS = [
  ['name', 'env_name'],
  ['tags', 'env_tags'],
  ['slots', 'env_slots'],
  ['about', 'env_about'],
];

function line(row, number, writable) {
  const off = writable ? '' : 'disabled';
  const name = row.name.trim() || t('config.env_number', { n: number });
  const fields = FIELDS.map(([field, word]) => {
    const hint = field === 'tags' ? t('config.env_tags_hint') : '';
    const mode = field === 'slots' ? 'numeric' : 'text';
    return html`<label class="env-${field}"><span class="env-l vh">${t(`config.${word}`)}</span><input type="text" inputmode="${mode}" data-env="${row.id}" data-field="${field}" data-key="env-${row.id}-${field}" value="${row[field]}" placeholder="${hint}" ${off} /></label>`;
  });
  const remove = row.main
    ? ''
    : html`<button class="ic" type="button" data-env-rm="${row.id}" data-key="env-${row.id}-rm" aria-label="${t('config.env_remove_of', { name })}" title="${t('config.remove')}" ${off}>×</button>`;
  const rename = renamed(row)
    ? html`<p class="env-say">${t('config.env_renamed', { name: row.name.trim() })}</p>`
    : '';
  const refused = (draft.refused?.[row.id] ?? []).map(
    (text) => html`<p class="env-say note bad">${text}</p>`,
  );
  return html`<div class="envrow" role="group" aria-label="${name}">${fields}<span class="env-end"><label class="env-main"><input type="checkbox" data-env-main="${row.id}" data-key="env-${row.id}-main" ${row.main ? 'checked' : ''} ${off} /> ${t('config.env_main')}</label>${remove}</span>${rename}${refused}</div>`;
}

function body(view, writable) {
  if (view.surface.environments === null)
    return html`<p class="note bad">${t('config.env_broken', { file: view.surface.file })}</p>`;
  const list = rows();
  const columns = FIELDS.map(([, word]) => html`<span>${t(`config.${word}`)}</span>`);
  const table = list.length
    ? html`<div class="envhead" aria-hidden="true">${columns}<span></span></div>${list.map((row, i) => line(row, i + 1, writable))}`
    : html`<p class="note">${t('config.env_none')}</p>`;
  return html`${table}<button class="addc" type="button" data-env-add data-key="env-add" ${writable ? '' : 'disabled'}>${t('config.env_add')}</button><p class="hint">${t('config.env_published')}</p>`;
}

// Nothing with no planning surface: those projects edit their own file.
export function environments(view, writable) {
  if (!view.surface) return '';
  return html`<section class="sgroup envs"><h3>${t('config.group_environments')}</h3><span class="sub">${t('config.group_environments.text')}</span>${body(view, writable)}</section>`;
}

const ask = () => [{ key: ENVIRONMENTS, value: listValue(rows()) }];
const set = (id, field, value) =>
  editRows((list) => list.map((row) => (row.id === id ? { ...row, [field]: value } : row)));

// `act(ask)` judges and draws, `redraw()` draws.
export function environmentHandlers(root, act, redraw) {
  const focus = (key) => root.querySelector(`[data-key="${key}"]`)?.focus();
  return [
    // the row follows the typing, so a redraw never takes a typed letter back
    delegate(root, 'input', '[data-env]', (_, el) =>
      set(el.dataset.env, el.dataset.field, el.value),
    ),
    delegate(root, 'change', '[data-env]', (_, el) => {
      set(el.dataset.env, el.dataset.field, el.value);
      act(ask);
    }),
    delegate(root, 'change', '[data-env-main]', (_, el) => {
      editRows((list) => marked(list, el.dataset.envMain, el.checked));
      act(ask);
    }),
    // an added row is judged when something is typed in it
    delegate(root, 'click', '[data-env-add]', () => {
      const id = `n${++added}`;
      editRows((list) => [...list, blankRow(id)]);
      redraw();
      focus(`env-${id}-name`);
    }),
    delegate(root, 'click', '[data-env-rm]', async (_, el) => {
      editRows((list) => list.filter((row) => row.id !== el.dataset.envRm));
      await act(ask);
      focus('env-add');
    }),
  ];
}
