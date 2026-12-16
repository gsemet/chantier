// The Batch Timeline's geometry, with no markup and no words: the time scale (12px a minute at zoom
// 1, a recorded pause over 30 minutes folded), the ticks (quarter hours, thinned when they would
// overlap), the blocks of a run (very short
// steps gathered), the groups of agents that run together. Times are milliseconds here; the batch's
// `timeline` carries ISO instants.

export const MINUTE = 60000;
export const PX_PER_MIN = 12;
export const PAD = 28; // the room before the first start
export const AIR = 44; // the room after the "now" line
export const FOLD_W = 150; // the width of a folded pause
export const FOLD_OVER = 30 * MINUTE; // a pause longer than this is folded
export const TINY = 14; // a closed step narrower than this is not drawn at its own width
export const PIP = 8; // a lone tiny step's block
export const PIP_MANY = 16; // the block of several tiny steps in a row
const QUARTER = 15 * MINUTE;
const TICK_PX = 64; // the room a tick's label needs
const TICK_MIN = [15, 30, 60, 120, 180, 360, 720, 1440]; // the minutes between two ticks

const ms = (iso) => Date.parse(iso);

const COLORS = 6; // the lane colours cycle through six pairs

// The class of a lane's colour pair, by its place among the batch's lanes: the Timeline's lanes and
// the Gantt's bars read it, so a CR has one colour on both.
export const laneClass = (index) => `l${(index % COLORS) + 1}`;

// A lane that has no step: the stack driver's and a QA driver's.
export const isAgentLane = (unit) => unit === 'stack' || /^O-\d+$/.test(unit);

// The recorded pauses within [start, now], each folded when it ran over `FOLD_OVER`.
function bandsOf(pauses, start, now) {
  return (pauses ?? [])
    .map((p) => ({
      from: p.from,
      to: p.to,
      a: Math.max(ms(p.from), start),
      b: Math.min(p.to ? ms(p.to) : now, now),
    }))
    .filter((band) => band.b > band.a)
    .map((band) => ({ ...band, fold: band.b - band.a > FOLD_OVER }));
}

// The scale of a batch's lanes and pauses up to the server's instant, at a zoom (1 is PX_PER_MIN;
// only time stretches); `null` with no start. `x` places an instant, `at` finds the instant of a
// place (`closed`: the batch's end, not "now"), `fit(room)` is the zoom at which the whole batch is `room` pixels wide.
export function scaleOf(lanes, pauses, nowIso, zoom = 1, closed = false) {
  const starts = lanes.flatMap((lane) => lane.runs.map((run) => ms(run.start)));
  if (!starts.length) return null;
  const start = Math.min(...starts);
  const now = Math.max(ms(nowIso) || start, start);
  const bands = bandsOf(pauses, start, now);
  const folds = bands.filter((band) => band.fold);
  const k = (PX_PER_MIN * zoom) / MINUTE;
  const x = (instant) => {
    const at = Math.min(Math.max(instant, start), now);
    let px = PAD;
    let cur = start;
    for (const f of folds) {
      if (at <= f.a) break;
      px += (f.a - cur) * k;
      if (at < f.b) return px + (FOLD_W * (at - f.a)) / (f.b - f.a);
      px += FOLD_W;
      cur = f.b;
    }
    return px + (at - cur) * k;
  };
  const at = (px) => {
    let left = px - PAD;
    let cur = start;
    for (const f of folds) {
      const run = (f.a - cur) * k;
      if (left <= run) break;
      left -= run;
      if (left < FOLD_W) return f.a + ((f.b - f.a) * left) / FOLD_W;
      left -= FOLD_W;
      cur = f.b;
    }
    return Math.min(Math.max(cur + left / k, start), now);
  };
  const timed = folds.reduce((sum, f) => sum - (f.b - f.a), now - start);
  const fit = (room) =>
    ((room - PAD - AIR - folds.length * FOLD_W) * MINUTE) / (PX_PER_MIN * timed);
  const xNow = x(now);
  return {
    closed,
    start,
    now,
    bands,
    x,
    at,
    fit,
    pxPerMin: PX_PER_MIN * zoom,
    xNow,
    width: xNow + AIR,
  };
}

