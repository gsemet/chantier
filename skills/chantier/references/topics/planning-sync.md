# The planning sync's states

The Chantier Board's planning sync is the one writer of the plan: it commits the published paths (`projects/`, the root `chantier.yaml`), rebases and pushes within 5 minutes; with no planning sync a write to the surface is refused (but the inbox's and the backlog's, written with `--unpublished`, and what `init` creates, kept on this machine unpublished). You never commit the plan by hand; the surface's other files stay yours. While the planning sync runs, never pull or push the surface by hand: it pushes your hand commits too. On a `planning sync:` line (of `status`, `seat`, P13, `sync`) or a journal line:
- conflict: in the surface's checkout `git fetch`, `git rebase origin/<branch>`; resolve each file to your best guess or ask the user; never a force push; the planning sync pushes once integrated.
- blocked: the way out the line gives, else tell the user the reason; a stash git cannot reapply: tell where the edits are, with the stash's name. A `git-error` that lasts is a failing planning sync: its line gives since when, how many cycles and the last error; tell the user once per episode; P13 is red while it lasts.
- offline or late: tell the user once per episode.
- not running: start the Chantier Board (`help board`); a line naming an older board: ask the user to stop it with the stop command it gives, then start the Board.
- stopped: tell the reason once per episode, restart the Board as for not running.
A Foreman's `planning sync off` ask: the same; `$CHANTIER sync now` when a step must reach the forge at once. A Griller with the planning sync not running or stopped: `help griller-offline`.
