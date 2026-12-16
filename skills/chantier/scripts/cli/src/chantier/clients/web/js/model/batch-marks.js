// The marks of a closed batch's bars (the dated steps of an archived CR): their words, and their
// grouping by closeness. Pure (the words come from `words.js`).
import { hhmm, shortDate } from '../core/format.js';
import { t } from './words.js';

export const MARK_GAP = 12; // two marks closer than this many pixels are one

const ms = (iso) => Date.parse(iso);

export const stampOf = (iso) => `${shortDate(iso)} ${hhmm(iso)}`;
const stamp = stampOf;

const STEP_KEYS = {
  Verdict: 'batch.step_verdict',
  'Long gate': 'batch.step_long_gate',
  'Handed back': 'batch.step_handed_back',
  Merged: 'batch.step_merged',
  Blocked: 'batch.step_blocked',
  Carried: 'batch.step_carried',
  Accepted: 'batch.step_accepted',
};

// A step's name as the board words it. The first `Shipped` is the PR's opening, each later one a push.
function labelOf(name, nth) {
  if (name === 'Shipped') return t(nth === 0 ? 'batch.step_pr_opened' : 'batch.step_new_push');
  const round = /^Round (\d+)$/.exec(name);
  if (round) return t('batch.step_round', { n: round[1] });
  return STEP_KEYS[name] ? t(STEP_KEYS[name]) : name;
}

// The marks of a bar: one per dated step, but the `Merged` that is the CR's end (the end mark stands
// for it). A step dated after the end is flagged.
export function marksOf(steps, end) {
  let ships = 0;
  const out = [];
  for (const s of steps) {
    if (s.name === 'Merged' && end && ms(s.at) === ms(end)) continue;
    const nth = s.name === 'Shipped' ? ships++ : -1;
    out.push({
      at: s.at,
      label: labelOf(s.name, nth),
      result: s.result ?? null,
      after: Boolean(end) && ms(s.at) > ms(end),
    });
  }
  return out;
}

// The marks of a bar gathered by closeness: `xOf(iso)` places one, two closer than `gap` pixels are
// one group `{ x, items }` (at the first one's place), in time order.
export function groupMarks(marks, xOf, gap = MARK_GAP) {
  const out = [];
  for (const m of [...marks].sort((a, b) => ms(a.at) - ms(b.at))) {
    const x = xOf(m.at);
    const last = out.at(-1);
    if (last && x - last.x < gap) last.items.push(m);
    else out.push({ x, items: [m] });
  }
  return out;
}

// What a group of marks says: a head and one line per step (its name, its result, its time, and "after
// the CR's end" when it is dated past it).
export function markWords(group) {
  const lines = group.items.map(
    (m) =>
      `${m.label}${m.result ? ` · ${m.result}` : ''} · ${stamp(m.at)}${m.after ? ` · ${t('batch.mark_after')}` : ''}`,
  );
  const head =
    group.items.length > 1 ? t('batch.mark_many', { n: group.items.length }) : group.items[0].label;
  return { head, lines };
}
