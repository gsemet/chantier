# The surface server

The surface server, started with chantier serve, is one process per planning surface and machine. The planning folder stays the only truth: plain JSON and Markdown, edited by the CLI, the agents, git and you, with no database; the server reads it and, on its own, edits only the backlog and the configuration, through the CLI's own commands, never a batch; besides, its Griller writes in one CR's folder, and a logged-in client's command changes what it would when run locally. The process holds the web board with its published API (a WebSocket, and HTTP as the same protocol, behind a key: the private key reads and acts, the public key reads only), the forge hub, which reads the forge read-only at most every 20 s, while a client is subscribed (or always, when started with --forge-always), and appends journal lines, and the writer, which commits, rebases and pushes the surface's published paths within 5 minutes of a change. Apart from the hub, while a client asks for a batch's PRs (one read or a subscription), the server reads them on the forge itself, read-only, with your own gh or glab, at most once every 10 s per project and batch while a PR of the batch is not done, and appends a journal line for a merge the record does not hold. For a holder of the private key it also starts the board's Griller, a headless run on an item of the inbox, the backlog or 3-ready only, which writes only in that CR's folder, on a host where it is implemented (T3 Code is not one); and it runs, on its own machine and behind the private key, the command of a client logged in with chantier login (any but serve, webui, watch, live, login, logout, gate, push and help). It never edits a batch itself, only such a command does, and it messages no session: the Griller's run gets a fixed brief and the words typed. It reads the files cheaply: each project's state sits in memory behind a fingerprint of its folder, a walk of file stats with no file opened; the system's change notifications (watchfiles) say what moved; one walk follows once a project's files are quiet for 1 s, at most 5 s after the first change; the archives and the trash are read for their last folders only. Each session's watcher subscribes to the events of its project, gets only that project's journal lines and wakes its session; the Chief of Staff's also reads the open batch's record. The clients are the web board, chantier live in a terminal and any API client.

## Header

```md
## 🖥️ The surface server

One process per planning surface and machine: it serves the plan, and the plan stays the only truth.
```

## Clients (left)

```md
🌐 The web board
browser, phone
```

```md
⌨️ chantier live
terminal, reads the server only
```

```md
🔌 Any API client
scripts, other tools
```

```md
🔑 Two keys
private: reads and acts
public: reads only
```

## The server process

```md
chantier serve
· one process, six jobs
```

```md
🌐 The web board and its published API

one API: a WebSocket, and HTTP as the same protocol (for a network where a WebSocket does not pass)
behind a key: the private key reads and acts, the public key reads only
serves the record, the planning folder's files and the web client's files
while a client asks for a batch's PRs, it reads them itself, read-only, with your gh or glab:
at most every 10 s, while one is not done; a merge not yet recorded: a journal line
```

```md
👁️ How it reads

each project's state sits in memory, behind a fingerprint of its folder:
a walk of file stats, no file opened; a project that did not change answers 304
the system's change notifications (watchfiles) say what moved
one walk once a project's files are quiet for 1 s, at most 5 s after the first change
the archives and the trash: only their last folders; no notifications: a check every 5 s
```

```md
🏛️ The forge hub

reads the forge, read-only, with your own gh or glab, through the connector of its forge
at most every 20 s, while a client is subscribed (or --forge-always); runs no git, messages no agent
appends journal lines: a merge, a red CI, a conflict, a wait met
```

```md
✍️ The writer

commits, rebases and pushes the surface's published paths (projects/, root chantier.yaml)
within 5 minutes of a change, with your own git identity and hooks, never forced
one writer per surface and machine, held by an OS lock
```

```md
🔥 The board's Griller, a headless run the server starts

for a holder of the private key, one run per message typed in the board
on an item of the inbox, the backlog or 3-ready only; it writes only in that CR's folder
on a host where it is implemented, which T3 Code is not
```

```md
💻 A logged-in client's command

after chantier login, a client's chantier command runs on the server's machine
behind the private key; it edits and records what it would when run locally
not serve, webui, watch, live, login, logout, gate, push or help
```

```md
The server never edits a batch itself: only a logged-in client's command does.
It messages no session: the Griller's run gets a fixed brief and the words typed.
```

## Session watchers (right)

```md
👀 Session watchers

one per project and session,
gets only its project's
journal lines (events topic),
and wakes its session; the
Chief of Staff's also reads
the open batch's record
```

```md
events
```

## The forge and the surface's remote (right)

```md
🦊 The forge

GitHub · GitLab
PRs and MRs, read only
```

```md
reads
```

```md
the board's read of a batch's PRs,
while a client asks for them
```

```md
🌿 The surface's remote

its git repository,
fetched and pushed
```

```md
fetch · push
```

## The planning folder (bottom)

```md
reads the files, appends journal lines, edits the backlog and the configuration
```

```md
🗄️ The planning folder, the only truth

plain JSON and Markdown, no database
edited by the CLI, the agents, git and you
on its own the server edits only the backlog and the configuration;
also written there: its Griller's work in one CR's folder, a logged-in client's command
```
