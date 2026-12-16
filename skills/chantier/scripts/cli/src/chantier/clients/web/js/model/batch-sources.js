// What each source of a closed batch gives of one CR (Part 2 and 4 of CR-649): `record` (its runs),
// `archive` (its STATUS.json steps), `record_dates` (the PR's opening and the end). Each is
// `{ source, draw, start, end, stop, marks, times, ... }`: `draw` says how the Gantt shows it (`bar`,
// `end` mark alone, `none`, or the `cross` of a CR that did not start). Pure.
import { marksOf } from './batch-marks.js';

export const ms = (iso) => Date.parse(iso);
export const good = (iso) => (typeof iso === 'string' && !Number.isNaN(ms(iso)) ? iso : null);

// A CR that started: a round, a cost (priced or not) or a PR is recorded for it (Q13).
export const startedOf = (c) =>
  (c.rounds ?? 0) > 0 ||
  c.cost_usd != null ||
  Object.keys(c.cost_unpriced ?? {}).length > 0 ||
  Boolean(c.pr);

// A run of the record, its steps given their ends (the next step's start, else the run's end) and
// its open end the batch's end.
function runOf(run, end) {
  const stop = run.end ?? end;
  const steps = run.steps ?? [];
  return {
    start: run.start,
    end: stop,
    result: run.result ?? null,
    steps: steps.map((s, i) => ({
      kind: s.kind,
      round: s.round ?? null,
      detail: null,
      start: s.start,
      end: steps[i + 1]?.start ?? stop,
    })),
  };
}

export const NO_TIMES = {
  segments: [],
  rounds: [],
  verifier_at: null,
  verdict: null,
  verdict_at: null,
};

// What each source gives of one CR: `draw` says how the Gantt shows it (`bar`, `end` mark alone,
// `none`, or the `cross` of a CR that did not start), `start`/`end`/`stop` the instants, `marks`,
// `spanKey` the word of the bar's tooltip, `times` the row's.
export function fromRecord(e, ended, end) {
  const times = e.times ?? {};
  const runs = (times.runs ?? []).map((r) => runOf(r, end));
  const start = runs[0]?.start ?? null;
  return {
    source: 'record',
    draw: runs.length ? 'bar' : 'cross',
    start,
    end: ended,
    stop: ended,
    marks: [],
    runs,
    times: {
      ...NO_TIMES,
      segments: (times.segments ?? []).map((s) => ({ ...s, to: s.to ?? end })),
      rounds: times.rounds ?? [],
      verifier_at: times.verifier_at ?? null,
      verdict: times.verdict ?? null,
      verdict_at: times.verdict_at ?? null,
    },
  };
}

export function fromArchive(e, ended) {
  const steps = e.steps ?? [];
  const first = steps[0].at;
  const last = steps.at(-1).at;
  const start = ended && ms(ended) < ms(first) ? ended : first;
  const stop = ended ?? last;
  const rounds = [];
  for (const s of steps) {
    const n = /^Round (\d+)$/.exec(s.name)?.[1];
    if (n && !rounds.some((r) => r.n === Number(n)))
      rounds.push({ n: Number(n), coder_at: s.at, inspector_at: null, missing: true });
  }
  const verdict = steps.findLast((s) => s.name === 'Verdict' && /VERIFIED/.test(s.result ?? ''));
  return {
    source: 'archive',
    draw: 'bar',
    start,
    end: ended,
    stop,
    marks: marksOf(steps, ended),
    spanKey: 'batch.span_first',
    endNote: !ended,
    times: {
      ...NO_TIMES,
      segments: [{ state: 'span', from: start, to: stop, span: 'batch.span_first' }],
      rounds,
      verdict: verdict?.result ?? null,
      verdict_at: verdict?.at ?? null,
    },
  };
}

export function fromDates(shipped, ended) {
  if (shipped && ended) {
    const start = ms(ended) < ms(shipped) ? ended : shipped;
    return {
      source: 'record_dates',
      draw: 'bar',
      start,
      end: ended,
      stop: ended,
      marks: [],
      spanKey: 'batch.span_pr',
      times: {
        ...NO_TIMES,
        segments: [{ state: 'span', from: start, to: ended, span: 'batch.span_pr' }],
      },
    };
  }
  if (ended) {
    return {
      source: 'record_dates',
      draw: 'end',
      start: null,
      end: ended,
      stop: ended,
      marks: [],
      startUnknown: true,
      times: NO_TIMES,
    };
  }
  return {
    source: 'record_dates',
    draw: 'bar',
    start: shipped,
    end: null,
    stop: shipped,
    marks: [],
    spanKey: 'batch.span_pr',
    endNote: true,
    times: {
      ...NO_TIMES,
      segments: [{ state: 'span', from: shipped, to: shipped, span: 'batch.span_pr' }],
    },
  };
}
