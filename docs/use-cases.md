# chantier by use case

Each section is a situation, what you say to the Site Manager, and what happens. New to
chantier? Start with the [tutorial](tutorial-claude-code.md).

This page holds what does not depend on who steers a batch. The situations that do (running a
batch, steering it, releasing) are in one document per configuration, below.

## Choose your configuration

A batch is steered by a session of its own, a **Foreman**, or by the Site Manager itself in
**direct mode**. The lifecycle is the same; what differs is how dynamic the batch is while it
runs: with a Foreman a CR may join a running batch and a QA driver runs during it; in direct mode a CR already
grilled and specified joins it too (`order add`, taken when a slot frees), but the Site Manager holds no grill
while it runs, and a CR that is not ready waits for the pause.

| Configuration | Where it runs | Use cases |
| --- | --- | --- |
| Foreman mode | Claude Desktop (nested session), a Copilot agent session, a T3 Code thread | [Foreman mode](use-cases-foreman.md) |
| Direct mode | any Claude Code entry point (the Desktop app, the terminal, VS Code, a Remote Control session), a Copilot agent session, a T3 Code thread | [Direct mode](use-cases-direct.md) |

GitHub Copilot is not a third configuration: each document ends with its own "On GitHub Copilot"
section.

The plan the Site Manager shows before a batch says who steers it, and why. With no argument the
mode follows the surface: Foreman at the desktop, direct under Remote Control or where the host
cannot start a Foreman session (a terminal or IDE host). `/chantier:site-manager foreman` or
`/chantier:site-manager direct` (or saying so) forces one for the session.
`/chantier:site-manager factory` is Foreman mode with a batch kept open for a continuous flow of
changes. After any of the three, `parallel`, `series`, `stack` (or `continuous-stack`) or `final-stack` names the next
batch's mode. Your go decides:
nothing starts without it.

## The life of a batch

![The life of a batch: running, paused, closed](batch-lifecycle.svg)

- A batch is **running** from `open` until every CR has ended (merged, done, cancelled or abandoned); done is a CR that opened no PR and whose findings you accepted.
- It is then **paused**: the cost to date is shown, `STATUS.md` is its exit report, and you get the
  Completion report. Several CRs can join it; the first start sets it running again, and it pauses again at the end.
- It is **closed** only on your word ("close the batch"), after a check and the final cost.

One batch at a time. Whoever steers it, the three states are the same.

