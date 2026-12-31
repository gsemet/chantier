# Planning modes

Chantier plans in a **planning folder**, in one of two modes. Every command, card and agent works
the same in both.

![Planning modes: in-project and external](planning-modes.svg)

| | In-project (the default) | External |
| --- | --- | --- |
| Planning folder | `<project>/.agents/changes/` | `<surface>/projects/<name>/changes/` |
| Declared by | nothing | the surface's `projects/<name>/` (`checkout.yml`, `changes/`) |
| CLI | `$CHANTIER <command>` | `$CHANTIER --project <folder> <command>` (the `cli:` lines carry it) |
| Archive in the PR | no | by the project's setting, default no |

## What runs where

| Session | In-project | External |
| --- | --- | --- |
| Chief of Staff | none: it follows a planning surface | the surface's root; one session for every project, with no seat, writing into none |
| Site Manager | the project's main checkout, default branch | the surface's checkout, its default branch; one session per project |
| Griller | the main checkout; or a never-merged worktree, files sent to the Site Manager | the surface's checkout; or a never-merged surface worktree, files sent to the Site Manager |
| Foreman | the project's main checkout; it fast-forwards it after each merge | the surface's checkout; the CLI removes merged CRs' worktrees with `git -C <clone>`; it fast-forwards the clone after each merge |
| Driver, workers | the CR's worktree of the project | the CR's worktree of the project, under `checkout.yml`'s `worktrees` |

The surface's planning sync runs in the Chantier Board (`chantier board`), on one machine per surface:
it is the only process that commits and pushes the plan. Only the project's code gets worktrees. The surface is never worked in a worktree by the Site
Manager or the Foreman.

## The planning surface

A git repository of its own, with one folder per project:

```text
<surface>/
├── AGENTS.md                      the surface's own rules
└── projects/<name>/
    ├── project.md                 the project: its remote, its default branch, its rules
    ├── checkout.yml               where the project's clone and worktrees are
    └── changes/                   the planning folder: 1-inbox … 6-trash
```

It is an isolated, multi-user workspace for a very small active team (2 to 4 people) working
around one subject. It works like an Obsidian vault with obsidian-git: the Chantier Board's
planning sync commits, rebases and pushes the plan, within 5 minutes of a change
([below](#the-surfaces-planning-sync)). Chantier does not coordinate several Site Managers's work
beyond that: two machines, each with its planning sync, meet as two git clones.

- `checkout.yml` has two keys, `repo:` and `worktrees:`, paths relative to `projects/<name>/`
  (defaults `.repo/` and `.worktrees/`). The project's clone is used for git only
  (`git -C <clone>`); no chantier session runs in it.
- `project.md` is your prose. One fixed line is read: `- Archive in the PR: yes` or `no`
  (`no` when absent).
- The surface root and each project's folder may hold a `chantier.yaml` (or `chantier.yml`): the
  configuration of all its projects, and of that project. The code repository's own `chantier.yaml`
  is the strongest layer, and the plugin's shipped defaults the weakest (see
  [your own agents and models](agents-and-models.md#the-layers)).
- A tracker issue, when there is one, is a link inside the CR, not part of its folder's name.

## Pointing a project to its surface

The project's `AGENTS.md` may hold one optional line in its `chantier` section:

```markdown
- planning: https://github.com/<you>/<surface>, projects/<name>
```

The Site Manager reads it: a session started in the project that finds it, with no checkout of
the surface, says "this project plans in the surface at …" and plans nothing in the project.
`chantier init` in the surface prints the line and never writes it: you write it, or the Site
Manager does on your yes.

The CLI reads it too, in this form only (a URL, then `projects/<name>`), when a command is run
without `--project`:

- `open` refuses when the project's own `.agents/changes/` is empty (no CR folder, no trace of a
  batch), and writes nothing. A planning folder that holds something is used as before.
- `preflight` adds a `P6 warn` line and `brief` a `warning:` on stderr; neither changes its result.

Each of them prints the `--project` to pass, when a clone of the surface lies beside the main
checkout (same `origin`, https or ssh). Nothing is fetched or cloned, and the CLI never switches
to the surface by itself.

## What stays local, what is pushed

Never in the surface's git (the CLI keeps a `.gitignore` in the planning folder): the batch's own
files (`batch.json`, `events.jsonl`, `brief.md`, the STATUS files, locks, `.batch-number`,
`seat.json`), the detailed logs (`work/gates/`, `*.log`), the scratch folder (`work/scratch/`) and downloaded CI
artifacts (any `artifacts-*/` folder under a `work/` folder). Pushed while a CR runs: its
documents (`intake/`, `01`–`03`), its `evidence/` and the reports in `work/`, by the planning sync,
within 5 minutes of a change. The planning sync pushes every local commit of the surface's branch, the
ones you made by hand included; it never commits the surface's other files (`AGENTS.md`,
`scripts/`), an ignored path, or the project's clone and worktrees. With no Chantier Board
running, chantier writes nothing to the surface, but what `init` creates and an isolated
Griller's inbox and backlog, kept on this machine unpublished.

## Archives, in two places

- In the surface's `5-archives/<YYMMDD-HHMM>-<number>-<slug>/`: the CR's folder as the surface
  holds it (no detailed logs), with a `delivery.md` that names the PR, the merge time and whether
  the archive is also in the PR.
- In the CR's PR, in external mode, when `project.md` says `yes`: the Driver
  commits, before each hand-back `ready`, a cleaned archive at `.agents/changes/5-archives/…/`
  with `intake/`, `evidence/`, `01-intent.md`, `02-answers.md`, `03-change-spec.md`,
  `delivery.md` and `STATUS.md`, and the retained prototype or mock (`prototypes/NN-<idea>/`, zipped if
  it is big); no `work/`, no logs. A project that ignores `.agents/changes/`
  gets the PR as it is and the Site Manager asks you.

## Grillers

A Griller writes prototypes, plans and other artifacts cleanly in the CR's folder, in every mode,
never in the host's scratchpad. Its writes are published by the planning sync, as every session's. In a
never-merged worktree it commits nothing: its files go to the Site Manager, who places them in
the planning folder. If the surface's rules rank above the cards, they can say so: "a session in a
worktree of the surface sends its files to the Site Manager."

## The surface's planning sync

One planning sync per surface and machine, the one that keeps the state and exposes the Board's API (chantier's
equivalent of Vercel Board). It runs in the Chantier Board, as long as the server does, and:

- **commits** the plan's published files, once they have been still for 10 s (or the oldest change
  is 2 minutes old), with your own git identity and hooks; **fetches**, **rebases** on the upstream
  and **pushes**, never forcing. It pushes every local commit of the branch, the surface's other
  files' commits included. Nobody pulls or pushes the surface by hand while it runs.
- **shows its state:** `synced`, `pending`, `syncing`, `offline`, `conflict` or `blocked` (with the
  reason), as a `planning sync:` line in `status` and `seat`, and as a pill on the board
  ([`chantier-web.md`](chantier-web.md#the-surfaces-planning-sync)). `$CHANTIER sync now` (or the board's
  **Sync now**) asks for a cycle at once.
- **stops with the server:** after one final cycle, up to 30 s, that commits and pushes what is
  pending.
- **hands a conflict to the Site Manager:** a rebase that conflicts is left for the Site
  Manager to resolve; the planning sync pushes once it is done. It never commits a file git holds
  unmerged: it is `blocked (unmerged)` until the file is resolved and added (a file it does not
  publish: added, then unstaged with `git restore --staged`).
- **writes nothing with no server running:** every command that writes in the surface is
  refused, with the way to start the board. Two exceptions: `init`, which creates what is missing
  of a project's files and stage folders and says they are not published; and an isolated Griller (no planning sync, no
  live Site Manager on this machine) files, triages and grills with `--unpublished`, which
  writes the inbox and the backlog only, kept on this machine; a server started later commits and
  pushes the same files.

Preflight P13 fails, so no batch starts, while the planning sync is `blocked` or `stopped`: a planning sync
whose cycles fail says so on its `planning sync:` line, with since when, how many cycles and the last
error (`planning sync: blocked (git-error) since 09:10, 38 cycles: …`), never `synced`. P13 warns while
the planning sync is `offline`, in `conflict` or not running, when the surface's `AGENTS.md` still tells
the sessions to pull or push by hand, or an autosync of the surface's own is running.

## With no agent

