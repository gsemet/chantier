// The drag of a view's background to pan it (`ui/pan.js`): a mouse or a pen, never
// a touch (a finger keeps the browser's own scroll). The background is what is not a block, a card, a
// lane head, a link or a button, and not a scroll bar. A drag past a few pixels opens nothing on
// release. The boxes are found again at each move: a redraw replaces them.
// The one box of the view moves on both axes; it is found again with `boxOf()` at each move, and
// while it is dragged it carries the class `panning`.

const DRAG = 5; // a pointer that moves this far drags
// not the background: a press on one of these is its own
const OWN =
  'a, button, input, select, textarea, label, .card, .blk, .lhead, [data-nav], [data-open], [role="link"], [role="button"]';

const movesX = (box) => Boolean(box) && box.scrollWidth > box.clientWidth;
const movesY = (box) => Boolean(box) && box.scrollHeight > box.clientHeight;

const onBar = (event, box) => {
  const rect = box.getBoundingClientRect();
  return (
    event.clientX - rect.left - box.clientLeft >= box.clientWidth ||
    event.clientY - rect.top - box.clientTop >= box.clientHeight
  );
};

// Whether a press is on the box's background, so that it may drag it.
function onBackground(event, box) {
  if (event.button !== 0 || event.pointerType === 'touch' || !box?.contains(event.target))
    return false;
  const own = event.target.closest(OWN);
  if (own && box.contains(own)) return false;
  if (onBar(event, box)) return false;
  return movesY(box) || movesX(box);
}

const swallow = (event) => {
  event.preventDefault();
  event.stopPropagation();
};

// The release of a drag is not a click.
function swallowClick() {
  window.addEventListener('click', swallow, true);
  setTimeout(() => window.removeEventListener('click', swallow, true), 0);
}

// One move of a drag: nothing until the pointer has gone DRAG pixels, then the box follows it.
function moveBox(drag, box, event) {
  const dx = event.clientX - drag.x;
  const dy = event.clientY - drag.y;
  if (!drag.moved && Math.hypot(dx, dy) < DRAG) return;
  drag.moved = true;
  box.classList.add('panning');
  box.scrollLeft = drag.left - dx;
  box.scrollTop = drag.top - dy;
}

export function bindDrag(root, boxOf) {
  let drag = null;
  const onMove = (event) => {
    const box = boxOf(null);
    if (!drag || !box) return;
    if (!event.buttons) {
      end();
      return;
    }
    moveBox(drag, box, event);
  };
  const end = () => {
    window.removeEventListener('pointermove', onMove);
    window.removeEventListener('pointerup', end);
    window.removeEventListener('pointercancel', end);
    boxOf(null)?.classList.remove('panning');
    if (drag?.moved) swallowClick();
    drag = null;
  };
  const onDown = (event) => {
    const box = boxOf(event.target);
    if (!onBackground(event, box)) return;
    const { clientX: x, clientY: y } = event;
    drag = { x, y, left: box.scrollLeft, top: box.scrollTop, moved: false };
    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', end);
    window.addEventListener('pointercancel', end);
  };
  // no text selection starts from a drag; the box still takes the focus a click gives it
  const onMouseDown = (event) => {
    if (!drag) return;
    event.preventDefault();
    boxOf(null)?.focus({ preventScroll: true });
  };
  root.addEventListener('pointerdown', onDown);
  root.addEventListener('mousedown', onMouseDown);
  return () => {
    end();
    root.removeEventListener('pointerdown', onDown);
    root.removeEventListener('mousedown', onMouseDown);
  };
}
