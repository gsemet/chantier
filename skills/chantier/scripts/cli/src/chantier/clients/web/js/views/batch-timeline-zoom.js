// The Timeline's zoom: from the scale at which the whole batch fits up to four times 12px a minute,
// kept for the page load. The instant under the pointer, else at the box's middle, stays in place.
//   zoomLevel() is the factor to draw with; zooming(root, scale) is the zoom of `ui/pan.js`, `scale`
//   returning the one of the last render.
import { $ } from '../core/dom.js';
import { update } from '../core/store.js';

const MAX_ZOOM = 4;
const LEAST = 0.01; // the lowest zoom, when the folds alone are wider than the box

let zoom = 1;

export const zoomLevel = () => zoom;

// The lowest zoom: the whole batch fits the box, or 1 when it already does at 1.
const least = (box, scale) => Math.min(1, Math.max(scale?.fit(box.clientWidth) || 1, LEAST));

// The zoom a factor leads to, within its bounds; 1 is a stop on the way.
function nextZoom(floor, factor) {
  const next = Math.min(MAX_ZOOM, Math.max(Math.min(floor, zoom), zoom * factor));
  return (zoom - 1) * (next - 1) < 0 ? 1 : next;
}

const offsetOf = (box, clientX) =>
  clientX === undefined
    ? box.clientWidth / 2
    : clientX - box.getBoundingClientRect().left - box.clientLeft;

export function zooming(root, scale) {
  const boxOf = () => $('[data-scroll="timeline"]', root);
  return {
    atMin: () => !boxOf() || zoom <= least(boxOf(), scale()) + 1e-9,
    atMax: () => zoom >= MAX_ZOOM - 1e-9,
    by(factor, clientX) {
      const box = boxOf();
      if (!box || !scale()) return;
      const next = nextZoom(least(box, scale()), factor);
      if (next === zoom) return;
      const offset = offsetOf(box, clientX);
      const instant = scale().at(box.scrollLeft + offset);
      zoom = next;
      update({});
      const redrawn = boxOf();
      if (redrawn) redrawn.scrollLeft = scale().x(instant) - offset;
    },
  };
}
