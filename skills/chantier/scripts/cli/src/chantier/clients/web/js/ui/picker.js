// The project picker: the button that names the project shown, and the menu it opens. The menu
// lists the planning surface first (its name), then each project of it.
import { html } from '../core/dom.js';
import { percent } from '../core/format.js';
import { ALL } from '../core/router.js';
import { t } from '../model/words.js';
import { icon } from './icons.js';
import { mark } from './parts.js';

export const projectsOf = (state) => state.board?.projects ?? [];

// The forge of the words every project listed shares: "MR" only when every one is on GitLab.
export const sharedForge = (projects) =>
  projects.length && projects.every((p) => p.forge === 'gitlab') ? 'gitlab' : null;

// More than one project: only then is there something to pick.
export const canPick = (state) => projectsOf(state).length > 1;

export const current = (state) => projectsOf(state).find((p) => p.id === state.project) ?? null;

// The surface the board serves: its path, and its name (the root folder's name).
export const surfacePath = (state) => state.board?.served ?? '';
export const surfaceName = (state) => {
  const path = surfacePath(state).replace(/\/+$/, '');
  return path.slice(path.lastIndexOf('/') + 1) || path || '…';
};

// A project's two paths, each labelled: its folder in the surface, and its repository as
// `checkout.yml` writes it. A path too long is cut by the CSS and shown whole on hover.
export const pathsOf = (project) =>
  project.folder === undefined
    ? ''
    : html`<span class="pth" title="${project.folder}"><i>${t('project.folder')}</i> ${project.folder}</span><span class="pth" title="${project.repo}"><i>${t('project.repo')}</i> ${project.repo}</span>`;

// A project's line: its batch and state, or the no-batch words.
export function lineOf(project) {
  if (!project.batch) return t('project.no_batch');
  return t('project.line', { batch: project.batch.id, state: project.batch.state });
}

// With one project there is nothing to pick: a plain block, named only in the strip.
const single = (cls, body, name, folded) =>
  folded
    ? html`<div class="${cls}" role="group" title="${name}" aria-label="${name}">${body}</div>`
    : html`<div class="${cls}">${body}</div>`;

// The button: the project's mark, its name and a line, and a caret when there is a menu.
// Collapsed (`folded`), only the mark shows: the name is the tooltip and the accessible name.
export function trigger(state, cls, folded = false) {
  const all = state.project === ALL;
  const project = current(state);
  const name = all ? surfaceName(state) : (project?.id ?? '…');
  const sub = all
    ? html`<small class="pth sur" title="${surfacePath(state)}">${surfacePath(state)}</small><small class="sur" title="${t('project.head', { n: projectsOf(state).length })}">${t('project.head', { n: projectsOf(state).length })}</small>`
    : html`<small>${project ? lineOf(project) : ''}</small>`;
  const caret = canPick(state) ? html`<span class="car">${icon('chev')}</span>` : '';
  const face = all ? html`<span class="mark all">${icon('overview')}</span>` : mark(name);
  const body = html`${face}<span class="who"><b>${name}</b>${sub}</span>${caret}`;
  if (!canPick(state)) return single(cls, body, name, folded);
  const label = folded ? name : t('project.change');
  const named = folded ? html` aria-label="${name}"` : '';
  return html`<button class="${cls}" type="button" data-menu="toggle" data-key="${cls}-picker" aria-haspopup="true" aria-expanded="${state.menu}" title="${label}"${named}>${body}</button>`;
}

// The check mark of the current line.
const ok = () => html`<span class="ok">${icon('check')}</span>`;

// The menu's second line, only while a batch runs: the batch and the share of its CRs merged, as
// Home's batch meter counts them.
const progress = (project) =>
  project.running
    ? html`<small>${t('project.pct', { batch: project.batch.id, p: Math.round(percent(project.merged, project.total)) })}</small>`
    : '';

const row = (project, state) =>
  html`<button class="row${project.id === state.project ? ' on' : ''}" type="button" data-project="${project.id}" role="menuitem">${mark(project.id)}<span class="who"><b>${project.id}</b>${progress(project)}</span>${project.id === state.project ? ok() : ''}</button>`;

// The open menu, or nothing.
export function menu(state) {
  if (!state.menu || !canPick(state)) return '';
  const projects = projectsOf(state);
  const all = html`<button class="row sfc${state.project === ALL ? ' on' : ''}" type="button" data-project="${ALL}" role="menuitem"><span class="mark all">${icon('overview')}</span><span class="who"><b>${surfaceName(state)}</b><small>${t('project.overview', { n: projects.length })}</small></span>${state.project === ALL ? ok() : ''}</button>`;
  return html`<div class="menu" role="menu">${all}<div class="sep" role="separator"></div>${projects.map((p) => row(p, state))}</div>`;
}
