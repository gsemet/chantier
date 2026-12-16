# The planning sync

With a planning surface the planning sync commits, pulls and pushes it, never you.
- A `planning sync:` line in `conflict` or `blocked`: `$CHANTIER asks "planning sync <state>: <reason>"`, once per episode.
- `planning sync: not running` or `planning sync: stopped: <why>`: `$CHANTIER asks "planning sync off"`, once per episode, and no `take` until a `planning sync:` line in another state comes back, which ends the episode.