// The ticks: the round quarter hours of the local clock (fewer once their labels would overlap),
// the hours stronger; none inside a fold.
export function ticksOf(scale) {
  const every = TICK_MIN.find((min) => min * scale.pxPerMin >= TICK_PX) ?? TICK_MIN.at(-1);
  const out = [];
  for (let m = Math.ceil(scale.start / QUARTER) * QUARTER; m < scale.now; m += QUARTER) {
    const clock = new Date(m);
    if ((clock.getHours() * 60 + clock.getMinutes()) % every) continue;
    if (scale.bands.some((b) => b.fold && m > b.a && m < b.b)) continue;
    out.push({ at: m, x: scale.x(m), hour: clock.getMinutes() === 0 });
  }
  return out;
}

// The steps of a run, each with its start and end in milliseconds. A CR's run opens with the
// `driver` step (up to its first step); the stack driver's and a QA driver's run is one `run`.
export function stepsOf(unit, run, now) {
  const open = !run.end;
  const end = run.end ? ms(run.end) : now;
  const whole = { round: null, detail: null, start: ms(run.start), end, open };
  if (isAgentLane(unit)) return [{ ...whole, kind: 'run' }];
  const steps = run.steps ?? [];
  const first = steps[0] ? ms(steps[0].start) : end;
  return [
    { ...whole, kind: 'driver', end: first, open: open && !steps.length },
    ...steps.map((s, i) => ({
      kind: s.kind,
      round: s.round ?? null,
      detail: s.detail ?? null,
      start: ms(s.start),
      end: s.end ? ms(s.end) : end,
      open: open && i === steps.length - 1,
    })),
  ];
}

// The blocks of a run's steps. A closed step narrower than TINY is a `pip`: alone, a PIP block; in a
// row, one PIP_MANY block that counts them; the room comes from the neighbour (at most 16px).
export function blocksOf(steps, scale) {
  const out = [];
  for (const s of steps) {
    const small = !s.open && scale.x(s.end) - scale.x(s.start) < TINY;
    const last = out.at(-1);
    if (small && last?.pip) {
      last.steps.push(s);
      last.end = s.end;
    } else out.push({ pip: small, steps: [s], start: s.start, end: s.end, open: s.open });
  }
  for (const g of out) {
    g.x1 = scale.x(g.start);
    g.x2 = g.open ? scale.xNow : scale.x(g.end);
  }
  out.forEach((g, i) => {
    const min = g.steps.length > 1 ? PIP_MANY : PIP;
    if (!g.pip || g.x2 - g.x1 >= min) return;
    const [prev, next] = [out[i - 1], out[i + 1]];
    if (next) {
      g.x2 = g.x1 + min;
      next.x1 = g.x2;
    } else if (prev) {
      g.x1 = g.x2 - min;
      prev.x2 = g.x1;
    } else g.x2 = g.x1 + min;
  });
  return out;
}

// The starts and returns of every run, in time order (a start before a return at the same instant).
function edgesOf(lanes) {
  return lanes
    .flatMap((lane) => lane.runs)
    .flatMap((run) => [
      { at: ms(run.start), d: 1 },
      ...(run.end ? [{ at: ms(run.end), d: -1 }] : []),
    ])
    .sort((p, q) => p.at - q.at || q.d - p.d);
}

// The groups of agents running together: one opens when a run starts while none is running and
// closes when none is left. `started` and `returned` count runs, a second start of a lane counts again.
export function groupsOf(lanes) {
  const groups = [];
  let open = null;
  let live = 0;
  for (const e of edgesOf(lanes)) {
    live += e.d;
    if (e.d > 0 && !open) {
      open = { from: e.at, to: null, started: 0, returned: 0 };
      groups.push(open);
    }
    if (!open) continue;
    if (e.d > 0) open.started += 1;
    else open.returned += 1;
    if (!live) {
      open.to = e.at;
      open = null;
    }
  }
  return groups;
}
