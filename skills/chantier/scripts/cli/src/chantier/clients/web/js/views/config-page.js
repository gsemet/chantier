// The Configuration page's parts around the flows: the banner, "Everywhere, replace" and, at the
// bottom, the one Save bar (or the line naming the files the page saves in).

import { html } from '../core/dom.js';
import { shortDate } from '../core/format.js';
import { choiceOf, describe, effectiveList, isParent, listOf, replaced } from '../model/choices.js';
import { t, tn } from '../model/words.js';
import { roleName } from './config-flows.js';
import { draft, ENVIRONMENTS, unheld } from './config-save.js';
import { FIELDS } from './config-settings.js';

const capital = (text) => text.charAt(0).toUpperCase() + text.slice(1);

function moved(view, move) {
  const line = t('config.newest_moved', {
    date: shortDate(move.at),
    family: capital(move.family),
    old: move.old,
    new: move.new,
    host: view.hosts[move.host]?.name ?? move.host,
    role: move.role,
  });
  return move.generic ? `${line}; ${t('config.newest_generic')}` : line;
}

export function banner(view) {
  const lines = [];
  if (!view.writable) lines.push(html`<p class="note ro">${t('config.read_only')}</p>`);
  if (view.batch)
    lines.push(html`<p class="note">${t('config.next_batch', { batch: view.batch })}</p>`);
  for (const p of view.problems) lines.push(html`<p class="note bad">${p}</p>`);
  for (const w of view.gone_warnings ?? []) lines.push(html`<p class="note">${w}</p>`);
  for (const m of view.newest ?? []) lines.push(html`<p class="note">${moved(view, m)}</p>`);
  return lines;
}

const roleKeys = (row) => ['model', row.escalation.allowed && 'escalation'].filter(Boolean);

// One entry per choice among `words`, the first written one kept.
const choices = (host, words) => [...new Map(words.map((w) => [choiceOf(host, w), w])).values()];

// The two selects of "Everywhere, replace": the models the host's roles hold in effect, then its
// families and exact models.
export function everywhere(view, hostId, every, writable) {
  const host = view.hosts[hostId];
  const held = choices(
    host,
    host.roles.flatMap((row) => roleKeys(row).flatMap((key) => effectiveList(row, key))),
  );
  if (!held.length) return '';
  const catalog = hostId === 'copilot' ? host.catalog.map((m) => m.id) : [];
  const exact = hostId === 'claude' ? [] : held.filter((w) => !describe(host, hostId, w).newest);
  const parent = hostId === 't3code' ? ['inherit'] : [];
  const families = host.families.map((f) => f.alias);
  const targets = choices(host, [...families, ...catalog, ...exact, ...parent]);
  const from = held.includes(every.from) ? every.from : held[0];
  const to = targets.includes(every.to)
    ? every.to
    : targets.find((w) => choiceOf(host, w) !== choiceOf(host, from));
  const name = (word) =>
    isParent(word) ? t('config.parent_model') : describe(host, hostId, word).long;
  const select = (id, words, value) =>
    html`<select id="cfg-${id}" data-every="${id}" data-key="every-${id}" ${writable ? '' : 'disabled'}>${words.map((w) => html`<option value="${w}" ${w === value ? 'selected' : ''}>${name(w)}</option>`)}</select>`;
  const same = to === undefined || choiceOf(host, from) === choiceOf(host, to);
  return html`<div class="every"><label for="cfg-from">${t('config.every')}</label>${select('from', held, from)}<label for="cfg-to">${t('config.every_by')}</label>${select('to', targets, to)}<button class="btn" type="button" data-every-run data-key="every-run" ${writable && !same ? '' : 'disabled'}>${t('config.every_run')}</button></div>`;
}

// The changes "Everywhere, replace" asks for on a host: each list that holds `from`, as written.
export function everyChanges(view, hostId, from, to) {
  const host = view.hosts[hostId];
  return host.roles.flatMap((row) =>
    roleKeys(row).flatMap((key) => {
      const list = listOf(row, key);
      const value = replaced(host, list, from, to);
      if (!value || value.join('\n') === list.join('\n')) return [];
      return [{ host: hostId, role: row.role, key, value }];
    }),
  );
}

function names(view, hostId, changes) {
  const name = (change) => {
    if (change.key === ENVIRONMENTS) return t('config.group_environments');
    if (!change.host) return t(`config.set_${FIELDS[change.key].id}`);
    const role = roleName(change.role);
    return change.host === hostId ? role : `${role} (${view.hosts[change.host].name})`;
  };
  return [...new Set(changes.map(name))];
}

// When the pending changes apply, one sentence per kind held.
function applies(changes) {
  const kinds = new Set(
    changes.map((c) => {
      if (!c.host) return 'limits';
      return c.key === 'agent' ? 'agent' : 'start';
    }),
  );
  return ['start', 'agent', 'limits']
    .filter((kind) => kinds.has(kind))
    .map((kind) => t(`config.applies_${kind}`))
    .join(' ');
}

function footer(view) {
  if (!view.file) return '';
  const surface = view.surface ? ` ${t('config.saved_surface', { file: view.surface.file })}` : '';
  return html`<p class="foot">${t('config.saved_in', { file: view.file })}${surface}</p>`;
}

export function dock(view, hostId, writable) {
  const changes = [...draft.pending, ...draft.surface];
  // a list not held is still a change the bar names; a refused one keeps Save waiting
  const list = draft.refused ? { key: ENVIRONMENTS } : unheld();
  if (list && !changes.some((c) => c.key === ENVIRONMENTS)) changes.push(list);
  const saved = draft.saved.map((l) => html`<p class="note ok">${l}</p>`);
  const refused = draft.lines.map((l) => html`<p class="note bad">${l}</p>`);
  const shown = names(view, hostId, changes);
  const bar = changes.length
    ? html`<div class="savebar"><div class="what"><b>${tn('config.changes', shown.length)}: ${shown.join(', ')}</b><span>${applies(changes)}</span></div><button class="btn" type="button" data-cancel data-key="cancel">${t('config.cancel')}</button><button class="btn pri" type="button" data-save data-key="save" ${writable && !draft.refused ? '' : 'disabled'}>${t('config.save')}</button></div>`
    : footer(view);
  const stuck = changes.length || refused.length ? ' on' : '';
  return html`<div class="dock${stuck}" role="status">${saved}${refused}${bar}</div>`;
}
