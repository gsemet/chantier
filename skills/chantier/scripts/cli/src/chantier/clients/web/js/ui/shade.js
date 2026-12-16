// The soft shadow of a column that can still scroll (DESIGN.md "The Batch views"): the Batch Kanban's
// columns say, at their top and bottom edge, that more cards lie that way. The sheet draws it
// (`css/components/column.css`, from the `data-shade` of a `.column-body`); this module measures
// and sets the state. A column that fits, or is empty, has none; an end counts as reached within
// 1 px, as `pan.js` does. No import: `shadeOf` is the pure rule, `bindShade` the wiring.
//   shadeOf(top, height, length) returns "off", "top", "end" or "top end" for a column body's
//     scrollTop, clientHeight and scrollHeight.
//   bindShade(root) returns { sync(), stop() }: `sync` measures every column body under `root`
//     (all reads, then all writes), `stop` removes the scroll listener and the observer.

const TOLERANCE = 1;

export function shadeOf(top, height, length) {
  if (length - height <= TOLERANCE) return 'off';
  const words = [];
  if (top > TOLERANCE) words.push('top');
  if (top + height < length - TOLERANCE) words.push('end');
  return words.length ? words.join(' ') : 'off';
}

const bodies = (root) => [...root.querySelectorAll('.column-body')];
const read = (el) => shadeOf(el.scrollTop, el.clientHeight, el.scrollHeight);

export function bindShade(root) {
  const seen = new Set();
  const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(() => sync());

  // A redraw replaces the columns: observe the ones now there, and their cards (a card's size moves
  // the scroll length with no change of the column's own size).
  function watch(list) {
    if (!observer) return;
    const now = new Set(list.flatMap((el) => [el, ...el.children]));
    if (now.size === seen.size && [...now].every((el) => seen.has(el))) return;
    observer.disconnect();
    seen.clear();
    for (const el of now) {
      observer.observe(el);
      seen.add(el);
    }
  }

  function sync() {
    const list = bodies(root);
    const states = list.map(read);
    list.forEach((el, i) => {
      if (el.dataset.shade !== states[i]) el.dataset.shade = states[i];
    });
    watch(list);
  }

  // Scroll events do not bubble: listen in the capture phase on the root.
  const onScroll = (event) => {
    const el = event.target;
    if (!el?.classList?.contains('column-body')) return;
    const state = read(el);
    if (el.dataset.shade !== state) el.dataset.shade = state;
  };
  root.addEventListener('scroll', onScroll, true);

  return {
    sync,
    stop() {
      root.removeEventListener('scroll', onScroll, true);
      observer?.disconnect();
      seen.clear();
    },
  };
}
