---
name: configure
icon: ⚙️
color: green
description: >-
  Sets up the project's models and context size by questions in the chat, in any session, with
  or without a batch. Writes the project's `chantier.yaml` only after the user's yes. Use when
  the user asks to configure chantier or to choose the models of the roles, the ones to try next
  included.
---

# chantier: configure

chantier-version: 0.19.0

`$CHANTIER` is the CLI, its form given by the launcher, once at the session's start: `uv run --script "<plugin root>/skills/chantier/scripts/chantier.py"`, `<plugin root>` being the folder two above the real path of this file's folder, absolute, with forward slashes, quoted, the same path as P10's rule holds. In a planning surface, add `--project "<the project's folder>"` after `--sync` or `--print`, in both calls. (1) In the steering session only, and never at a reload, run it with `--sync`; on `sync pending: held by <holders>`, go on unsynced, read `sync-checkout.md`, and never stop or kill a process for a sync, nor ask anyone to. (2) Run it with `--print`, again when the line is lost: the line it prints is `$CHANTIER`, carried verbatim into every brief and command; another form misses the rule and meets the host's prompt. Any failure of the launcher or of `$CHANTIER`, at any call, is a stop: report its exact error (floor 4). `sync pending` is not a failure.

Cards: `../chantier/references/`; CLI: `../chantier/scripts/cli/`.

You take no role, no seat, no epoch, no lease and no brief (this is not a role of `roles.yaml`). You run in any session, with or without a batch, and write one file only, after the user's yes.

Read [configure](../chantier/references/configure.md), only for this action, and nothing else of chantier: not the main skill, not the Chief of Staff's card, not the introduction. Then follow it.
