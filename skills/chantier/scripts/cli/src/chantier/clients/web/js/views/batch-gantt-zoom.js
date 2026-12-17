// The Gantt's zoom: the time area is one to four times the box's width (`--z`), kept for the page load
// and in the address (`z=`, `core/router.js`). The instant under the pointer stays in place.
//   zoomLevel() is the factor to draw with; adoptZoom() takes the address's, once, at the first render;
//   zooming(root, sync) is the zoom of `ui/pan.js`, `sync` bringing the pan buttons in step.
import { $ } from '../core/dom.js';
import { askedZoom, setZoom } from '../core/router.js';
import { update } from '../core/store.js';
import { within, zoomText } from '../model/zoom-address.js';

const MAX_ZOOM = 4;

let zoom = 1; // 1: the time area fits the box

export const zoomLevel = () => zoom;

export function adoptZoom() {
  const n = askedZoom();
  if (n === null) return;
  zoom = within(n, 1, MAX_ZOOM);
  setZoom(zoomText(zoom, 1));
}

// The zoom buttons and the wheel: the instant under `clientX` (else at the box's middle, right of
// the labels) stays there.
export function zooming(root, sync) {
  const boxOf = () => $('[data-scroll="gantt"]', root);
  return {
    atMin: () => zoom <= 1,
    atMax: () => zoom >= MAX_ZOOM,
    by(factor, clientX) {
      const box = boxOf();
      const area = $('.gt-area', root);
      const next = Math.min(MAX_ZOOM, Math.max(1, zoom * factor));
      if (!box || !area || next === zoom) return;
      const edge = box.getBoundingClientRect().left + box.clientLeft;
      const labels = $('.gt-labels', box).offsetWidth;
      const x = Math.max(clientX ?? edge + box.clientWidth / 2, edge + labels);
      const rect = area.getBoundingClientRect();
      const share = Math.min(1, Math.max(0, (x - rect.left) / rect.width));
      zoom = next;
      setZoom(zoomText(zoom, 1));
      update({});
      const redrawn = $('.gt-area', root)?.getBoundingClientRect();
      if (redrawn) boxOf().scrollLeft += redrawn.left + share * redrawn.width - x;
      sync();
    },
  };
}
