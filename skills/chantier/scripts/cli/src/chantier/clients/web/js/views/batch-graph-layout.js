// Where the Batch graph's pieces stand and how they are laid out again (`views/batch-graph-view.js`):
// the measures, the centring on the In progress band, the aligned bands, the width, the shadows, the
// arrows, and the user's own scroll that stops the following.
import { $, $$ } from '../core/dom.js';
import { centreFor, clearScroll, signature, stopsFollowing } from '../model/centring.js';
import { indexIn, ladderOf, NARROW } from '../model/graph-widths.js';
import { shadeOf } from '../ui/shade.js';
import { drawEdges } from './batch-graph.js';
import { chosen, v, wanted } from './batch-graph-state.js';

const INTENT_MS = 1500; // a scroll this soon after the user's wheel, key, touch or press is theirs

export const boxOf = (root) => $('.gbox', root);
const viewOf = (root) => $('.gview', root);
export const isSingle = (root) => viewOf(root)?.classList.contains('one') ?? false;
const isPaged = (root) => viewOf(root)?.classList.contains('paged') ?? false;
export const isClosed = (root) => viewOf(root)?.classList.contains('closed') ?? false;

// Several projects on a narrow page, told by the sheet's own rule (`--gfill`), so the two never
// disagree.
function fitsColumns(root) {
  const box = boxOf(root);
  return (
    !isSingle(root) && !!box && getComputedStyle(box).getPropertyValue('--gfill').trim() === '1'
  );
}

// What scrolls: the box, or, when the view is paged, the nearest ancestor that does: what is under
// the head (`.gunder`), else the page; in the full page it is the box again.
export function scrollerOf(root) {
  const box = boxOf(root);
  if (!box || !isPaged(root)) return box;
  for (let el = box; el; el = el.parentElement) {
    const y = getComputedStyle(el).overflowY;
    if (y !== 'auto' && y !== 'scroll') continue;
    if (el.classList.contains('gunder') || el.scrollHeight > el.clientHeight) return el;
  }
  return document.scrollingElement;
}

const headOf = (box) => $('.bhd', box)?.offsetHeight ?? 0;

// The part of the screen the view is read in: under the column heads in the box; or under the narrow
// page's head, where `.gunder` scrolls; or, when the page scrolls, below the sticky breadcrumb bar
// and the buttons and head stuck under it. It ends above the phone's bottom bar.
function regionOf(root, box) {
  const sc = scrollerOf(root);
  if (!isPaged(root) || sc === box) {
    const r = box.getBoundingClientRect();
    return {
      top: r.top + box.clientTop + headOf(box),
      bottom: r.top + box.clientTop + box.clientHeight,
    };
  }
  const bar = $('.bnav')?.getBoundingClientRect();
  const end = bar?.height ? Math.min(window.innerHeight, bar.top) : window.innerHeight;
  if (sc?.classList.contains('gunder')) {
    const r = sc.getBoundingClientRect();
    return { top: r.top, bottom: Math.min(r.bottom, end) };
  }
  const head = $('.main > .head');
  const line = $('.gstuck', viewOf(root));
  const stuck = line && getComputedStyle(line).position === 'sticky';
  return {
    top:
      (head ? Math.max(0, head.getBoundingClientRect().bottom) : 0) +
      (stuck ? line.getBoundingClientRect().height : 0),
    bottom: end,
  };
}

// Where the middle of the In progress band stands in the visible region.
export function measure(root) {
  const box = boxOf(root);
  const sc = scrollerOf(root);
  const band = $('.band[data-band="progress"]', root);
  if (!box || !sc || !band) return null;
  const region = regionOf(root, box);
  const b = band.getBoundingClientRect();
  return { sc, region, mid: b.top + b.height / 2 };
}

// For each card, the scrolls between which the lower edge of the column heads (at `top`) is inside it.
const underHead = (root, sc, top) =>
  $$('.node', root).map((node) => {
    const r = node.getBoundingClientRect();
    return [r.top - top + sc.scrollTop, r.bottom - top + sc.scrollTop];
  });

export function centre(root) {
  const m = measure(root);
  if (!m) return;
  const { sc, region, mid } = m;
  const max = sc.scrollHeight - sc.clientHeight;
  const to = centreFor({
    mid,
    top: region.top,
    bottom: region.bottom,
    scrollTop: sc.scrollTop,
    max,
  });
  const clear = fitsColumns(root) ? clearScroll(to, underHead(root, sc, region.top), max) : to;
  sc.scrollTo({ top: clear, behavior: 'instant' });
  v.last = sc.scrollTop;
  v.anchor = measure(root)?.mid - region.top;
}

// Once the user has moved the view it stays where they put it: when the bands above grow or shrink,
// the In progress band keeps its place on the screen.
function keepAnchor(root) {
  const m = measure(root);
  if (!m) return;
  const at = m.mid - m.region.top;
  if (v.anchor !== null && Math.abs(at - v.anchor) > 0.5) {
    m.sc.scrollTo({ top: m.sc.scrollTop + (at - v.anchor), behavior: 'instant' });
    v.last = m.sc.scrollTop;
    const again = measure(root);
    v.anchor = again ? again.mid - again.region.top : at;
  } else v.anchor = at;
}

