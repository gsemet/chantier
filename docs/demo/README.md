# The demo planning surface

A fictional planning surface, kept in the repository for one purpose: `just docs-screenshots`
copies it to a temporary folder, starts Chantier Web on the copy and takes the screenshots of
`docs/chantier-web/`, or, for a PR's before and after (`just docs-screenshots-pr`), the pictures of the
views the PR changes. A live demo of chantier itself reads it too ([A live demo](#a-live-demo)); nothing
else does.

- It is **not** a planning folder of this repository: chantier's own planning is `.agents/changes/`.
  This folder has no `.agents/changes/` and the CLI never discovers it from the repository's root.
- Everything in it is made up: the shop, its people, its pull requests (`example` URLs that no
  screenshot follows) and its dates (the capture fixes the clock at `2026-06-18T10:30:00Z`).
- It is a multi-project planning surface, as [planning-modes](../planning-modes.md) describes:
  `projects/<name>/` with `project.md`, `checkout.yml` and `changes/`.

| Project | What it shows |
| --- | --- |
| `shop-api` | a batch running in stack mode, with every state a CR can be in; an inbox, a backlog from P1 to P4 (P3 left empty), `3-ready`, a CR with sub-folders |
| `mobile-app` | no batch running; an inbox; the last merged CRs in `5-archives/`; two closed batches, `batch-01` and `batch-02`, with their records in `5-archives/batches/` (the earlier batches of Home and Costs) |
| `docs-portal` | a small project, for the surface's overview table |

The record files a running batch keeps (`batch.json`, `events.jsonl`, `seat.json`) are kept here
too, in the format the server reads. The capture script adds what git does not hold: it initialises
a git repository in its copy, with a bare repository as its origin, so that the Chantier Board's
planning sync has an upstream and the board's pill has a fixed state to draw (`synced`).

## A live demo

The recipe of chantier's own demo, the guided visit the Chief of Staff offers of a finished stack
or a batch (the `demo:` line of the `chantier` section of `AGENTS.md` points here). It runs the
Chantier Board of the commit shown, on a copy of this folder, beside the owner's own board and
without touching it. The owner's planning surface, board, planning sync and keys are never used.
`<worktree>` and `<data>` stand for folders of this machine; write them so in what you keep.

1. A detached worktree on the commit, as the QA driver makes one: `git -C <clone> worktree add --detach <worktree> <sha>`.
   No branch is made, moved or pushed.
2. The data, in a throwaway folder outside any repository: copy `<worktree>/docs/demo/` to
   `<data>/surface`, make it a git repository on `main` with one commit
   (`-c user.name=demo -c user.email=demo@example.com`) and a local bare origin
   (`git init --bare -b main <data>/origin.git`, `remote add origin`, `push -u origin main`,
   `remote set-head origin main`), as `scripts/docs_screenshots.py` does. Everything in it is
   made up.
3. Start the board from `<data>/surface`, as a host background task, with its own environment
   (`CHANTIER_ROOT=<data>/surface`, `CHANTIER_CONFIG_HOME=<data>/config`,
   `CHANTIER_CLAUDE_PROJECTS=<data>/no-transcripts`) and a free port: `uv run --locked --project <worktree> chantier board --host 127.0.0.1 --port 0 --clock 2026-06-18T10:30:00Z`.
   It prints `board on <address> over ...`. Write down the task's id, the port and the process
   id of the process that listens on it (`lsof -nP -iTCP:<port> -sTCP:LISTEN`; on Windows
   `Get-NetTCPConnection -LocalPort <port> -State Listen`), not the launcher's.
4. The link: `uv run --locked --project <worktree> chantier web`, in the same environment and
   folder, prints the page's address with its key. The key is never written in a file that is
   kept: write the command instead.
5. Stop: `$CHANTIER host stop-own-background-task` with the task's id, then check that the port
   is silent. If it still answers and the process listening on it is the recorded one, stop that
   process id and check again; never by name or pattern.
6. Remove `<data>` and the worktree (`git -C <clone> worktree remove --force <worktree>`).
