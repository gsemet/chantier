// What the Timeline, the Gantt and the time cards draw: ONE description of the batch, built here, so
// the three views never read the batch themselves. Pure (the words come from `words.js`).
//   liveDraw(state)           the running batch, as the views drew it before: its CRs, its `timeline`,
//                             the server's instant as the end.
//   closedDraw(record, times) a closed batch, from its record and the `batch.times` answer: each CR is
//                             drawn from the first source it has (`record`, `archive`, `record_dates`,
//                             `none`), and the lines above the view say which and what is missing.
// A description holds:
//   closed      false for a live batch
//   rows        the CRs, each with `times` ({ started_at, ended_at, state_at, segments, rounds,
//               verifier_at, verdict, verdict_at }), as the live batch's rows have them
//   ganttRows   the Gantt's rows: `rows`, with the batch's own bar first when no CR is placed in time
//   items       closed only: a CR's `item` by its id (see `itemOf`)
//   lanes       the Timeline's lanes ({ unit, runs, ended } and, for an old bar, `span`)
//   pauses, slots   the live Timeline's, else empty and null
//   origin      the earliest instant of the Gantt's axis, or null
//   end         the end instant of the scale: the server's now, or a closed batch's `closed`
//   notes       closed only: the lines above the views, { all, timeline }
//   drawable    closed only: whether the Timeline and the Gantt have anything to place in time
import {
  fromArchive,
  fromDates,
  fromRecord,
  good,
  ms,
  NO_TIMES,
  startedOf,
} from './batch-sources.js';
import { recordRows } from './history.js';
import { t } from './words.js';

const ISO = /^\d{4}-\d\d-\d\dT/;

// ----- the live batch -----

export function liveDraw(state) {
  const batch = state.data.batch;
  const tl = batch.timeline;
  return {
    closed: false,
    rows: batch.crs,
    ganttRows: batch.crs,
    items: null,
    lanes: tl?.lanes ?? null,
    pauses: tl?.pauses ?? [],
    slots: tl?.slots ?? null,
    origin: batch.created ?? state.data.events?.[0]?.t ?? null,
    end: state.now,
    notes: null,
    drawable: true,
  };
}

// ----- a closed batch -----

// One CR of a closed batch: its row (the graph's, with `times`) and how it is drawn.
// The source a CR's times come from: the first it has.
function foundOf(e, ended, shipped, end) {
  if (e?.source === 'record') return fromRecord(e, ended, end);
  if (e?.source === 'archive' && e.steps?.length) return fromArchive(e, ended);
  if (shipped || ended) return fromDates(shipped, ended);
  return { source: 'none', draw: 'none', start: null, end: null, marks: [], times: NO_TIMES };
}

function itemOf(row, c, e, end) {
  const ended = good(e?.ended ?? c.ended);
  const shipped = good(e?.shipped ?? c.shipped);
  let found = foundOf(e, ended, shipped, end);
  const old = found.source === 'record_dates' || found.source === 'none';
  const unstarted = old && !startedOf(c);
  if (unstarted) found = { ...found, source: 'unstarted', draw: 'cross', start: null, end: null };
  const { times, ...rest } = found;
  const item = { cr: row.cr, file: e?.file ?? null, ...rest, started: !unstarted };
  const own = {
    started_at: item.start,
    ended_at: item.end,
    state_at: item.end ?? item.start,
    ...times,
  };
  return { ...item, row: { ...row, times: own } };
}

// The Timeline's lane of an item, or null (a CR that did not start has none).
function laneOf(item) {
  const { cr, draw, source } = item;
  if (source === 'unstarted') return null;
  if (source === 'record') {
    return item.draw === 'cross' ? null : { unit: cr, runs: item.runs, ended: item.end };
  }
  if (draw === 'none') return { unit: cr, runs: [], ended: null, none: true };
  const at = item.start ?? item.end;
  return {
    unit: cr,
    runs: [{ start: at, end: item.stop ?? at, result: null, steps: [] }],
    ended: item.end,
    span: {
      draw,
      key: item.spanKey ?? null,
      marks: item.marks,
      endNote: Boolean(item.endNote),
      startUnknown: Boolean(item.startUnknown),
    },
  };
}

const firstOf = (lane) => (lane.runs[0] ? ms(lane.runs[0].start) : Infinity);

// Every instant the answer and the record hold, to bound the scale.
function instants(rec, answer) {
  const out = [rec.opened, rec.closed, ...(rec.crs ?? []).flatMap((c) => [c.shipped, c.ended])];
  const walk = (v) => {
    if (typeof v === 'string') out.push(v);
    else if (Array.isArray(v)) v.forEach(walk);
    else if (v && typeof v === 'object') Object.values(v).forEach(walk);
  };
  walk(answer?.crs);
  return out.filter((v) => typeof v === 'string' && ISO.test(v) && good(v)).map(ms);
}

