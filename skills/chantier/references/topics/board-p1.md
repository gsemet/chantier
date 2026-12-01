# The board (part 1 of 2)

The surface server: it serves the web board, the planning files to live clients, the surface's writer and the forge hub. It listens on this machine only unless `board.host: network` or `--host` says otherwise (a phone reaches it only once the user asked). One board serves a surface, on whatever port; a second session's `serve --seat <id>` registers on it (on a surface it keeps `$CHANTIER`'s `--project`). With no server, a write to the planning surface is refused.
- It starts with the watcher, on the session's one yes (`help watcher`). On a host that cannot run a watcher, ask first, then run `$CHANTIER serve --seat <own session id> --forge-always` in the background by the host row, no `--stop-idle`; the yes covers a later restart of it. A host with no background command: one line with the reason. A Griller, a Foreman, a Driver and the router never start it.
- The forge is read every 20 s while a client is subscribed (always with `--forge-always`), only for the PRs a running batch waits for; it needs the network.
- A watcher's board stops by itself when the seat leaves or 30 minutes after its last client.
- A reload starts nothing; the board survives a compaction.
- Pass each `board` line on once, as printed. An announced link is no readiness proof (only a successful probe such as `GET /api/board` is; say none ran otherwise); on a `board: listens on the local network (...)` line, say LAN reach is untested. A board started by hand runs in the background, never the foreground. The board never blocks a session, a preflight, a batch or a report.
