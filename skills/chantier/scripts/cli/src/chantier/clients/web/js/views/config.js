// The Configuration view, one page for one host at a time: the jump links, the banner,
// "Everywhere, replace", the roles as flows of cards with the editor of the focused one
// (`config-flows.js`, `config-editor.js`), the settings (`config-settings.js`) and the Save bar
// (`config-page.js`). A change is judged by a dry run first, then written by Save
// (`config-save.js`).
//   render(state) returns the view's markup; titleSlot(state) the host selector of the title row;
//   mount(root, state) returns a cleanup.

import { $, delegate, html } from '../core/dom.js';
import { paint } from '../core/paint.js';
import { pref, setPref, snapshot } from '../core/store.js';
import { listOf, moveUp, putAt, removeAt } from '../model/choices.js';
import { frozen } from '../model/newer.js';
import { t } from '../model/words.js';
import { empty } from '../ui/parts.js';
import { editor } from './config-editor.js';
import { environmentHandlers } from './config-environments.js';
import { flows } from './config-flows.js';
import { banner, dock, everyChanges, everywhere } from './config-page.js';
import { cancel, draft, judge, load, reset, save, shownView } from './config-save.js';
import { settings, written } from './config-settings.js';

const HOSTS = [
  ['t3code', 'T3 Code'],
  ['claude', 'Claude Code'],
  ['copilot', 'Copilot'],
];
const HOST_KEY = 'config.host';
const JUMPS = { team: 'cfg-team', settings: 'cfg-settings' };
const HASHES = { '#limits': 'cfg-settings', '#timing': 'cfg-waiting' };

function storedHost() {
  try {
    const held = pref(HOST_KEY);
    return HOSTS.some(([id]) => id === held) ? held : HOSTS[0][0];
  } catch {
    return HOSTS[0][0];
  }
}

function storeHost(id) {
  try {
    setPref(HOST_KEY, id);
  } catch {
    // no storage: the choice lasts until the page is reloaded
  }
}

// What the page shows: the host, the card in focus, the open model menu and "Details".
const ui = { host: storedHost(), focus: 'coder', menu: null, open: new Set(), every: {} };

export function titleSlot() {
  const buttons = HOSTS.map(
    ([id, name]) =>
      html`<button type="button" data-host-pick="${id}" aria-pressed="${ui.host === id}">${name}</button>`,
  );
  return html`<div class="seg cfg-hosts" role="group" aria-label="${t('config.host_label')}">${buttons}</div>`;
}

export function render(state = snapshot()) {
  if (draft.failed) return html`<div class="config">${empty(t('config.unreadable'))}</div>`;
  if (!draft.base || draft.project !== state.project)
    return html`<div class="config">${empty(t('stats.loading'))}</div>`;
  const view = shownView();
  const writable = view.writable && !frozen(state);
  const hostId = ui.host;
  const host = view.hosts[hostId];
  const jumps = Object.keys(JUMPS).map(
    (id) =>
      html`<button class="jump" type="button" data-jump="${id}">${t(`config.${id}`)}</button>`,
  );
  const context = {
    host,
    hostId,
    focus: ui.focus,
    writable,
    pending: new Set(draft.pending.filter((c) => c.host === hostId).map((c) => c.role)),
    editorOf: (row) => editor({ host, hostId, row, ui, writable }),
  };
  const team = html`<div class="anchor" id="cfg-team">${everywhere(view, hostId, ui.every, writable)}${flows(context)}</div>`;
  return html`<div class="config" data-key="config"><nav class="jumps" aria-label="${t('config.jumps')}">${jumps}</nav>${banner(view)}${team}${settings(view, hostId, writable)}${dock(view, hostId, writable)}</div>`;
}

const redraw = (root) => paint(root, render(snapshot()));
const find = (root, key) => root.querySelector(`[data-key="${CSS.escape(key)}"]`);
const scrollTo = (root, id) => root.querySelector(`#${id}`)?.scrollIntoView({ block: 'start' });

// Judge a change, then draw; a refused field goes back to the value the page holds.
async function act(root, ask, field = null) {
  await judge(ask);
  redraw(root);
  const el = field && find(root, field);
  if (el) el.value = el.getAttribute('value') ?? '';
}

const roleOf = (el) => el.closest('[data-editor]').dataset.editor;
const rowIn = (view, role) => view.hosts[ui.host].roles.find((r) => r.role === role);

// The change of one key of the role whose editor holds `el`.
const change = (el, key, value) => {
  const role = roleOf(el);
  return () => [{ host: ui.host, role, key, value }];
};

// A change of the role's list: `edit(list)` gives the new one.
function listChange(el, key, edit) {
  const role = roleOf(el);
  const host = ui.host;
  return (view) => {
    const list = listOf(rowIn(view, role), key);
    return [{ host, role, key, value: edit(list) }];
  };
}

function closeMenu(root) {
  const { key, index } = ui.menu;
  ui.menu = null;
  redraw(root);
  (find(root, `pick-${key}-${index}`) ?? find(root, `add-${key}`))?.focus();
}

function openMenu(root, key, index) {
  const open = ui.menu?.key === key && ui.menu.index === index;
  if (open) return closeMenu(root);
  ui.menu = { key, index, exact: false };
  redraw(root);
  const menu = root.querySelector('.mdl-menu');
  (menu?.querySelector('[aria-selected="true"]') ?? menu?.querySelector('button, input'))?.focus();
}

// Put a chosen model in the row the menu is open on.
function choose(root, el, word) {
  if (!word) return;
  const { key, index } = ui.menu;
  const ask = listChange(el, key, (list) => putAt(list, index, word));
  closeMenu(root);
  act(root, ask);
}

