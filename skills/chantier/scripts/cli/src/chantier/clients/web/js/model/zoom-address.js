// The zoom of a Batch view in the address (`z=`, `core/router.js`): pure, so a probe can run it.
// Each view keeps its own unit: the Timeline's and the Gantt's factor, the Kanban's percentage, the
// Batch graph's column width in pixels. The address says a zoom only when it is not the view's own default.

// The number a `z=` says, or null for no number (a missing value, text, an empty value).
export function parseZoom(text) {
  if (typeof text !== 'string' || text.trim() === '') return null;
  const n = Number(text);
  return Number.isFinite(n) ? n : null;
}

// A zoom as a short decimal, or null when it is the default (nothing to write).
export function zoomText(value, standard) {
  const n = Math.round(value * 1000) / 1000;
  return n === standard ? null : String(n);
}

// A number brought inside a range.
export const within = (n, low, high) => Math.min(high, Math.max(low, n));

// The step of a list nearest to a number (the Batch graph's widths).
export const nearest = (steps, n) =>
  steps.reduce((best, step) => (Math.abs(step - n) < Math.abs(best - n) ? step : best));