A CR grilled enough goes to the next batch (`3-ready`, the default) or, while a batch is open, to
the running batch (`4-batch/1-pending/`), where placing it is the go; the batch ends as any other.
See [Running batch or next batch](../README.md#running-batch-or-next-batch).

## Start on a new project

> "init" · "I am new here."

`chantier init` creates the empty stage folders of `.agents/changes/` (`1-inbox`, `2-backlog`,
`3-ready`, `4-batch` with `1-pending`, `2-actives` and `3-done`, `5-archives`, `6-trash`), and
says which it created and which existed. In a
planning surface it also creates the project's `project.md`, `checkout.yml` and `chantier.yaml`,
and prints the lines to add elsewhere and what is still missing
([setting one up](planning-modes.md#setting-one-up)). For a project that already plans in its own
`.agents/changes/`, `chantier migrate` moves that plan into the surface, after a dry run and on your
yes ([moving a plan](planning-modes.md#moving-a-projects-plan-to-a-surface)). The
Site Manager then gives a guided tour of your project: it reads your instructions, your build
files and your CI lightly, and tells the story of one CR of your project, from the request to the
archive. You choose the chat or an HTML page. The tour writes nothing in the project, except what
you say yes to at the end: `AGENTS.md` rules, or a CR filed in the inbox for work that needs code.
Without a git repository, it explains what chantier needs and offers `git init`, which it runs
only on your yes. Run `init` again whenever you like: it overwrites nothing, completes what is
missing and assesses the improvements again.

The other way in:

> "chantier, prepare yourself to work on this project."

The Site Manager reads `AGENTS.md` (or `CLAUDE.md`, or `.github/copilot-instructions.md`) and
tells you how it will build, test, ship, merge and release here, and on which branch. It asks
about what the instructions leave open (a long gate, say), with a recommended answer, and offers
to write that answer in `AGENTS.md`. There is no other configuration: every agent reads
`AGENTS.md`, at every session, and chantier writes only in `.agents/changes/`, and fast-forwards a clean main checkout after a merge it records. Startup effects are explicit: official CLI preparation is bounded to the selected source/version, the board asks before launch, and the Chantier Board publishes the plan (it commits and pushes it).

When you correct the Site Manager or a Griller and the correction would serve again, it offers once to keep it as a project rule. On a yes, the line arrives as a PR or, during a batch, as an inbox item.

## Turn ideas into ready work

> "File this: export the report as CSV." · "Make it a P2." · "Let's refine the CSV export."

Each item becomes a CR folder in the inbox, with the raw request kept as received. Refining
(the "grill") can happen at any stage: the Site Manager asks only the questions that change the
result, each with a recommended answer, and writes every answer in `02-answers.md` at once, so
nothing waits in the conversation only. Only you set priorities.

When the questions run out, the Site Manager restates the CR: what it changes, every decision
taken, what is still open, and one line on the critic (`critic: yes, it touches the Drivers'
contract` or `critic: no, two lines of docs`; you can ask for it or cancel it). You correct it,
and a correction is an answer. Only then it asks
whether the CR is grilled enough, and you decide, never the Site Manager.

> "It is grilled enough."

When the CR comes from a ticket (GitHub, GitLab or Jira), the Site Manager drafts a short
comment, a plan and, when the change can be imitated, a demo page for the ticket's reporter, and
shows them to you. It posts them on the ticket only after your yes for that ticket, and proposes a
one-line link to the pull request when it opens.

A **spec-writer** agent writes the Change Specification (`03-change-spec.md`) in the background,
while you go on talking. On T3 Code with a Claude model it does not: the session waits for the
agent, as for the spec critic below, and is busy for a few minutes meanwhile. The Site Manager
reviews it against your answers, nothing dropped and nothing invented, before it shows it to you. On
a CR the Site Manager judges impactful, a fresh **spec critic** (🧐) then checks the specification against your request, your answers and the rest
of the software; the planning sync first applies the findings that need no decision of yours, and the
critic's questions come to you with the specification's own, after one summary line (for example
"10 findings, 6 fixed without you, 4 questions"). Open questions come to you, and the planning sync runs
again with your answers. A specified CR waits in the inbox or the backlog until you say it is for
the next batch: it then moves to `3-ready`. A simple CR may go there with no specification
(automatable): its Driver works from the request alone.

> "Drop the dark-mode idea for good."

Only on your explicit word does a CR go to `6-trash/`.

## A Site Manager and Grillers in remote

> "Start `/chantier:site-manager`." · in a second session: "You are a griller." (`/chantier:griller`)

One session per repository is the **Site Manager**: the only one that opens and runs batches.
Any other session can be a **Griller**: it refines the inbox and the backlog (questions,
`02-answers.md`, the restated CR, the spec-writer, the spec critic) and never opens a batch. Each session shows its
role in its title, in the form `[Battle] 💬 Chantier · SM` or `[Battle] 💬 Chantier · Griller` (💬 a session you talk to, ⚙️ the Foreman), so you tell them apart in the session list.

In a remote session, the steps are yours (chantier explains them and never does them):

1. Start the Site Manager locally (desktop, no worktree, tools allowed in auto mode): a session
   you create from the remote client lands in a worktree (batch-06), while a session the Site
   Manager starts from remote with no `cwd` lands in its own main checkout (proved 2026-11-20).
2. Run `/chantier:site-manager`, then put the session in remote (Remote Control). In remote,
   reuse that session: with no argument, its next batch is direct; a forced `foreman` starts a
   new Foreman in its folder.
3. Optionally, on your word the Site Manager starts a Griller session the same way; or start
   Griller sessions in worktrees that are never merged: their files go to the Site Manager.
4. Each session renames itself.

A second session tells you who holds the seat and offers one thing only: say "become site
manager" to take over. To hand the seat over, say so in the new session. The old Site Manager
finishes the running work and starts no new Driver; then the new one answers "I have the batch"
and takes the seat, and the batch follows it.

- A Griller files its work in the CR folders; the Site Manager reads the folders, not the Griller.
  When a Griller works in a worktree, its files go to the main checkout's folders.
- The Site Manager holds the **seat** (`seat.json` in the planning folder). A new session that asks for
  it is told who holds it and does not take it.
- A running batch follows the new Site Manager; its cost counts both.
- The steps above are unproved until followed once by hand; what is proved and what is not is in
  the [Claude Code reference, "Starting a session from Remote Control"](../skills/chantier/references/topics/host-remote.md)
  (`chantier help host-remote`) and its [trials](proofs/claude-code.md).

## Follow several projects at once

> "Where does everything stand?" · "Tell alpha to go."

With several projects in one planning surface, `/chantier:chief-of-staff` in a session at the
surface's root follows them all, tells what needs you with its link, and passes your words to each
project's Site Manager. Merges, releases and grills stay between you and the Site Manager. See
[planning modes](planning-modes.md#following-several-projects-the-chief-of-staff).

## Plan outside your project's repository

> "Plan this project in my planning surface."

Chantier can keep the whole planning in a git repository of its own, with one folder per project.
See [planning modes](planning-modes.md).

## Your pull requests' description

Each CR's pull request (a merge request on GitLab) is described from a default template shipped in
the skill, for a reader outside your team: Summary, Issues References (only with a source
ticket), Deliverables (small visuals, the before/after of a visible change, and the impactful
choices), Blast radius, Autonomous decisions and Known gaps (what the PR leaves on purpose),
visible; then Changes, Human decisions (what you decided during the grill), Impacts and Test plan,
folded in one collapsed "Details" block, and last, outside it, Internal references. A section with
nothing to say is left out. The title and the body are in English,
and name no CR, batch, round or agent: the CR's name goes in the last
section, "Internal references", and nowhere else. A Verifier checks it once, just before the PR is ready.

Your project ranks above the default: a pull request template the forge reads, or a PR rule in
your instructions, is used as written.

> "I want my own PR template."

The Site Manager files it as a CR, grilled and specified like any other; a CR Driver delivers it
by pull request, and once merged your version ranks above the default.

## Use your own agents

> "Use my `rust-coder` agent as the coder."

The Site Manager writes it in `chantier.yaml`, at your project's root (a `model` and the skills
a role needs go there too, and `chantier playbook` shows what each role runs); every Driver's prompt
names it, and the coder role runs your agent with the same contract as ours: it gets the
specification, the worktree, the work folder and the project's rules in its prompt.

> "Add a security review with `sec-reviewer`: OWASP top 10 on the diff."

A new role becomes an extra review step: after the Inspector approves a round, your reviewer
checks the diff from its angle and answers APPROVE or FIX-REQUIRED; a fix sends the CR into
another round.

> "Which agents and models?" · "Back to the default coder."

The Site Manager writes the team in `chantier.yaml` (the review steps stay in the `chantier`
section of `AGENTS.md`), so your colleagues get the same one. The next batch uses it; a running batch keeps the agents it started with until it moves to another host ([hosts](hosts.md)), and reads the models again at each start.

> "Set the models." (`/chantier:configure`)

In any session, with or without a batch, it asks in the chat which models each role runs on this
host, in what order, recommends from what the host offers, restates every change and writes the
project's `chantier.yaml` only after your yes ([the role's list](agents-and-models.md#the-roles-list)).
A change applies to every agent started afterwards, even in a running batch.

## Know what it costs

> "What did tonight's batch cost?" · "Who cost the most?"

`chantier cost` measures the steering session and every agent under it, in one line for the
steering session, one per Driver type and one per worker type (or by CR), from the transcripts
(Claude) or the billed records (Copilot). With a Foreman, the first line is the Foreman; in direct
mode it is `Site Manager, steering the batch`, counted in the batch's spend and budget as a Foreman's
is. Your Site Manager's grill and specifications with you are a line of their own, outside the budget. A missing transcript is an error, never an estimate; the calls of a model with no price are counted apart and the figure is a floor. The rest of your own
session is priced apart. Ask "why did it cost that?" and the figures are explained from what was
measured: the calls, the model, the shares of cost, the calls after the cache expired, the
restarted Drivers.

On a batch with no recorded steering transcript yet (no Foreman started, or the Site Manager's
steering not claimed), `cost` and `close` both refuse: `close` deletes nothing it cannot price,
except on your yes, with the cost recorded as unknown. On every host, T3 Code included (a steering
thread it cannot read), `close` refuses a final cost it cannot price, naming the cause and what to
do; on your yes to closing with the cost unknown, `close --unpriced` shows what goes and
`close --unpriced --yes` closes the batch, its record keeping `closed_unpriced` with the cause. The
same yes covers a `close` stopped by a subagent's `.meta.json` that cannot be read. An agent that is
stopped but whose transcript is gone or cannot be read passes only on your word, named
(`close --stopped <name>`); if it was a Driver, the total is a floor that says so.
Once a batch is paused, `status` and `cost` without `--batch` read the only paused batch by
themselves; a command that would act on a paused batch without `--batch` names it and `--batch <name>`.

You also get it unasked: one line per CR when it is ready to merge or merged, and the full cost to date when
the batch is paused, final at `close` (total, budget, the split between the steering session,
Drivers and workers, the costliest CRs).

## When chantier says no

chantier stops instead of improvising: in a linked worktree, unattended, without project
instructions, with a missing agent, a refused tool or an unknown model. Foreman mode also needs
the Claude Desktop app, the Copilot App or a T3 Code thread ([supported hosts](hosts.md)); with no argument, direct mode is used where the host
cannot start a Foreman session, and a forced `foreman` there is refused with the reason. On a planning surface, a command that
writes the plan is refused while no Chantier Board runs, and nothing is written: it says to start
the Chantier Board (a Griller with no Site Manager on this machine still files and grills the
inbox and the backlog, kept there unpublished; `init` creates a project's files all the same,
unpublished). It tells you which condition failed and what you can do; it
never offers a workaround.