// Arrow keys move in the open menu; Escape closes it and gives the focus back.
function keys(root, event) {
  if (!ui.menu) return;
  if (event.key === 'Escape') {
    event.preventDefault();
    event.stopPropagation();
    closeMenu(root);
    return;
  }
  if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
  const items = [...root.querySelectorAll('.mdl-menu button')];
  if (!items.length) return;
  event.preventDefault();
  const at = items.indexOf(document.activeElement);
  const step = event.key === 'ArrowDown' ? 1 : -1;
  items[(at + step + items.length) % items.length].focus();
}

function menuHandlers(root) {
  return [
    delegate(root, 'click', '[data-pick]', (_, el) =>
      openMenu(root, el.dataset.pick, Number(el.dataset.index)),
    ),
    delegate(root, 'click', '[data-add]', (_, el) => {
      const row = rowIn(shownView(), roleOf(el));
      openMenu(root, el.dataset.add, listOf(row, el.dataset.add).length);
    }),
    delegate(root, 'click', '[data-choose]', (_, el) => choose(root, el, el.dataset.choose)),
    delegate(root, 'click', '[data-exact]', () => {
      ui.menu.exact = !ui.menu.exact;
      redraw(root);
      find(root, ui.menu.exact ? 'typed' : 'menu-exact')?.focus();
    }),
    delegate(root, 'click', '[data-typed-add]', (_, el) =>
      choose(root, el, el.closest('.typed').querySelector('[data-typed]').value.trim()),
    ),
    delegate(root, 'keydown', '[data-typed]', (event, el) => {
      if (event.key !== 'Enter') return;
      event.preventDefault();
      choose(root, el, el.value.trim());
    }),
    delegate(root, 'keydown', '.config', (event) => keys(root, event)),
  ];
}

function editorHandlers(root) {
  return [
    delegate(root, 'click', '[data-role-card]', (_, el) => {
      const role = el.dataset.roleCard;
      ui.focus = ui.focus === role ? null : role;
      ui.menu = null;
      redraw(root);
    }),
    delegate(root, 'click', '[data-up]', (_, el) =>
      act(
        root,
        listChange(el, el.dataset.up, (list) => moveUp(list, Number(el.dataset.index))),
      ),
    ),
    delegate(root, 'click', '[data-rm]', (_, el) =>
      act(
        root,
        listChange(el, el.dataset.rm, (list) => removeAt(list, Number(el.dataset.index))),
      ),
    ),
    delegate(root, 'click', '[data-effort]', (_, el) => {
      const effort = el.dataset.effort;
      act(root, change(el, 'effort', effort === 'default' ? null : effort));
    }),
    delegate(root, 'change', '[data-agent]', (_, el) =>
      act(root, change(el, 'agent', el.value.trim() || null), el.dataset.key),
    ),
    delegate(root, 'click', '[data-inherit]', (_, el) =>
      act(root, change(el, el.dataset.inherit, null)),
    ),
    // the element opens itself after the click: the page keeps which one is open
    delegate(root, 'click', '[data-details]', (_, el) => {
      const role = el.dataset.details;
      if (el.parentElement.open) ui.open.delete(role);
      else ui.open.add(role);
    }),
  ];
}

function pageHandlers(root) {
  return [
    delegate(root, 'click', '[data-jump]', (_, el) => scrollTo(root, JUMPS[el.dataset.jump])),
    delegate(root, 'change', '[data-every]', (_, el) => {
      ui.every = { ...ui.every, [el.dataset.every]: el.value };
      redraw(root);
    }),
    delegate(root, 'click', '[data-every-run]', () => {
      const [from, to] = ['from', 'to'].map((id) => $(`#cfg-${id}`, root).value);
      const host = ui.host;
      act(root, (view) => everyChanges(view, host, from, to));
    }),
    delegate(root, 'change', '[data-set]', (_, el) => {
      if (el.validity.badInput) return;
      const key = el.dataset.set;
      const value = written(key, el.value);
      act(root, () => [{ key, value }], el.dataset.key);
    }),
    delegate(root, 'click', '[data-save]', async () => {
      await save();
      redraw(root);
    }),
    delegate(root, 'click', '[data-cancel]', async () => {
      await cancel();
      redraw(root);
    }),
  ];
}

export function mount(root, state) {
  reset(state.project);
  Object.assign(ui, { focus: 'coder', menu: null, every: {} });
  ui.open.clear();
  const jump = () => HASHES[location.hash] && scrollTo(root, HASHES[location.hash]);
  load().then(() => {
    redraw(root);
    jump();
  });
  // a click outside the open menu closes it, before the page's own handlers
  const outside = (event) => {
    if (!ui.menu || event.target.closest('.pw, [data-add]')) return;
    ui.menu = null;
    setTimeout(() => redraw(root));
  };
  document.addEventListener('click', outside, true);
  window.addEventListener('hashchange', jump);
  const offs = [
    ...menuHandlers(root),
    ...editorHandlers(root),
    ...pageHandlers(root),
    ...environmentHandlers(
      root,
      (ask) => act(root, ask),
      () => redraw(root),
    ),
    // the host selector stands in the title row, outside the view
    delegate(document.body, 'click', '[data-host-pick]', (_, el) => {
      ui.host = el.dataset.hostPick;
      storeHost(ui.host);
      ui.menu = null;
      ui.every = {};
      paint($('#batch-mode'), titleSlot());
      redraw(root);
    }),
  ];
  return () => {
    document.removeEventListener('click', outside, true);
    window.removeEventListener('hashchange', jump);
    for (const off of offs) off();
  };
}
