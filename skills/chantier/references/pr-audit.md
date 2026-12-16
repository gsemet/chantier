# PR audit

The audit of a CR's `pr-body.md`, run by the CR Driver before each post (the Verifier's one check follows); a project template or PR rules rank above it.

1. English, written for a reader outside the team.
2. No section missing that has something to say, and none empty or "None".
3. No internal reference or chantier role as the doer, outside Internal references.
4. With an `issue:` line: each ticket is there with the right closing verb.
5. Changes, Impacts and Deliverables match the diff: nothing claimed that is not done, nothing done left out; a structural change has a visual.
6. Blast radius has one grade, explained.
7. Autonomous decisions and Human decisions match the notes and `02-answers.md`: nothing dropped or invented.
8. Known gaps holds every unproven claim and every gap left on purpose.
9. Internal references is last, outside the fold.
10. No count of commits, files or lines; another figure comes from a command's output.

Blocking: a false or unproven claim, a delivered change or a gap left out, a decision invented or dropped, a missing ticket, the Review box checked with no recorded pass. The rest is a fix you name, never blocking. With a project template or PR rules, check its sections as it asks.
