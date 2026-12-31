# Chantier

The construction site for your Software Factory.

chantier runs a team of agents on your project's Change Requests (CRs), in batches, on Claude Code,
GitHub Copilot or T3 Code ([supported hosts](docs/hosts.md)). You talk to one session, the Site
Manager, and rarely open another: it keeps the backlog, asks the questions a change needs and opens a
batch on your go. A Foreman, or the Site Manager itself in direct mode, steers the batch; one
Driver per CR runs its workers (coder, inspector, verifier...) in the CR's own worktree, up to a
pull request that you merge. The `chantier` CLI keeps the record (orders, asks, waits, leases, the
seat) and the rails: it refuses a step out of turn and advises the next one, but never decides a
merge; the agents judge. The steering session wakes on a timer (the steering wake) and, where the
host runs one, on a watcher's events (a merge, a red CI, a PR in conflict, a write on the Chantier Board).
To see all of it from outside, without asking an agent, open Chantier Web
([seeing it from outside](#seeing-it-from-outside)).

- **Change Requests beside your tracker.** A Change Request (CR) is one more level over your
  tracker's issues: small requests are accepted and prioritised here, without entering the
  tracker ([more](#change-requests-lifecycle)). A CR is a folder whose content varies, from one
  line of text to several HTML prototypes; the agents read it and find the request's intent.

  CRs are fungible in the plan: they can be handled, split, and so on.
- **Working in batches.** chantier is not continuous delivery (1 intent = 1 PR = 1 release). It is
  n CRs → m PRs (normally close to n) → p batches (1, 2, 3...) → 1 release.
- **One person to talk to.** You talk to the Site Manager, in your own session. It keeps the
  backlog and asks the questions a change needs. Nothing starts without your go, and you merge
  the pull requests. Optional: a Griller session grills beside it.
- **Direct or Foreman.** The Site Manager steers a batch itself (direct mode), or a nested
  Foreman session steers it (Foreman mode). The mode follows where you are: Foreman at the
  desktop, direct from the phone under Remote Control, or in a terminal or VS Code; `foreman` or
  `direct` forces one, and `/chantier:site-manager factory` is Foreman mode with a batch kept
  open for a continuous flow of changes. In Direct and Foreman mode alike, a CR added while the
  batch runs is queued and taken when a slot frees. Direct mode is simpler to use remotely, from a
  phone; Foreman mode lets you grill future topics with the Site Manager naturally while the
  Foreman runs the batch.
- **Respect the project's rules.** Your changes must be able to land without chantier: chantier is
  there to industrialise. Your `AGENTS.md`, and an optional `chantier.yaml` (the project's, and its planning surface's;
  the agent of each role and its list of models, the skills it needs), are the
  only configuration. Everything
  chantier writes is Markdown and JSON in the planning folder: `.agents/changes/` in your project,
  or the project's folder of an [external planning surface](docs/planning-modes.md) (and, from the
  board or `chantier models set`, a project's `chantier.yaml` in its planning surface or the
  surface's root one, or, with no
  surface, your repository's root `chantier.yaml`, which you commit, and the project's
  `chantier.yaml` that `/chantier:configure` edits after your yes); in a planning surface, the surface
  server commits and pushes the plan.

## How Chantier works

Everything starts with a new session and one boot skill, `/chantier:site-manager`, with or
without an argument. With none, the mode follows the surface; `foreman` or `direct` forces one, and
`factory` is Foreman mode with a batch kept open. After any of the three, `parallel`, `series`,
`stack` (or `continuous-stack`) or `final-stack` names the next batch's mode.

![How Chantier works](docs/batch-flow-server.svg)

**Foreman mode** (`/chantier:site-manager` at the desktop, or `/chantier:site-manager foreman`):
a nested Foreman session steers each batch; your Site Manager stays free for a natural, dynamic
conversation while it runs. With `/chantier:site-manager factory`, it also opens an empty, paused
batch (a stack delivered continuously) when none is open, and recommends that batch for each change
you call grilled enough, before its specification.

![How chantier works, in Foreman mode](docs/how-chantier-works-simple-foreman.svg)

**Direct mode** (`/chantier:site-manager` under Remote Control, in a terminal or VS Code, or
`/chantier:site-manager direct`; a batch word after it, as in
`/chantier:site-manager direct series`, names the next batch's mode): the Site Manager steers
the batch itself; it works in a remote session; to grill while a batch runs, open a Griller
session.

![How chantier works, in direct mode](docs/how-chantier-works-simple-direct.svg)

The plugin ships a Claude Code mod (`/chantier-pane`) that shows Chantier Pane right beside your
session in Claude Code (not available in Remote Control; see [views](docs/views.md)).

![A direct batch: the Site Manager's transcript, its Drivers and a Verifier in the Background tasks, and Chantier Pane](docs/direct-mode-session.png)

A direct batch: the Drivers run straight from the current session.

While the batch runs, the Site Manager in direct mode declines to grill new requests and points
you to a separate Griller session (`/chantier:griller`).

The difference that matters most: in direct mode the Site Manager, busy steering, holds no
grill while the batch runs; in Foreman mode it stays free to grill. In both, a new CR can join
the running batch and waits for a free slot.

## Seeing it from outside

The views show what the agents are doing with no question asked of any of them: the batch and each
CR's state, round and cost; what waits for you (Notifications: a question, an approval, a PR to
merge, a blocked CR); the PRs as the forge says they are; the backlog and the grill; the costs and
the history of the batches. Four ways show it, served by the Chantier Board (`chantier board`):

- **Chantier Web**, which `chantier web` opens: it starts the Chantier Board when none runs and prints the page's link. Every view is in [Chantier Web](docs/chantier-web.md).
- **Chantier Pane**, in Claude Code, read-only, `/chantier-pane`. It is a Claude Code mod, so it is in
  Claude Code only (nothing of it on Copilot), and it is not shown in a Remote Control view
  ([views](docs/views.md)).
- **Chantier Live**, `chantier live`, the terminal view, which watches one to four running Chantier Boards.
- **The progress report**, `/chantier:status`, in any session: the table of the CRs, their state,
  their PR and the cost.

The views are a window, not a control surface. The Chantier Board reads the planning folder and reads the forge,
read-only, with your own `gh` or `glab`; it writes only in the backlog (a new idea, triage between
the inbox, the priorities, the next batch and the running batch's mark, labels, groups, a backlog
item's Markdown) and in the
project's configuration. It never touches a batch and sends no agent a message: you answer, approve
and merge in your session. Chantier Web's Grill button is not shown in this version.

![Chantier Web: a batch in stack mode, its CRs in the Kanban tab by stage, the PRs to review and the drafts](docs/chantier-web/batch-pc.png)

*Chantier Web with a batch running, on a made-up project.* It updates live, and it is one client
of the Chantier Board's published API ([server API](docs/server-api.md)), which a script or another app can
use too ([the Board, drawn](docs/chantier-board.svg)). It serves this machine by default, and your
phone or any device of the local network once you open it to the network, behind two keys: a
private one that reads and acts, and a public one that only reads, so a read-only link can be
shared.

## Planning modes

Chantier works on Change Requests, a folder of Markdown files describing what you want. It starts
from an intent, written by hand or taken from a Jira, GitHub or GitLab issue, and the Site
Manager helps you turn it into a Change Specification.

Chantier plans in one of two places, the **planning folder**:

- **In-project** (the default, nothing to declare): `.agents/changes/` in your project.
- **External**: a git repository of its own, the *planning surface*, with one folder per project
  (`projects/<name>/` with `project.md`, `checkout.yml` and `changes/`). Your project's repository
  gets only the code and, if you want, each CR's cleaned archive in its PR.

The Site Manager, the Foreman and the Griller run on the default branch: your project's main
checkout in-project, the surface's checkout in external mode. Only the code gets worktrees: each
CR's Driver and workers, in your project. About remote sessions (proved 2026-11-20): a session the
Site Manager starts from remote with no `cwd` lands in its own main checkout, so the Site
Manager starts locally, then goes remote (Remote Control); there it can start a Foreman and a
Griller the same way, and its batches stay direct with no argument.

![Planning modes: in-project and external](docs/planning-modes.svg)

The full account (the surface, what stays local, archives, outside contributors, privacy, setting
one up) is in [planning modes](docs/planning-modes.md).

With several projects in one surface, an optional **Chief of Staff** (`/chantier:chief-of-staff`,
at the surface's root) follows them all: it says where everything stands, tells what needs you and
passes your words to each project's Site Manager.

![Several projects: the Chief of Staff](docs/multi-project.svg)

## Batch modes

Chantier is meant to work a set of changes and deliver them in coordination. Most of the time you
plan a set of CRs ahead and build a batch: for instance you grill during the day and chantier
implements the whole batch on its own overnight, up to a ready-to-merge PR/MR stack.

A batch has one of three modes. They say how the pull requests of the batch relate, and who merges
what, when. You never merge through chantier: you merge, and the steering session guides you.

![Batch modes: parallel, series and stack](docs/batch-modes.svg)

- **Parallel** (`open`'s default; the Site Manager asks you for the shape at the opening, with its recommendation): every CR starts from the default branch at once and
  its PR is on the default branch. The first one ready to merge wins: you merge in the order things become
  ready to merge, unless you say otherwise. After each merge, every PR still open is rebased onto the
  default branch and its checks run again, conflict or not.
- **Series** ("run these in series"): the CRs have a precise order, the one you gave. The next CR
  starts once the previous one is handed back ready, from the previous CR's pushed branch, and its
  PR is a draft. Once the previous one merges, the next one is rebased onto the default branch and
  turns ready to merge. The Site Manager guides you merge by merge. On request ("switch to a stack", "switch to parallel"), a
  running batch changes to any other mode at once; merged CRs never change.
- **Stack** ("build a stack of these"): parallel, with a stack driver. Every CR starts at once, the
  PRs go each on the previous one, and as soon as two PRs are handed back ready the stack driver makes one native
  stack on the forge, and the CRs started afterwards are built on it (GitHub; install the `gh stack` extension, which chantier recommends). You merge
  it in one action from the top PR, or one PR at a time from the bottom, as you choose merge by
  merge; a release commit sits above the changes it releases. A change inserted into a stack ready to merge
  sends the PRs above it back to draft first, then restacks and verifies the stack before they turn
  ready to merge again.

A CR that depends on another (`depends.json`) waits for it in every mode. A fix CR
sits outside a series and a stack; a release CR sits above the CRs it waits for and below the others, and a batch may hold
several releases, run one at a time. The lifecycle of a batch (running, paused, closed) is the same in
all three.

## Running batch or next batch

When a CR is grilled enough, you choose where it goes, at "grilled enough?" and at every start of
its spec-writer:

- **The next batch** (`3-ready`), the default: the CR waits there for the next batch's plan.
  `3-ready` always means the next batch.
- **The running batch** (`4-batch/1-pending/`), offered only while a batch is open: the CR is
  marked (`triage <folder> --running-batch`) at any stage of its grill, even before its specification
  is started, then joins by
  `order add` once the specification is final. Placing a CR in `1-pending` is the go, in every mode
  (parallel, series, stack): the steering session takes it when a slot frees.

There is no special mode: a batch's last CR leads to the ordinary pause, then the offer of a retro,
written only on your yes, and the close offer. Until your `close`, the paused batch is still the running batch, and a CR placed in
`1-pending` starts it again at the next `take`. A batch opened with no CR is an ordinary paused
batch that waits for its CRs in `1-pending`. On Chantier Web, the backlog page's last column holds the
same choice: "Current batch" over "Next batch".

## What a batch costs

These figures come from two real batches of chantier's own eval, run on 2026-11-15 on a small sandbox
repository: the same five frozen CRs, a $20 budget, one run each. Run 1 was steered by a Foreman on
Sonnet 5.5, in stack mode; run 2 by the Site Manager in direct mode on Opus 5.5, in parallel mode.
The workers (Drivers, Coder, Inspector, Verifier, conflict resolver) ran on Sonnet 5.5 in both. They
are orders of magnitude, not averages.

| | Run 1: Foreman (Sonnet 5.5), stack | Run 2: direct (Opus 5.5), parallel |
|---|---|---|
| The batch (its budget's spend) | $10.28 | $11.52 ($11.91 once closed) |
| Steering, inside that spend | $2.10 (20%) | $3.39 (30%) |
| The Site Manager's session, outside the budget | about $4.67 | $0.05 |
| All in | about $14.6-15.0 | about $11.5-11.9 |

In Foreman mode the Site Manager's $4.67 came from being woken at each Foreman turn, with a context
of about 200k tokens.

What the two runs show:

- Steering and Drivers together are over 60% of the batch in both runs; coding is 7-8%.
- A steering session starts at about 70k tokens of context before any work.
- Inside the budget, the Sonnet Foreman cost less than the Opus Site Manager steering the same five
  CRs ($2.10 against $3.39, with about as many calls). But Foreman mode adds a second session, the
  Site Manager's, and in run 1 it cost more outside the budget than the Foreman saved: all in, run 1
  cost about $3 more than run 2.
- The workers' cost follows the batch mode, not the steering: parallel mode spent more on Verifiers
  and on rebases, stack mode spent on its stack driver.

What they do not show:

- No general conclusion that a Foreman is cheaper or dearer than direct mode: one run each, and the
  two runs differ in batch mode as well as in steering.
- Nothing on whether a Sonnet Foreman steers as well as the Opus Site Manager: both batches ended
  green, on a small sandbox, with an operator who knew the answers.
- No spread: a fair comparison needs the same batch mode in both steerings and a few runs each.

To measure your own, ask "what did it cost?" or run `chantier cost` (the batch's spend by role: the
steering line, each Driver type, each worker type), `chantier cost --by cr` (by CR) and
`chantier cost --explain` (what explains each figure: agents, calls, model, cache shares). The Site
Manager's own session is priced apart, on its own lines, and never in the budget. How the cost is
measured and capped is in [Costs and budgets](docs/costs.md).

## Change Requests Lifecycle

A "Change Request" is one more level over the issues of your tracker (Jira, GitHub, GitLab...).
Small requests that do not belong in the tracker (an idea, a bug, a report) are accepted and
prioritised as CRs. The tracker keeps the strategic vision, the external requests and the long-term planning.
The planning folder, in your project or external, is the tactical, short-term plan, the closest to
the work site; Jira, GitLab work items or GitHub issues keep the strategic, long-term plan, or
serve as the interface for outside customers and support.

Chantier turns each request into a folder in the planning folder, carried through planning, study, implementation, QA, deployment and finally archive.

![A change request's life in one line: who acts at each step](docs/cr-lifecycle-line.svg)

![docs/cr-lifecycle-simple.svg](docs/cr-lifecycle-simple.svg)

Several files, essentially markdown will be injected into the folder with prototypes, studies, spec, reports,...

Some names are mandatory, you are free to add any you see fit (svg, drawio, ...).

Custom connection to any external tools is also possible, as long as it translates to a text, XML, SVG, or local file an agent can interpret with our without specialized tools.

![docs/cr-folder-lifecycle.svg](docs/cr-folder-lifecycle.svg)

## Detailed lifecycle

This displays the major operations:

- Planning, mainly with the Site Manager
- the central implementation loop, which delegation to drivers and strict reviews
- a QA loop, where a validation agent can act like a user to validate all that is **not** validated by the integration, e2e tests
- release process with supervised auto-merge, that can monitor the deployment (to production environment, to package registries, to documentation pages,...)

![cr-lifecycle](docs/cr-lifecycle.svg)

## Releases

A release is a CR like the others: a Release driver runs it by your project's own release procedure, from your "release" to the archive. You approve each irreversible action, or say "auto".

![What a Release driver does](docs/release-driver.svg)

A release procedure ranges from a simple package publish (PyPI, npm) to a long one, and the
Release Driver and the Site Manager follow your project's own. For example, one project's
procedure, which the Release Driver follows with the tools its session has, each irreversible step
on your approval: the project publishes to GitHub Pages and to a marketplace, so the Release Driver
creates the release and its notes and puts them up for review, follows the release pipeline, waits
for the marketplace to publish (about ten minutes on the VS Code marketplace, an order of size),
publishes the release notes and the announcement thread on X/Twitter. The retro offered at the
batch's pause covers the release too and, on your yes, improves the procedure, which stays written
and maintained in the project.

## Install

chantier is a [Claude Code plugin](https://code.claude.com/docs/en/plugins), a GitHub Copilot
plugin and an [Agent Plugin](https://agent-plugins.org/): one skill and one agent per role and
host. Claude Code and Copilot get different agents: their tools and model fields differ.

On Claude Code:

```bash
claude plugin marketplace add gsemet/chantier
```

```bash
claude plugin install chantier@chantier
```

On GitHub Copilot:

```bash
copilot plugin marketplace add https://github.com/gsemet/chantier.git
```

```bash
copilot plugin install chantier@chantier
```

On T3 Code (from a local checkout, symlinking the seven skills into `~/.agents/skills/`):

```bash
just install-t3code-skills
```

chantier fits Claude Code best, notably thanks to its `Monitor` tool, which keeps the watcher
running and wakes the session at each event, saving at least one tool call per event (the watcher's
restart). While a batch runs or waits for your merges, `Monitor` costs one re-arm every 30 minutes
when nothing happens.

New to chantier? Follow the [step-by-step tutorial for Claude Code](docs/tutorial-claude-code.md),
then browse the [use cases](docs/use-cases.md), with one page per configuration:
[Foreman mode](docs/use-cases-foreman.md) and [direct mode](docs/use-cases-direct.md). To plan
outside your project's repository, see [planning modes](docs/planning-modes.md).

Then restart the session and type one of the entries, written here with the plugin's prefix (or the
bare name, depending on how your host found the skill: see Skill names, below):
`/chantier:chantier` asks Site Manager, Griller, Researcher or Chief of Staff, `/chantier:chief-of-staff`, in a
session at a planning surface's root, makes it the Chief of Staff, who follows every project of the surface (below), `/chantier:site-manager` makes it the Site
Manager, its mode following the surface (`/chantier:site-manager foreman` or
`/chantier:site-manager direct` to force one, `/chantier:site-manager factory` for a continuous
flow of changes, and after any of them the next batch's mode, as in
`/chantier:site-manager factory series`), `/chantier:griller` makes it a Griller, a session that
refines the inbox and the backlog while the Site Manager runs batches, `/chantier:researcher` makes it a Researcher, a study's own session (a question whose result is a report, in no batch), `/chantier:status` gives the progress report of the running batch at once, in the same shape as the Site Manager's, and `/chantier:configure` asks in the chat which models each role runs, in what order, then writes the project's `chantier.yaml` after your yes. Besides
the plugin, the only thing to install is [`uv`](https://docs.astral.sh/uv/); as a plugin the CLI runs from the plugin's own folder (`uvx --from`), so
its first run only fetches the CLI's Python packages: it needs the network once, and uv's cache is
enough after that; working on a
repository also needs `git` and the forge's CLI, logged in: `gh` for GitHub, `glab` for GitLab; the CLI uses it too, and the network, when it reads a PR's base or draft state (`ship`, and `take`, `round` and `handoff` for a stacked CR) and in `forge-stack`.

**Skill names.** chantier ships seven skills: `chantier`, `chief-of-staff`, `site-manager`, `griller`, `researcher`,
`status` and `configure`. A session can offer each one under two names:

- `/chantier:<name>`, with the plugin's prefix, when it comes from the installed plugin (Claude Code
  names plugin skills this way);
- `/<name>`, the bare name (`/site-manager`), when it comes from a personal skills folder such as
  `~/.agents/skills/`, which `just install-t3code-skills` fills for T3 Code with links to a
  checkout's `skills/<name>` folders.

Which form you get depends on how your host discovered the skill, not only on the host: the same
host can offer both, or only one, depending on what is installed where. One observed case, not a
rule: in a GitHub Copilot session with the chantier plugin installed and personal skills of the same
names, the personal skills were the ones selected, and only the plugin skill that had no personal
copy appeared with the `chantier:` prefix.

To tell which one you have, look at your host's own list of skills (the completion list when you
type `/`, or its skills listing where it has one). The `chantier:` prefix means the plugin. A bare
name may be a personal copy: your personal skills folder (`~/.agents/skills/<name>`, for instance)
shows whether one is there and where it points. Both forms run the same skill text when both point
at the same chantier; a personal copy linked to another checkout runs that checkout's text. To go
back from the T3 Code links to the plugin's copy, run `just install-t3code-skills --uninstall` in
the checkout they point at: it removes them.

Once after installing, open a session on your project and run `/chantier:site-manager init`. It
checks `uv` and `git`, and the forge's CLI with its rights and branch rules, and offers to install a missing `gh` or `glab`. On Claude Code it checks
the allow rules and adds the missing ones on your yes, or gives you one command line to run at
your computer. It checks the long gate in `AGENTS.md` and writes the lines on your yes, with the root `chantier.yaml` entry (`long_gate.commands`) that makes it runnable.

## Use

Talk to the Site Manager in plain language:

| You say | What happens |
| --- | --- |
| "init", "I am new here" | the five stage folders are created, then a guided tour of how your project works with chantier, and the checks of your machine, each missing piece asked and fixed |
| "become site manager" (`/chantier:site-manager`) | this session takes the seat: the one session that opens and runs batches in the repository |
| "you are a griller" (`/chantier:griller`) | this session refines the inbox and the backlog, never opens a batch; the Site Manager picks up what it files |
| "study this" (`/chantier:researcher`) | a session of its own for a question whose result is a report: it explores in worktrees of its own, shows you the result, and you then decide on one CR, several or none |
| "status?" (`/chantier:status`) | the progress report: the table of CRs, their state, their PR and the cost; it changes nothing |
| "configure", "set the models" (`/chantier:configure`) | questions in the chat about each role's models and their order, with recommendations from what your host offers; it writes the project's `chantier.yaml` after your yes and shows the result |
| "chantier reload" (`/chantier:chantier reload`, `/chantier:site-manager reload`, `/chantier:griller reload`, `/chantier:researcher reload`) | the session reads chantier's rules again, typically after a compaction; on Claude Code the plugin also tells the session, at every compaction, to call its role skill again with `reload` |
| "file this idea" | a CR folder in the inbox; it can be refined at any stage |
| "make it a P2" | it moves into the prioritized backlog |
| "it is grilled enough" | the spec-writer writes the Change Specification; on an impactful CR the spec critic checks it after |
| "run the P1s", "run these in series", "build a stack of these" | preflight, questions, the plan, then a Foreman starts on your go, or the Site Manager steers in direct mode, as the plan says (the surface, or your `foreman` / `direct`); a stack is one native stack on the forge, merged in one action from its top PR or one PR at a time from the bottom, as you choose; a PR ready to merge (out of draft) is mergeable at once, a PR in draft is not |
| "status?" | one line per CR with its PR; a blocked CR comes back as a question; a CR that waits outside the batch is parked (its slot freed, its dependents waiting with it, back on top once its wait is cleared), and `close`, and any release that waits for it, wait for it |
| "drop CR-103", "I merged #42" | an order for the steering session (the Foreman, or the Site Manager in direct mode), never a direct action on a Driver; a dropped CR goes where you say (the trash, the next batch or the backlog, never the inbox); "hold CR-103" keeps it out of the order without leaving the batch |
| "close the batch" | the check and the final cost, then closing on your yes |
| "release v1.4.0" | a release CR, run by your project's procedure; you approve each irreversible action |
| "what did it cost?" | measured cost: the Foreman, each Driver type, each worker type, and why |
| "use my `rust-coder` agent as the coder" | that role runs your agent from the next batch |
| "add a security review with `sec-reviewer`" | a new review step the Driver runs after the Inspector |
| "our long gate is `npm test`" | the Site Manager proposes the `AGENTS.md` line and the root `chantier.yaml` entry (`long_gate.commands`) that makes the gate runnable, and writes both on your yes (see [Your gates](docs/gates.md)) |
| "which agents and models?" | the team: each role, its agent, its model (`chantier playbook`) |
| "run the inspector on Opus" | a `model` for the role under `hosts.<host>.roles` in `chantier.yaml` (one, or an ordered list; `chantier models set` writes it), which the CLI resolves to the exact model (or refuses an unknown or ambiguous name) |

## More

- [Views](docs/views.md): Chantier Pane, Chantier Web and Chantier Live.
- [Chantier Web](docs/chantier-web.md): every view, with pictures taken from the real page.
- [The Board's API](docs/server-api.md): protocol 1, over a WebSocket and over HTTP, for any client.
- [Chantier Live](docs/views.md#chantier-live): `chantier live`, a running Chantier Board watched in the terminal.
- [Your gates](docs/gates.md): the fast gate and the long gate you declare in your `AGENTS.md`, and whose command `chantier.yaml` holds.
- [Configuring a project](docs/configuring-a-project.md): where a project's settings live, and listening to your `/chantier` comments on GitHub issues.
- [Your own agents and models](docs/agents-and-models.md): which agent and model each role runs.
- [The planning folder](docs/planning-folder.md): its layout, and a batch's pause and close.
- [Supported hosts](docs/hosts.md): hosts, forges and Windows.
- [Forge connectors](docs/forge-connectors.md): how chantier reads a forge, how to add a connector, and an outside poller for issues.
- [Costs and budgets](docs/costs.md): what a batch costs and how it is capped.
- [Planning modes](docs/planning-modes.md): plan in the project or outside it.
- [Use cases](docs/use-cases.md): [Foreman mode](docs/use-cases-foreman.md) and [direct mode](docs/use-cases-direct.md).
- [The release process](docs/release-process.md): how a release is cut.
- [Protective rules](docs/protective-rules.md): the rules that protect you and your repository, and where each one lives.
- [Incidents](docs/incidents.md): the stories behind rules the cards state without their reason.

## Develop

See [CONTRIBUTING.md](CONTRIBUTING.md) for how the project is built and how a release is made.

```bash
just check                  # structure tests (a few seconds)
just scenario               # one whole batch, end to end, no model
```

See [`evals/README.md`](evals/README.md) for the eval campaigns with real agents (full,
real-foreman, real-direct, claude-planted, copilot), how to run one, and their last results.
