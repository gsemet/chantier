// The Configuration view's surface group, under the Limits tab: the two keys of the whole planning
// surface (`surface.slots`, `surface.reservation`), apart from the project's own limits because
// they are saved in the surface root's file, alone, with that file's hash (`view.surface.sha256`).
// It names the file. Its own Save and Cancel sit in the group.

import { html } from '../core/dom.js';
import { t } from '../model/words.js';

export const SURFACE = [
  { key: 'surface.slots', id: 'slots', number: true },
  { key: 'surface.reservation', id: 'reservation', number: false },
];

function effective(held) {
  if (held.effective == null) return t('config.limits.unset');
  return t('config.in_layer', { value: held.effective, layer: held.layer });
}

function row(spec, held, writable) {
  const off = writable ? '' : 'disabled';
  const input = spec.number
    ? html`<input type="number" min="1" step="1" data-surface="${spec.key}" value="${held.value ?? ''}" placeholder="${t('config.inherited')}" ${off} />`
    : html`<input type="text" data-surface="${spec.key}" value="${held.value ?? ''}" placeholder="${t('config.inherited')}" ${off} />`;
  return html`<div class="lrow" data-limit-row="${spec.key}"><div>${t(`config.surface.${spec.id}`)}<small>${t(`config.surface.${spec.id}.text`)}</small></div><div>${input}<div class="eff">${t('config.effective')} ${effective(held)}</div></div></div>`;
}

// `pending` is the change judged and not yet saved, if any.
export function surfaceGroup(view, pending) {
  const group = view.surface;
  if (!group) return '';
  const bar = pending
    ? html`<div class="bar"><button class="btn pri" type="button" data-surface-save ${view.writable ? '' : 'disabled'}>${t('config.surface.save')}</button><button class="btn" type="button" data-surface-cancel>${t('config.surface.cancel')}</button></div>`
    : '';
  const rows = SURFACE.map((spec) => row(spec, group[spec.id], view.writable));
  return html`<section class="limits" data-surface-group><h2>${t('config.surface.title')}</h2><div class="note">${t('config.surface.text', { file: group.file })}</div>${rows}${bar}</section>`;
}

// The change a control asks for: a whole number or a duration, or null for the inherited value.
export function surfaceChange(key, text) {
  const value = text.trim();
  if (value === '') return { key, value: null };
  return { key, value: key === 'surface.slots' ? Number(value) : value };
}
