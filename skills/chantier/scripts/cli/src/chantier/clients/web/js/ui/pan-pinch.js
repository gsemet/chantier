// The pinch of a narrow touch screen (`ui/pan.js`): two fingers on the box of a view that zooms
// (the Timeline, the Gantt) zoom it through the view's own `zoom.by(factor, clientX)`, the instant
// between the fingers staying in place, within the view's own bounds. The browser's pinch is off on
// the box (`touch-action: pan-x pan-y`, `css/views/batch-views.css`), and its one-finger scroll goes
// on: a pinch that ends with one finger down is a pan again, with no jump (the distance is taken
// again at each change of the number of fingers). Touch events, as they go on while the browser
// scrolls. A view with no zoom (the Kanban) binds none.

import { narrowTouch } from '../views/batch-touch.js';

const gap = ([a, b]) => Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY);

export function bindPinch(root, boxOf, zoom) {
  let last = 0; // the distance between the two fingers at the last event, 0 when not pinching
  const onStart = (event) => {
    const box = boxOf();
    last =
      narrowTouch().matches && event.touches.length === 2 && box?.contains(event.target)
        ? gap(event.touches)
        : 0;
  };
  const onMove = (event) => {
    if (!last || event.touches.length !== 2) return;
    const [a, b] = event.touches;
    const now = gap(event.touches);
    if (event.cancelable) event.preventDefault();
    if (now > 0) zoom.by(now / last, (a.clientX + b.clientX) / 2);
    last = now || last;
  };
  const onEnd = (event) => {
    last = event.touches.length === 2 ? gap(event.touches) : 0;
  };
  const listen = [
    ['touchstart', onStart, { passive: true }],
    ['touchmove', onMove, { passive: false }],
    ['touchend', onEnd, { passive: true }],
    ['touchcancel', onEnd, { passive: true }],
  ];
  for (const [type, handler, options] of listen) root.addEventListener(type, handler, options);
  return () => {
    for (const [type, handler, options] of listen) root.removeEventListener(type, handler, options);
  };
}
