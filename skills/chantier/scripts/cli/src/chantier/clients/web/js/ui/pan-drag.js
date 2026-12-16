// The drag of a view's background to pan it (`ui/pan.js`, the Batches page): a mouse or a pen, never
// a touch (a finger keeps the browser's own scroll). The background is what is not a block, a card, a
// lane head, a link or a button, and not a scroll bar. A drag past a few pixels opens nothing on
// release. The boxes are found again at each move: a redraw replaces them.
// One gesture can move two boxes: `boxesOf(target, key)` gives `{ x, y, key }`, the box that scrolls
// sideways and the one that scrolls up and down (the Batches page: the row and a column), either
// optional; `target` is the pressed element (`null` at a move) and `key` the one the press returned,
// so a redraw does not lose the drag. A view with one box gives that element: it moves on both axes.
// `onDrag(boxes)` runs once a drag has moved.

const DRAG = 5; // a pointer that moves this far drags
// not the background: a press on one of these is its own
const OWN =
  'a, button, input, select, textarea, label, .card, .blk, .lhead, [data-nav], [data-open], [role="link"], [role="button"]';

// One box, or the pair.
const pair = (found) => (found instanceof Element ? { x: found, y: found, key: null } : found);

const movesX = (box) => Boolean(box) && box.scrollWidth > box.clientWidth;
const movesY = (box) => Boolean(box) && box.scrollHeight > box.clientHeight;

const onBar = (event, box) => {
  const rect = box.getBoundingClientRect();
  return (
    event.clientX - rect.left - box.clientLeft >= box.clientWidth ||
    event.clientY - rect.top - box.clientTop >= box.clientHeight
  );
};

// Whether a press is on the boxes' background, so that it may drag them.
function onBackground(event, boxes) {
  if (event.button !== 0 || event.pointerType === 'touch' || !boxes) return false;
  const holders = [...new Set([boxes.y, boxes.x])].filter((b) => b?.contains(event.target));
  if (!holders.length) return false;
  const own = event.target.closest(OWN);
  if (own && holders.some((b) => b.contains(own))) return false;
  if (holders.some((b) => onBar(event, b))) return false;
  return movesY(boxes.y) || movesX(boxes.x);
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

const each = (boxes, fn) => {
  for (const box of new Set([boxes?.x, boxes?.y])) if (box) fn(box);
};

// One move of a drag: nothing until the pointer has gone DRAG pixels, then both boxes follow it.
function moveBoxes(drag, boxes, event, onDrag) {
  const dx = event.clientX - drag.x;
  const dy = event.clientY - drag.y;
  if (!drag.moved && Math.hypot(dx, dy) < DRAG) return;
  const first = !drag.moved;
  drag.moved = true;
  each(boxes, (box) => box.classList.add('panning'));
  if (boxes.x) boxes.x.scrollLeft = drag.left - dx;
  if (boxes.y) boxes.y.scrollTop = drag.top - dy;
  if (first) onDrag?.(boxes);
}

export function bindDrag(root, boxesOf, onDrag = null) {
  let drag = null;
  const found = (target = null) => pair(boxesOf(target, drag?.key ?? null));
  const onMove = (event) => {
    const boxes = found();
    if (!drag || !boxes) return;
    if (!event.buttons) {
      end();
      return;
    }
    moveBoxes(drag, boxes, event, onDrag);
  };
  const end = () => {
    window.removeEventListener('pointermove', onMove);
    window.removeEventListener('pointerup', end);
    window.removeEventListener('pointercancel', end);
    each(found(), (box) => box.classList.remove('panning'));
    if (drag?.moved) swallowClick();
    drag = null;
  };
  const onDown = (event) => {
    const boxes = pair(boxesOf(event.target, null));
    if (!onBackground(event, boxes)) return;
    const { clientX: x, clientY: y } = event;
    drag = {
      x,
      y,
      left: boxes.x?.scrollLeft ?? 0,
      top: boxes.y?.scrollTop ?? 0,
      key: boxes.key ?? null,
      moved: false,
    };
    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', end);
    window.addEventListener('pointercancel', end);
  };
  // no text selection starts from a drag; the box still takes the focus a click gives it
  const onMouseDown = (event) => {
    if (!drag) return;
    event.preventDefault();
    const boxes = found();
    (boxes?.y ?? boxes?.x)?.focus({ preventScroll: true });
  };
  root.addEventListener('pointerdown', onDown);
  root.addEventListener('mousedown', onMouseDown);
  return () => {
    end();
    root.removeEventListener('pointerdown', onDown);
    root.removeEventListener('mousedown', onMouseDown);
  };
}
