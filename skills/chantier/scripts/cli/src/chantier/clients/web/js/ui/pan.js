// The pan and zoom means of the Batch's wide views (Timeline, Gantt, Kanban, and the graph's). A view marks its
// one scrolling box with `data-pan-box` (and what sticks over its left edge with `data-pan-stuck`),
// writes `panControls()` in its frame and binds with `bindPan(root, zoom)`: a drag of the background
// (`pan-drag.js`), the left and right buttons, Left and Right on the focused box, Shift + wheel, and,
// for a view that zooms, Ctrl + wheel (a trackpad pinch) and Safari's gestures. A bare vertical wheel
// is never turned sideways. The box is found again at each use: a redraw replaces it.
//   zoom: { by(factor, clientX), atMin(), atMax() }; with no `clientX` the box's middle stays.

import { $, $$, delegate, html } from '../core/dom.js';
import { t } from '../model/words.js';
import { leaveTop } from '../views/batch-touch.js';
import { columnButton } from './cr-column.js';
import { fullPageButtons, toggleBrowserFullscreen, toggleFullPage } from './fullpage.js';
import { bindDrag } from './pan-drag.js';
import { bindPinch } from './pan-pinch.js';

const STEP = 0.8; // a press moves by this share of the box's visible width
const ZOOM_STEP = 1.5;
const LINE = 16; // the pixels of a wheel's line

const button = (kind, way, glyph, label) =>
  html`<button type="button" class="tag off" data-${kind}="${way}" data-key="vctl-${way}" aria-label="${label}" title="${label}">${glyph}</button>`;

// The one control group of a view: left and right, and for a view that zooms, out and in, then the
// full page and the browser's full screen (`fullpage.js`); with
// `column`, the button of the CR column first (`cr-column.js`, the Timeline's and the Gantt's), and
// with `lead`, a view's own button (markup) first (the Kanban's very small cards), and with `labels`
// (`{ out, in }`, words), the zoom buttons' names (the Batch graph's: the columns' width).
export function panControls({ zoom = false, column = false, lead = '', labels = null } = {}) {
  const zooms = zoom
    ? html`${button('zoom', 'out', '−', labels?.out ?? t('batch.zoom_out'))}${button('zoom', 'in', '+', labels?.in ?? t('batch.zoom_in'))}`
    : '';
  return html`<div class="vctl" data-key="vctl">${lead}${column ? columnButton() : ''}${button('pan', 'left', '‹', t('batch.pan_left'))}${button('pan', 'right', '›', t('batch.pan_right'))}${zooms}${fullPageButtons()}</div>`;
}

function step(box, way) {
  const stuck = $('[data-pan-stuck]', box)?.offsetWidth ?? 0;
  const behavior = matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth';
  box.scrollBy({ left: way * STEP * Math.max(box.clientWidth - stuck, 1), behavior });
}

const pixels = (event, box) => event.deltaY * [1, LINE, box.clientWidth][event.deltaMode];

// A focused button that goes hands the focus to the box, not to the page.
function put(el, box, prop, value) {
  if (value && document.activeElement === el) box.focus({ preventScroll: true });
  el[prop] = value;
}

// The buttons follow the box: none to pan when nothing scrolls sideways, each off at its end.
function syncPan(root, box) {
  const max = box.scrollWidth - box.clientWidth;
  box.classList.toggle('can-pan', max > 1);
  for (const el of $$('[data-pan]', root)) {
    put(el, box, 'hidden', max <= 1);
    const left = el.dataset.pan === 'left';
    put(el, box, 'disabled', left ? box.scrollLeft <= 1 : box.scrollLeft >= max - 1);
  }
}

function syncZoom(root, box, zoom) {
  for (const el of $$('[data-zoom]', root))
    put(el, box, 'disabled', el.dataset.zoom === 'out' ? zoom.atMin() : zoom.atMax());
}

function wheelZoom(event, box, zoom) {
  if (!zoom) return;
  event.preventDefault();
  const delta = Math.max(-50, Math.min(50, pixels(event, box)));
  zoom.by(Math.exp(-delta * 0.005), event.clientX);
}

