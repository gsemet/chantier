# Delivery time: the floor of a batch

The least time a batch can take, counted from facts, never a prediction; extra rounds, a Verifier or a wait add to it and are not counted. Say it "at least about <h> h", a delivery time "not before <time>" in the user's time zone. You count it by hand; the CLI prints none. The name in the card is this topic; no other word for it.
- The depth: the longest chain of CRs that wait for one another (`depends.json`, an approved chain, the order of a series; a release waits for the CRs of its `after`, the earlier releases among them, one more level). Say it with the chain: "critical path: CR-a -> CR-b". A parallel batch with no `after` has depth 1.
- The gates: CRs still to pass their long gate, queued behind one lock whatever the slots. A CR exempt (`handback --no-gate`) or covered by a waiver does not count; under a stack waiver the top counts once (each part's top with releases). Under a rule that asks a local run, every CR of a parallel or series batch that owes it counts, and a stack's top counts once (each part's top with releases), unless a waiver's words name that gate.
- Lock term = gates times the gate's time. Chain term = depth times (the gate's time plus one CI run). The floor is the larger; say which.
- The gate's time comes from the record only: the latest passed runs, the `gate` events of one `run` id in `events.jsonl` (end at the last event's `t` in UTC; start from the run id `<yyyymmdd>-<hhmmss>-<pid>`, local time, converted); else the project's rules; else unknown.

- A CI run's time: the latest passed runs on its PRs or default branch, read on the forge, read-only (`gh run list --json`, each run's start and update times; `glab ci list`); no CI on PRs counts 0, said so. Unreadable (no `gh` or `glab`, no rights, no passed run yet): `CI time unknown, not counted`.
- No source for the gate's time: the floor is the depth alone, as levels with the critical path, and the delivery time is unknown: say so and state none; ask nobody and run no gate to measure it.
- Any sentence that tells when work will be done comes from the floor, said with its terms; without it, no time is promised.
- Example (a symbol for the CI time): "lock: 13 gates × 35 min = about 7.6 h; chain: 6 levels × (35 min + <CI> min); at least the larger; critical path: CR-a -> CR-b -> CR-c -> CR-d -> CR-e -> CR-f."
