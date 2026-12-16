// The project records the Batches page holds, one per column, with the live spend laid over. The CR
// panel opened from a column reads its project's record here, as the shown project's record is the
// store's `data` everywhere else.
const records = new Map(); // project id -> the `project` topic's value, through `withLive`

export const recordOf = (project) => records.get(project) ?? null;

export const keepRecord = (project, data) => records.set(project, data);

export const dropRecord = (project) => records.delete(project);

export const dropRecords = () => records.clear();