// Shift turns a vertical wheel sideways. A horizontal delta (a trackpad, a tilt wheel, or Shift
// already swapping it) is the browser's.
function wheelPan(event, box) {
  if (!event.shiftKey || !event.deltaY || event.deltaX) return;
  if (box.scrollWidth <= box.clientWidth) return;
  event.preventDefault();
  if (getComputedStyle(box).scrollSnapType !== 'none') step(box, Math.sign(event.deltaY));
  else box.scrollLeft += pixels(event, box);
}

// Safari tells a trackpad's pinch as gestures, not as a wheel (a touch screen's pinch is left to the
// page, outside a narrow touch screen; there `pan-pinch.js` takes it).
function gestures(boxOf, zoom) {
  let seen = 1;
  return (event) => {
    if (!boxOf()?.contains(event.target)) return;
    event.preventDefault();
    const change = event.type === 'gesturechange';
    if (change) zoom.by(event.scale / seen, event.clientX);
    seen = change ? event.scale : 1;
  };
}

// The keys and the wheel over the box, the scroll and the window's size.
function listeners(boxOf, zoom, sync) {
  let frame = 0;
  const onKey = (event) => {
    const box = boxOf();
    if (event.target !== box || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey)
      return;
    const way = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!way) return;
    event.preventDefault();
    step(box, way);
  };
  const onWheel = (event) => {
    const box = boxOf();
    if (!box?.contains(event.target)) return;
    if (event.ctrlKey) wheelZoom(event, box, zoom);
    else wheelPan(event, box);
  };
  const onResize = () => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(sync);
  };
  const onScroll = (event) => {
    if (event.target === boxOf()) sync();
  };
  return { onKey, onWheel, onResize, onScroll, cancel: () => cancelAnimationFrame(frame) };
}

function presses(root, boxOf, zoom) {
  return [
    delegate(root, 'click', '[data-pan]', (_e, el) => {
      const box = boxOf();
      if (box) step(box, el.dataset.pan === 'left' ? -1 : 1);
    }),
    delegate(root, 'click', '[data-zoom]', (_e, el) =>
      zoom?.by(el.dataset.zoom === 'in' ? ZOOM_STEP : 1 / ZOOM_STEP),
    ),
    delegate(root, 'click', '[data-leave]', (_e, el) => leaveTop(el)),
    delegate(root, 'click', '[data-fullpage]', toggleFullPage),
    delegate(root, 'click', '[data-browserfs]', toggleBrowserFullscreen),
  ];
}

// `grab: true` lets a drag start on a block or a lane head too (the Timeline's).
export function bindPan(root, zoom = null, { grab = false } = {}) {
  const boxOf = () => $('[data-pan-box]', root);
  const sync = () => {
    const box = boxOf();
    if (!box) return;
    syncPan(root, box);
    if (zoom) syncZoom(root, box, zoom);
  };
  const { onKey, onWheel, onResize, onScroll, cancel } = listeners(boxOf, zoom, sync);
  // Not passive: Ctrl + wheel must not zoom the page, and Shift + wheel must not scroll twice.
  const listen = [
    [root, 'keydown', onKey],
    [root, 'wheel', onWheel, { passive: false }],
    [root, 'scroll', onScroll, true],
    [window, 'resize', onResize],
  ];
  if (zoom && !('ontouchstart' in window)) {
    const onGesture = gestures(boxOf, zoom);
    for (const type of ['gesturestart', 'gesturechange'])
      listen.push([root, type, onGesture, { passive: false }]);
  }
  for (const [target, type, handler, options] of listen)
    target.addEventListener(type, handler, options);
  const offs = [...presses(root, boxOf, zoom)];
  offs.push(bindDrag(root, boxOf, { grab }));
  if (zoom) offs.push(bindPinch(root, boxOf, zoom));

  const stop = () => {
    cancel();
    for (const off of offs) off();
    for (const [target, type, handler, options] of listen)
      target.removeEventListener(type, handler, options);
  };
  return { sync, stop };
}