const iso = (n) => new Date(n).toISOString();

// Where the times come from (the source line): by what the batch holds.
function sourceNote(rec, items) {
  const has = (n) => items.some((i) => i.source === n);
  if (has('archive')) {
    const dates = items.filter((i) => i.source === 'record_dates').length;
    return [
      t('batch.note_archive'),
      dates ? t(dates === 1 ? 'batch.note_dates_one' : 'batch.note_dates_some', { n: dates }) : '',
    ];
  }
  if (has('record_dates')) return [t('batch.note_dates')];
  if (has('record')) return [];
  return [t(good(rec.opened) && good(rec.closed) ? 'batch.note_none_dated' : 'batch.note_none')];
}

// The files the old sources need: all or some missing (for a CR that started), some unreadable.
function fileNotes(answer, items) {
  const old = items.filter((i) => i.started && i.source !== 'record');
  const missing = old.filter((i) => i.file === 'missing').length;
  const lines = [];
  if (missing) {
    lines.push(
      missing === old.length
        ? t('batch.note_files_all')
        : t(missing === 1 ? 'batch.note_files_one' : 'batch.note_files_some', { n: missing }),
    );
  }
  if (answer?.unreadable) lines.push(t('batch.note_unreadable', { n: answer.unreadable }));
  return lines;
}

// The lines above the views (Part 3 and 4): the source of each CR's times and what is missing.
function notesOf(rec, answer, items) {
  const all = [...sourceNote(rec, items), ...fileNotes(answer, items)].filter(Boolean).join(' ');
  const record = items.some((i) => i.source === 'record');
  return { all, timeline: record ? [t('batch.note_record'), all].filter(Boolean).join(' ') : all };
}

// The batch's own bar, when no CR is placed in time but the record has the batch's two dates.
function wholeOf(rec) {
  const opened = good(rec.opened);
  const closed = good(rec.closed);
  if (!opened || !closed) return null;
  const row = {
    cr: rec.batch,
    title: t('batch.whole_title'),
    state: 'closed',
    whole: true,
    after: [],
    order: -1,
    times: {
      ...NO_TIMES,
      started_at: opened,
      ended_at: closed,
      state_at: closed,
      segments: [{ state: 'span', from: opened, to: closed, span: 'batch.span_dates' }],
    },
  };
  const lane = {
    unit: rec.batch,
    runs: [{ start: opened, end: closed, result: null, steps: [] }],
    ended: closed,
    whole: true,
    span: { draw: 'bar', key: 'batch.span_dates', marks: [], endNote: false, startUnknown: false },
  };
  return { row, lane };
}

export function closedDraw(rec, answer) {
  const every = instants(rec, answer);
  const end = good(rec.closed) ?? (every.length ? iso(Math.max(...every)) : null);
  const crs = new Map((rec.crs ?? []).map((c) => [c.cr, c]));
  const found = new Map((answer?.crs ?? []).map((e) => [e.cr, e]));
  const list = recordRows(rec).map((row) =>
    itemOf(row, crs.get(row.cr) ?? {}, found.get(row.cr), end),
  );
  const lanes = list.map(laneOf).filter(Boolean);
  const placed = list.some((i) => i.draw === 'bar' || i.draw === 'end');
  const whole = placed ? null : wholeOf(rec);
  if (whole) lanes.unshift(whole.lane);
  lanes.sort((a, b) => (firstOf(a) < firstOf(b) ? -1 : firstOf(a) > firstOf(b) ? 1 : 0));
  const rows = list.map((i) => i.row);
  return {
    closed: true,
    rows,
    ganttRows: whole ? [whole.row, ...rows] : rows,
    items: new Map([
      ...list.map((i) => [i.cr, i]),
      ...(whole ? [[rec.batch, wholeItem(whole)]] : []),
    ]),
    lanes,
    pauses: [],
    slots: null,
    origin: every.length ? iso(Math.min(...every)) : null,
    end,
    notes: notesOf(rec, answer, list),
    drawable: placed || Boolean(whole),
  };
}

const wholeItem = ({ row }) => ({
  cr: row.cr,
  source: 'batch',
  draw: 'bar',
  start: row.times.started_at,
  end: row.times.ended_at,
  stop: row.times.ended_at,
  marks: [],
  spanKey: 'batch.span_dates',
  started: true,
  row,
});
