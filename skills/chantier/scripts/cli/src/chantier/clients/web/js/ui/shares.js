// A share's trend as one small line, coloured by its direction (a rise red, a fall green, no
// change muted). Nothing when there is no trend: no previous batch, or a share not measured. A
// trend that rests on a floor says so in its tooltip.
import { html } from '../core/dom.js';

export function shareTrend(trend) {
  if (!trend) return '';
  return html`<small class="trend ${trend.dir}" title="${trend.title ?? ''}">${trend.text}</small>`;
}
