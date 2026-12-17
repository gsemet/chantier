// The Timeline's zoom: from the scale at which the whole batch fits up to four times 12px a minute,
// kept for the page load, and in the address (`z=`, `core/router.js`: a link opens at the zoom it had;
// the address's value is raised to the lowest zoom once the box is drawn). The instant under the pointer, else at the box's middle, stays in place.
//   zoomLevel() is the factor to draw with; zooming(root, scale) is the zoom of `ui/pan.js`, `scale`
//   returning the one of the last render.
import { $ } from '../core/dom.js';
import { askedZoom, setZoom } from '../core/router.js';
import { update } from '../core/store.js';
import { within, zoomText } from '../model/zoom-address.js';

const MAX_ZOOM = 4;
const LEAST = 0.01; // the lowest zoom, when the folds alone are wider than the box

let zoom = 1;
let raise = false; // the address set the zoom: it may be under the lowest one, known with the box

// The zoom the address asks for, taken once by the first render of the place.
export function adoptZoom() {
  const n = askedZoom();
  if (n === null) return;
  zoom = within(n, LEAST, MAX_ZOOM);
  raise = true;
  setZoom(zoomText(zoom, 1));
}

// After a paint: an address's zoom under the lowest one is raised to it; true when it was.
export function settleZoom(box, scale) {
  if (!raise || !box || !scale) return false;
  raise = false;
  const next = Math.max(zoom, least(box, scale));
  if (next === zoom) return false;
  zoom = next;
  setZoom(zoomText(zoom, 1));
  return true;
}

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
      setZoom(zoomText(zoom, 1));
      update({});
      const redrawn = boxOf();
      if (redrawn) redrawn.scrollLeft = scale().x(instant) - offset;
    },
  };
}
