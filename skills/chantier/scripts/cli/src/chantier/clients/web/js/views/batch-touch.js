// The narrow touch screen of the Batch's three wide views (Timeline, Gantt, Kanban): a phone or a
// touch tablet, where the view takes the whole screen once the page is scrolled to it (DESIGN.md
// "The Batch views"). One media query, written here once and, with the same text, in the `@media`
// rule of `css/views/batch-views.css` (a test holds the two equal). 1100px of window is a touch
// screen's own step, the one the rule for a narrow touch screen keeps; the PR column's panel follows
// the page's width, 960px (`core/page-width.js`), for any pointer, and a touch screen of 1100px or
// less always has a page narrower than that.
//   leaveBar()   the thin bar at the top of a view's frame, a button; empty off this screen and in the full page
//   leaveTop(el) scroll the page back to its top (the header in view)

import { html } from '../core/dom.js';
import { snapshot } from '../core/store.js';
import { t } from '../model/words.js';
import { icon } from '../ui/icons.js';

export const NARROW_TOUCH = '(max-width: 1100px) and (pointer: coarse)';

export const narrowTouch = () => window.matchMedia(NARROW_TOUCH);

// The bar is drawn on a narrow touch screen only: a drag from it scrolls the page, a tap returns it
// to its top. It is not part of the box that pans.
export const leaveBar = () =>
  narrowTouch().matches && !snapshot().fullPage
    ? html`<button type="button" class="leave" data-leave data-key="leave" aria-label="${t('batch.view_leave')}" title="${t('batch.view_leave')}">${icon('chev')}</button>`
    : '';

// Every scroller above `el` that is scrolled goes back to its top (`.main` above 1000px, `.app` at
// 1000px or less), smooth unless reduced motion is asked for.
export function leaveTop(el) {
  const behavior = matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth';
  for (let up = el.parentElement; up; up = up.parentElement)
    if (up.scrollTop > 0) up.scrollTo({ top: 0, behavior });
}
