# chantier by use case: Foreman mode

In Foreman mode a separate session, the **Foreman**, runs the batch: it starts the Drivers, hears
them and reports to the Chief of Staff. It is the default, and the most dynamic mode:

- CRs join the batch while it runs (`order add`), and QA runs during it;
- your Chief of Staff session stays free: you grill, file, triage and discuss there while the batch
  runs.

It runs in Claude Desktop (the Foreman is a nested session), in a Copilot agent session and in a T3 Code
thread ([supported hosts](hosts.md)). With no
argument, at the desktop (`/chantier:chief-of-staff`), or forced with
`/chantier:chief-of-staff foreman` (or `/chantier:chief-of-staff factory`, which also keeps a batch
open; a batch word after either, as `parallel`, `series`, `stack`, `continuous-stack` or
`final-stack`, names the next batch's mode), the plan
names Foreman mode and why. Under Remote Control, or where a host cannot start a Foreman session,
the mode with no argument is [direct](use-cases-direct.md); under Remote Control a forced `foreman`
starts the Foreman in the Chief of Staff's folder, and where a host cannot start one it is refused
with the reason. The mode is yours to change before the go. The situations that do not depend on the steering (a new project, ready work, PR
descriptions, your own agents, cost) are on the [common page](use-cases.md).

## Run a batch overnight

> "Run the P1s, three slots, budget 20 dollars, I'm going to bed."

After the preflight, the plan and your go, the Foreman runs up to three CRs at once. The plan
names who steers; here, a Foreman. A CR that needs you is parked as blocked with its question; the
others go on. A CR that waits on something outside the batch (your trial or answer, an approval, an outside pipeline or merge) is parked by the Foreman: its slot is free, it leaves the stack and the series order, the CRs that wait with it (a started series successor included) wait too, and it comes back on top once its wait is cleared. `close`, and any release that waits for it, wait for it. Past the budget, nothing new starts until you answer. In the morning:

> "Status?" · "What did it cost, by CR?"

## Build independent pull requests

> "These three do not depend on each other: run them."

Parallel is `open`'s default, but the Chief of Staff asks you for the shape at the opening and recommends one. Every CR starts from the default branch at once and its
PR is on the default branch. The first one ready to merge wins: you merge in the order things become ready to merge,
unless you say otherwise. The Foreman hears each merge from its own watcher, so it records it and goes on without waiting for its next wake. After each merge you report, every PR still open is rebased onto the
default branch and its checks run again, conflict or not. When two CRs edit the same lines, the
plan may propose that one waits for the other, with its reason; you approve or refuse it at the
go.

## Build a stack of pull requests

> "Build a stack of these three."

Asked for, `open --mode stack`. The CRs run in parallel, each PR based on the default branch until two are
handed back ready. The stack is made then, and the CRs started after are built on it: a stack driver orders the stack, rebases and pushes each
PR on the one below it, and heavy CI runs once at the top. It then makes one native stack on the
forge (GitHub: the `gh stack` extension, which chantier recommends, else a chantier command over the
REST API), reads it back, and you merge it in one action from the top PR or one PR at a time from the bottom, as you choose. A CR
stands on another before that moment only by a dependency or a chain the Foreman decided, which you can
turn off while the CR is queued. After a partial merge you report, it restacks the rest on the default
branch.

By default you are asked to merge as the stack grows (`continuous-stack`). Say "one ask at the end" and the
batch is delivered `final`: you are asked once, when the stack is complete or nothing more can move, with
the CRs left out and why; say "ask as it goes" to go back.

## Insert a change into a stack ready to merge

> "Add this change to the stack, below the release."

The Chief of Staff first puts back to draft every PR that will sit above the new one, so the stack
cannot be merged while it changes, then adds the CR. Its PR is inserted at the place you named, the
PRs above are restacked on it, the stack is updated on the forge and read back, and only then do the
PRs above turn ready to merge again. A release PR stays above what it releases, and the notes of one that waits for the change are redone to name it.
The stack is not mergeable until the Foreman reports it ready to merge again.

## Build a series of pull requests

> "Run these three in series, in this order."

Asked for, `open --mode series`: the CRs have a precise order, the one you gave. Only the first
starts. The next starts once the previous one is handed back ready, from the previous CR's pushed
branch, and its PR is a draft. The Chief of Staff tells you which PR to merge next, the bottom one,
ready to merge on the default branch; the others are PRs in draft waiting on it (do not merge). After you say it is merged, the
next one is rebased onto the default branch and turns ready to merge; if the previous one changes during
review, the next is rebased on it. You can switch at any time:

> "Switch to a stack."

Every CR left then starts at once, each on the previous one, and a stack driver keeps the stack up
to date.

## Steer a running batch

| You say | What happens |
| --- | --- |
| "Add the rate-limit item to tonight's batch." | the CR (already specified) joins the queue |
| "Drop CR-104 export-csv, we'll do it later." | its Driver stops; its folder goes where you say (`order drop --note`): the trash (`6-trash/`, `status` shows it as `cancelled`), the next batch (`3-ready`) or the backlog (`P1` to `P4`), never the inbox; the Chief of Staff asks once when your word does not say; the CR keeps its work, and its branch and worktree stay until you close the batch and say yes; a second drop of it is refused ("already dropped") |
| "Drop the release, we'll cut it later." | a release leaves as any CR does, but not while it works with its PR open, nor once it did something that cannot be undone; what you gave it lapses, it comes back only as a release, and CRs stacked on its unmerged changes are not merged until those are out |
| "Abandon the release, it cannot finish." | on your own words only, for a release that did something irreversible: it ends in the batch as `abandoned`, what it did listed; its open PR is closed, its branch and worktree kept |
| "Hold CR-105 for now." · "Put CR-105 back." | `order hold` keeps a live CR (working, queued, or ready in a stack) out of the order without leaving the batch, in every mode; its Driver stops, the CRs that wait with it wait too, and the batch stays open while one is held; `order unhold` puts it back on top (one held while working comes back `blocked`, to be taken again) |
| "I take CR-105 from here." · "Give CR-105 back." | a handover (`order handover`), of a `working` or `blocked` CR, on your word only: you work on it in your own session, on the same worktree and branch, from the block it prints; its Driver stays, paused, and answers your questions (T3 Code only; elsewhere you read `handoff` and `log`); the CR shows `handover` and holds no slot. Your session writes a handover note, amends the specification, pushes, then returns it (`order return`): a new Driver keeps what you added and proves everything again |
| "CR-103 goes first." | a note on the CR; the Foreman gives it the next free slot |
| "For CR-102, keep the old API too." | a note on the CR; its Driver decides: next round, restart, or after the PR, and says which |
| "Hold." · "Resume." | slots 0: no new CR starts (a hold); a number resumes |
| (Two ready PRs of a parallel batch conflict.) | the Chief of Staff names the PRs and the files they both change, says each stays ready to merge on its own but merging one makes the other conflict, and offers the switch to a stack; your "Switch to a stack." below is the yes, and a no leaves the batch parallel |
| "Switch to a stack." (or "to a series") | the batch changes mode at once (`order mode --note stack`, from parallel or series): the open PRs are stacked, the CRs to come join on top, the PRs above the bottom go to draft meanwhile; merged CRs never change |
| "Switch to parallel." | the batch changes mode at once (`order mode --note parallel`): each open PR is rebased on main, its gate and CI run again, and it leaves draft once ready |
| "Insert this change into the stack, below the release." | the PRs above it go back to draft at once, the CR joins and is ordered there; the stack is not mergeable until the Foreman reports it ready to merge again, and the notes of a release that waits for it name the change |
| "I merged #42." | the CR moves to `3-done`; a PR ready to merge that stops merging goes back to a Driver, which rebases it |
| "I accept CR-7's findings." | a CR that opened no PR (`findings ready`) ends done (`order accept`), after you saw its verdict and warnings; the findings you keep become inbox items |

Every order goes to the Foreman with an id, and `status` shows it until it is done; an order read
twice runs once. `status` keeps two lines: `orders pending` for the orders nothing has touched yet
(a note, a QA, the drop of a live CR), and one for those the CLI has applied, which the Foreman
still has to mark `order done`. `pause` waits until both are done. Without a Foreman, `order done
<O-k>` ends them so that `pause` can pass, but `close` needs a recorded steering transcript, here
the Foreman's: it prices the batch from it, and refuses without one unless you say yes to closing
with the cost unknown (`close --unpriced`, then `close --unpriced --yes`). An agent that is stopped
but whose transcript is gone or cannot be read passes on your word alone (`close --stopped <name>`),
not while its unit holds a live lease.

## When the batch is paused, and when you close it

When every CR has ended (merged, done, cancelled or abandoned), the CLI removes the merged and done CRs' worktrees and branches
and pauses the batch. You get the Completion report: the cost to date, what the batch did not
prove, and what is for you, with the offer of a retro, written only on your yes. The batch is **paused**: nothing runs, and it stays paused, however
long, until you say so.

> "Add the CSV export to this batch."

Several CRs can join a paused batch; it stays paused until the first one starts, then runs again and pauses again at the end, with the cost to date
grown. A paused batch still blocks a new plan: new work joins it. A CR you send to the running batch (see [Running batch or next batch](../README.md#running-batch-or-next-batch)) joins it by `order add`, before your close, and starts it again.

> "Close the batch."

Only on your word. The Chief of Staff runs the check: it refuses, naming the cause, while a CR is
not merged, done, cancelled or abandoned, an order is open, an agent of the batch still runs (one it recorded and still holds, or the current Foreman; one stopped without handing back, or whose transcript cannot be read, passes on your word; the session's other subagents and replaced Foremans are listed, not a block), or nothing at all
can be priced. When it passes, you see the final cost and what goes, and you say yes. Then the
batch's own files are deleted, each merged or done CR (and an abandoned release) moves to `5-archives`, and the dropped CRs' worktrees and branches are removed (an abandoned release keeps its own). Without your yes,
everything stays.

## Ask for user testing

> "Run QA on the CSV export."

During a batch, a QA driver uses the project as a user would, at the head of its default branch,
never an unmerged PR. It leaves its findings, its proof and its long tests in a `qa-<date>` folder
in the inbox: an ordinary item you triage, which holds no CR back. It takes a slot.

## Make a release

Say "release v1.4.0" along with the work, best in a stack batch. A release is a CR of the batch:
by default it waits for every other CR of the batch, those that join before it starts included (you
can change that until it acts: until it has a PR, a pushed branch, an approval, the procedure word,
a `go`, a publication or a merged release PR), starts once they are all handed back ready, and in a
stack or a
series its PR sits above them and below what it does not wait for. A batch may hold several releases:
they run one at a time, in the order you added them, and while one runs a ready CR it does not wait
for is not to be merged. You review the work and the release together, and merge the stack in one
action from the release PR or one PR at a time from the bottom; the release PR comes after what it
releases, and your merge starts your release procedure. In a parallel batch no branch holds all
the work before the merges, so the release is prepared after them, and your merge of its PR is the
go there too. The version is the one you settled when you filed the release; if you left it open,
the Release driver picks the best one and says why in the release PR. It never asks you.

Your project describes how it releases, in `AGENTS.md` or a document it links: a tag, a release commit, heavy checks, notes
edited by hand. chantier adds no procedure of its own; if yours is missing or unclear, the Chief
of Staff asks you and offers to write the answer in the project. If it has no long check on the
default branch's exact head before the version commit, the Chief of Staff asks whether to plan
one; your answer rules, chantier imposes no gate.

A Release driver follows that procedure and stops before each irreversible action, as your
procedure names them, until the release PR is merged and, where the procedure asks for a go, you
approve it; it pushes the release branch and opens the release PR, images included, without
stopping. If your procedure has no release PR, the Chief of Staff asks you, once the CRs it waits
for are merged, whether to run it. Release notes wait in the CR's folder from the start: you get a
link and can edit them while the release runs.

When a step finds a defect, the driver does not fix it: a fix CR goes to a CR Driver and, once it
is merged, the procedure starts again from its first step. For a release that may take several
attempts, you can allow more up front, always within a budget:

| You say | What it allows |
| --- | --- |
| "up to 3 releases without asking, budget $20" | for the release you name: the Foreman merges its PR for you, alone, and the steps your procedure asks a go for go ahead, up to that number of releases, within its own amount or the batch's budget |
| "merge the fixes yourself" | the Foreman merges a release's fixes ready to merge with `gh` or `glab`, by your project's method, if the forge gives it the rights |

The release's own PR is yours to merge, after what it releases. The Foreman merges it only under
that release's grant, alone, once every CR it waits for has ended and no open PR is below it (in a
stack it stays a draft until then); an approval never lets it, and no grant lets it merge another
CR's PR.

When the batch pauses, the Chief of Staff offers a retrospective, which covers a release of the
batch too. It is written only on your yes, and adds to the batch's cost: each problem met with its
long-term fix, one line each. You then pick the points to file. Each point is tagged for the
project or for chantier: a picked project point becomes an inbox item, a picked chantier point a
draft issue on chantier's GitHub repository.

## Recover after a restart

> "I restarted the app." · "Resume."

The Chief of Staff checks whether the Foreman is alive. If not, it tells you what it found and,
on your word, runs the preflight again and starts a new Foreman, which relaunches the Driver of
every CR still in progress, from its recorded state and worktree. Uncommitted work in a worktree
is kept. A CR whose old Driver's lease is not confirmed is taken again with `take --reclaim` once the
steering session checked with the host that the Driver ended; while the lease is live, only on your
word.

## Switch to direct mode

> "Switch the batch to direct mode." · "Take over the batch."

On your word, on a running or paused Foreman batch, whether its Foreman answers or not. A live
Foreman stops its Drivers and itself; a Foreman that does not answer has its session stopped by
you, or by the Chief of Staff on your yes on Claude Desktop, from the machine. The Chief of Staff
checks that each old Driver has ended, then takes over the batch and restarts each of those CRs
from its recorded state and worktree (a CR whose old Driver's lease is only not confirmed is taken
with `take --reclaim` once that check is done; while the lease is live, only on your word). Nothing is lost: queued CRs stay queued, and the pull
requests, branches and worktrees are kept. The old Foreman's spend stays in the batch's cost. The
batch can go back to Foreman mode on your word.

## On GitHub Copilot

Everything above works in a Copilot agent session the same way, with two differences: the
Foreman's heartbeat runs at the configured steering wake (four minutes by default) through `/every` (the Chief of Staff arms it, and asks
you to delete it when the batch is paused); and your own agents are named by their file in
`.github/agents/` or `~/.copilot/agents/`.
