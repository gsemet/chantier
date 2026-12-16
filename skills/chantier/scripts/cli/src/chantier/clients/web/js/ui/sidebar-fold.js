// The sidebar's width: open (today's 248px) or collapsed to a strip of icons. One choice for every
// project, kept in the browser (`pref`, `setPref`, key `sidebar`; a storage that throws leaves the
// choice to the page's life). With no kept choice the sidebar is open. No window width changes the
// choice: at 1000px of window or less the sidebar is not there, and the choice waits.
import { $ } from '../core/dom.js';
import { pref, setPref, update } from '../core/store.js';

const KEY = 'sidebar';

let page = null; // the choice when the storage is off: it lasts until the page is closed

function kept() {
  try {
    const value = pref(KEY);
    if (value === 'open' || value === 'collapsed') return value;
  } catch {
    // storage is off (a private window): the page's own choice, if any
  }
  return page;
}

export const sidebarCollapsed = () => kept() === 'collapsed';

// The shell's class, `folded`, is what the sheets read.
export const applyFold = () => $('.app')?.classList.toggle('folded', sidebarCollapsed());

export function toggleSidebar() {
  page = sidebarCollapsed() ? 'open' : 'collapsed';
  try {
    setPref(KEY, page);
  } catch {
    // storage is off or full: the choice lasts until the page is closed
  }
  update({});
}
