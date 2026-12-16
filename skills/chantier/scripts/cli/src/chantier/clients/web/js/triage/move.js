// Moving post-its: to a column or a row of Triage. A post-it already in the target column writes
// nothing (there is no rank inside a row); a marked CR dropped on its own column is sent (the server
// clears the mark), and one dropped on "Current batch" again writes nothing (`dropWrites`).
import { moveItems } from '../api/backlog.js';
import { snapshot } from '../core/store.js';
import { dropWrites } from '../model/triage.js';
import { run } from './actions.js';

// Move the slugs whose drop on `to` writes something; null when none is left to move.
export function moveTo(slugs, to) {
  const { project, data } = snapshot();
  const here = slugs.filter((s) => dropWrites(data?.backlog, s, to));
  return here.length ? run(here, () => moveItems(project, here, to)) : null;
}
