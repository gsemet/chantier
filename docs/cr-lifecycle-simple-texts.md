# Life of a change request, in short

A change request (CR) is one folder in .agents/changes/ and usually becomes one pull or merge request (PR/MR). Agents do the work; you decide at four points: triage, spec, go and merge. Plan, with the Chief of Staff: a request from the intake (Jira, GitLab, GitHub, the chat or a finding) is filed in 1-inbox/; you triage it with the Chief of Staff (or a Griller, optional), who drops it or clarifies it, or, when the grill already answered the request, archives it straight to 5-archives/ as done (triage --done, on your word); on your word the spec-writer, started by the Chief of Staff or a Griller, writes the spec, 03-change-spec.md; on an impactful CR a spec critic (🧐) then checks it before you approve it, its fixes going back to the spec-writer and its questions coming to you; it then waits in 2-backlog/ with a priority P1 to P4, or in 3-ready/ for the next batch, or, while a batch is open, joins the running batch, as you choose when it is grilled enough, until your go. Build, run by the Foreman, or by the Chief of Staff in direct mode, in 4-batch/: one CR driver per CR, in its own worktree and branch, runs rounds of a Coder and an Inspector, at most 3; it rebases, passes the gate and ships a PR; CI and the Verifier check the pushed head, and a red result starts a new round. A CR whose spec says it opens no PR (an analysis, a QA pass) is handed back with its findings, findings ready (🔵), and the Verifier checks the worktree's head. Merge: you merge the PR and the CR moves to 3-done/, or, with no PR, you accept its findings (order accept) and it is done (☑️) in 3-done/; either way it moves to 5-archives/ at close, with its final status, and the findings you keep go back to the intake. Optional: the stack driver orders, restacks and ships stacked PRs; on your request a QA driver uses the project's head as a user; the release driver runs your release procedure, with at most 3 fix CRs. Out-of-scope bugs and QA findings go back to the intake as findings. The retro points take another way, only when you say yes to the retro offered at a batch's pause, which covers the release too: a read-only retro critic (🔬) checks each one against its sources and keeps, merges or drops it, dropping by default, and only the kept points you pick go on: a project point to the intake, filed in 1-inbox/, while a point about chantier itself becomes a GitHub issue instead, posted on your yes. Each stage is a folder; the chantier CLI moves it. At any time, chantier order drop moves a CR to 6-trash/, 2-backlog/Pn/ or 3-ready/ (the next batch), with its work.

## Header

```md
## 🔄 Life of a change request, in short

One CR, one folder, usually one PR/MR. Agents do the work; you decide at four points: triage, spec, go, merge (or accept).
```

## Legend

```md
👤 you · 🤵 Chief of Staff · ✍️ spec-writer · 🧐 spec critic · 🔥 Griller (optional) · 👷 Foreman · 🚜 driver · 🔨 worker · 🔬 retro critic
```

## Phases

```md
PLAN · 🤵 Chief of Staff, or a 🔥 Griller (optional), with you
BUILD · 👷 Foreman runs the batch
or 🤵 the Chief of Staff, in direct mode
MERGE
```

## Plan

```md
## 📨 Intake

Jira, GitLab, GitHub,
chat, findings
```

```md
## ⚖️ Triage

🤵 or 🔥 with 👤 you
drop · clarify · spec
answered: done → 5-archives/
1-inbox/
```

```md
## 📐 Spec

✍️ spec-writer writes
03-change-spec.md
🧐 critic checks impactful CRs
👤 you approve
1-inbox/
```

```md
## 📋 Backlog

P1…P4, set by you,
or the next batch, or the
running batch, as you choose;
👤 your go starts it
2-backlog/ · 3-ready/
```

## Build

```md
## 🚜 CR driver

own worktree · branch
🔨 Coder ⇄ 📏 Inspector
4-batch/ · ≤ 3 rounds
```

```md
## 🚀 PR

rebase · gate · ship
🧪 CI · ✅ Verifier
or no PR: 🔵 findings ready
4-batch/
```

```md
🔴 red → new round
```

## Merge

```md
## 👤 you merge

the PR/MR
→ 3-done/
no PR: you accept,
☑️ done
```

```md
## 📦 Archived

final status
at close
5-archives/
```

## Optional

```md
OPTIONAL
```

```md
## 🧱 Stack driver

orders, ships, one forge stack
```

```md
## 🦺 QA driver

on request, uses
the head as a user
```

```md
## 🚚 Release driver

your procedure
≤ 3 fix CRs
```

## Findings

```md
🐞 out-of-scope bug
findings
📝 findings go back to the intake
retro points: only on your yes
🔬 retro critic · read-only
keep, merge or drop · drops by default
checks each point against the sources
👤 your word
you pick what is filed
a project point → the intake
a chantier point instead: a GitHub issue,
posted on your yes
```

## Footer

```md
Each stage is a folder in the planning folder (.agents/changes/ or a surface); the chantier CLI moves it. At any time: order drop → 6-trash/, 2-backlog/Pn/ or 3-ready/ (the next batch), with its work.
```
