// The long gate's words, from the row's `gate` object: the words `chantier status` uses. Pure.
import { prNumber, safeUrl } from '../core/format.js';
import { t } from './words.js';

function waivedWords(g) {
  const by = g.validated_by;
  if (by) {
    const number = prNumber(by.pr);
    return t('gate.waived_by', { target: number ? `${by.cr} (${number})` : by.cr });
  }
  return g.follow_up ? t('gate.waived_follow', { folder: g.follow_up }) : t('gate.waived');
}

// A carried pass, with what it came across and whether the run is owed over it.
function carriedWords(g) {
  const crs = g.owed_across ?? [];
  const unread = g.across_unread ? t('gate.across_unread') : '';
  const what = crs.length ? t('gate.across', { crs: crs.join(', ') }) : unread;
  if (!what) return t('gate.carried', { head: g.head });
  return t(g.owes_run ? 'gate.carried_owed' : 'gate.carried_across', { head: g.head, what });
}

// Empty for a CR with no gate to say (none, and no stack to validate).
export function gateWords(c) {
  const g = c.gate;
  if (!g) return '';
  const own = {
    queued: t('gate.queued'),
    running: t('gate.running'),
    passed: t('gate.passed', { head: g.head }),
    carried: carriedWords(g),
    failed: t('gate.failed', { head: g.head }),
    exempt: t('gate.exempt', { rule: g.waiver }),
    waived: waivedWords(g),
  }[g.state];
  const validates = g.validates?.length ? t('gate.validates', { crs: g.validates.join(', ') }) : '';
  return [own, validates].filter(Boolean).join('; ');
}

// The PR of the CR whose gate validates a covered CR, when it has a web address.
export const gateLink = (c) => safeUrl(c.gate?.validated_by?.pr);
