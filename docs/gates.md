# Your gates

The fast gate and the long gate that guard every change, and how to declare them.

Two checks guard every change, in any project. You declare them in your `AGENTS.md`.

- **The fast gate** (a short check): what the Coder runs after every round, and the Inspector may
  run to check a claim. It should take seconds to a minute: lint, type check, the tests near the
  change. The Driver also runs it once more before the CR's first push, at the rebased head, unless
  your project writes in its `AGENTS.md` that the PR's CI is its pre-push gate. Your project may
  also name an extra pre-push check in its `AGENTS.md`: it runs at the same time and the same way
  (one command per item, never through `chantier gate`).
- **The long gate**: the full check the Driver runs once before the PR with `chantier gate`,
  as many at once as your `chantier.yaml` allows (one by default, see below); when more wait,
  the CR you merge next goes first in a stack or series batch, then those the Foreman moved
  first, then arrival order. `handback ready` requires it passed at the PR's head (or carried
  over a clean rebase), and the Verifier's `VERIFIED` there. `VERIFIED` is refused while a point the
  specification numbers under its evidence heading (`C1`, `C2`, ...) has no line in the Verifier's
  `work/verify.md`; a line saying `UNVERIFIED` with its reason is enough. The gate carries over a clean rebase that
  leaves the patch unchanged: `ship` proves it with git, by the exact patch-ids of the CR's own
  commits, and records it. The verdict carries on a looser test (the same added and removed lines, each in its
  place, context aside), so the two can carry separately: a clean move owes no new inspector or verifier. A carry that crosses another CR of the batch, one that came below
  since the run, or one git cannot read, leaves the long gate owed on a CR with no CR above it (each part's top in a
  stack; every CR of a parallel or series batch). CI still runs at the new head. One command may
  serve as both gates. The fast gate is never run through `chantier gate`.

For a change request whose Driver runs on [another
machine](configuring-a-project.md#a-driver-on-another-machine), `chantier gate` runs there, in its
worktree, with the commands the main machine's `chantier.yaml` names, and the Board records the
result. That machine counts its own long gates, `long_gate.parallel` at once, in arrival order
(`gate --first` orders the main machine's queue only), and its Driver stops one with `gate --stop`.
When the Board does not answer at the end of a gate, the result is kept there, and `gate <cr>
--resend` sends it with no second run.

The long gate is declared in two places: your `AGENTS.md` names it, and the code repository's root
`chantier.yaml` (`long_gate.commands`) holds its command; a planning surface's `commands` are
ignored. `chantier gate` runs only a name given there, never a free command. Declare the gates
with one line each, the exact commands, one command per item, never chained with `&&` or `;`
(the Driver passes each name as its own argument to `chantier gate`, so it runs the same way on
every OS):

```markdown
- Fast gate (after each change): `npm run lint`, `npm test -- --changed`.
- Long gate (before a pull request): `npm test`.
- Before the first push, for a change under `src/`: `<cmd>`.
- A change to the docs alone needs no long gate.
```

```yaml
# chantier.yaml, at the code repository's root
long_gate:
  commands:
    tests: npm test
```

An exemption (the last line) and a project with no long gate at all (`This project has no long
gate: <why>`) are written there too: the Driver quotes that rule with `handback ready
--no-gate`, and the Foreman (or the Chief of Staff steering) checks it. A rule that is not
written is a question for you, never a pass.

A project whose CI runs the long suite faster than the machine may name that pipeline job as its
long gate instead:

```markdown
- Long gate: the pipeline's `test` job, green at the PR's head.
```

The Driver then runs no local gate, waits for that job on the forge and quotes the rule with
`--no-gate`, and the Foreman (or the Chief of Staff steering) reads the job's state at the PR's
head. A project with no CI, or whose runner is the same slow machine, gains nothing. GitLab and
Copilot: unproved.

A long gate that is isolated per worktree (its own ports, folders and services) can run several at
once with `long_gate:` then `parallel: <n>` in `chantier.yaml`; the number is what your machine
carries. With no such key the long gates run one at a time.

To have chantier declare them, say "init" (the tour looks for both gates and proposes the exact
lines), or tell the Chief of Staff "our long gate is `<command>`". Either writes them only on
your yes.
