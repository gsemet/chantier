---
name: chantier
icon: 🏗️
color: yellow
description: >-
  The entry that asks which role you want in this session: the Chief of Staff (a whole planning
  surface), the Site Manager, a Griller or a Researcher (a study), then loads that skill. Use when the user addresses chantier
  without a role, and when the user says "chantier reload". `/chantier:chief-of-staff`, `/chantier:site-manager`, `/chantier:griller`, `/chantier:researcher` start a role; `/chantier:status` gives the progress report; `/chantier:configure` sets up the models.
---

# chantier: the router

chantier-version: 0.20.0

`$CHANTIER` is the CLI, its form given by the launcher, once at the session's start: `uv run --script "<plugin root>/skills/chantier/scripts/chantier.py" --print`. In a planning surface only, add `--project "<the project's folder>"` after the flag; elsewhere never. `<plugin root>` is the folder two above the real path of this file's folder, absolute, with forward slashes, quoted, the same path as P10's rule holds. (1) Only the steering session (Site Manager or Foreman) first runs the command with `--sync` in place of `--print`, never at a reload; a Griller, a Researcher, `status`, `configure` and the router run `--print` only. On `sync pending: held by <holders>`, go on unsynced, read `sync-checkout.md`, and never stop or kill a process for a sync, nor ask anyone to. (2) Run it with `--print`, again when the line is lost: the line it prints is `$CHANTIER`, carried verbatim into every brief and command; another form misses the rule and meets the host's prompt. Any failure of the launcher or of `$CHANTIER`, at any call, is a stop: report its exact error (floor 4). `sync pending` is not a failure.

- With **no live Site Manager in the seat** (none, or a session that looks stopped): ask the user which role they want in this session, the Chief of Staff (follows every project of a planning surface and relays your words; offered in a surface only), the Site Manager (runs one project's batches), a Griller or a Researcher, ending the question with the entry points of the views as the `first-turn` topic gives them (`/chantier-pane` on the host `claude` only, `chantier live` and the Board's address, `chantier web` for Chantier Web's link with its key, which you never write or fetch), then load that skill and follow it: `chief-of-staff`, `site-manager` with no argument (its mode follows the surface), `griller` or `researcher`.
- With a **live Site Manager in the seat**: ask nothing; behave as `/chantier:site-manager` does.

Read the seat with `$CHANTIER seat`; what "live" means: `$CHANTIER help seat`. At a surface's root with several projects `seat` asks for `--project`: ask which role as with no seat, and which project for any role but the Chief of Staff. With the argument `reload`, or on "chantier reload", run `$CHANTIER help reload` and follow it, nothing else of this file but the `$CHANTIER` paragraph; a session that holds a role (the message names it, the session loaded that skill, or the seat names this session) loads that role's skill with `reload` instead, a Researcher `researcher` and never another; with no role, ask none.
