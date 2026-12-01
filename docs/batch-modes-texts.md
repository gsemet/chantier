# Batch modes: parallel, series and stack

A batch has one of three modes. Parallel, `open`'s default (the Chief of Staff asks you for the shape at the opening and recommends one): every CR starts from the default branch at once and every PR is on the default branch; the first one ready to merge wins and the user merges in the order things become ready to merge; after each merge, every PR still open is rebased onto the default branch and checked again. Series: the CRs have a precise order; the next CR starts once the previous one is handed back, from the previous CR's pushed branch, and its PR is a draft; once the previous one is merged, the next one is rebased onto the default branch and turns ready to merge; the Chief of Staff guides the user merge by merge; on request a series switches to a stack. Stack: parallel with a stack driver; every CR starts at once, the PRs go each on the previous one and the stack driver makes one native stack on the forge as soon as two PRs are handed back ready, and the CRs started afterwards are built on it; the user merges it in one action from the top PR or one PR at a time from the bottom, each release above the CRs it waits for. A change inserted into a stack ready to merge: the PRs above go back to draft, insert, restack, update the stack on the forge, verify, then the PRs turn ready to merge.

## Header

```md
🔀 Batch modes
Three ways to relate the pull requests of one batch: who starts when, on which base, and who merges what, when.
```

## Parallel lane

```md
Parallel
(`open`'s default)
Ask: the Chief of Staff asks you.
Every CR starts at once,
from the default branch.
The first one ready to merge wins: you
merge in the order things
become ready to merge, unless told
otherwise.
time
CR A
CR B
CR C
CR A on main
to merge
you merge A
CR B on main
to merge
rebase + checks
you merge B
CR C on main
rebase + checks
to merge
rebase + checks
you merge C
After each merge, every open PR is rebased
onto main and its checks run again.
```

## Series lane

```md
Series
(on request)
Ask: "run these in series".
The CRs have a precise order.
The next one starts once the
previous one is handed back, on its
branch, as a draft. After the
previous one merges, it is
rebased on main and turns
ready to merge. The Chief of Staff
guides you merge by merge.
time
CR A
CR B
CR C
CR A on main
to merge
you merge A
CR B on A (draft)
rebase
to merge
you merge B
CR C on B (draft)
rebase
to merge
you merge C
On request: switch to any other mode, at once:
order mode --note parallel|series|stack; merged CRs never change.
```

## Stack lane

```md
Stack
(on request)
Ask: "build a stack of these".
Parallel, with a stack driver:
every CR starts at once, the
PRs go each on the previous
one, then one native stack on
the forge. You merge it at once
from the top, or one by one.
time
CR A
CR B
CR C
CR A on main
CR B on main
CR C on main
stack
driver
stacks
ready to merge on main
ready to merge on A
ready to merge on B
you merge: stack, or one by one
one stack, merged from the top or one by one, releases above their CRs
insert: drafts above, insert, restack, stack, verify, ready to merge
```

## Legend

```md
CR driver works
ready to merge
PR in draft or driver on a draft
rebase, checks, restack
you merge
```
