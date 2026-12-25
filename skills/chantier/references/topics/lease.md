# The lease

Your lease on your unit (the CR, `stack`, or a QA order `O-k`) is 10 minutes, renewed by every command that carries `--lease <n>`, the number `take` or the order printed. The main machine keeps it (a Driver elsewhere renews it through the Board); its times are UTC.
- Before a wait over 3 minutes, `--hold [N]` on the `brief`, `phase` or `ship` that starts it (45 minutes, at most 90); else, or if it goes on, `lease <unit> hold --lease <n> [--minutes N]`, which runs nothing. `lease <unit> renew --lease <n>` only at a wake with no command with `--lease`; a QA driver renews at every wake.
- A long gate of yours, running or queued, keeps the lease live with no `hold`.
- A Driver on another machine: a lease line also gives the time left (`live until 12:10:00 UTC, 9 min left`); `clock: <name> is N min ahead of the Board` means lease times are the Board's, not yours.
- `suspended`: the user has your CR (`order handover`): no expiry, no `claim lost`; recording commands are refused, `gate <cr> --stop` and the reads work (`help cr-handover-driver`).
- `not confirmed`: it ran out while you waited, a hold included; no failure: your next command with the current number is accepted (logged `lease-late`) while nobody took the unit again; read it with `lease <unit>`. A running gate is never stopped for it.
- `claim lost`: your lease ended (your hand-back or the order's end, a `--reclaim`, `cancel`, `order drop`, `order hold`, `agents set <cr> -`). Stop at once, record nothing more, tell the steering session.
- A CR's command given the stack's number is refused with what to run: the stack driver runs `ship`, `gate` and `note` of a CR with no `--lease`; an old Driver whose own ended number it was stops as for `claim lost`.
- `take --reclaim` is the steering session's, after it checked with the host that the Driver ended, or on the user's word for a live lease. A Driver never reclaims.
- A refusal you do not understand (a write, a `take`, a push): `access <unit> --lease <n>` explains it and changes nothing.
