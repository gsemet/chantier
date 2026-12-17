# The archive in the PR: rare cases, and evidence uploads

What the archive holds is on the `archive rule:` line under the `archive:` fact of `take`, `handoff` and your brief; `ship`'s `archive missing` line points to it. The rare cases:

- The retained prototype (a mock is one) goes in as `prototypes/NN-<idea>/`, or zipped as `prototypes/NN-<idea>.zip` above 1 MB (up to 10 MB); follow a decision in `02-answers.md` on a very big folder. No other version, no `experiments/`; none retained: nothing from `prototypes/`. Above 10 MB with no recorded decision: out of the archive, a `note`, Known gaps "retained prototype not in the archive: too big, no decision recorded"; the same gap names a folder that grew very big.
- The project ignores `.agents/changes/`: `note` it, hand back the PR as it is (no `git add -f`).
- Each image you add to the archive or attach to the PR (the two cases below included) passes the look first (`help pr-images`).
- A taken-back note `evidence: <path>` is an image to attach: drop its Known gaps bullet, attach it, one short `verifier` (`--pass image`) on it alone (images attached together share it), hand back ready. An image linked into a commit of the branch is no upload; one found after a move (`ship`'s `off: pr-body.md line <n> shows an image from …`) is attached by you with the forge's CLI, from `work/` or `git show <old>:<path>`, before the PR turns ready; recaptured only if a Verifier is due anyway.
- A Driver never opens an image file; it attaches those the Verifier or the Demo explorer names, by path and caption. The release driver reads the images it produced.
