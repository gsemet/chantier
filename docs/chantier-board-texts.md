# Chantier Board

The Chantier Board, started with chantier board, is one process per planning surface (or per project that plans in its own repository) and machine. It has one published API and two functions. The forge reader reads the forge, read-only, with your own gh or glab, at most every 20 s while a client is subscribed (always with --forge-always): the batch's pull requests and their CI and, when the project listens to its issues, your /chantier comments on them; it notes what happened in the project's journal. The planning sync, in a planning surface only, commits, rebases and pushes the plan within 5 minutes of a change, never forced. Its clients are Chantier Web in a browser, Chantier Live in a terminal and any API client, each with a key: the private key reads and acts, the public key reads only. Each session's watcher subscribes to its project's events and wakes its session. The planning folder stays the only truth: the Board reads it, and edits only the backlog, the project's chantier.yaml and the journal. With the private key, two more things run on the Board's machine: the command of a client logged in with chantier login, which changes what it would when run locally, and the Griller of the Chantier Board, which writes in one backlog CR's folder (on Claude Code only; its button is hidden for now). On its own, the Board never edits a batch, never messages a session, never opens, merges or comments on a pull request, and never forces a push.

## Header

```md
🖥️ Chantier Board
Shows your plan live, reads your forge, publishes your plan. One per planning surface and machine.
```

## Clients (left)

```md
Clients
```

```md
🌐 Chantier Web
chantier web
```

```md
⌨️ Chantier Live
chantier live
```

```md
🔌 Any API client
a script, another app
```

```md
🔑 Two keys
private: reads and acts
public: reads only
```

## Chantier Board (centre)

```md
🖥️ Chantier Board · chantier board
```

```md
📡 One API
live state, events, edits of the backlog
```

```md
🏛️ Forge reader
pull requests, CI, your /chantier comments on issues
at most every 20 s, while a client is subscribed
```

```md
🔄 Planning sync
commits, rebases and pushes your plan
within 5 minutes of a change, in a planning surface
```

```md
With the private key, also run here:
commands of a client logged in with chantier login
Griller of the Chantier Board (Claude Code; button hidden for now)
```

## Around it (right)

```md
👀 Session watchers
each wakes its session
```

```md
🦊 Forge
GitHub · GitLab
with your own gh or glab
```

```md
🌿 Planning remote
git repository
of your plan
```

## Arrows

```md
events
```

```md
reads
```

```md
fetch, push
```

```md
reads, edits a few files
```

## Planning folder

```md
🗄️ Planning folder: single source of truth
plain JSON and Markdown, no database
```

## Reads, edits, never (bottom)

```md
👁️ Reads
planning folder, at each change
PRs of the batch, read-only
labelled issues, if you turn it on
```

```md
✏️ Edits
backlog, up to the next batch
chantier.yaml of the project
journal: what happened
```

```md
🚫 Never, on its own
edits a batch, or messages a session
opens, merges or comments on a PR
forces a push
```
