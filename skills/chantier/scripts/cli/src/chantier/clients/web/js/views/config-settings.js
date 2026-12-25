// The Configuration page's "Settings": the project's limits, the two limits of the whole planning
// surface and its machines (`config-environments.js`) and, read-only, how long the shown host's agents wait. A field shows the value in effect;
// emptied, its key is removed. A shown unit never changes a value, and an untouched field is never
// written.

import { html } from '../core/dom.js';
import { t } from '../model/words.js';
import { empty } from '../ui/parts.js';
import { environments } from './config-environments.js';

const thousands = {
  unit: 'ktokens',
  show: (value) => Math.round(Number(value)) / 1000,
  write: (n) => Math.round(n * 1000),
};
const whole = { show: (value) => value, write: (n) => n };
const SECONDS = { s: 1, m: 60, h: 3600 };
const minutes = {
  unit: 'min',
  show: (value) => {
    const found = /^(\d+)([smh])$/.exec(value);
    return found ? Math.round((found[1] * SECONDS[found[2]] * 100) / 60) / 100 : value;
  },
  write: (n) => (Number.isInteger(n) ? `${n}m` : `${Math.round(n * 60)}s`),
};

export const FIELDS = {
  'specifying.parallel': { id: 'parallel', ...whole, unit: 'changes', min: 1 },
  'batch.slots': { id: 'slots', ...whole, unit: 'drivers', min: 0 },
  'context.autocompact': { id: 'autocompact', ...thousands, min: 0 },
  'context.maximum': { id: 'maximum', ...thousands, min: 0 },
  'surface.slots': { id: 'surface_slots', ...whole, unit: 'drivers', min: 1 },
  'surface.reservation': { id: 'reservation', ...minutes, min: 1 },
};

// The value a field of the page writes: null for an emptied one.
export const written = (key, text) => (text.trim() === '' ? null : FIELDS[key].write(Number(text)));

function field(key, held, writable) {
  const spec = FIELDS[key];
  const id = `set-${spec.id}`;
  const value = held.effective == null ? '' : spec.show(held.effective);
  const help = t(`config.set_${spec.id}.text`);
  const small = help ? html`<small>${help}</small>` : '';
  const over = held.overridden_by
    ? html`<p class="over">${t('config.limit_overridden', { path: held.overridden_by })}</p>`
    : '';
  const placeholder = t(key === 'surface.slots' ? 'config.no_limit' : 'config.not_set');
  return html`<div class="set"><label for="${id}">${t(`config.set_${spec.id}`)}${small}</label><span class="val"><input id="${id}" type="number" min="${spec.min}" step="any" data-set="${key}" data-key="${id}" value="${value}" placeholder="${placeholder}" ${writable ? '' : 'disabled'} /><span class="u">${t(`config.unit_${spec.unit}`)}</span></span>${over}</div>`;
}

const block = (group, body, sub = '') =>
  html`<section class="sgroup"><h3>${t(`config.group_${group}`)}</h3>${sub ? html`<span class="sub">${sub}</span>` : ''}${body}</section>`;

function limits(view, writable) {
  if (!view.limits) return empty(t('config.limits_unreadable'));
  const rows = (keys) => keys.map((key) => field(key, view.limits[key], writable));
  const warned = (view.context_warnings ?? []).map((w) => html`<p class="note bad">${w}</p>`);
  const surface = view.surface
    ? block(
        'surface',
        [
          field('surface.slots', view.surface.slots, writable),
          field('surface.reservation', view.surface.reservation, writable),
        ],
        t('config.group_surface.text'),
      )
    : '';
  return html`${block('batches', rows(['specifying.parallel', 'batch.slots']))}${block('context', [warned, rows(['context.autocompact', 'context.maximum'])])}${surface}${environments(view, writable)}`;
}

const SETTINGS = ['steering_wake', 'cache_ttl', 'ci_reruns'];

// One row where the columns agree, one per column where they differ.
function waitingRows(host, id) {
  const setting = host.settings[id];
  const used = host.columns
    .map((column) => ({ column, cell: setting.columns[column.id] }))
    .filter(({ cell }) => !cell.not_used);
  const same = new Set(used.map(({ cell }) => cell.text)).size <= 1;
  const shown = same ? used.slice(0, 1) : used;
  const word = t(`config.timing_${id}`);
  const help = html`<small>${t(`config.timing_${id}.text`)}</small>`;
  const line = (label, value, title) =>
    html`<div class="set"><span>${label}${help}</span><span class="val"><span class="ro" title="${title}">${value}</span></span></div>`;
  if (!shown.length) return line(word, t('config.not_used'), '');
  return shown.map(({ column, cell }) =>
    line(
      same ? word : t('config.per_column', { setting: word, column: column.name }),
      cell.text,
      cell.default ? '' : `${cell.layer}: ${cell.src}`,
    ),
  );
}

function waiting(view, hostId) {
  const host = view.timing?.[hostId];
  const name = view.hosts[hostId]?.name ?? hostId;
  if (!host) return html`<p class="note">${t('config.timing_unreadable')}</p>`;
  const cold = view.hosts[hostId]?.timing_warnings?.length
    ? html`<p class="note bad">${t('config.wake_warning')}</p>`
    : '';
  return html`<section class="sgroup anchor" id="cfg-waiting"><h3>${t('config.group_waiting', { host: name })}</h3><span class="sub">${t('config.group_waiting.text')}</span>${SETTINGS.map((id) => waitingRows(host, id))}${cold}</section>`;
}

export function settings(view, hostId, writable) {
  return html`<div class="settings anchor" id="cfg-settings"><h2 class="big">${t('config.settings')}</h2>${limits(view, writable)}${waiting(view, hostId)}</div>`;
}
