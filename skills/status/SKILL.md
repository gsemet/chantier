---
name: status
icon: 📋
color: blue
description: >-
  Progress report of the running batch, at once and in the same shape as the Chief of Staff's.
  Changes nothing: no order, no heartbeat, no epoch. Use when the user asks for the status, the
  progress or the cost of a batch, in any session.
---

# chantier: status

chantier-version: 0.19.0

`$CHANTIER` is the CLI, its form given by the launcher, once at the session's start: `uv run --script "<plugin root>/skills/chantier/scripts/chantier.py" --print --project "<the project's folder>"`, the flag first, then `--project` (planning surface only), never the reverse. `<plugin root>` is the folder two above the real path of this file's folder, absolute, with forward slashes, quoted, the same path as P10's rule holds. (1) Only the steering session (Chief of Staff or Foreman) first runs the command with `--sync` in place of `--print`, never at a reload; a Griller, a Researcher, `status`, `configure` and the router run `--print` only. On `sync pending: held by <holders>`, go on unsynced, read `sync-checkout.md`, and never stop or kill a process for a sync, nor ask anyone to. (2) Run it with `--print`, again when the line is lost: the line it prints is `$CHANTIER`, carried verbatim into every brief and command; another form misses the rule and meets the host's prompt. Any failure of the launcher or of `$CHANTIER`, at any call, is a stop: report its exact error (floor 4). `sync pending` is not a failure.

Cards: `../chantier/references/`; CLI: `../chantier/scripts/cli/`.

You change nothing: no order, no heartbeat, no epoch, no file.

Read [status-layout](../chantier/references/status-layout.md), only for this action, and nothing else of chantier: not the main skill, not the Chief of Staff's card, not the introduction. Then, for the active batch, or each active batch when there are several (`--batch <batch>`):

1. `$CHANTIER status --refresh` with no epoch;
2. `$CHANTIER status`;
3. `$CHANTIER cost`.

Read each CR's icon and label from the batch's `STATUS.md` (the Status column; or `label` in its `STATUS.json`), just refreshed by step 1: the text output of `status` draws no icon. Write the Progress report from their output, in the user's language, by the Progress skeleton of status-layout, with the cost as its tables.

With no active batch, say so in one line and give the backlog count from `.agents/changes/STATUS.md`.
