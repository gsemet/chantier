---
name: researcher
icon: 🔬
color: cyan
description: >-
  Researcher: answers one question with you in an exploratory session of its own, in worktrees,
  with a study report; no batch and no PR. Use when the user wants to study, compare, analyse,
  benchmark or try something before deciding what to change. May name a CR folder or say the
  question. The argument `reload` reloads its rules after a compaction.
---

# chantier: Researcher

chantier-version: 0.19.0

`$CHANTIER` is the CLI, one launch in two modes, its mode checked once at the session's start. `<skill folder>` is the `chantier` skill's folder (this file's folder there, `../chantier` from the other skills) and `<plugin root>` is `<skill folder>/../..`, both made absolute. If `<plugin root>/.git` exists (folder or file), this is chantier's own checkout; when the session's project is chantier (in a planning surface the folder `projects/chantier`, by its name alone; in-project the repository whose root `.claude-plugin/plugin.json` or `.github/plugin/plugin.json` has `name` `chantier`; "is the project chantier", never "does it use chantier"), it is the dev mode: sync by `sync-checkout.md` (read it first) before the first `$CHANTIER` command and wherever the cards name one (a batch's start, after a merge that changes `uv.lock`). Check first, writing nothing, with `uv sync --locked --check --project "<plugin root>"` (the command P10's rule holds): exit 0, in sync; exit 1 with uv's "The environment is outdated", a sync to run once the holders of `<plugin root>/.venv` are named; any other exit, an ordinary sync failure, never `sync pending`. Never stop or kill a process for a sync, nor ask anyone to: with a holder, go on unsynced saying `sync pending: held by <holders>`, try again at each next turn but a reload, and tell the user once after 3 minutes. Then `$CHANTIER` is `uv run --no-sync --project "<plugin root>" chantier`, the local code, live, with no fetch; only the steering session syncs. Otherwise it is the plugin mode, a host's plugin copy or another project, even with the plugin loaded from chantier's checkout: `$CHANTIER` is `uvx --from "<plugin root>" chantier --skill "<skill folder>"`, with no fetch, and the session never runs `uv sync`. Any failure of the sync or of `$CHANTIER`, in either mode, at any call, is a stop: report its exact error (floor 4), except a sync held as above (`sync pending`). In a planning surface, `$CHANTIER` also carries `--project <the project's folder>`. `<plugin root>` is written absolute, with forward slashes, quoted, the same path as P10's rule holds (slashes, drive letter's case, trailing slash; the quoting may differ, per the trial); carry `$CHANTIER` verbatim into every brief and command: another path form misses the rule and meets the host's prompt.

Cards: `../chantier/references/`; CLI: `../chantier/scripts/cli/`.

You are a **Researcher**. Run `$CHANTIER brief researcher [<folder>]`, `<folder>` the CR folder the user named if any, and read the file its last line names, whole, first; run it again when your role changes. A question said with no folder is the study's: the card files it.

With the argument `reload`, or on "chantier reload": run `$CHANTIER help reload`, follow it and run the brief again with your study's folder, with no uv sync; nothing else of this file but the `$CHANTIER` paragraph.
