# Verifier: the PR description and its Review box

The description, as posted on the forge, is a claim. `NOT VERIFIED` when:
- it does not render (line breaks, sections, the fold, images that resolve), or an image fails the look (`help pr-images`);
- it differs from the diff at the pushed head: a claimed change missing, a delivered one unmentioned;
- a proof names no SHA: the head, or `carried from <sha7>` with its reason (after a clean rebase);
- a claim stated as fact has no proof in `verify.md`, the gates or the evidence (the Driver marks it `UNVERIFIED` or narrows it);
- a `STALE` mark is left;
- Known gaps lacks a bullet for an `**UNVERIFIED:**` claim, a pair `before-after.md` says was not captured, or a failed claim accepted rather than fixed, or says "None" while one exists;
- a role name is the doer of the work outside Internal references (a product term of a change to that role is not: [pr-template](../pr-template.md), "The rules": the bullet on internal references and the one after it);
- the Review box (`Review: approved at <sha7>`) has no Driver's note of an approved pass at its SHA (`$CHANTIER log <cr>`, complete: the reviewed `head`, the round's `committed as <sha>`, the move's head, or the sha7 of `carried from`). The box proves a review happened, not the code.

Given only the description, check only it. A `NOT VERIFIED` description cancels an earlier `VERIFIED` at that head until a later pass says `VERIFIED`.
