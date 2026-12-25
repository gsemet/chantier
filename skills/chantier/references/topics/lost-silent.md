# A lost Driver: proof, and no hand-back

- Proof of death, one of: the host refuses a message because the agent no longer exists; `[foreman→driver <cr>] ping` gets no `pong` by the next wake (on Claude Code a Driver cannot answer before its end, so its stop is the sign; a Driver elsewhere is reached by a message, and its completion notice may not arrive); the host says it was stopped (`help lost-outside`).
- A Driver on another machine: `status` says `on <name>, heard N min ago`; one not heard past its lease is an item of `next --epoch` (`help remote-driver`); one `waiting:` on an answer is not lost.
- A `pong` proves it alive, not moving: no new round, head or note for 3 hours gets `stop`.
- Ended with no hand-back recorded (the `status` flag, or its `[driver <cr>→foreman] hand-back …` while the CR is `working`): resume it once, `[foreman→driver <cr>] record your hand-back: $CHANTIER handback <cr> as your report says, then send the line it prints as it says`, and `agents set <cr> <id> --epoch <n>`. It records: handle it as any hand-back. None by the next wake, or the host refuses: `help lost-restart`. Never record a hand-back yourself.
- When a Driver ends, read its row in `status` before `agents set <cr> -`: `ended, no hand-back recorded` is handled first, with the id still recorded (the flag reads it).
