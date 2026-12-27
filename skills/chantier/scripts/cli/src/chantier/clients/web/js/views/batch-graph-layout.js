// Where the Batch graph's pieces stand and how they are laid out again (`views/batch-graph-view.js`):
// the measures, the centring on the In progress band, the aligned bands, the width, the shadows, the
// arrows, and the user's own scroll that stops the following.
import { $, $$ } from '../core/dom.js';
import { centreFor, signature, stopsFollowing } from '../model/centring.js';
import { FILL, indexIn, ladderOf } from '../model/graph-widths.js';
import { shadeOf } from '../ui/shade.js';
import { drawEdges } from './batch-graph.js';
import { chosen, v, wanted } from './batch-graph-state.js';

const INTENT_MS = 1500; // a scroll this soon after the user's wheel, key, touch or press is theirs

export const boxOf = (root) => $('.gbox', root);
const viewOf = (root) => $('.gview', root);
export const isSingle = (root) => viewOf(root)?.classList.contains('one') ?? false;
const isPaged = (root) => viewOf(root)?.classList.contains('paged') ?? false;
export const isClosed = (root) => viewOf(root)?.classList.contains('closed') ?? false;

// What scrolls: the box, or, when the page scrolls, the nearest ancestor that does.
export function scrollerOf(root) {
  const box = boxOf(root);
  if (!box || !isPaged(root)) return box;
  for (let el = box.parentElement; el; el = el.parentElement) {
    const y = getComputedStyle(el).overflowY;
    if ((y === 'auto' || y === 'scroll') && el.scrollHeight > el.clientHeight) return el;
  }
  return document.scrollingElement;
}

const headOf = (box) => $('.bhd', box)?.offsetHeight ?? 0;

// The part of the screen the view is read in: under the column heads in the box, or, when the page
// scrolls, below the sticky breadcrumb bar and the line of buttons stuck under it, and above the
// phone's bottom bar.
function regionOf(root, box) {
  if (!isPaged(root)) {
    const r = box.getBoundingClientRect();
    return {
      top: r.top + box.clientTop + headOf(box),
      bottom: r.top + box.clientTop + box.clientHeight,
    };
  }
  const head = $('.main > .head');
  const line = $('.vbar', viewOf(root));
  const stuck = line && getComputedStyle(line).position === 'sticky';
  const bar = $('.bnav')?.getBoundingClientRect();
  return {
    top:
      (head ? Math.max(0, head.getBoundingClientRect().bottom) : 0) +
      (stuck ? line.getBoundingClientRect().height : 0),
    bottom: bar?.height ? Math.min(window.innerHeight, bar.top) : window.innerHeight,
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

export function centre(root) {
  const m = measure(root);
  if (!m) return;
  const { sc, region, mid } = m;
  const to = centreFor({
    mid,
    top: region.top,
    bottom: region.bottom,
    scrollTop: sc.scrollTop,
    max: sc.scrollHeight - sc.clientHeight,
  });
  sc.scrollTo({ top: to, behavior: 'instant' });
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

// The steps the box leaves and the one asked of it. A narrow page is told by the sheet's own rule
// (`--gfill`), so the two never disagree; with no width chosen, one column fills the box there.
export function steps(root) {
  const single = isSingle(root);
  const box = boxOf(root);
  const narrow =
    !single && !!box && getComputedStyle(box).getPropertyValue('--gfill').trim() === '1';
  return {
    ladder: ladderOf(single, box?.clientWidth, narrow),
    want: narrow ? (chosen(single) ?? FILL) : wanted(single),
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

// The box and the columns are new after each paint: watch the ones now there.
export function watch(root) {
  if (!v.observer) return;
  const now = [boxOf(root), $('.gcols', root)].filter(Boolean);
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
  if (event.target === box) shades(root);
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
