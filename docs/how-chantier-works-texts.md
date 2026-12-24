# How chantier works

A CR is a change request: an idea, a bug, a feature, an intent. You talk to one Chief of Staff, which reads the project's AGENTS.md: your rules and your gates. An optional Griller, another session of yours, grills and specifies the backlog beside the Chief of Staff. On your word that a CR is grilled enough, its Spec-writer writes the Change Specification, in the background; on an impactful CR a Spec critic checks it and never edits it. On your go the Chief of Staff starts the batch in one of two modes. In Foreman mode, a nested session, one Foreman per batch, not recommended in a remote session, the conversation with the Chief of Staff stays fully dynamic and natural; the Foreman runs the model configured for it, Sonnet 5.6 by default at effort medium (Copilot takes no effort). In direct mode the Chief of Staff plays the Foreman's role in the same session: it works in a remote session, but it cannot grill while the batch runs, so use a Griller session. The steering session starts Drivers; the CR driver runs short workers: Investigator, Coder, Inspector, which reads the diff before the commit, Verifier, which runs it at the pushed head, and Debugger; the Pruning driver (mutation testing) runs the same workers on a pruning CR, a campaign that removes useless tests, and opens a PR as the CR driver does; both the CR driver and the stack driver can run the conflict resolver. When you ask for a retro at a batch's pause, the steering session, in either mode, starts a read-only retro critic, which checks the retro's points and drops by default. When a stack is ready to merge, and again near a batch's end, the Chief of Staff offers a demo and, on your yes, starts a demo driver, which prepares the visit; the Chief of Staff then guides you through it, and you click. The project harness, AGENTS.md and its encoded rules, always prevails and can define custom agents or skills. The chantier Python CLI frames them: the change-request lifecycle, the limits and the means to synchronise. It writes only in the planning folder (.agents/changes in the project, or an external planning surface), as JSON and Markdown; in a planning surface, the Chantier Board (its API, the forge reader and the planning sync, drawn in chantier-board.svg) commits and pushes it. Foreman mode runs in Claude Desktop, a Copilot SDK host or T3 Code; direct mode in any Claude Code entry point, a Copilot agent session or a T3 Code thread.

## Header

```md
## 🏗️ How chantier works

One office to talk to; the agents do the work.
```

## Unit of work (top right box)

```md
## **CR** = Change Request

an idea, a bug, a feature, an intent
```

## Lanes

```md
MAIN SESSION
GRILLER
STEERING
DRIVERS
WORKERS
```

## AGENTS.md

```md
## 📐 AGENTS.md

your rules, your gates
```

## Spec critic

```md
🧐 Spec critic
checks an impactful CR's spec,
never edits it
```

## Spec-writer

```md
✍️ Spec-writer
writes the Change Specification,
in the background, on your word
```

## Chief of Staff

```md
YOU
```

```md
## 🤵 Chief of Staff

/chantier:chief-of-staff · foreman or direct
your session · questions, prototypes, change requests
```

## Griller (optional)

```md
## 🔥 Griller

optional
another session of yours ·
grills and specifies the backlog,
beside the Chief of Staff
/chantier:griller
```

## Demo driver

```md
🎬 Demo driver
prepares the demo
of a stack or a
batch · started by
the Chief of Staff,
on your yes
```

## Retro critic

```md
🔬 Retro critic
read-only · checks
the retro's points,
drops by default ·
started by the
steering session
```

## Arrow steering session -> Retro critic

```md
the steering session
(either mode)
```

## Arrows Chief of Staff <-> Foreman mode

```md
📋 orders
🙋 asks
```

## Arrow Chief of Staff -> direct mode

```md
same session
```

## Foreman mode (left half)

```md
## 👷 Foreman mode

a nested session · one per batch
fully dynamic, natural talk with the Chief of Staff
not recommended in remote
its configured model: Sonnet 5.6 by default,
effort medium (Copilot: no effort)
```

## Direct mode (right half)

```md
## 🤵 direct mode

the Chief of Staff plays the Foreman's role
works in a remote session
no grill while the batch runs:
use a 🔥 Griller session
```

## Drivers

```md
## 🚜 CR driver

takes one CR
to completion
```

```md
## 🧱 Stack driver

responsible for
PR/MR stacks
```

```md
## 🦺 QA driver

tests like a user
```

```md
## 🚚 Release driver

follows your procedure
monitors deployment
```

## Workers

```md
🔦 Investigator
🔨 Coder
📏 Inspector
reads the diff, before the commit
✅ Verifier
runs it, at the pushed head
🔧 Debugger
➕ your agents
⛓️ Conflict resolver
```

## Note under workers

```md
**Project harness** (AGENTS.md, encoded rules) always prevails and can define custom agents or skills.
```

## Storage

```md
## 🗄️ planning folder: .agents/changes/ or an external surface

1-inbox → 2-backlog → 3-ready → 4-batch → 5-archives · 6-trash
```

## chantier CLI

```md
## chantier

Python CLI
```

```md
## 🔄 CR lifecycle

open, take, ship, pause
```

```md
## 🚧 Limits

slots, budget, rounds
```

```md
## 📣 Sync

order, status
```

## Chantier Board (in the chantier box)

```md
🖥️ Chantier Board
forge reader · planning sync
chantier-board.svg
```

## Coding Agents

```md
## Coding Agents

👷 Foreman mode
Claude Desktop · T3 Code ·
Copilot SDK host
🤵 direct mode
any Claude Code entry point ·
Copilot agent session · T3 Code
```
