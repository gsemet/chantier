# Findings ready: the user's acceptance

A CR handed back with `--no-pr` reads `findings ready` (🔵), with `NOT VERIFIED` or `no verdict` when that is so: never "ready to merge", and no place in a stack or a series.
- The ask (`judge <cr> --epoch <n>`, in a stack batch too) carries the findings and where they are in the CR's folder, the verdict, and each warning the hand-back recorded: the commits of its own, a CR above that holds them (its PR would deliver them: check that is wanted, else rebase it without them), a recorded PR (chantier never reads or closes it). The user sees all of it before the acceptance; a warning refuses nothing, the user decides.
- The user's word is the Chief of Staff's `order accept <cr> --note "<the user's words>"` (no `--epoch`); it prints the verdict and warnings again, and the CR ends done (☑️) in `4-batch/3-done/` with `delivery.md`; `close` archives it. Not satisfied: `take <cr> --note "<why>"`, or the user's `order drop`.
- At the batch's end a done CR's worktree and branch go with the merged CRs', but stay, on a `kept:` line, when it has commits of its own or its head moved after the hand-back.
- Findings: after `order accept` or a `triage --done` of a folder holding findings, the Chief of Staff lists them to the user and files those kept with `file`, one item each, naming the CR (its number, else its slug) and the file inside its folder (`experiments/04-program.md`), never an archive path.
- A pruning CR (`kind: pruning`): after `order accept` or `order merged`, the Chief of Staff lists the findings of its `04-pruning-report.md` to the user and files those kept with `file`, one item each, naming the CR and the report.
- No session closes a PR or deletes a branch on its own: say what the CLI named, and leave it to the user.