// ---- the layout

// The tallest band of each kind over the columns is every column's band's height.
function align(root) {
  const bands = $$('.band', root);
  for (const b of bands) b.style.setProperty('--bmin', '0px');
  const tallest = {};
  for (const b of bands) {
    const kind = b.dataset.band;
    tallest[kind] = Math.max(tallest[kind] ?? 0, Math.ceil(b.getBoundingClientRect().height));
  }
  for (const b of bands) b.style.setProperty('--bmin', `${tallest[b.dataset.band]}px`);
  v.heights = tallest;
}

// The steps the box leaves and the one asked of it; with no width chosen, a narrow page with several
// projects takes the narrowest.
export function steps(root) {
  const single = isSingle(root);
  const narrow = fitsColumns(root);
  return {
    ladder: ladderOf(single, boxOf(root)?.clientWidth, narrow, $$('.bcol', root).length),
    want: narrow ? (chosen(single) ?? NARROW) : wanted(single),
  };
}

export function width(root) {
  const { ladder, want } = steps(root);
  const px = ladder[indexIn(ladder, want)].px;
  v.px = px;
  $('.gcols', root)?.style.setProperty('--gw', `${px}px`);
}

export function shades(root) {
  const frame = $('.gframe', root);
  const box = boxOf(root);
  if (!frame || !box) return;
  frame.style.setProperty('--ghead', `${headOf(box)}px`);
  const state = isPaged(root) ? 'off' : shadeOf(box.scrollTop, box.clientHeight, box.scrollHeight);
  if (frame.dataset.shade !== state) frame.dataset.shade = state;
}

// Which projects are in view among all of them: one dot each, and the sentence, only when some
// project is out of view.
export function dots(root) {
  const box = boxOf(root);
  const more = $('.gmore', root);
  if (!box || !more) return;
  more.hidden = box.scrollWidth - box.clientWidth <= 1;
  const r = box.getBoundingClientRect();
  const marks = $$('.gdots i', more);
  for (const [i, col] of $$('.bcol', root).entries()) {
    const c = col.getBoundingClientRect();
    const middle = c.left + c.width / 2;
    marks[i]?.classList.toggle('on', middle > r.left && middle < r.right);
  }
}

function arrows(root) {
  for (const col of $$('.bcol', root)) {
    const mine = v.columns().find((c) => c.id === col.dataset.col);
    if (mine && $('.graph', col)) drawEdges(col, mine.rows);
  }
}

// What the view is made of changed (a state, a width, a size): measure again, draw again, and put the
// view where it follows or where the user left it.
export function layout(root, refit) {
  if (!boxOf(root)) return;
  width(root);
  align(root);
  arrows(root);
  shades(root);
  dots(root);
  if (!isClosed(root)) {
    const sig = v
      .columns()
      .map((c) => `${c.id}/${signature(c.rows)}`)
      .join('#');
    if (v.following) {
      if (refit || v.sig !== sig) centre(root);
    } else keepAnchor(root);
    v.sig = sig;
  }
  v.pan?.sync();
}

export function later(root) {
  cancelAnimationFrame(v.frame);
  v.frame = requestAnimationFrame(() => layout(root, true));
}

// The box, the columns and what scrolls under a head may be new after a paint: watch those there.
export function watch(root) {
  if (!v.observer) return;
  const now = [boxOf(root), $('.gcols', root), $('.gunder', root)].filter(Boolean);
  if (now.length === v.watched.length && now.every((el, i) => el === v.watched[i])) return;
  v.observer.disconnect();
  for (const el of now) v.observer.observe(el);
  v.watched = now;
}

// ---- following

export function setFollowing(root, on) {
  v.following = on;
  for (const b of $$('[data-recentre]', root)) b.dataset.on = String(on);
}

const anchorNow = (root) => {
  const m = measure(root);
  return m ? m.mid - m.region.top : null;
};

// A vertical move the user made, on what scrolls, stops the following for the whole view; a sideways
// one, or one the browser or a resize made, does not.
function onScroll(root, event) {
  const box = boxOf(root);
  if (event.target === box) {
    shades(root);
    dots(root);
  }
  const sc = scrollerOf(root);
  if (!sc || event.target !== sc) return;
  const moved = Math.abs(sc.scrollTop - v.last);
  v.last = sc.scrollTop;
  const theirs = Date.now() - v.intent <= INTENT_MS || box?.classList.contains('panning');
  const stops = stopsFollowing({ moved, theirs, following: v.following, closed: isClosed(root) });
  if (stops) setFollowing(root, false);
  if (stops || !v.following) v.anchor = anchorNow(root);
}

// Listens to what tells the user's scroll from the browser's: returns what stops listening.
export function bindScroll(root) {
  const touched = () => {
    v.intent = Date.now();
  };
  const heard = ['wheel', 'keydown', 'pointerdown', 'touchstart', 'touchmove', 'touchend'];
  for (const type of heard)
    document.addEventListener(type, touched, { capture: true, passive: true });
  const scrolled = (event) => onScroll(root, event);
  document.addEventListener('scroll', scrolled, true);
  return () => {
    for (const type of heard) document.removeEventListener(type, touched, { capture: true });
    document.removeEventListener('scroll', scrolled, true);
  };
}
