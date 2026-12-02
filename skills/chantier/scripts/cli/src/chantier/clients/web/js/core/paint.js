// Draw markup into an element so that a refresh is not felt: nothing is redrawn when the markup is
// the one already there, and a redraw keeps every scroll position and the keyboard focus.
import { $, $$, applyVars, setHtml, textOf } from './dom.js';

const SEEN = new WeakMap();
const FOCUSABLE = 'a[href],button,input,select,textarea,[tabindex]';

// A focused element is found again by its `data-key`, else by its place among the focusables.
function focusOf(root) {
  const active = document.activeElement;
  if (!active || active === root || !root.contains(active)) return null;
  return { key: active.dataset.key ?? null, index: $$(FOCUSABLE, root).indexOf(active) };
}

const scrolled = (el) => el.scrollTop > 0 || el.scrollLeft > 0;

// What finds a scrolled element of the markup again after a redraw: its `data-scroll` (a name that
// wins), else its own `data-key`, else its place: its tag and classes, and its rank among the
// elements alike under its nearest `data-key` ancestor (the root when none), as focus is found.
function nameOf(el, root) {
  if (el.dataset.scroll) return { scroll: el.dataset.scroll };
  if (el.dataset.key) return { key: el.dataset.key };
  const holder = el.parentElement.closest('[data-key]');
  const anchor = holder && holder !== root && root.contains(holder) ? holder : null;
  const like = [el.tagName.toLowerCase(), ...[...el.classList].map((c) => `.${CSS.escape(c)}`)];
  const selector = like.join('');
  return {
    anchor: anchor?.dataset.key ?? null,
    selector,
    index: $$(selector, anchor ?? root).indexOf(el),
  };
}

function find(name, root) {
  if (name.scroll) return $(`[data-scroll="${CSS.escape(name.scroll)}"]`, root);
  if (name.key) return $(`[data-key="${CSS.escape(name.key)}"]`, root);
  const anchor = name.anchor ? $(`[data-key="${CSS.escape(name.anchor)}"]`, root) : root;
  return anchor ? $$(name.selector, anchor)[name.index] : null;
}

// Every scroll a redraw could lose: the root, the scrollers that hold it (`.main`, kept by
// reference: they are not replaced) and every element of the markup scrolled above 0, named or not.
function scrollsOf(root) {
  const held = [{ el: root, top: root.scrollTop, left: root.scrollLeft }];
  for (let up = root.parentElement; up; up = up.parentElement) {
    if (scrolled(up)) held.push({ el: up, top: up.scrollTop, left: up.scrollLeft });
  }
  const inner = $$('*', root)
    .filter(scrolled)
    .map((el) => ({ name: nameOf(el, root), top: el.scrollTop, left: el.scrollLeft }));
  return { held, inner };
}

function restore(root, focus, { held, inner }) {
  for (const { el, top, left } of held) Object.assign(el, { scrollTop: top, scrollLeft: left });
  for (const { name, top, left } of inner) {
    const el = find(name, root);
    if (el) Object.assign(el, { scrollTop: top, scrollLeft: left });
  }
  if (!focus) return;
  const byKey = focus.key && $(`[data-key="${CSS.escape(focus.key)}"]`, root);
  const target = byKey || $$(FOCUSABLE, root)[focus.index];
  if (target) target.focus({ preventScroll: true });
}

// Draw `markup` into `element` unless it is what the element already holds.
export function paint(element, markup) {
  const text = textOf(markup);
  if (SEEN.get(element) === text) return false;
  const focus = focusOf(element);
  const scrolls = scrollsOf(element);
  SEEN.set(element, text);
  setHtml(element, markup);
  applyVars(element);
  restore(element, focus, scrolls);
  return true;
}

// Forget what an element holds: its next paint draws from nothing (a new view or project).
export function forget(element) {
  SEEN.delete(element);
}
