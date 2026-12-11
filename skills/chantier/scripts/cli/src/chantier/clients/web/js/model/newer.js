// A board that met data written by a newer chantier is read-only until it is restarted: its write
// controls are drawn disabled (the server refuses their writes whatever the page does).
export const frozen = (state) => Boolean(state.board?.newer);
