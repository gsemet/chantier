// The two cost shares of a batch, as views for the receipt, the Costs page and Home. Pure, no
// DOM. The server computed them (`cost_receipt.shares`) and their trend (`cost_trend`); this only
// words them. A share is { pct, floor, cause }: `pct` null says it was not measured, `cause` why.
// A trend is { delta, since, floor } in points, or null (no previous batch, or not measured).

import { t } from './words.js';

export const SHARES = ['orchestration', 'chief'];

// The direction of a trend: 'up' a rise (red), 'down' a fall (green), 'same' no change.
const directionOf = (delta) => (delta > 0 ? 'up' : delta < 0 ? 'down' : 'same');

function trendView(trend) {
  if (!trend || trend.delta == null) return null;
  const dir = directionOf(trend.delta);
  const n = Math.abs(trend.delta);
  const key = dir === 'same' ? 'costs.share_trend_same' : `costs.share_trend_${dir}`;
  const title = trend.floor ? t('costs.share_trend_floor') : '';
  return { dir, text: t(key, { n, batch: trend.since }), title };
}

// The tooltip of a share: what it counts (orchestration only: S4) and, where it is not exact, why.
function titleOf(name, share, steering) {
  const what =
    name === 'orchestration'
      ? t(steering === 'direct' ? 'costs.share_tip_direct' : 'costs.share_tip_foreman')
      : '';
  return [what, share?.cause].filter(Boolean).join(' - ');
}

function shareView(name, share, trend, steering) {
  const label = t(`costs.share_${name}`);
  const title = titleOf(name, share, steering);
  if (share?.pct == null) {
    return { name, label, text: t('costs.share_unmeasured'), title, trend: null };
  }
  const key = share.floor ? 'costs.share_atleast' : 'costs.share_value';
  return { name, label, text: t(key, { n: share.pct }), title, trend: trendView(trend?.[name]) };
}

// The two views of a receipt with figures, or null for an older record whose receipt has none
// (`shares` absent: nothing to show, never a dash: the dash is for a receipt not computed yet).
export function sharesOf(receipt, trend, steering) {
  if (!receipt?.shares) return null;
  return SHARES.map((name) => shareView(name, receipt.shares[name], trend, steering));
}

// The same two as a dash with "not computed yet": a paused batch whose receipt is not computed.
export const pendingShares = () =>
  SHARES.map((name) => ({
    name,
    label: t(`costs.share_${name}`),
    text: '—',
    title: '',
    trend: null,
    pending: true,
  }));
