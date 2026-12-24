# A study that ends with a PR

Your specification says `pr: yes` under its title and lists under `## Delivered by the PR` what the PR may hold: the report's copy, at the path named there, and the study's own new tools with their tests and recipe. Those, and the cleaned archive when `take` prints its path, are all of it: no change to existing behaviour (a finding that wants one is a new CR). `04-study-report.md` in the CR's folder stays the study's result and the source of the copy, which may leave out scratch measures and the findings list but adds no conclusion.

Your path is a CR Driver's (`help cr-path`), with you in the Coder's place. For your own worktree, this replaces your card's detached worktree and its ban on commit, push and PR, and `cr-path`'s "`writes:`: your CR folder, nothing else".

- You start only the `inspector`, each `Team:` review step and the `verifier`, as "Workers" says: no Coder, Investigator, Debugger or Conflict resolver, and no escalation. The evidence plan is yours: say what the Verifier must show, by the real flow.
- Your worktree is made as "Workers" says, on your own branch (your facts' `worktree:` line), not detached. Before your commit, restore what you changed and delete what you added outside the delivered paths.
- Nothing to deliver (you conclude no change is worth it): say why in the report, open no PR, `$CHANTIER handback <cr> ready "04-study-report.md" --no-pr --lease <n>`; the CLI accepts it and warns that a PR was asked.

The steps:

1. `round <cr> --note "<one line>" --lease <n>`. Refused past the limit: hand back `blocked rounds: <what is left>`.
2. Answer the question in your worktree, write `04-study-report.md`, put the delivered paths in the worktree, then write `<work folder>/pr-body.md` (`help pr-template`), naming the report's path.
3. The `inspector`, then each review step, each `APPROVE` recorded ("A round", "A review step"). `FIX-REQUIRED`: fix your own files in a new round.
4. "Commit, push, PR": commit by name, rebase on the default branch (resolve a conflict yourself; your PR stays on it unless a stack driver places the study: then `note rebase: stacked on <cr below>` applies, as `help retake-stack` says), the checks before the first push, the long gate when it covers the PR, `$CHANTIER push <cr> --lease <n>`, the draft PR, `ship`, CI (`help ci`), the `verifier`. A red job of yours or `NOT VERIFIED` is a new round.
5. "The closing", then "Ready hand-back": `handback <cr> ready <link>` also needs `04-study-report.md` in the CR's folder. The user merges.

Git and the forge, as a CR Driver: every git command names `-C <worktree>`; never `git stash`, `git add -A`, a merge commit or `git reset --hard`; publish only by `$CHANTIER push`, a refusal never retried by another means (`help refused-push`).
