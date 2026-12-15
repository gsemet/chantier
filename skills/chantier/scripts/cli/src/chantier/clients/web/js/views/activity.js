// The Recent activity card of the Notifications page: what happens in the current batch, newest
// first, live, as `chantier live`'s Flow shows it. The Home's block and feed, with more per line, a
// filter, and the new lines counted while the reader is scrolled down. It reads only.
//   render(state) returns the card's markup; mount(root) starts its feed and returns a cleanup.

import { $, delegate, html, whole } from '../core/dom.js';
import { ALL } from '../core/router.js';
import { snapshot, update } from '../core/store.js';
import { details, holds, plain, stamp } from '../model/activity.js';
import { eventLine } from '../model/events.js';
import { t, tn } from '../model/words.js';
import { hold, watchActivity } from './activity-feed.js';

const LIST = '[data-scroll="activity"]';
const NOTHING = { lines: [], unseen: [], watched: [], more: 0 };

// A line's event as words: a record event as the Home words it, then what the Home leaves out; a
// journal line as its sentence.
function wording(line) {
  if (!line.event) {
    const cr = line.cr ? html`<b>${whole(line.cr)}</b> ` : '';
    return { mark: '·', tone: '', body: html`${cr}${line.said}` };
  }
  const { mark, tone, body } = eventLine(line.event);
  const more = details(line.event);
  return { mark, tone, body: more.length ? html`${body} · ${more.join(' · ')}` : body };
}

const shows = (line, text) =>
  !text || holds([line.project, line.cr, line.who, plain(wording(line).body)], text);

function row(line, several, now) {
  const { mark, tone, body } = wording(line);
  const project = several ? html`<span class="act-project">${line.project}</span>` : '';
  return html`<li><span class="t">${stamp(line.t, now)}</span>${project}<span class="act-who" title="${line.who}">${line.who}</span><span class="act-event"><span class="ic ${tone}">${mark}</span><span class="act-text">${body}</span></span></li>`;
}

// What the empty list says: no line yet, or none the filter shows.
function emptyWord(box, noBatch) {
  if (box.lines.length) return t('activity.no_match');
  return t(noBatch ? 'activity.no_batch' : 'activity.none');
}

export function render(state) {
  const all = state.project === ALL;
  const batch = all ? null : (state.data?.batch?.id ?? null);
  const box = state.activity?.scope === state.project ? state.activity : NOTHING;
  const text = state.activityFilter;
  const several = all && box.watched.length > 1;
  const lines = box.lines.filter((line) => shows(line, text)).reverse();
  const waiting = box.unseen.filter((line) => shows(line, text)).length;
  const fresh = waiting
    ? html`<button type="button" class="btn small" data-activity-new data-key="activity-new">${tn('activity.new', waiting)}</button>`
    : '';
  const body = lines.length
    ? lines.map((line) => row(line, several, state.now))
    : html`<li class="none">${emptyWord(box, !all && !batch)}</li>`;
  const more = box.more ? html`<p class="inbox-note">${tn('activity.more', box.more)}</p>` : '';
  return html`<div class="home"><section class="block"><h2>${t('activity.heading')} <span class="sub">${batch ?? ''}</span></h2><div class="act-bar"><input type="search" data-activity-filter data-key="activity-filter" value="${text}" placeholder="${t('activity.filter_hint')}" aria-label="${t('activity.filter')}" />${fresh}</div><ul class="feed" data-scroll="activity">${body}</ul>${more}</section></div>`;
}

export function mount(root) {
  const scope = snapshot().project;
  // before the redraw, which would else put the list back where it was
  const toTop = () => {
    const list = $(LIST, root);
    if (list) list.scrollTop = 0;
  };
  // a new text shows the start of the list, with the lines that waited
  const narrow = (text) => {
    toTop();
    update({ activityFilter: text });
    hold(scope, false);
  };
  const offs = [
    delegate(root, 'input', '[data-activity-filter]', (event, el) => {
      if (!event.isComposing) narrow(el.value); // a redraw would break the composition
    }),
    delegate(root, 'compositionend', '[data-activity-filter]', (_, el) => narrow(el.value)),
    delegate(root, 'click', '[data-activity-new]', () => {
      toTop();
      hold(scope, false);
    }),
  ];
  const onScroll = (event) => {
    if (event.target.matches?.(LIST)) hold(scope, event.target.scrollTop > 1);
  };
  root.addEventListener('scroll', onScroll, true); // `scroll` does not bubble
  offs.push(watchActivity());
  return () => {
    for (const off of offs) off();
    root.removeEventListener('scroll', onScroll, true);
  };
}
