// The CR's file panel. The contract the views use: `openPanel(state, target)` opens the folder of
// a target (see model/targets.js) and `closePanel()` closes it. The panel is a head, the folder's
// tree and the file view. The page draws it from the store (`panel`, `panelTree`, `panelFile`), so
// a live refresh redraws it in place and it stays on its file.
import { $, delegate, html } from '../core/dom.js';
import { ALL } from '../core/router.js';
import { snapshot, update } from '../core/store.js';
import { bindEditor, confirmLeave, syncEditor } from '../edit/markdown-editor.js';
import { recordOf } from '../model/batch-records.js';
import { frozen } from '../model/newer.js';
import { targetFor } from '../model/targets.js';
import { t } from '../model/words.js';
import { fileView } from './file-view.js';
import { bindGriller, grillAction, grillerPlace, isOn, syncGriller } from './griller.js';
import { head } from './head.js';
import { loadFile, loadTree } from './load.js';
import { treeMarkup } from './tree.js';

let openerKey = null; // the `data-key` of the element that opened the panel: it gets the focus back
let shownKey = null; // the key of the panel the focus was last moved for

export function openPanel(state, target) {
  openerKey = document.activeElement?.dataset?.key ?? null;
  update({
    panel: { ...target, project: state.project },
    grillOn: null,
    panelTree: null,
    panelFile: null,
    editing: null,
  });
}

export const closePanel = () =>
  update({
    panel: null,
    grillOn: null,
    griller: null,
    panelTree: null,
    panelFile: null,
    editing: null,
  });

// A panel opened from a column of the Batches page (on "All projects") belongs to the column's
// project: that project's record stands in for the shown project's.
const scoped = (state) =>
  state.panel && state.project === ALL && state.panel.project !== ALL
    ? { ...state, data: recordOf(state.panel.project) }
    : state;

const onBatches = (state) => state.project === ALL && state.view === 'batches';

// The target as the data now says it (a live refresh moves a CR's round or cost); as it was opened
// when the record no longer holds it.
const current = (state) => ({ ...state.panel, ...targetFor(state, state.panel.key) });

// What the panel holds for the state: nothing while it is closed.
export function panelMarkup(shown) {
  if (!shown.panel) return '';
  const state = scoped(shown);
  const target = current(state);
  const { panelTree: tree, panelFile: file } = state;
  const list = tree?.list ?? null;
  const grilling = isOn(state);
  const open = grilling ? 'doc:grill' : file ? `doc:${file.path}` : 'doc';
  const doc = grilling
    ? grillerPlace()
    : fileView(target, list, file, state.editing, frozen(state));
  // as the card's figure: the scratch files are listed, never counted
  const counted = list?.filter((f) => !f.rel.startsWith('work/scratch/'));
  const count = counted?.length ?? target.files ?? 0;
  return html`${head(target, state.data?.batch, count, grillAction(state, target))}<div class="pbody"><nav class="tree" data-scroll="tree" aria-label="${t('panel.tree')}">${treeMarkup(list, file?.path, tree?.failed)}</nav><div class="doc" data-scroll="${open}" tabindex="0" role="region" aria-label="${t('panel.doc')}">${doc}</div></div>`;
}

// Read what the open panel needs and does not have: its listing, again when the folder's file
// count moved. Called after every draw; a read already asked is not asked twice.
export function syncPanel(shown) {
  if (!shown.panel) return;
  if (shown.panel.project !== shown.project && !onBatches(shown)) {
    closePanel();
    return;
  }
  const state = scoped(shown);
  const target = current(state);
  const loaded = state.panelTree;
  const same = loaded?.folder === target.folder;
  if (!loaded || !same || (loaded.list && loaded.count !== target.files)) {
    loadTree(target, same);
  }
}

// The focus goes into the panel when it opens and back to what opened it when it closes.
export function afterPanel(root, state) {
  syncEditor(root, state);
  syncGriller(root, state);
  const key = state.panel?.key ?? null;
  if (key === shownKey) return;
  shownKey = key;
  const target = key
    ? $('[data-close]', root)
    : openerKey && $(`[data-key="${CSS.escape(openerKey)}"]`);
  target?.focus({ preventScroll: true });
}

// A click on a file of the tree opens it (after asking, when an edit would be lost); the editor's
// own buttons are bound here too.
export function bindPanel(root) {
  const offs = [
    bindEditor(root),
    bindGriller(root),
    delegate(root, 'click', '[data-file]', async (_, button) => {
      if (!(await confirmLeave())) return;
      const { panel, panelTree: tree } = snapshot();
      const entry = tree?.list?.find((f) => f.path === button.dataset.file);
      if (panel && entry) {
        if (isOn(snapshot())) update({ grillOn: null });
        loadFile(panel.key, entry);
      }
    }),
  ];
  return () => {
    for (const off of offs) off();
  };
}
