// The editor of the focused card: one row per choice of its `model` list (and of its escalation
// one where the shipped defaults carry an escalation), its model menu, its effort, and the closed
// "Details" (agent, how it starts, each layer's value).

import { html } from '../core/dom.js';
import { choiceOf, describe, idOf, listOf, mine } from '../model/choices.js';
import { parseModel } from '../model/models.js';
import { t } from '../model/words.js';
import { logo } from '../ui/logos.js';
import { roleName } from './config-flows.js';

const PLANS = {
  pro: 'Pro',
  pro_plus: 'Pro+',
  max: 'Max',
  business: 'Business',
  enterprise: 'Enterprise',
};
const PROVIDERS = [
  ['anthropic', 'Claude'],
  ['google', 'Gemini'],
  ['openai', 'GPT'],
  ['xai', 'Grok'],
  [null, null],
];
const EFFORTS = ['low', 'medium', 'high', 'xhigh', 'max'];
const off = (writable) => (writable ? '' : 'disabled');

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

// What a row's button and a menu's option say of a model: its mark, its name, then `now` (the
// version a "newest" choice stands for) or `pinned` where an exact one can be pinned.
function label(context, word, note = null) {
  const { host, hostId } = context;
  const d = describe(host, hostId, word);
  let side = note;
  if (side === null && d.now) side = t('config.newest_now', { version: d.now });
  if (side === null && !d.newest && d.provider && hostId !== 'claude') side = t('config.pinned');
  const name = d.newest || hostId !== 'claude' ? d.long : d.short;
  return html`${logo(d.provider)}<span class="n">${name}</span>${side ? html`<span class="now">${side}</span>` : ''}`;
}

function option(context, word, current, note) {
  const { host } = context;
  const picked = current !== undefined && choiceOf(host, current) === choiceOf(host, word);
  return html`<button type="button" role="option" aria-selected="${picked}" data-choose="${word}" data-key="opt-${word}">${label(context, word, note)}</button>`;
}

// The models the list's other rows hold: not offered again.
function free(context, list, index, words) {
  const taken = new Set(list.filter((_, i) => i !== index).map((w) => idOf(context.host, w)));
  return words.filter((w) => !taken.has(idOf(context.host, w)));
}

function families(context, list, index) {
  const words = free(
    context,
    list,
    index,
    context.host.families.map((f) => f.alias),
  );
  const provider = (word) =>
    parseModel(context.host.families.find((f) => f.alias === word).id).provider;
  return PROVIDERS.map(([id, name]) => {
    const own = words.filter((w) => provider(w) === id);
    if (!own.length) return '';
    const head = html`<div class="grp" role="presentation">${name ?? t('config.other_provider')}</div>`;
    return html`${head}${own.map((w) => option(context, w, list[index]))}`;
  });
}

// The exact models: a typed identifier, Copilot's catalogue (with the plans), and on T3 Code the
// parent's model.
function exact(context, list, index) {
  const { host, hostId } = context;
  const hint = t(host.open_models ? 'config.typed_open' : 'config.typed');
  const typed = html`<div class="typed"><input type="text" data-typed data-key="typed" aria-label="${hint}" title="${hint}" placeholder="${hint}" /><button class="btn" type="button" data-typed-add data-key="typed-add">${t('config.add')}</button></div>`;
  const catalog = hostId === 'copilot' ? host.catalog : [];
  const words = free(
    context,
    list,
    index,
    catalog.map((m) => m.id),
  );
  const options = words.map((w) =>
    option(context, w, list[index], plansOf(catalog.find((m) => m.id === w)) || ''),
  );
  const parent = hostId === 't3code' ? option(context, 'inherit', list[index], '') : '';
  return html`${typed}<div role="listbox" aria-label="${t('config.menu_label')}">${options}${parent}</div>`;
}

