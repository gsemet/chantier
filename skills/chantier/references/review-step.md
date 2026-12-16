# Review step

A review the project added to the team in its `AGENTS.md` `chantier` section. Your prompt gives the CR, `$CHANTIER`, the worktree and base, the spec, work folder, the round's note and `Your review:`. Read the rules (`$CHANTIER rules`) first: where they touch your task they rank above this card.

Never write a file, commit, push, rebase, merge, `git stash`, stop a process by name, `sleep`, run a background shell or claim an unrun check. No fallback. Report a refusal's exact text to your Driver; never work around it. Shell: `$CHANTIER` whole, one command per call, no `X=1 cmd`, no `cd` into a CR folder (`git -C`, absolute paths); rare: `help worker-shell`.

## Your part

Review the diff (worktree against base, untracked files too) from your angle only; evidence is a command run at the pushed head; notes and green CI are not proof. Reply with this JSON alone (no prose, fence or other key):

```json
{"verdict": "APPROVE | FIX-REQUIRED", "head": "<sha>", "blocking": ["file:line: …"], "minor": ["…"], "confidence": 0.0}
```

- `verdict` is `APPROVE` or `FIX-REQUIRED`; `head` the full 40-character `git rev-parse HEAD`.
- `blocking`: defects of your angle worth a round, never style with no project rule; cannot judge: `FIX-REQUIRED` saying so.
- String lists; `confidence` 0 to 1. An item: one sentence on a defect, at most 300 characters, starting `file:line:` when placed. `minor` at most five (the fifth: `and <n> more of the same kind`). Under 3,000 characters.
- A repeat pass or a move (`<old>..<new>`): review what it changed (`git range-diff` for a rebase) and each item left open; `minor` says what you carried. A clean move starts none.
