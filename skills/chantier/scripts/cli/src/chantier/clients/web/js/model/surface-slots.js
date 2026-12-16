// The surface's slots on a batch: the figure beside the project's own slots, and the sentence the
// server gives for a slot held back or idle. The sentence is shown as it comes (the CLI words it,
// the board has no words of its own); only the labels here go through `t()`.
//   surfaceFigure(batch) is "Surface 5 of 6", "5 running, limit 3" above the limit, or '' with no limit.
//   reasonOf(batch) is the server's sentence, or ''.

import { t } from './words.js';

export function surfaceFigure(batch) {
  const s = batch.slots?.surface;
  if (!s) return '';
  return s.above
    ? t('surface.above', { running: s.running, limit: s.limit })
    : t('surface.of', { running: s.running, limit: s.limit });
}

export const reasonOf = (batch) => batch.slots?.reason ?? '';
