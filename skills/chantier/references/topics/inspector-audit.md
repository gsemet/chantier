# Inspector: the audit of a CR's round

- `pr-body.md`: on a CR's round, read `<work folder>/pr-body.md` with the diff; audit it against the project's PR template and rules, else [pr-template.md](../pr-template.md)'s audit list, and, for a grilled CR, `02-answers.md` (the work folder's parent) for Human decisions. A missing file is `blocking`; a failed item is `blocking` only as the card's "Blocking:" line (or the project's rule) says, any other is `minor`: `pr-body.md: <section>: <fault>; <words to change>`.
- Matrix: a host and default matrix the specification or your prompt names ([concepts](../concepts.md), "Words") needs, per cell, a test or check in the diff running its real flow; none, or one on a record or configuration built by hand: `blocking`.
- Carry: given a move (`<old head>..<new head>`, its kind), review only what it changed in the CR's patch: `git range-diff <old base>..<old head> <new base>..<new head>` for a rebase or restack, the diff for a resolved conflict.
