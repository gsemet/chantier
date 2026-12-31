// The Batch DAG tab (DESIGN.md "The Batch DAG"): the batch's CRs as small cards in layers, top to
// bottom, the finished ones at the top and every declared dependency drawn as an arrow from the CR
// that finishes first to the CR that waits for it. The places are `model/dag-layout.js` (pure); this
// module draws them: one box that scrolls both ways (`ui/pan.js`), a stage of the layout's size
// scaled by CSS `zoom` (`batch-dag-zoom.js`, the layout is not computed again), the cards (the `dag`
// variant of `ui/card.js`), the arrows in two SVG layers as the Graph's (`svg.edges`, and above the
// cards `svg.edges.top` for the lit ones) and the Graph's legend. A hover or a focus lights a CR, what
// it waits for and what waits for it (`light()` of `batch-graph.js`, the Graph's rule and styles).
// A closed batch's record draws the same, its cards opening nothing.
//   dagView(rows, { closed, paged, head, under }) returns the markup (`head` and `under` as the
//     Graph's); `bindDag(root, rowsNow)` wires the box, the
//   zoom and the light and returns its cleanup; `afterDag(root, rowsNow)` runs after each paint.
import { $, delegate, html, vars } from '../core/dom.js';
import { slug, title } from '../core/format.js';
import { layoutDag } from '../model/dag-layout.js';
import { crKey } from '../model/targets.js';
import { t } from '../model/words.js';
import { card } from '../ui/card.js';
import { opener } from '../ui/open.js';
import { bindPan, panControls } from '../ui/pan.js';
import { shadeOf } from '../ui/shade.js';
import { adoptZoom, dagZoom, zooming } from './batch-dag-zoom.js';
import { badge, forgetLight, light, relight } from './batch-graph.js';
import { legend } from './batch-graph-view.js';
import { stayed } from './batch-stay.js';

const TIP = 8; // an arrowhead's length and half-width are 8 and 4.5 px
const HALF = 4.5;

// A CR's card: the number and the state badge, the slug on one line, the title on two at most.
function node(c, at, closed) {
  const place = vars({ '--x': `${at.x}px`, '--y': `${at.y}px` });
  const attrs = closed
    ? html`data-id="${c.cr}" data-key="dag-node-${c.cr}" data-vars="${place}" tabindex="0"`
    : html`data-id="${c.cr}" data-vars="${place}" ${opener(crKey(c), 'dag-')}`;
  return card({
    classes: 'dagnode',
    variants: ['dag', 'lines'],
    attrs,
    top: html`<span class="dagtop"><span class="dagrow"><span class="dagno">${c.cr}</span>${badge(c)}</span><span class="dagslug" title="${slug(c.folder)}">${slug(c.folder)}</span></span>`,
    title: title(c.title),
  });
}

// One arrow: its curve, the arrowhead at its end and the ring where it starts, each naming both ends
// (the light's hooks). A met wait is `met`: dashed and lighter.
function arrow(e) {
  const met = e.met ? 'met' : '';
  const { x, y } = e.head;
  const head = `M${x - HALF},${y - TIP} L${x},${y} L${x + HALF},${y - TIP} z`;
  return {
    path: html`<path class="${met}" data-from="${e.from}" data-to="${e.to}" d="${e.d}"></path>`,
    head: html`<path class="head" data-from="${e.from}" data-to="${e.to}" d="${head}"></path>`,
    ring: html`<circle class="ring ${met}" data-from="${e.from}" data-to="${e.to}" cx="${e.ring.x}" cy="${e.ring.y}" r="3"></circle>`,
  };
}

export function dagView(rows, { closed = false, paged = false, head, under = '' } = {}) {
  adoptZoom();
  const lay = layoutDag(rows);
  const byId = new Map(rows.map((c) => [c.cr, c]));
  const cards = Object.values(lay.cards).map((at) => node(byId.get(at.id), at, closed));
  const arrows = lay.edges.map(arrow);
  const size = { width: lay.width, height: lay.height };
  const stage = vars({
    '--dz': String(dagZoom()),
    '--dw': `${Math.ceil(lay.width)}px`,
    '--dh': `${Math.ceil(lay.height)}px`,
  });
  const sep =
    lay.strip?.line == null
      ? ''
      : html`<div class="dagline" data-vars="${vars({ '--y': `${lay.strip.line}px` })}"></div>`;
  const svg = (klass, inner) =>
    html`<svg class="${klass}" width="${Math.ceil(size.width)}" height="${Math.ceil(size.height)}" aria-hidden="true">${inner}</svg>`;
  const base = svg(
    'edges',
    html`${arrows.map((a) => a.path)}${arrows.map((a) => a.head)}${arrows.map((a) => a.ring)}`,
  );
  const boxName = t('batch.box_label', { view: t('batch.tab_dag') });
  const klass = `gview one dagview${paged ? ' paged' : ''}${closed ? ' closed' : ''}`;
  const bar = html`<div class="vbar">${panControls({ zoom: true })}</div>`;
  const drawing = html`<div class="gframe" data-shade="off"><div class="gshade top"></div><div class="gbox dagbox" data-scroll="dag-box" data-pan-box tabindex="0" role="region" aria-label="${boxName}"><div class="dagstage" data-key="dagstage" data-vars="${stage}">${sep}${base}${cards}${svg('edges top', '')}</div></div><div class="gshade end"></div></div>${legend(rows)}`;
  const body = head
    ? stayed(bar, head, 'dag-under', html`${drawing}${under}`)
    : html`${bar}${drawing}`;
  return html`<div class="${klass}" data-key="dagview">${body}</div>`;
}

// ---- the box's soft shadows: the Graph's (`.gshade`, `data-shade` on `.gframe`)

function shades(root) {
  const box = $('[data-scroll="dag-box"]', root);
  const frame = box?.closest('.gframe');
  if (!frame) return;
  const paged = Boolean(box.closest('.paged'));
  const state = paged ? 'off' : shadeOf(box.scrollTop, box.clientHeight, box.scrollHeight);
  if (frame.dataset.shade !== state) frame.dataset.shade = state;
}

// ---- the light

const viewOf = (root) => $('.dagview', root);

function bindHover(root, rowsNow) {
  const lit = (node, id) => {
    const view = viewOf(root);
    if (view) light(view, rowsNow(), id);
    return node;
  };
  const on = (_e, node) => lit(node, node.dataset.id);
  const off = (event, node) => {
    if (!node.contains(event.relatedTarget)) lit(node, null);
  };
  return [
    delegate(root, 'mouseover', '.dagnode[data-id]', on),
    delegate(root, 'mouseout', '.dagnode[data-id]', off),
    delegate(root, 'focusin', '.dagnode[data-id]', on),
    delegate(root, 'focusout', '.dagnode[data-id]', off),
  ];
}

let pan = null; // the binding of `ui/pan.js`, while mounted

export function bindDag(root, rowsNow) {
  pan = bindPan(root, zooming(root));
  const onScroll = (event) => {
    if (event.target?.dataset?.scroll === 'dag-box') shades(root);
  };
  root.addEventListener('scroll', onScroll, true);
  const onResize = () => shades(root);
  window.addEventListener('resize', onResize);
  const offs = bindHover(root, rowsNow);
  return () => {
    for (const off of offs) off();
    root.removeEventListener('scroll', onScroll, true);
    window.removeEventListener('resize', onResize);
    pan?.stop();
    pan = null;
    forgetLight();
  };
}

export function afterDag(root, rowsNow) {
  pan?.sync();
  shades(root);
  const view = viewOf(root);
  if (view) relight(view, rowsNow());
}
