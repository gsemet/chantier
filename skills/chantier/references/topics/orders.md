# Orders

Orders are the user's word. `status` lists them until you mark each `order done`: `orders pending` holds those nothing has touched (a note, a QA, the drop of a live CR); another line holds those the CLI applied, which await only your `order done`. `pause` waits for both. Their effect on the state is applied; what needs your hands is yours: stop a Driver, tell one, send a CR handed back to a Driver with `--note` saying why (its Driver turns the PR back to a draft).
- `order rounds`: `escalate: rounds` (`help escalation`).
- An order note `restack for a demo: ...` (on the batch, no CR): `take stack --epoch <n> --note "restack: for the demo of O-<k>, on <default branch> <sha7>"`, or the same words as a note to a running stack driver; on its hand-back make the usual checks of a stack ask, then green: the stack's ask again with the new top commit (`help stack-asks`) and `order done O-<k>`; not green: a `blocked` ask, at once.
- `order handover` of a `working` CR: send its Driver `[foreman→driver <cr>] pause handover: <O-n>`; on `paused: handover; …`, `order done <O-n>`, and only then may the user write. No answer: stop it (`$CHANTIER host stop-driver`), `order handover <cr> --unreachable`, then `order done`. A `blocked` CR is given at once: nothing to send.
- `order return`: stop the old Driver if it still runs, `agents set <cr> - --epoch <n>`, `take <cr> --note "resume: handover <O-n> returned" --epoch <n>` (a free slot, before queued CRs), and start a new Driver; no round is counted.
- A dropped live CR: `cancel <cr> --epoch <n>` moves it to the destination its drop order recorded; you never choose one. A `cancel` refused for a missing destination goes up as an ask. Then `help drop`.
- An order note `evidence: <path>` (the user's own screenshot) becomes `take <cr> --note "evidence: <path>"`.
- A refusal you do not understand: `access <cr> --epoch <n>` explains it and changes nothing.
The Site Manager's order verbs: `help order-verbs`.
