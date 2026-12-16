// The planning sync panel's events: open and close it, and the one action, Sync now. The board's server
// runs the planning sync; this only asks it for a cycle, and shows the answer.
import { post } from '../core/api.js';
import { delegate } from '../core/dom.js';
import { snapshot, update } from '../core/store.js';
import { t } from '../model/words.js';
import { tickPlanSync } from './plansync-tick.js';

const setUi = (patch) => update({ plansync: { ...snapshot().plansync, ...patch } });

// The words for a refusal (409): the server's line; a network failure has our own.
const failure = ({ data }) => data?.error ?? t('plansync.err.network');

async function run() {
  setUi({ busy: true, error: '' });
  try {
    const answer = await post('plansync.sync', {});
    const shown = answer.data?.plansync;
    update({
      ...(shown ? { board: { ...snapshot().board, plansync: shown } } : {}),
      plansync: { ...snapshot().plansync, busy: false, error: answer.ok ? '' : failure(answer) },
    });
  } catch {
    setUi({ busy: false, error: t('plansync.err.network') });
  }
}

export function bindPlanSync(body) {
  delegate(body, 'click', '[data-plansync="toggle"]', () =>
    setUi({ open: !snapshot().plansync.open, error: '' }),
  );
  delegate(body, 'click', '[data-plansync-sync]', () => run());
  // in the capture phase: a click that redraws the panel must be judged on the element it hit
  document.addEventListener(
    'click',
    (event) => {
      if (snapshot().plansync.open && !event.target.closest('.aswrap')) setUi({ open: false });
    },
    true,
  );
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && snapshot().plansync.open) setUi({ open: false });
  });
  tickPlanSync();
}