Start the board from the surface's root with
`uvx --from git+https://github.com/gsemet/chantier@v<version> chantier board` (the version the
surface's planners use). The board serves and runs the planning sync until you stop it; you guarantee it
is running while you work. A Site Manager session that starts later reuses it (`board already running
at`), and its leaving does not stop it. A session running another chantier version is refused
with the board's version, PID and stop command, as today ([`chantier-web.md`](chantier-web.md), "When
it stops"): keep the surface's pinned version on the planners' release.

## Following several projects: the Chief of Staff

![Several projects: the Chief of Staff](multi-project.svg)

With several projects in one surface, `/chantier:chief-of-staff`, started at the surface's root,
makes a session that follows them all. It is optional: each project keeps its Site Manager, which
works as before.

- **Where everything stands.** It reads the surface again at each question (`surface read`, the data
  of the Chantier Board's "All projects" page) and reports every project, what waits for you first.
- **What matters, as it happens.** Its watch (`watch --surface`) wakes it on a block, a question or an
  approval waiting, a merge to make, the end of a batch, a budget exceeded and an ask that needs you,
  and on nothing else. While work is open (a batch running, or paused with an open PR, or an ask
  unread) it also wakes every 10 minutes and says nothing when nothing is new; with no work left it
  arms no further wake until your next message or a go, and after a go it relays it watches until
  that batch opens (30 minutes at most). Without a running Board it asks you once
  before it starts one. Where the host cannot run a watcher, it says so, and reads the surface at
  each of your messages.
- **Your words, passed on.** It relays what you said, quoted, to the project's Site Manager. That
  covers your go and your agreements, never a merge, a release or an answer to a grill: those you
  give the Site Manager yourself.

It grills, specifies, opens, launches, merges and releases nothing, takes no seat and writes into no
project. The trials of its path on each host are not run yet: its host rows say `untested`.

## Two sessions on one surface

Several Site Manager sessions may work one surface on one machine (two projects, two batches).
None stages, pulls or pushes: one planning sync commits and pushes for all, and the other sessions write
the working tree under the CLI's locks. One board serves the surface, whatever the port. `preflight` (P14) and `status` list the
other batches of the surface (project, batch, state, steering, and how many Drivers each runs), so
a session picks its slots knowing the machine's load; there is no cap. The CLI sends nothing between
sessions; a Site Manager may send another a line (`[site-manager→site-manager]`), never your word. Only the projects of the same surface are seen.

## Outside contributors

They submit a CR, into `1-inbox` or a priority of `2-backlog`, only by a pull request on the
surface. You review and merge it on the forge; the Site Manager reads the CR like any other.

A PR or MR merged on the project without chantier is archived on your word ("archive <link>") as
`5-archives/<YYMMDD-HHMM>-outside-<number>-<slug>/`, with `intake/request.md` and `delivery.md`. In
a planning surface the planning sync publishes it; with no planning sync, nothing is written (`--unpublished`
covers the inbox and the backlog only).

## Remote

Proved 2026-11-20: a session the Site Manager starts from remote with no `cwd` and no preset
lands in its own main checkout. A session you create from the remote client lands in a worktree
(batch-06), which blocks planning on the default branch. So start the Site Manager locally
(desktop, no worktree), then put it in remote (Remote Control): its batches stay direct with no
argument, a forced `foreman` starts the Foreman in its own folder, and on your word it starts a
Griller the same way. See the
[Claude Code reference](../skills/chantier/references/topics/host-remote.md) (`chantier help
host-remote`). On Copilot: not tried.

## Privacy

A public surface exposes the requests, the grills, the reports and the evidence. You choose the
surface's visibility.

## Next to a tracker

The planning folder, in the project or external, is the tactical, short-term plan, the closest to
the work site. Jira, GitLab work items or GitHub issues keep the strategic, long-term plan, or
serve as the interface for outside customers and support.

## Moving a project's plan to a surface

A project that plans in its own `.agents/changes/` keeps its CRs when it moves. Set the surface's
project up first (below), with its clone at `checkout.yml`'s path, then:

1. `chantier migrate --project <surface>/projects/<name>` is a dry run: it checks everything, lists
   what would move and what would be deleted, and changes nothing. `init` names the command while
   CRs or batch records are still in the clone and the surface's project holds no plan.
2. On your yes, `migrate --yes` moves every CR of every stage (the trash included), the batch
   records, the number counters, `issues.json` and any file it does not know, byte for byte, then
   deletes the clone's `.agents/changes/`. This machine's state (seat, locks, `STATUS` files,
   journals) is not moved. A link is named, neither followed nor moved, and its target is untouched.
   What changed or appeared in the source during the move stays there and is named: compare it with
   the surface's copy before you delete it.
3. The planning sync publishes the plan on the surface, **what was kept only on your machine until
   then included**. Wait for `planning sync: synced` (`sync now`).
4. When git tracks files of `.agents/changes/`, their removal goes through a PR, which the agent
   opens from a worktree of the clone on a branch of its own and you merge. Until it is merged and
   pulled, the main checkout shows the files as deleted: restore none. With nothing tracked, there
   is nothing to commit.
5. Point the project to its surface (the `- planning:` line above).

`migrate` refuses, having written nothing, and says the way out: a batch running or paused, or a CR
left under `4-batch/`; a surface project that already holds a plan (it merges nothing), or a file in
the way; a stage folder, `4-batch/` or `5-archives/batches/` that is a link; no `--project`, project
folder, clone or CR; a linked worktree; no running planning sync; a Chantier Board or watcher of the
code repository still running, or a specification being written there; a run through a profile. A
failed copy leaves the source whole, so it can be run again; after one killed while copying, the
refusal says that the surface's `changes/` holds only copies and can be removed. It moves all or
nothing, only from the clone to a surface, and does not rewrite the links inside the files.

## Setting one up

1. Start the Site Manager in the surface and say `init`, with the project's name and its
   repository's URL. It runs `chantier init --project <surface>/projects/<name> --remote <url>`,
   which creates `projects/<name>/` with `project.md`, `checkout.yml`, `chantier.yaml` and the
   stage folders. Run again, it completes what is missing and overwrites nothing. With no
   `--remote`, the repository is the one of the clone at `checkout.yml`'s path, else of
   `project.md`'s `Remote:` line. With no repository yet (no remote, nothing at the clone's path),
   it prints the commands that create it (`gh repo create <name> --private --add-readme`, or `glab
   repo create` on GitLab), clone it and run `init --remote` again; it runs none of them, and the
   agent runs each on your yes (`--public` only on your word).
2. On your yes to each, it runs the printed `git clone` and writes the proposed lines (the
   project's `planning:` line, the row of the surface's `README.md`, which you commit). Each other
   `left:` line says what to do.
3. Let the host write there: the clone and its worktrees are outside the surface's folder (Claude
   Code: additional working directories; unproved, see its reference).
