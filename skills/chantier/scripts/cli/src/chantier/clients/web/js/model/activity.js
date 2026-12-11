// The lines of the Recent activity card (`views/activity.js`), as `chantier live`'s Flow makes them:
// one per record event of the open batch or journal line, oldest first here. Pure: no page, no
// store, no transport. A line keeps its event, so the view words it in the page's language.
import { prNumber } from '../core/format.js';

export const FLOW = 2000; // lines kept, those waiting included

const DETAILS = ['result', 'round', 'order_kind', 'reason', 'note'];
// What `eventLine` already says of a kind, so the card does not say it twice.
const SAID = { gate: ['result'], verdict: ['result'], handback: ['result'], round: ['round'] };
const ENDS = ['merged', 'accept']; // the orders `eventLine` words without their note
const UNESCAPED = { amp: '&', lt: '<', gt: '>', quot: '"', '#39': "'" };

export const recordLine = (project, event) => ({
  t: event.t ?? '',
  project,
  who: String(event.actor ?? ''),
  cr: String(event.cr ?? ''),
  event,
});

export const journalLine = (project, entry) => ({
  t: entry.t ?? '',
  project,
  who: String(entry.source ?? ''),
  cr: String(entry.cr ?? ''),
  said: String(entry.text || entry.type || ''),
});

function saidOf(event) {
  if (event.kind !== 'order') return SAID[event.kind] ?? [];
  return ENDS.includes(event.order_kind) ? ['order_kind'] : ['order_kind', 'note'];
}

// What an event holds beyond the words of `eventLine`.
export function details(event) {
  const said = saidOf(event);
  const found = DETAILS.filter((k) => (event[k] ?? '') !== '' && !said.includes(k)).map((k) =>
    k === 'round' ? `r${event[k]}` : String(event[k]),
  );
  if (event.pr && event.kind !== 'ship') found.push(prNumber(event.pr));
  return found;
}

// The record events after the last one already shown (the whole object matched); all of them when
// none was shown yet.
export function newRecords(before, events) {
  if (!before) return events;
  const shown = before.map((e) => JSON.stringify(e));
  const now = events.map((e) => JSON.stringify(e));
  const at = now.lastIndexOf(shown.at(-1));
  if (at >= 0) return events.slice(at + 1);
  return events.filter((_, i) => !shown.includes(now[i]));
}

// The journal lines after the last seq seen, and the last seq seen with them (`rev` is the
// server's cursor, also when it sends no line).
export const after = (entries, seen) => entries.filter((e) => seen === null || e.seq > seen);

export const lastSeq = (entries, rev, seen) =>
  Math.max(seen ?? 0, Number(rev) || 0, ...entries.map((e) => Number(e.seq) || 0));

const at = (line) => Date.parse(line.t) || 0;

// By time; lines of one time keep their order.
export const merged = (lines, added) => [...lines, ...added].sort((a, b) => at(a) - at(b));

// At most `FLOW` lines in all, those waiting included, the oldest dropped first.
export function capped(lines, waiting) {
  const unseen = waiting.slice(-FLOW);
  const room = FLOW - unseen.length;
  return { lines: lines.slice(Math.max(0, lines.length - room)), unseen };
}

// The plain text of a markup made by `html`: what the filter reads.
export const plain = (markup) =>
  String(markup)
    .replace(/<[^>]*>/g, '')
    .replace(/&(amp|lt|gt|quot|#39);/g, (_, name) => UNESCAPED[name]);

// Whether the text, in any case, is in one of the line's texts; an empty text shows all.
export const holds = (texts, text) =>
  !text || texts.some((x) => x.toLowerCase().includes(text.toLowerCase()));

const two = (n) => String(n).padStart(2, '0');

// "14:05:09" in local time, with "06-17 " before it when it is not of the day of `now`.
export function stamp(iso, now) {
  const when = new Date(iso);
  if (Number.isNaN(when.getTime())) return '—';
  const time = `${two(when.getHours())}:${two(when.getMinutes())}:${two(when.getSeconds())}`;
  if (when.toDateString() === new Date(now ?? Date.now()).toDateString()) return time;
  return `${two(when.getMonth() + 1)}-${two(when.getDate())} ${time}`;
}
