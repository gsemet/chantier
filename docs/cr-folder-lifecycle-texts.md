# A CR is a folder that moves

A change request is one folder of Markdown files in the planning folder (.agents/changes/ or an external surface); its life is that folder moving from stage to stage, never copied, and gaining files on the way. A request from the intake (a Jira issue, a GitLab or GitHub issue, the chat, a Markdown file, QA or CR findings, or the retro points a read-only retro critic kept, filed on your word) is converted to Markdown and filed with chantier file into 1-inbox/<slug>/, with intake/ as received and 01-intent.md, the request summarised; 02-answers.md holds your answers if you are grilled, 03-change-spec.md the spec; they are written with you by the Chief of Staff, or by a Griller (optional, another session of yours). chantier triage moves a CR to 2-backlog/P1…P4/<slug>/; nothing new, you set its priority. chantier triage --ready moves a CR from 1-inbox or 2-backlog to 3-ready/<slug>/, where it waits for the next batch, specified or automatable. When the grill already answered the request, chantier triage --done moves it, on your word, from 1-inbox/, 2-backlog/ or 3-ready/ straight to 5-archives/<YYMMDD-HHMM>-<slug>/, done, with a delivery.md that holds the reason. To start its implementation, chantier open moves it into the batch, 4-batch/1-pending/<number>-<slug>/, where it gains STATUS.md and STATUS.json, written by the CLI; chantier take moves it to 2-actives/ when a Driver takes it, where it gains work/, written while it runs: notes, gate logs, the PR body, and for a release CR fix-<n>.md; and evidence/, the Verifier's proofs. Once its PR or MR is merged, chantier order merged moves it to 3-done/; a CR whose spec says it opens no PR (an analysis, a QA pass) is handed back with its findings, and on your word chantier order accept moves it to 3-done/, done; the findings you keep are filed back into the intake, one item each. When the batch is closed, chantier close moves it to 5-archives/<YYMMDD-HHMM>-<number>-<slug>/, where it gains a delivery.md (the PR and the merge time, or, for a done CR, its result, done without a PR, and the acceptance time); the batch's record, with a retro you asked for, is kept apart, in 5-archives/batches/batch-NN.json and batch-NN.md. In external mode, by the project setting, a cleaned copy of the archive (no work/, no logs) is also in the CR's PR. At any stage before the archive, chantier order drop moves it to 6-trash/, 2-backlog/Pn/ or 3-ready/ (the next batch), with its work.

## Header

```md
## 📁 A CR is a folder that moves

A CR is one folder of Markdown files in the planning folder (.agents/changes/ or an external surface).
Folder moves from stage to stage, never copied, gaining files on the way.
```

## Legend (top right)

```md
new in this stage
carried along
```

## Intake (left box)

```md
### 📨 Intake

🎫 Jira issue
🦊 GitLab · GitHub
💬 chat
📝 Markdown file
📝 QA · CR findings
🔬 kept retro points
filed on your word

the request, any source
```

## Moves (arrows between stages)

```md
chantier file                convert to markdown
chantier triage              set a priority
chantier triage --ready      waiting for the next batch
chantier open                start implem.
chantier take                a Driver starts
chantier order merged        PR/MR merged
(or accept)
chantier close               archive it
```

## Done from the grill (box above the 5-archives folder)

```md
chantier triage --done
from 1-inbox/, 2-backlog/ or 3-ready/:
the grill answered it; ☑️ done, on your word
```

## Stage headers

```md
### 📥 1-inbox/
filed, not prioritised

### 📋 2-backlog/
under P1…P4/, prioritised by you

### 🧰 3-ready/
waiting for the next batch

### 🏗️ 4-batch/
the project's one current batch · its own files stay beside the three states

### 1-pending/
in the batch, queued

### 2-actives/
taken by a Driver

### 3-done/
merged or done, until close

### 5-archives/
merged or done, named by that time
```

## 1-inbox folder (all new)

```md
📂 <slug>/

📁 intake/              as received
📄 01-intent.md         summarised
📄 02-answers.md        your answers
📄 03-change-spec.md    the spec
```

## 2-backlog folder (all carried)

```md
📂 <slug>/

📁 intake/              as received
📄 01-intent.md         summarised
📄 02-answers.md        your answers
📄 03-change-spec.md    the spec

nothing new · you set P1…P4
```

## 3-ready folder (all carried)

```md
📂 <slug>/

📁 intake/              as received
📄 01-intent.md         summarised
📄 02-answers.md        your answers
📄 03-change-spec.md    the spec

nothing new · the spec may be absent
```

## 1-pending folder (new: STATUS)

```md
📂 <number>-<slug>/

📁 intake/
📄 01-intent.md
📄 02-answers.md
📄 03-change-spec.md
📄 STATUS.md, .json
```

## 2-actives folder (new: work/, evidence/)

```md
📂 <number>-<slug>/

📁 intake/                          as received
📄 01-intent.md                     summarised
📄 02-answers.md                    your answers
📄 03-change-spec.md                the spec
📄 STATUS.md, .json                 where it stands
📁 work/                            while it runs
  └ notes · gate logs · PR body
  └ fix-<n>.md                     release CR
📁 evidence/                        Verifier proofs
```

## 3-done folder (nothing new)

```md
📂 <number>-<slug>/

📁 intake/
📄 01-intent.md
📄 02-answers.md
📄 03-change-spec.md
📄 STATUS.md, .json
📁 work/
📁 evidence/

nothing new · merged or done
```

## 5-archives folder (new: delivery.md)

```md
📂 <YYMMDD-HHMM>-<number>-<slug>/

📁 intake/                          as received
📄 01-intent.md                     summarised
📄 02-answers.md                    your answers
📄 03-change-spec.md                the spec
📄 STATUS.md, .json                 where it stands
📁 work/                            while it runs
  └ notes · gate logs · PR body
  └ fix-<n>.md                     release CR
📁 evidence/                        Verifier proofs
📄 delivery.md                     PR or done, time
```

## Archive, two places (box under the 5-archives folder)

```md
The archive, in two places
📄 delivery.md (PR or done, time) travels with it
· the planning folder's 5-archives/
· external: by project.md's setting, a cleaned copy
  in the CR's PR (no work/, no logs)
· batches/batch-NN.json, .md: the batch's record
```

## Note under the 1-inbox folder

```md
written with you by
🤵 the Chief of Staff, or a
🔥 Griller (optional)
```

## Trash (bottom)

```md
chantier order drop

### 🗑️ 6-trash/
order drop → 6-trash/, 2-backlog/Pn/ or 3-ready/ (the next batch), with its work
```
