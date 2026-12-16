// Drives the real `ui/pan-drag.js` with a stubbed scroll box, for a Python test: the Gantt's
// markup (the parts a press can land on) in a box that overflows, or fits. Prints
// { name: scrollLeft after a mouse drag of 100 px to the left }. Nothing here draws or lays out.
import { pathToFileURL } from 'node:url';

const listeners = new Map();
const win = {
  addEventListener: (type, fn) => listeners.set(type, [...(listeners.get(type) ?? []), fn]),
  removeEventListener: (type, fn) =>
    listeners.set(type, (listeners.get(type) ?? []).filter((f) => f !== fn)),
  emit: (type, event) => for_(listeners.get(type) ?? [], event),
};
const for_ = (fns, event) => [...fns].forEach((fn) => fn(event));
Object.defineProperty(globalThis, 'window', { value: win, configurable: true });
// pan-drag.js tells one box from a pair with `instanceof Element`, a global Node does not have.
class Element {}
Object.defineProperty(globalThis, 'Element', { value: Element, configurable: true });

// An element: a tag, classes and attributes, and a parent. `closest` knows the selector forms
// pan-drag.js's OWN list uses: tag, .class, [attr] and [attr="value"].
const el = (tag, { cls = [], attrs = {}, parent = null } = {}) => ({
  tag,
  cls,
  attrs,
  parent,
  closest(selector) {
    const parts = selector.split(',').map((s) => s.trim());
    const hit = (e, p) => {
      const m = p.match(/^\[([\w-]+)(?:="([^"]*)")?\]$/);
      if (m) return m[1] in e.attrs && (m[2] === undefined || e.attrs[m[1]] === m[2]);
      return p.startsWith('.') ? e.cls.includes(p.slice(1)) : e.tag === p;
    };
    for (let e = this; e; e = e.parent) if (parts.some((p) => hit(e, p))) return e;
    return null;
  },
});

const box = (overflow) => {
  const b = Object.assign(new Element(), {
    ...el('div', { cls: ['gscroll'], attrs: { 'data-pan-box': '' } }),
    clientWidth: 566,
    clientHeight: 300,
    clientLeft: 0,
    clientTop: 0,
    scrollWidth: overflow ? 1900 : 566,
    scrollHeight: 300,
    scrollLeft: 400,
    scrollTop: 0,
    classList: { add() {}, remove() {} },
    focus() {},
    getBoundingClientRect: () => ({ left: 0, top: 0 }),
  });
  b.contains = (e) => {
    for (let n = e; n; n = n.parent) if (n === b) return true;
    return false;
  };
  return b;
};

const { bindDrag } = await import(
  new URL('js/ui/pan-drag.js', `${pathToFileURL(process.argv[2]).href}/`).href
);

const out = {};
// [name, tag, classes, attributes, box overflows]
const cases = [
  ['background', 'div', ['gt-area'], {}, true],
  ['svg', 'svg', ['edges', 'gt-svg'], {}, true],
  ['bar', 'rect', ['seg', 'green'], { 'data-part': 'CR-1:0' }, true],
  ['mark', 'circle', ['mark', 'merged'], { 'data-part': 'CR-1:end' }, true],
  ['cross', 'line', [], { 'data-part': 'CR-1:cross' }, true],
  ['axis-label', 'text', ['gt-t'], {}, true],
  ['axis', 'div', ['gt-axis'], {}, true],
  ['row', 'div', ['gt-row'], { 'data-open': 'CR-1' }, true],
  ['pr-link', 'a', ['gt-pr'], {}, true],
  ['fits', 'div', ['gt-area'], {}, false],
];
for (const [name, tag, cls, attrs, overflow] of cases) {
  listeners.clear();
  const b = box(overflow);
  const target = el(tag, { cls, attrs, parent: b });
  const root = { addEventListener() {}, removeEventListener() {} };
  let down;
  root.addEventListener = (type, fn) => {
    if (type === 'pointerdown') down = fn;
  };
  const off = bindDrag(root, () => b);
  const base = { button: 0, pointerType: 'mouse', buttons: 1, target };
  down({ ...base, clientX: 300, clientY: 100 });
  win.emit('pointermove', { ...base, clientX: 200, clientY: 100 });
  win.emit('pointerup', {});
  off();
  out[name] = b.scrollLeft;
}
console.log(JSON.stringify(out));
