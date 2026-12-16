// The sidebar: the project picker, the views, and the foot (the data's age, the language button).
// Collapsed (`folded`), the same pieces draw as icons, each with its words as tooltip and accessible name.
import { html } from '../core/dom.js';
import { waited } from '../core/format.js';
import { unreachable } from '../core/refresh.js';
import { ALL } from '../core/router.js';
import { nextLanguage, t, wordOf } from '../model/words.js';
import { countOf, VIEWS } from '../views/registry.js';
import { icon } from './icons.js';
import { menu, trigger } from './picker.js';

// A view shows on the current project when it has a project module, or on All projects only when it
// has an overview.
export const shown = (view, state) =>
  state.project === ALL ? Boolean(view.overview) : Boolean(view.module);

// Collapsed, the view's name and its count are the button's tooltip and accessible name, and the
// notifications' icon carries a mark while its count is not zero.
const item = (view, state, folded) => {
  const n = countOf(view, state);
  const count = n == null ? '' : html`<span class="n">${n}</span>`;
  const on = state.view === view.id;
  const name = t(view.word);
  const full = n == null ? name : t('nav.with_count', { name, n });
  const tip = folded ? html` title="${full}" aria-label="${full}"` : '';
  const mark = folded && view.id === 'inbox' && n > 0 ? html`<span class="nmark"></span>` : '';
  return html`<button class="nav${on ? ' on' : ''}" type="button" data-view="${view.id}" data-key="nav-${view.id}"${tip}${on ? html` aria-current="page"` : ''}><span class="ic">${icon(view.icon)}${mark}</span><span class="nl">${name}</span>${count}</button>`;
};

export const projectSide = (state, folded = false) =>
  html`${trigger(state, 'ws', folded)}${menu(state)}`;

export const navigation = (state, folded = false) =>
  VIEWS.filter((v) => shown(v, state)).map((v) => item(v, state, folded));

// The control at the sidebar's top: what a press does is its tooltip and accessible name.
export const foldLabel = (folded) => t(folded ? 'side.expand' : 'side.collapse');
export const foldButton = () => icon('fold');

// "Data: 3 min ago" (with " (HTTP)" on the long-poll), "Board unreachable: data 3 min ago", that
// nothing was read yet, or that the board was upgraded.
export function heard(state) {
  if (state.upgraded) return t('foot.upgraded');
  if (!state.heard) return t('foot.never');
  const age = waited(state.heard);
  if (unreachable(state.fails)) return t('foot.unreachable', { age });
  return t(state.mode === 'http' ? 'foot.data_http' : 'foot.data', { age });
}

// Collapsed, the line shows for two states only, as an icon with the line as tooltip and accessible
// name: the board was upgraded (it wins), or it is unreachable. Else nothing.
export function heardIcon(state) {
  const kind = state.upgraded
    ? 'upgraded'
    : state.heard && unreachable(state.fails)
      ? 'unreachable'
      : null;
  if (!kind) return '';
  const text = heard(state);
  return html`<span class="hico ${kind}" role="img" title="${text}" aria-label="${text}">${icon(kind)}</span>`;
}

// The word the button shows is the language to switch to; collapsed, it is the tooltip and the name.
export const languageWord = () => wordOf(nextLanguage(), 'lang.switch');

export const languageButton = () =>
  html`<span class="ic">${icon('lang')}</span><span class="lt">${languageWord()}</span>`;