function menu(context, key, list, index) {
  const { hostId, ui } = context;
  if (ui.menu?.key !== key || ui.menu.index !== index) return '';
  const claude = hostId === 'claude';
  const pin = claude
    ? ''
    : html`<button class="more" type="button" data-exact data-key="menu-exact">${t(ui.menu.exact ? 'config.back_newest' : 'config.pin')}</button>`;
  const body = ui.menu.exact
    ? exact(context, list, index)
    : html`<div role="listbox" aria-label="${t('config.menu_label')}">${families(context, list, index)}</div>`;
  const note = claude ? html`<p class="hint">${t('config.claude_version')}</p>` : '';
  return html`<div class="mdl-menu">${note}${body}${pin}</div>`;
}

function picker(context, key, list, index) {
  const { ui, writable } = context;
  const open = ui.menu?.key === key && ui.menu.index === index;
  const word = list[index];
  const inner =
    word === undefined ? html`<span class="n">${t('config.choose')}</span>` : label(context, word);
  return html`<div class="pw"><button class="pick" type="button" data-pick="${key}" data-index="${index}" data-key="pick-${key}-${index}" aria-haspopup="listbox" aria-expanded="${open}" ${off(writable)}>${inner}</button>${menu(context, key, list, index)}</div>`;
}

function acts(context, key, list, index) {
  const { host, hostId, writable } = context;
  const model = describe(host, hostId, list[index]).long;
  const button = (attr, word, sign, text) =>
    html`<button class="ic" type="button" ${attr}="${key}" data-index="${index}" data-key="${attr}-${key}-${index}" aria-label="${text}" title="${word}" ${off(writable)}>${sign}</button>`;
  const up = index
    ? button('data-up', t('config.move_up'), '↑', t('config.move_up_of', { model }))
    : '';
  const remove =
    list.length > 1
      ? button('data-rm', t('config.remove'), '×', t('config.remove_of', { model }))
      : '';
  return html`<span class="act">${up}${remove}</span>`;
}

const rowLabel = (first, i) =>
  i === 0 ? first : t(i === 1 ? 'config.row_next' : 'config.row_then');

// The rows of a list, then its "Add a choice"; a choice being added is a row of its own.
function rows(context, key, first) {
  const { row, ui, writable } = context;
  const list = listOf(row, key);
  const count = list.length + (ui.menu?.key === key && ui.menu.index === list.length ? 1 : 0);
  const lines = Array.from({ length: count }, (_, i) => {
    const act = i < list.length ? acts(context, key, list, i) : html`<span class="act"></span>`;
    return html`<div class="r"><span class="l">${rowLabel(first, i)}</span>${picker(context, key, list, i)}${act}</div>`;
  });
  const none =
    list.length || count
      ? ''
      : html`<div class="r"><span class="l">${first}</span><span class="hint">${t('config.no_model')}</span></div>`;
  const over = (row.overridden_keys ?? []).includes(key)
    ? html`<p class="over">${t('config.overridden', { path: row.overridden_by })}</p>`
    : '';
  const add = html`<div class="r"><span class="l"></span><button class="addc" type="button" data-add="${key}" data-key="add-${key}" ${off(writable)}>${t('config.add_choice')}</button></div>`;
  return html`${lines}${none}${add}${over}`;
}

function escalationRows(context) {
  const { row, host } = context;
  const esc = row.escalation;
  if (!esc.allowed) return '';
  const notes = [];
  if (!host.named_agent_model_at_start) notes.push(t('config.esc_generic'));
  if (!esc.applies) notes.push(t('config.esc_not_applied'));
  const lines = notes.map((n) => html`<p class="hint">${n}</p>`);
  const bad = esc.refusal ? html`<p class="note bad">${esc.refusal}</p>` : '';
  return html`<div class="hr"></div>${rows(context, 'escalation', t('config.row_hard'))}${lines}${bad}`;
}

