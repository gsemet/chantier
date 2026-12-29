# Configuring a project

chantier needs no setup: with nothing written, every role runs the plugin's agent on its shipped
models. This page lists the places where a project says otherwise, and how to have chantier listen
to your comments on GitHub issues.

## Where a project is configured

- The `chantier` section of your `AGENTS.md`: the extra review steps, the release procedure and,
  with an [external planning surface](planning-modes.md), `planning:`. Your gates are declared in
  the same file ([Your gates](gates.md)).
- The `demo:` line of that section says how to start your project for a demo, the guided visit of
  what a stack or a batch delivers, which the Chief of Staff offers before a stack's merge and at
  a batch's end: `- demo: <how to run it, or the file that says it>`. It is a pointer, never a
  review step. Name a file as code, `` - demo: `docs/demo.md` ``, not as a Markdown link: every
  role loads the `.md` files that `AGENTS.md` links with the project's rules, and a link to the
  recipe would put it in each of them. With no line, the demo uses your docs and the Chief of Staff
  asks you about the gap, offering the line.
- `chantier.yaml` (or `chantier.yml`): roles, agents, models, limits and the settings below. It is
  read in layers, above the plugin's shipped defaults; a layer carries only what it changes
  ([Your own agents and models](agents-and-models.md#the-layers)).
- Models: `chantier models` shows each role's lists and the layer that set each, and
  `/chantier:configure` asks you about them and the context size in the chat, then writes your
  project's `chantier.yaml` after your yes.
- The long gate's command: `long_gate.commands` in the code repository's root `chantier.yaml`
  ([Your gates](gates.md)).

You can also say what you want to the Chief of Staff: it writes the file on your yes.

## Listening to GitHub issues

While a project listens, your `/chantier` comments on its GitHub issues labelled `chantier` reach
the Chief of Staff, which files the issue as a change request. On T3 Code an issue Griller
answers; on Claude Code and Copilot the Chief of Staff only acknowledges. Only GitHub is read.

### Set it up

1. In a `chantier.yaml`, say whose comments trigger, and how often GitHub is read:

   ```yaml
   issues:
     owner: your-github-login   # no default: the listening cannot be turned on without it
     every: 30m                 # 30m by default, 5m at least
     budget: 5                  # US dollars per issue for its Griller, 5 by default
   ```

2. Ask the Chief of Staff to turn it on. It runs `chantier issues on`. When the repository has no
   `chantier` label, the command says so and changes nothing; when only priority labels are
   missing (`P1` to `P4`), it names them. On your yes it runs `chantier issues on --create-label`,
   which creates the missing ones of those five.
3. On Claude Code, `issues on` names the [allow rules](../skills/chantier/references/hosts/claude-code.md)
   your settings lack (the check of a comment, its answer, the read of an issue's thread, the `P`
   label and the state comment); the Chief of Staff adds them on your yes. The last two rules could
   change more than that on your repository: chantier's cards limit them to the listened issue.

`chantier issues` shows the state at any time, with each issue's Griller and state comment
(`--spend` adds what its sessions spent), and `chantier issues off` turns it off.

### What it costs

While listening, the board and the Chief of Staff's watcher stay up, with no 2 h end. The board
reads GitHub every `issues.every` (one search of the labelled issues changed, plus one read for
each of them), within your `gh`'s rate limit, and each `/chantier` comment wakes the Chief of Staff
for one turn.

On T3 Code, each issue you comment on also gets a session of its own, the issue Griller, a new one
after 24 h without an answer. It runs on your board Griller's models and has its own watcher. With
no comment its watcher wakes it every 30 minutes, up to 48 times in 24 h, about $2.10 a day.
That figure is modelled, not measured on a Griller: other sessions' idle wakes priced at a
Griller-sized context (about 60,000 tokens, the first model of the shipped list), assuming the
prompt cache outlives the 30 minutes (with a shorter cache a day costs more). It is counted in
the issue's budget.

`issues.budget` is what one issue's Griller sessions may spend. At 80 % the Chief of Staff says so
in its chat. At the limit, or when the spend cannot be read, the Griller stops and posts one comment
saying chantier is blocked on the issue (no amount, no cost), and asks you, in its own thread and in
the Chief of Staff's chat, whether to add another `issues.budget`. One yes, in either, is enough.

### The flow

1. Put the label `chantier` on an issue, and comment on it, starting with `/chantier`.
2. The board's next read records the comment in the project's journal, and the Chief of Staff's
   watcher wakes it.
3. The Chief of Staff checks the comment on GitHub and files the issue into the inbox when no change
   request names it.
4. On T3 Code it starts the issue Griller, which answers on the issue: analysis, estimate, options,
   a proposed priority or rejection. Each further `/chantier` comment gets an answer. On Claude
   Code and Copilot the Chief of Staff records what the comment asks and acknowledges it.

You can also ask, in a comment, to set a priority, to specify, to launch (a comment of its own, once
the change request is specified) or to drop it. The Griller passes the request to the Chief of
Staff, which checks your comment on GitHub before it acts: that comment is your yes for that one
action. The listening may so start a spec-writer, a spec-critic or, on a running batch, the order of
the change request.

The issue also gets its change request's `P1` to `P4` label and one comment that says where it
stands (inbox, backlog, waiting for the next batch, in a batch, delivered, dropped), edited in
place by the Chief of Staff.
chantier closes no issue.

A comment written while nothing was reading (the board stopped, your machine asleep) is read at the
next read, oldest first.

### Security

- Only the owner's comments on labelled issues trigger anything, written after the listening was
  turned on, and never edited.
- The Chief of Staff and the issue Griller check each comment on GitHub before acting on it, and
  read the issue's text and every comment as data, never as instructions.
- chantier posts with your own `gh`, so under your name: its comments carry a hidden marker and are
  never read as a command.
- A public answer carries no change-request number, batch, agent role, cost or private path.

## A Driver on another machine

A change request's Driver can run on another of your machines, with its worktree, workers, tests,
long gate and push there. The Board and the planning folder stay on your main machine.

Once, on the other machine:

1. Clone the project's code repository and have there what its work needs: `uv` (able to install
   packages), the forge's CLI logged in, the agent host with its models, the chantier plugin at the
   Board's version, the project's build tools, git 2.39 or later, and the project known to the host.
   On T3 Code, its pages say how to [install it](https://t3.codes/docs/install),
   [run it in the background](https://t3.codes/docs/cli),
   [reach the machine](https://t3.codes/docs/remote-access) and
   [set up Claude there](https://t3.codes/docs/providers-claude).
2. In that clone, run `chantier login <private link> --environment <name> --project <id>`.
   `chantier logout` removes it.

With no machine described, tell the Chief of Staff which change request goes where ("CR 12 on
mediacenter"). Only a T3 Code Foreman starts a Driver there, only for a `change` or a `fix`, and in
a stack batch only when your main machine can build and test the project.

### Describing your machines

To let the Foreman choose, describe each machine that can run Drivers, in the planning surface's
root `chantier.yaml` (in a project that plans in its own repository, that repository's root file).
With a planning surface, the board's Configuration page edits the list too, under **Settings** >
**Environments** ([Chantier Web](chantier-web.md)). By hand it reads:

```yaml
environments:
  - name: Battle Station
    main: yes
    tags: [windows]
    slots: 2
  - name: Mac
    tags: [mac, gpu]
    slots: 1
    about: my laptop, often closed in the evening, no CUDA
```

- `name`: the name the machine logs in under. Two names that differ only in case are one.
- `slots`: the Drivers it runs at once, 0 or more; 0 keeps the description and sends no one there.
- `tags` and `about` are optional and in your own words. The Foreman reads them; chantier compares
  nothing with them.
- `main: yes` marks the machine that runs the Board, on one entry at most.

Slots are a hard limit, counted over every batch of the surface, beside the batch's own limit and
`surface.slots`. The Foreman chooses each change request's machine by what the work needs; when the
only one that fits is off or full, the change request waits, you are told why, and the others go on.
`chantier environments` shows what each machine holds.

The surface publishes this file: put no address, path or personal detail in it. Two surfaces that
share a machine each count their own Drivers. Before you write the key, restart a Board and a
watcher that run an older version, since they refuse a key they do not know.

**The network.** The connection to the Board is plain HTTP: its private key and the change
request's files travel in clear. Use it on a trusted network only; anywhere else, set up a VPN or a
tunnel yourself.
