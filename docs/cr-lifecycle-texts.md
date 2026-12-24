# Life of a change request

Every change request, from Jira, a GitLab or GitHub issue, the chat, a Markdown file or a finding, is filed by the chantier CLI and lands in one Markdown file, 01-intent.md, in 1-inbox. A CR is usually implemented in a pull or merge request (PR/MR). Some CRs do not translate to a PR. The Chief of Staff, or a Griller (optional, another session of yours), triages it with you: drop it to 6-trash, archive it straight to 5-archives as done when the grill already answered the request (chantier triage --done, on your word), send it straight to the backlog when it is automatable with a short spec, start the spec-writer agent, which the Chief of Staff or a Griller starts, in the background, on your word that the CR is grilled enough, to write a Change Specification, which on an impactful CR a spec critic agent (🧐) checks first, the Chief of Staff or the Griller having the fixes that need no decision of yours applied through the spec-writer before you see it and asking you the critic's questions with the specification's own, and which you review until approved, or grill you (a Griller may too) and record your answers in 02-answers.md before triaging again. When the CR comes from a ticket, the Chief of Staff drafts a comment, a plan and a demo for its reporter, and posts them on your yes for that ticket; it proposes a one-line link when the PR opens, and the PR names the ticket in its Issues References. A prototype may feed your review: the destination, shown, such as a UI mockup or a vibe-coded app, often made by you, outside this cycle. In 2-backlog you set its priority, P1 to P4. When the CR is grilled enough, you choose where it goes: the next batch (3-ready, the default) or, while a batch is open, the running batch (4-batch/1-pending). The chantier triage command moves a CR to the backlog; chantier triage --ready moves it to 3-ready, where it waits for the next batch. On your go, the Chief of Staff opens a batch in 4-batch with chantier open, which queues the CRs in 1-pending; the steering session, the Foreman, or the Chief of Staff itself in direct mode (chantier open --direct), whose heartbeat loop runs chantier status --refresh, queues the CR and hands it with chantier take to a CR driver, runs it in its own worktree and branch: when the code is unfamiliar, an Investigator maps it before round 1; then rounds of Coder and Inspector until the driver approves the implementation, at most three rounds. Then a rebase, the gate and ship open the PR, so the gate passes on the final head; CI and a Verifier at the pushed head follow, and a red check or a failed verification is a new round. A driver starts two more workers only when needed: a Debugger, when a red check's cause is not plain, which hands over a diagnosis, not a fix; and a Conflict resolver, when a rebase conflicts, which resolves it, never by a merge, keeping both sides' intent. chantier take moves each CR to 2-actives. The driver hands back ready, you merge, and chantier order merged moves the CR to 3-done. A CR whose specification says it opens no PR (an analysis, a QA pass) is handed back with its findings, findings ready (🔵), the Verifier checking the worktree's head; on your word chantier order accept moves it to 3-done, done (☑️), and the findings you keep go back to the intake. A pruning CR (kind: pruning, mutation testing) is handed by chantier take to a Pruning driver, which writes a campaign plan and waits for your yes, then follows the CR driver's path to a PR you merge; it stands in a stack only when the Stack driver places its PR there, and the findings you keep go back to the intake. With a stacked batch, a Stack driver orders, restacks and ships the PRs, runs the heavy CI once at the top and hands each CR back ready. On your request, at any time of the batch, the Foreman starts a QA driver that uses the head of the default branch as its user would, never an unmerged PR; its findings come back to the intake. The batch has three parts, all started by the Foreman: quality assurance, implementation and release. Once the CRs it waits for are handed back ready under it (series, stack) or have ended (parallel), the Foreman hands the release CR to a Release driver with chantier take; it runs your release procedure and its checks, and asks the Foreman before merging the release PR, which chantier release go allows on your approval or grant. A failed step writes fix-n.md, which becomes a fix CR on your go, unless your grant covers it; the fast track takes up to three fixes per release. A CR driver makes the targeted fix. A fix merges on its own only under your fix grant, an exceptional authorisation for this release's fixes, always bounded by a budget: the Foreman merges it within the granted budget; otherwise you merge it. Either way, the Release driver resumes to finish the release. Once released, the Release driver may monitor the deploys, on package registries, pages and the like, notes each problem it met, facts only, for a retro you may ask for at the batch's next pause, and hands back ready; the release CR goes to 3-done. Once every CR has ended (merged, done, cancelled or abandoned), the CLI removes the merged and done CRs' worktrees and branches and pauses the batch itself: the batch is paused, and its STATUS.md becomes the exit report, with the cost to date; the Foreman sends it as final to the Chief of Staff, who shows you the report and the cost, and offers you a retro. Only on your yes does the Foreman draft the retro points (each problem met with its long-term fix, one line each), the release's points among them; a retro critic (🔬), read-only, which the steering session starts, checks each point against its sources and answers keep, merge or drop, dropping by default; the kept points are appended to 4-batch/retro.md and the dropped ones are listed apart. The Chief of Staff then shows you the kept retro points only, the steering session adding no recommendation or ranking of its own, before any close, the dropped list being shown on request; only a point you pick is filed, a project point in 1-inbox and a chantier point as a GitHub issue posted on your yes (in chantier's own repository, an inbox item). The batch stays paused and takes new CRs: new CRs join it, and the first take sets it running again, and it pauses again at the end. Only on your later word ("close the batch") and your yes does the Chief of Staff run chantier close, the check, then chantier close --yes, which moves each CR of 3-done to 5-archives and deletes the batch's own files. The batch itself, running, paused, closed, is drawn in batch-lifecycle.svg. A blocked driver hands back to the Foreman, which may raise the question to the Chief of Staff, who asks you and sends orders back. A CR that waits on something outside the batch is parked by the steering session (its slot is freed, it comes back on top once its wait is cleared), and order hold keeps a live CR out of the order without leaving the batch. A bug found outside the CR's scope goes to the Foreman too, which judges: the driver takes it into the CR, the Foreman raises it to the Chief of Staff, who presents it to you for a decision, or the Foreman files it as a finding in the intake. So work comes back to the intake: often several findings from QA, bugs from implementation, and the retro points you picked, which passed the retro critic first; from there the loop starts again. At any time, chantier order drop moves a CR to 6-trash, 2-backlog/Pn or 3-ready (the next batch), with its work. The chantier CLI gives guidance and feedback to agents and writes a human-readable STATUS.md.

## Header

```md
## 🔄 Life of a change request

Every Change Request (CR) lands in one Markdown file; the CR folder moves and is enriched with prototype, spec and reports.
A CR is usually implemented in a pull or merge request (PR/MR).
Some CRs do not translate to a PR.
```

## Legend

```md
👤 you
🤵 Chief of Staff
🔥 Griller (optional)
👷 Foreman (🤵 Chief of Staff in direct mode)
🚜 driver
🔨 worker · ✍️ spec-writer · 🧐 spec critic
🔬 retro critic
⌨️ chantier CLI
📄 file · 📁 folder
📨 intake
```

## Lanes

```md
PLANNING
QUALITY ASSURANCE
IMPLEMENTATION
RELEASE
PAUSE
RETRO LOOP
```

## Intake (red)

```md
## 📨 Intake

🎫 Jira issue
🦊 GitLab · GitHub
💬 chat
📝 Markdown file
📝 findings

kept as received,
never edited
```

## chantier file

```md
chantier
file
```

## 01-intent.md

```md
## 📄 01-intent.md

the request,
summarised

in 1-inbox/
```

## Triage

```md
## ⚖️ Triage

🤵 or 🔥
with you
```

## Griller (optional note in the planning lane)

```md
## 🔥 Griller, optional

another session of yours,
same planning, never a batch
```

## Triage branches (blue pills)

```md
drop
⚡ automatable · short spec
☑️ answered: triage --done → 5-archives/
📐 needs a spec
❓ needs clarification
```

## 6-trash

```md
🗑️ 6-trash/
```

## Spec loop

```md
## ✍️ spec-writer writes

03-change-spec.md
🤵 or 🔥 starts it on your word
```

```md
🧐 spec critic

checks the spec
impactful CRs · 🤵 or 🔥
fixes first
```

```md
## 👤 you review

the spec
```

```md
✏️ needs revision
✅ approved
```

```md
## 🎫 ticket summary

comment · plan · demo
posted on your yes
```

## Prototype (note beside the review)

```md
## 🎨 prototype

the destination, shown: a UI mockup, a vibe-coded app…
often made by you, outside this cycle
```

## Clarification loop

```md
## 🤵 or 🔥 grills you

with recommended answers
```

```md
## 👤 you answer

→ 02-answers.md
```

```md
↩ triage again
```

## chantier triage

```md
chantier triage
```

## 2-backlog

```md
## 📋 2-backlog/

P1…P4, set by you
```

## 3-ready

```md
chantier triage --ready
```

```md
## 🧰 3-ready/

waiting for the next batch
```

## Destination choice (note)

```md
at “grilled enough?”
you choose: the next batch
(3-ready/) or, with a batch
open, the running batch
(1-pending/)
```

## Your go

```md
## 👤 your go

on the CRs you pick
```

## Opens the batch

```md
## 🤵 opens the batch

4-batch/
```

## Foreman

```md
## 👷 Foreman

processing queue · starts every driver
```

```md
⏱ /loop · chantier status --refresh
chantier open
chantier take
```

## CR driver

```md
## 🚜 CR driver

worktree · isolated branch
```

## Investigator (optional)

```md
## 🔦 Investigator

when the code is unfamiliar
```

## Workers started only when needed

```md
🚜 a driver starts these two only when needed:
```

```md
## 🔧 Debugger

a red check, cause not plain:
a diagnosis, not a fix
```

```md
## ⛓️ Conflict resolver

a rebase conflicts: resolves it,
keeps both sides' intent
```

## Rounds

```md
## 🔨 Coder

implement the spec
```

```md
## 📏 Inspector

review against the spec
```

```md
## implem. approved?
```

```md
no
🔁 FIX-REQUIRED → next round (≤ 3)
yes
rounds out
```

## Blocked

```md
## ⛔ blocked

question, approval, budget…
```

```md
🚜 CR driver
asks Foreman
```

## Bug found

```md
## 🐞 bug found

outside the CR's scope
```

```md
👷 Foreman
files bugs as findings
```

```md
## 🤵 Chief of Staff

asked by Foreman; may raise to you
```

```md
👷 Foreman
may raise
```

```md
🤵 Chief of Staff
orders
```

## Ship

```md
## 🚀 push · PR

rebase, gate, ship
```

```md
## 🧪 CI

green?
```

```md
## ✅ Verifier

at the pushed head
```

```md
🔴 a new round
```

```md
## 🚜 handback

ready + PR link
```

## Stack (optional)

```md
## stacked?
```

```md
yes
no
```

```md
## 🧱 Stack driver

order · ship · one forge stack
```

```md
✅ ready, per CR
```

```md
🔵 no PR: findings ready → 👤 you accept → ☑️ done
```

```md
## 👤 you merge
```

```md
## 📦 3-done/

on `order merged` · `accept`
```

## QA (optional)

```md
👤 You
ask for QA
```

```md
## 🔍 QA?
```

```md
## 🦺 QA driver

uses the project's head as a user
```

```md
📝 findings
```

## Release

```md
chantier take
```

```md
👷 Foreman
merges release PR only under auto
```

```md
## 🚚 Release driver

runs your procedure · checks
```

```md
## 🚀 released?
```

```md
📝 fix-<n>.md
✅ yes
```

```md
👤 your go
unless granted
```

```md
## 🧯 fix CR

fast track · ≤ 3 fixes per release
```

```md
## 🚜 CR driver

targeted fix
```

```md
## fix grant?
```

```md
yes
no
```

```md
👷 Foreman merges
within the granted budget
```

```md
👤 you merge
```

## After release

```md
## 📡 monitor deploys

(optional) · registry, pages…
```

```md
## 📝 problem: notes

the release's, facts only
```

```md
📝 its points join
a retro you ask for
```

```md
## 🚚 handback

ready · release link
```

```md
## 📦 3-done/

release CR
```

## Pause

```md
👷 Foreman
every CR has ended
```

```md
chantier pause
```

```md
## 📊 STATUS.md

exit report · cost to date
```

```md
👷 Foreman
sends final
```

```md
## 🤵 Chief of Staff

report + cost to date
```

```md
## 👤 your word

later, to close it
```

```md
chantier close
```

```md
then close --yes: each CR of 3-done/ → 5-archives/,
the batch's record, with any retro, in 5-archives/batches/,
the batch's own files are deleted
```

```md
⏸️ the batch is paused; new CRs join it, and the first take sets it running again
```

## Retro loop

```md
👷 on your yes, Foreman drafts points
```

```md
## 📝 retro-points.md

the retro's draft points,
the release's among them
```

```md
## 🔬 retro critic

read-only · keep, merge or drop
drops by default, checks sources
started by the steering session
```

```md
## 📝 4-batch/retro.md

the kept points only
dropped: retro-dropped.md
```

```md
## 🤵 shows the kept points

before any close, with ideas;
the steering session adds no
recommendation or ranking;
dropped list shown on request
```

```md
## 👤 your pick

what is filed
```

```md
project point → 1-inbox/
```

```md
🐙 chantier point: GitHub issue
posted on your yes
(chantier itself: an inbox item)
```

## Footer

```md
chantier CLI gives guidance and feedback to agents, writes human-readable STATUS.md.
The batch itself: running → paused → closed, in `batch-lifecycle.svg`.
At any time: `order drop` → `6-trash/`, `2-backlog/Pn/` or `3-ready/` (the next batch), with its work.
```
