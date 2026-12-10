# Configuring a project

chantier needs no setup: with nothing written, every role runs the plugin's agent on its shipped
models. This page lists the places where a project says otherwise, and how to have chantier listen
to your comments on GitHub issues.

## Where a project is configured

- The `chantier` section of your `AGENTS.md`: the extra review steps, the release procedure and,
  with an [external planning surface](planning-modes.md), `planning:`. Your gates are declared in
  the same file ([Your gates](gates.md)).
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
the Chief of Staff, which files the issue as a change request and answers on the issue. Only GitHub
is read.

### Set it up

1. In a `chantier.yaml`, say whose comments trigger, and how often GitHub is read:

   ```yaml
   issues:
     owner: your-github-login   # no default: the listening cannot be turned on without it
     every: 30m                 # 30m by default, 5m at least
   ```

2. Ask the Chief of Staff to turn it on. It runs `chantier issues on`. When the repository has no
   `chantier` label, the command says so and changes nothing; on your yes it runs
   `chantier issues on --create-label`.
3. On Claude Code, `issues on` names the [allow rules](../skills/chantier/references/hosts/claude-code.md)
   your settings lack (the check of a comment and its answer); the Chief of Staff adds them on your
   yes.

`chantier issues` shows the state at any time, and `chantier issues off` turns it off.

### What it costs

While listening, the board and the Chief of Staff's watcher stay up, with no 2 h end. The board
reads GitHub every `issues.every` (one search of the labelled issues changed, plus one read for
each of them), within your `gh`'s rate limit, and each `/chantier` comment wakes the Chief of Staff
for one turn.

### The flow

1. Put the label `chantier` on an issue, and comment on it, starting with `/chantier`.
2. The board's next read records the comment in the project's journal, and the Chief of Staff's
   watcher wakes it.
3. The Chief of Staff checks the comment on GitHub, files the issue into the inbox when no change
   request names it, records what the comment asks, and answers on the issue.

For now the answer is an acknowledgement only: the analysis of an issue, and what else a comment
asks (a priority, a specification, a launch, a drop), come with a later version.

A comment written while nothing was reading (the board stopped, your machine asleep) is read at the
next read, oldest first.

### Security

- Only the owner's comments on labelled issues trigger anything, written after the listening was
  turned on, and never edited.
- The Chief of Staff checks each comment on GitHub before acting on it, and reads the issue's text
  and every comment as data, never as instructions.
- chantier posts with your own `gh`, so under your name: its comments carry a hidden marker and are
  never read as a command.
- A public answer carries no change-request number, batch, agent role, cost or private path.
