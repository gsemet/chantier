// The Gantt's time axis (`views/batch-gantt.js`): its scale, from the batch's start to the server's
// instant (a closed batch's close), and its ticks.
import { hhmm, shortDate } from '../core/format.js';

const MINUTE = 60000;
const DAY = 24 * 3600000;
const LABEL_PX = 56; // the room an axis label needs

// The axis: from the batch's start (its `created`, else its first event; never after a CR's start)
// to the server's instant, a closed batch's close. `pct(iso)` is an instant's place on it, in [0, 100].
// With no instant at all (a closed batch with no date) it is a minute from now, with no tick.
export function scaleOf(draw) {
  const known = (iso) => (iso && !Number.isNaN(Date.parse(iso)) ? Date.parse(iso) : null);
  const now = known(draw.end) ?? Date.now();
  const starts = [draw.origin, ...draw.rows.map((c) => c.times.started_at)];
  const start = Math.min(now, ...starts.map(known).filter((v) => v !== null));
  const span = Math.max(now - start, MINUTE);
  const pct = (iso) => Math.min(100, Math.max(0, ((Date.parse(iso) - start) / span) * 100));
  return { start, now, pct, dated: draw.origin !== null && known(draw.end) !== null };
}

// The whole hours of the axis (whole days when it spans more than 48 h), labelled in local time;
// only every few of them when the area is narrow.
export function ticksOf({ start, now, pct, dated }, width) {
  if (!dated) return [];
  const days = now - start > 2 * DAY;
  const at = new Date(start);
  at.setMinutes(0, 0, 0);
  if (days) at.setHours(0);
  const all = [];
  for (;;) {
    if (days) at.setDate(at.getDate() + 1);
    else at.setHours(at.getHours() + 1);
    if (at.getTime() > now) break;
    all.push(at.getTime());
  }
  const every = Math.max(1, Math.ceil(all.length / Math.max(1, Math.floor(width / LABEL_PX))));
  return all.map((ms, i) => ({
    x: pct(new Date(ms).toISOString()),
    label: i % every ? '' : (days ? shortDate : hhmm)(new Date(ms).toISOString()),
  }));
}