function effortRow(context) {
  const { row, writable } = context;
  if (!row.effort?.allowed) return '';
  const own = mine(row.effort) ?? 'default';
  const buttons = ['default', ...EFFORTS].map(
    (e) =>
      html`<button type="button" data-effort="${e}" data-key="effort-${e}" aria-pressed="${own === e}" ${off(writable)}>${t(`config.effort_${e}`)}</button>`,
  );
  const value = row.effort.inherited
    ? t(`config.effort_${row.effort.inherited}`)
    : t('config.effort_host');
  const over = (row.overridden_keys ?? []).includes('effort')
    ? html`<p class="over">${t('config.overridden', { path: row.overridden_by })}</p>`
    : '';
  return html`<div class="hr"></div><div class="r"><span class="l">${t('config.row_effort')}</span><div class="eff-box"><div class="seg eff" role="group" aria-label="${t('config.row_effort')}">${buttons}</div><span class="hint">${t('config.effort_then', { value })}</span></div></div>${over}`;
}

const layersOf = (row) => {
  const keys = [
    'model',
    row.escalation.allowed && 'escalation',
    !row.session && 'agent',
    row.effort?.allowed && 'effort',
  ].filter(Boolean);
  return keys.flatMap((key) =>
    Object.entries(row[key].layers)
      .filter(([, value]) => value != null)
      .map(([layer, value]) => {
        const name = t(`config.key_${key}`);
        if (value === 'reset') return `${name}: ${t('config.reset', { layer })}`;
        return t('config.layer_value', { key: name, value: [value].flat().join(', '), layer });
      }),
  );
};

function agentLine(context) {
  const { row, writable } = context;
  if (row.session) return ''; // a session runs no agent (the page names no role)
  const effective = row.agent.effective ?? '-';
  const layer = row.agent.layer;
  const value = layer ? t('config.in_layer', { value: effective, layer }) : effective;
  const over = (row.overridden_keys ?? []).includes('agent')
    ? html`<p class="over">${t('config.overridden', { path: row.overridden_by })}</p>`
    : '';
  return html`<label class="agent">${t('config.key_agent')}<input type="text" data-agent data-key="agent" value="${mine(row.agent) ?? ''}" placeholder="${t('config.inherited')}" ${off(writable)} /></label><p class="hint">${t('config.effective')} ${value}</p>${over}`;
}

function details(context) {
  const { row, ui, writable } = context;
  const inherit = ['model', row.escalation.allowed && 'escalation']
    .filter((key) => key && mine(row[key]) != null)
    .map(
      (key) =>
        html`<button class="btn" type="button" data-inherit="${key}" data-key="inherit-${key}" ${off(writable)}>${t('config.use_inherited', { key: t(`config.key_${key}`) })}</button>`,
    );
  const starts = row.refusal ?? t(`config.start_${row.start}`);
  return html`<details class="role-details" ${ui.open.has(row.role) ? 'open' : ''}><summary data-details="${row.role}" data-key="details">${t('config.details')}</summary>${agentLine(context)}<p>${t('config.starts_as')}: ${starts}</p><ul>${layersOf(row).map((line) => html`<li>${line}</li>`)}</ul>${inherit}</details>`;
}

function sentence(row) {
  const key = `config.role.${row.role}`;
  const text = t(key);
  return text === key ? (row.description ?? '').split('. ')[0] : text;
}

export function editor(context) {
  const { row, hostId } = context;
  const shared = row.role === 'board-griller' ? ` ${t('config.board_griller_note')}` : '';
  const generic =
    hostId === 'copilot' && row.start === 'generic'
      ? html`<p class="note">${t('config.generic_choice')}</p>`
      : '';
  const bad = row.refusal ? html`<p class="note bad">${row.refusal}</p>` : '';
  return html`<div class="ed" data-editor="${row.role}"><p class="what"><b>${roleName(row.role)}.</b> ${sentence(row)}${shared}</p>${rows(context, 'model', t('config.row_first'))}${generic}${bad}${escalationRows(context)}${effortRow(context)}${details(context)}</div>`;
}
