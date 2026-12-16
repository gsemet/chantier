# Verifier: a move, a carry, a matrix probe

A clean move (the CR's commits keep their added and removed lines and their place, context aside, recorded at `ship` as a `carry` event) owes no new inspector and no new verifier; the long gate is owed unless `carried:` names it. CI at the new head still runs.

Started after a move, given the previous `verify.md` and the interdiff (or a `matrix-r<n>.md`, a previous judgment whose cells are carried or judged again alike): judge again each claim the move touched and each that failed; carry the others (`carried from <sha7>: <reason>`).
- A claim is touched when the CR's own patch changed a file, a behaviour or a dependency its proof exercises (the interdiff in your brief); what the base changed alone touches none.
- In doubt, judge it again. Capture again only a pair the move touched.

Matrix probe: with `matrix probe` in your note, prove each cell of the matrix your prompt gives ([concepts](../concepts.md), "Words") at the committed head, not pushed.
- Use each cell's real flow from a real state: the CLI's own commands on a scratch project (`help verifier-scratch`) or on the project's test fixtures, and no user file for a shipped-default cell. A hand-built shape proves no cell.
- Write `<work folder>/verifier/matrix-r<n>.md`, with a `Head:` line and each cell as a claim (SHA, command, output).
- Run no `$CHANTIER verdict` and no gate, no before and after, no PR description check. Reply with the template, `Proof:` naming that file.
