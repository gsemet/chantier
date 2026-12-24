# How chantier works (simple, Foreman mode)

A CR is a change request: an idea, a bug, a feature, an intent. In Foreman mode a nested Foreman session steers each batch. You talk to one Chief of Staff, which reads the project's AGENTS.md: your rules and your gates; its Spec-writer writes the specification, on your word, and on an impactful CR a Spec critic checks it and never edits it. On your go the Chief of Staff starts one Foreman session per batch of changes; the Foreman starts Drivers; the CR driver runs short workers, any of which can be your own agent: Investigator, Coder, Inspector, which reads the diff before the commit, Verifier, which runs it at the pushed head, and Debugger; both the CR driver and the stack driver can run the conflict resolver. When you ask for a retro at a batch's pause, the Foreman starts a read-only retro critic, which checks the retro's points and drops by default. The Foreman runs the model configured for it, Sonnet 5.6 by default at effort medium (Copilot takes no effort). An optional Griller, another session of yours, grills and specifies the backlog beside the Chief of Staff.

## Header

```md
## 🏗️ How chantier works

Foreman mode: a Foreman session steers each batch.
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
NESTED SESSION
DRIVERS
WORKERS
```

## AGENTS.md

```md
## 📐 AGENTS.md

your rules, your gates
```

## Chief of Staff

```md
## 🤵 Chief of Staff

/chantier:chief-of-staff · desk or foreman
your session · stays free to talk while the batch runs
```

## Spec critic

```md
🧐 Spec critic
checks impactful specs,
never edits them
```

## Spec-writer

```md
✍️ Spec-writer
writes the spec,
in the background,
on your word
```

## Griller (optional)

```md
## 🔥 Griller

optional
another session of yours ·
grills and specifies the backlog ·
/chantier:griller
```

## Arrows Chief of Staff <-> Foreman

```md
📋 orders
🙋 asks
```

## Foreman

```md
## 👷 Foreman

one session per batch of changes · orchestrates
its configured model: Sonnet 5.6 by default,
effort medium (Copilot: no effort)
Foreman mode
```

## Retro critic

```md
🔬 Retro critic
read-only: checks
the retro's points,
drops by default;
the Foreman starts it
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

follows your
release procedure
```

## Workers

```md
🔦 Investigator
🔨 Coder
📏 Inspector
reads the diff,
before the commit
✅ Verifier
runs it, at the
pushed head
🔧 Debugger
➕ your agents
⛓️ Conflict
resolver
```

## Note under workers

```md
**Any role can run your own agent**, named in AGENTS.md.
```

## Planning folder note

```md
**Planning folder**: .agents/changes/ in the project, or in an external surface.
```
