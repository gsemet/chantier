// The Timeline's lead: the steering session's lane head, its line (solid while a group of agents
// runs, dotted between two groups) and the count of each group. Not drawn on a closed batch.
import { html, vars } from '../core/dom.js';
import { steeringWord } from '../model/semantics.js';
import { AIR } from '../model/timeline.js';
import { t } from '../model/words.js';
import { tag } from '../ui/parts.js';
import { at, FORK, num, pos } from './batch-timeline-lanes.js';

// The count of a group of agents: `returned/started` while it runs, `n/n` once all returned.
function chipOf(g, x2) {
  const open = g.to == null;
  const text = `${open ? g.returned : g.started}/${g.started}`;
  const tip = open
    ? t('batch.tl_count_open', { r: g.returned, n: g.started, from: at(g.from) })
    : t('batch.tl_count_closed', { n: g.started, from: at(g.from), to: at(g.to) });
  const place = open ? vars({ '--r': `${AIR + 12}px` }) : pos(x2 + FORK);
  return html`<span class="tlc${open ? ' open' : ''}" data-vars="${place}" title="${tip}">${tag('', text)}</span>`;
}

// The lead's line: solid while a group runs, dotted between two groups; the count of each group.
export function lead(groups, scale, rail) {
  const line = (x1, x2, idle = '') =>
    html`<path class="rail${idle}" d="M${num(x1)},${rail} L${num(x2)},${rail}"></path>`;
  const rails = groups.flatMap((g, i) => {
    const x1 = scale.x(g.from) - FORK;
    const gapLine = i ? [line(scale.x(groups[i - 1].to) + FORK, x1, ' idle')] : [];
    return [...gapLine, line(x1, g.to == null ? scale.xNow : scale.x(g.to) + FORK)];
  });
  const chips = groups.map((g) => chipOf(g, g.to == null ? scale.xNow : scale.x(g.to) + FORK));
  return { rails, chips };
}

// The lead's head: a swatch and the steering session's name (collapsed, the swatch alone).
export function leadHead(batch, scale, first, slim) {
  const gap = vars({ '--w': `${num(Math.max(scale.x(first) - 4, 0))}px` });
  const name = batch.steering === 'direct' ? t('batch.tl_lead_chief') : steeringWord(batch);
  if (slim)
    return html`<div class="hrow"><i class="gap" data-vars="${gap}"></i><span class="lhead plain slim" data-head="tlh-lead" data-tip="${name}" data-key="tlh-lead"><i class="sw"></i></span></div>`;
  return html`<div class="hrow"><i class="gap" data-vars="${gap}"></i><span class="lhead plain" data-key="tlh-lead"><i class="sw"></i><span class="nm">${name}</span></span></div>`;
}
