// The full page of a Batch view (Timeline, Gantt, Kanban, Graph): the frame alone in the window, above
// the sidebar, the bars and the page's head (`css/views/batch-fullpage.css`, keyed on `data-fullpage`
// of `.app`), and from there the browser's full screen. The state is the store's (`fullPage`,
// `browserFs`), so it outlasts a redraw; it is never in the address. The browser's full screen
// is asked of the whole document, not of the frame: the file panel and the tooltips stay in view.
//   fullPageButtons()  the two buttons of a view's control group (`panControls`)
//   toggleFullPage(), toggleBrowserFullscreen()  what a press does
//   syncFullPage(state)  after each draw: the attribute, and the browser's full screen left with the page
//   bindFullPage()  follows `fullscreenchange`
import { $, html } from '../core/dom.js';
import { snapshot, update } from '../core/store.js';
import { t } from '../model/words.js';
import { icon } from './icons.js';

const offered = () => Boolean(document.fullscreenEnabled);

const button = (kind, on, key, glyph) => {
  const label = t(on ? `batch.${key}_leave` : `batch.${key}`);
  return html`<button type="button" class="tag off" data-${kind} data-key="vctl-${kind}" aria-pressed="${on}" aria-label="${label}" title="${label}">${icon(glyph)}</button>`;
};

// Last in the group: the full-page button, and, in the full page only, where the browser has one, its full screen.
export function fullPageButtons() {
  const { fullPage, browserFs } = snapshot();
  const second = fullPage && offered() ? button('browserfs', browserFs, 'browserfs', 'screen') : '';
  return html`${button('fullpage', fullPage, 'fullpage', 'expand')}${second}`;
}

export const toggleFullPage = () => update({ fullPage: !snapshot().fullPage });

// A refused request leaves the page in the full page, with no error shown.
export function toggleBrowserFullscreen() {
  try {
    const done = document.fullscreenElement
      ? document.exitFullscreen()
      : document.documentElement.requestFullscreen();
    done?.catch?.(() => {});
  } catch {
    // no full screen here: the full page stays
  }
}

// The boxes take the new size the way they take a resize.
export function syncFullPage(state) {
  const app = $('.app');
  if (app.hasAttribute('data-fullpage') !== state.fullPage) {
    app.toggleAttribute('data-fullpage', state.fullPage);
    requestAnimationFrame(() => window.dispatchEvent(new Event('resize')));
  }
  if (!state.fullPage && document.fullscreenElement) toggleBrowserFullscreen();
}

export function bindFullPage() {
  document.addEventListener('fullscreenchange', () =>
    update({ browserFs: Boolean(document.fullscreenElement) }),
  );
}
