// The Configuration page's flows: each role of the shown host as a small card, joined by arrows,
// with the editor under the flow of the focused one. `FLOWS` is the page's layout: a role the
// board returns that no flow names stands "outside the flows", so a new role never disappears.

import { html } from '../core/dom.js';
import { describe, effectiveList } from '../model/choices.js';
import { t } from '../model/words.js';
import { card } from '../ui/card.js';
import { logo } from '../ui/logos.js';

// `lead`: a step with no model (a session of the user's, the user's yes).
export const FLOWS = [
  { id: 'specify', steps: [{ lead: 'griller' }, 'spec-writer', 'spec-critic'] },
  {
    id: 'build',
    steps: ['cr-driver', 'investigator', 'coder', 'inspector', 'verifier'],
    wrong: ['debugger', 'conflict-resolver'],
  },
  { id: 'study', steps: ['researcher', 'study-reviewer'] },
  {
    id: 'deliver',
    steps: ['stack-driver', 'demo-driver', { lead: 'merge' }, 'release-driver', 'retro-critic'],
  },
  { id: 'outside', loose: ['foreman', 'board-griller', 'qa-driver', 'pruning-driver'] },
];

const UPPER = new Set(['cr', 'qa']);
export const roleName = (role) =>
  role
    .split('-')
    .map((w) => (UPPER.has(w) ? w.toUpperCase() : w.charAt(0).toUpperCase() + w.slice(1)))
    .join(' ');

// The roles no flow names, after the ones "outside the flows" holds.
const named = new Set(FLOWS.flatMap((f) => [f.steps, f.wrong, f.loose].flatMap((l) => l ?? [])));
const unnamed = (host) => host.roles.map((r) => r.role).filter((r) => !named.has(r));

function modelLine(host, hostId, row, words) {
  if (!words.length) return html`<span class="rmod">${t('config.no_model')}</span>`;
  const first = describe(host, hostId, words[0]);
  const effort = row.effort?.effective;
  const shown = effort ? html`<em>${t(`config.effort_${effort}`)}</em>` : '';
  return html`<span class="rmod">${logo(first.provider)}<span>${first.short}</span>${shown}</span>`;
}

function roleCard(host, hostId, row, { focus, pending, writable }) {
  const words = effectiveList(row, 'model');
  const then =
    words.length > 1
      ? html`<span class="rfall">${t('config.then', { model: describe(host, hostId, words[1]).short })}</span>`
      : '';
  const generic =
    hostId === 'copilot' && row.start === 'generic'
      ? html`<span class="rnote">${t('config.generic_card')}</span>`
      : '';
  const refused = row.refusal
    ? html`<span class="rnote bad">${t('config.refused_card')}</span>`
    : '';
  const dot =
    writable && pending.has(row.role)
      ? html`<span class="rdot" title="${t('config.unsaved')}" aria-hidden="true"></span><span class="vh">${t('config.unsaved')}</span>`
      : '';
  const open = focus === row.role;
  const name = html`<span class="rname">${roleName(row.role)}</span>`;
  return card({
    as: 'button',
    variants: ['role', open && 'focus'],
    attrs: html`data-role-card="${row.role}" data-key="rc-${row.role}" aria-expanded="${open}"`,
    body: html`${name}${modelLine(host, hostId, row, words)}${then}${generic}${refused}${dot}`,
  });
}

const leadCard = (id) =>
  card({
    variants: ['role', 'lead'],
    body: html`<span class="rname">${t(`config.lead_${id}`)}</span><span class="rmod">${t(`config.lead_${id}.text`)}</span>`,
  });

// The row's cards of a list of steps, an arrow after each but the last.
function row(context, steps, arrows) {
  const { host, hostId } = context;
  const cards = steps
    .map((step) => {
      if (step.lead) return leadCard(step.lead);
      const found = host.roles.find((r) => r.role === step);
      return found ? roleCard(host, hostId, found, context) : null;
    })
    .filter(Boolean);
  const items = cards.map((one, i) => {
    const arrow =
      arrows && i < cards.length - 1 ? html`<span class="arr" aria-hidden="true">›</span>` : '';
    return html`<div class="step">${one}${arrow}</div>`;
  });
  return html`<div class="flow">${items}</div>`;
}

function section(context, flow, loose) {
  const { host, focus, editorOf } = context;
  const steps = flow.steps ? row(context, flow.steps, true) : '';
  const wrong = flow.wrong
    ? html`<p class="when">${t('config.wrong')}</p>${row(context, flow.wrong, false)}`
    : '';
  const others = loose.length ? row(context, loose, false) : '';
  const all = [flow.steps, flow.wrong, loose].flatMap((l) => l ?? []);
  const focused = all.includes(focus) ? host.roles.find((r) => r.role === focus) : null;
  return html`<section class="fsec" data-flow="${flow.id}"><h2>${t(`config.flow_${flow.id}`)}</h2><span class="sub">${t(`config.flow_${flow.id}.text`)}</span>${steps}${wrong}${others}${focused ? editorOf(focused) : ''}</section>`;
}

export function flows(context) {
  const loose = (flow) =>
    flow.loose ? [...flow.loose, ...unnamed(context.host)] : (flow.loose ?? []);
  return FLOWS.map((flow) => section(context, flow, loose(flow)));
}
