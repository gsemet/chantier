# Verifier: the PR description and its Review box

The description, as posted on the forge, is a claim. `NOT VERIFIED` when:
- it does not render (line breaks, sections, the fold, images that resolve; an empty section left out is no fault);
- it differs from the diff at the pushed head: a claimed change missing, a delivered one unmentioned;
- a claim stated as fact has no proof in `verify.md`, the gates or the evidence, a checked box with no recorded proof, a `STALE` mark left, a proof the head moved past;
- a gap is left out (bullet or section missing): an `**UNVERIFIED:**` claim, a pair `before-after.md` says was not captured, a failed claim accepted rather than fixed;
- a decision is invented or dropped, or a ticket of an `issue:` line is missing;
- the Review box is checked, or its line says approved, with no Driver's note of an approved pass at its SHA (`$CHANTIER log <cr>`: the reviewed `head`, the round's `committed as <sha>`, the move's head, or the sha7 of `carried from`);
- an image fails the look (`help pr-images`), or a project rule refuses the PR for the fault.

Every other fault leaves the verdict: an internal reference outside Internal references (CR, batch, round, order, `.agents/changes/` path), a chantier role as the doer, an undefined term, a badly worded bullet; an unchecked box whose proof is recorded, a recorded proof with no SHA shown, a carried proof with no earlier SHA or reason; an empty or "None" section, a missing ticket verb. Write each in your proof file as `Wording: <section>: "<as posted>" -> "<replacement>"` (`title` for the title; empty left adds, empty right removes; a SHA comes from the record), and reply one more line `Wording: <count>, in <file>`.

Given only the description, check only it. A `NOT VERIFIED` description cancels an earlier `VERIFIED` at that head until a later pass says `VERIFIED`.
