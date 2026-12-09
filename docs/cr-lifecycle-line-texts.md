# Life of a change request, in one line

A change request (CR) goes through ten steps, in one line, from your request to your merge, and each step names who acts. Intent: you. Grill: the Chief of Staff or a Griller, with you. Spec: the spec-writer. Spec critic, drawn dashed because it does not always run: the spec critic, when impactful. Driver: the CR driver, with its Coder, Inspector and gate. Ready locally, drawn dashed and rare, no PR yet: the driver hands back. PR in draft: the driver opens the PR, then CI runs. Verifier: the Verifier, at the pushed head. Ready to merge: the driver, or the stack driver, takes the PR out of draft. You merge the PR/MR. A CR whose spec says it opens no PR (an analysis, a QA pass) takes a shorter way: the driver hands back its findings, findings ready (🔵), the Verifier checks the worktree's head, and you accept them: the CR is done (☑️).

## Header

```md
## 🔄 Life of a change request, in one line

From your request to your merge, step by step, and who acts at each step.
```

## Legend

```md
👤 you · 🤵 Chief of Staff · 🔥 Griller (optional) · ✍️ spec-writer · 🧐 spec critic · 🚜 driver · 🔨 worker · 🧱 stack driver
```

## Steps

```md
## Intent

👤 you
```

```md
## Grill

🤵 or 🔥,
with 👤 you
```

```md
## Spec

✍️
spec-writer
```

```md
## Spec critic

🧐 spec critic
when
impactful
```

```md
## Driver

🚜 CR driver
🔨 Coder ·
📏 Inspector
gate
```

```md
## 🟣 Ready locally

🚜 hands
back
rare:
no PR yet
```

```md
## 🟤 PR in draft

🚜 opens
the PR,
then 🧪 CI
```

```md
## Verifier

✅ Verifier
at the
pushed
head
```

```md
## 🟢 Ready to merge

🚜 or 🧱,
out of draft
```

```md
## 👤 you merge

the PR/MR
```

## No PR

```md
No PR (an analysis, a QA pass): 🚜 hands back 🔵 findings ready · ✅ Verifier at the worktree's head · 👤 you accept → ☑️ done
```
