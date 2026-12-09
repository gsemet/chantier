# The closing

Carry it out yourself, one note as each step ends (a fresh Driver resumes at the first step with no note):
1. Evidence in Deliverables and the Test plan boxes updated (SHAs as in the PR template; a claim the Verifier could not prove is `UNVERIFIED` or narrowed in `pr-body.md` first), the pre-post audit, the `Wording:` lines of the full pass applied, the post (`gh pr edit --body-file`): `closing: body posted at <sha7>`.
2. A short `verifier` pass on the posted description alone (`VERIFIED` with `Wording:` lines: apply them, post again and go on, no new pass; `NOT VERIFIED` is fixed in the description, those lines included, then a new short `verifier` start, never a message to the one that replied): `closing: description pass VERIFIED at <sha7>`.
3. The PR ready when its base is the default branch, `closing: PR ready` (a PR that stays draft: `closing: PR kept draft on <base>`), then `ship <cr> <link>`.
4. `handback ready <pr link>` with the gaps the body's Known gaps hold.

The one note after `VERIFIED` (unless the log holds a `closing: VERIFIED at` note): `closing: VERIFIED at <sha7>; PR <link>; base <branch>; pr-body.md posted at <sha7 or not yet>; evidence: <files verify.md names>; UNVERIFIED: <claims or none>; next: <the steps>`. A matrix probe's `VERIFIED` and a verdict carried by `ship` need none.

Past the maximum (the last `context:` line ends `; maximum reached`), or when the host asks: `handback <cr> blocked context: closing: <last step done>; next: <what is left>`, and end; a fresh Driver starts with `resume: closing`.

The last edit of the PR body comes before the description pass; any later edit runs the pass again before the PR turns ready, never in the same command, except, after a carried verdict, the edit that only changes SHA marks to `at <head7> (carried from <sha7>)`, and the edit that only applies the `Wording:` lines of that pass.
