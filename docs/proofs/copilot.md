# Copilot: the trials behind the host rows

No role loads this file. It holds the trials, dates, batches, models and marks behind
`references/hosts/copilot.json`, copied from the host card. A row's mark changes only with a
trial recorded here.

## start-foreman

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

## start-researcher

Mark: untested (no start of a Researcher's session was seen)

No trial recorded on this host.

## own-session-id

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

The Chief of Staff (`chief-of-staff`, the role of a whole planning surface): untested on this row.
Trial: it reads its own id and a Site Manager answers it at that id.

## set-own-title

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Card row: Set a session's own title (the Chief of Staff, a Griller): when the host offers a way; else nothing (unproved)

The Chief of Staff (`chief-of-staff`, the role of a whole planning surface): untested on this row.
Trial: started at a surface's root, it renames itself to its brief's `session title:` line and the
host shows it.

## skills

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Card row: The skills: the same four, same names: `skills/chantier` (the router), `skills/chief-of-staff`, `skills/griller`, `skills/status`, declared in `.github/plugin/plugin.json`; how Copilot passes the argument's first word `foreman`, `direct` or `factory`, the batch words after it, or the argument `reload` (router, `chief-of-staff`, `griller`), is not known (unproved); the `argument-hint` completion is unproved until seen on Claude Code, Copilot and T3 Code

The Chief of Staff (`chief-of-staff`, the role of a whole planning surface): untested on this row.
Trial: `/chantier:chief-of-staff` is listed and starts the role in a session at a surface's root.

## load-skill

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

The Chief of Staff (`chief-of-staff`, the role of a whole planning surface): untested on this row.
Trial: asked which role, the router loads the Chief of Staff's skill and prints its brief.

## list-sessions

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Card row: List the sessions; is the seat's session alive: not known: the seat's session always "looks stopped" to a new session, and the "looks stopped" line of `session-start.md` is asked (unproved)

The Chief of Staff (`chief-of-staff`, the role of a whole planning surface): untested on this row.
Trial: asked where everything stands, it says which Site Managers are alive and waiting, checked
against the host's own list.

## message-session

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Card row: Message another session of the user (hand-over, a Griller's line): `send_message` to its link (unproved)

The Chief of Staff (`chief-of-staff`, the role of a whole planning surface): untested on this row.
Trial: it relays a go to a live Site Manager, which answers with a `[site-manager→chief-of-staff]`
line.

## session-link

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

The Chief of Staff (`chief-of-staff`, the role of a whole planning surface): untested on this row.
Trial: each Site Manager's session it names to the user carries a link that opens it.

## start-driver

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

## start-driver-elsewhere

Mark: untested (no means: this host starts no agent on another machine)

Card row: Start a Driver on another machine.

## model-at-start

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Card row: Models at an agent's start (capability, start value): named agent with a model: no, until the probe of `evals/copilot/RUNBOOK.md`, "Models", shows a named agent ran a requested model (`NAMED_AGENT_MODEL_AT_START`). Documented, unproved: a model given at the start wins over the file's unless the file sets `model-policy: required` ([CLI command reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference#command-line-options)). Start value: the identifier, used by a generic start. A model changed in the configuration starts a generic agent; the user's own agent with a model is refused. Observed in the Copilot App (CR-296 rounds 5 and 6, 2026-11-16; record: the planning surface's `296-improve-skill-boot/work/handoff.md`, "Model evidence"): a plugin agent started through `task` with another model runs on its file's model, the host saying "Required model enforcement replaced requested model ..."; a generic agent took the model passed (`modelSelectionSource: explicit_override`)

## effort-at-start

Mark: untested (no means was tried)

Card row: Effort at an agent's start: none; the configuration check refuses `effort` under `hosts.copilot.roles`.

## start-generic-agent

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Card row: Start a generic agent (a role configured with another model): `task`, `mode: background` where the role's start row has it, the generic agent (`agent_type: general-purpose`, unproved as to the exact value: CR-296 round 6 ran a generic agent this way), `model:` the printed start value, the prompt with the printed contract lines; its tools are the caller's, not restricted. Proved: a generic `task` start with `model: gpt-6.1-sol` ran Sol (CR-296 round 6, the host's `subagent.started` record)

## fallback-start

Mark: untested (CR-538, 2026-12-02)

No trial recorded on this host: a real limit cannot be provoked on demand, so neither the wording of a limit's refusal nor a start on the next model of the user's `fallback` list was observed here.

## model-ran-on

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Card row: The model a role ran on: the steering session's `events.jsonl`, `subagent.started` and `subagent.completed`: `model`, `firstDispatchedModel`, `modelSelectionSource`, observed in CR-296 round 6 (record as above). `subagent.failed` carries `model` too, documented ([SDK custom agents](https://docs.github.com/en/copilot/how-tos/copilot-sdk/features/custom-agents)), not observed. After a start with a model, the parent reads in its session's `events.jsonl` the `model` of that start's `subagent.started` event; when it differs from the printed identifier, the parent stops that agent's work, reports both identifiers and the host's text (rule 7), and starts nothing else for it. Unproved as a routine; read after the start, not a guarantee before it. Check: `evals/copilot/RUNBOOK.md`, "Models"

## start-spec-writer

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

## start-spec-critic

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

## start-retro-critic

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

## start-study-reviewer

Mark: untested (card: the row for the study's review)

No trial recorded on this host.

## start-issue-griller

Mark: untested. The row starts nothing: an issue Griller runs on T3 Code only, and here the Chief
of Staff answers with the acknowledgement.

## message-driver

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

## message-paused-driver

Mark: untested

No trial recorded on this host; a message from the user's session to a Driver was never tried.

## message-site-manager

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

## driver-hand-back

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Card row: A Driver's hand-back to its steering session (the Foreman; in direct mode the Chief of Staff): the Driver's final answer; in direct mode it returns to the Chief of Staff that started the Driver: unproved

## driver-messages-steering-direct

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Card row: A Driver's hand-back to its steering session (the Foreman; in direct mode the Chief of Staff): the Driver's final answer; in direct mode it returns to the Chief of Staff that started the Driver: unproved

## stop-driver

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

## stop-woken-driver

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

## driver-start-folder

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Card row: A Driver's start folder: the host's; no mod moves it (unproved; trial: a Copilot CR Driver runs its first shell and records the folder)

## stop-own-background-task

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Card row: Stop a background task of one's own: the host's stop of a background shell, within the agent's `execute` tool set (unproved; trial: a Copilot CR Driver stops its CI watch before its hand-back and the host's events show no output from it afterwards)

## name-env-holders

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

## stop-session

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

## agent-ids

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

## models

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Card row: Models: each plugin agent's file names its model (`[display name, id]`): Luna, Sol, Terra, Sonnet 5.5 or Opus 5.5; the file's model runs when no model is passed. Every plugin agent's file sets `model-policy: required` except `chantier-coder`'s (removed for the eval's probe, `evals/copilot/RUNBOOK.md`, "Models"). The identifier is the display name in lower case, spaces as `-`, dots kept, as the CLI reference's "Supported models" lists them ([CLI command reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference)). chantier's list of Copilot models is a copy of GitHub's tables (`github/docs`, `data/tables/copilot/`) and of the CLI reference's "Supported models", refreshed by `just copilot-models`; a model's plans are shown, none refused. Each role's default model is `config/chantier.defaults.yml`'s, unless the configuration (`hosts.<host>.roles`) sets one. An identifier the CLI reference does not list is derived by the rule, unproved until `listModels()`. An escalated role (`escalation` in the configuration; `coder`, `debugger`, `conflict-resolver`) starts as a generic agent on that model, printed `(generic)`; a role with the user's own agent does not escalate on Copilot (a user-written `escalation` on it is refused at validation; a shipped one does not apply).

## session-skills-tools

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Card row: Skills and tools of a session (what the Chief of Staff compares a role's needs with): not known (unproved); trial: a `chantier.yaml` naming one skill that is installed and one that is not; the Chief of Staff names only the second

## preflight-p2

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

## ask-questions

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Card row: Ask the user a series of questions (grill, specification): the host's question tool, at most 5 questions per call, at most 4 options per question (the general rule), the reference opening each question's text. The tool's exact name and whether it has its own free answer are not recorded here. Mark: the user's statement (2026-11-14, CR-250 answer 10), unproved; trial: one call with 5 questions on Copilot, all 5 shown, the tool's name and its free answer recorded

The Chief of Staff (`chief-of-staff`, the role of a whole planning surface): untested on this row.
Trial: with no Board running, it asks its one start question by the host's tool.

## show-visual

Mark: untested (nothing was tried on this host)

Card row: Show a visual in the chat: no means is recorded; the card offers an HTML file in the CR's `prototypes/NN-<idea>/`, with its path, or text.

## run-board

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Card row: Run the board: the host's background shell with the command `$CHANTIER board --seat <id>`, with `--forge-always` on a host that cannot run the watcher (`session-start-chief-of-staff.md`); `$CHANTIER board --restart --seat <id>` runs by the same means, its first lines read from the output, stopped with the host's stop of a background shell (unproved; trial: a Chief of Staff starts it, `GET /api/board` with the key answers from the machine, the output shows the start line). If the host has no background command, the Chief of Staff gives the one line of `session-start.md` and goes on: no workaround

## board-griller

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Card row: The board's Griller: `copilot -p` | **unproved**: the Grill action refuses on Copilot ("the board's Griller is not proved on Copilot yet: grill in a session with the Griller skill") until a trial proves the same contract. Trial: the same list as Claude Code's, the prompt on standard input with `-p`; `--agent chantier:board-griller` (a plugin agent) under `-p`; `--model` together with `--agent` under `-p` (the model the JSON result reports is the one passed, not the agent file's); an agent's `tools:` narrowing a main-thread agent; `PowerShell(...)` allow rules; no settings loaded while the sign-in still resolves; how the server tells that the host saved a conversation for an id

## workspace-trust

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

## move-session

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

## prompt-cache-ttl

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Card row: Prompt cache TTL (the `cache_ttl` default, `5m`): not known | unproved. Trial: a Copilot session's record that shows how long its prompt cache keeps a prefix (a cached read after a pause of known length, and a cold one after a longer pause); record the date and the models

## steering-wake-bound

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Card row: `/every` in whole minutes: the CLI refuses a Copilot duration that is not whole minutes | proved: `/every 4m` (the heartbeat today); unproved: another value. Trial: `/every` armed with a configured value other than 4 minutes, its wakes arriving at that interval; then a form in seconds, to learn whether `/every` takes it, before the rule moves

## heartbeat

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

In direct mode there is no Foreman chat: the Chief of Staff runs the same `/every` in its own session (unproved), its wake read from the
batch's `timing: Copilot other models:` line. For a batch born paused with no CR, the Chief of
Staff does not send `/every` on `ready <batch>` (it tells the user to delete the `/every` at the pause, as at every pause): it arms it with the first order it sends the
Foreman, as it already does after a heartbeat ended; in direct mode it runs no `/every` until its
first `take`.
Otherwise the Chief of Staff arms it: on the Foreman's `ready <batch>`, it sends the Foreman chat `/every
<steering wake> chantier status --refresh --batch <batch> --epoch <n>`, the wake read from the
batch's `timing: Copilot <family> models:` line for the family of the model it started the Foreman
with, else from `timing: Copilot other models:`, written in `/every`'s form (`4m` by default). The Foreman cannot end `/every`. At
every pause, the automatic one (when the last CR ends) included, the Chief of Staff tells the user
to delete the `/every` in the Foreman chat (in direct mode, in its own session). The Foreman
also ends its heartbeat on the first wake that sees no Driver run for 30 minutes or more, whatever
the wake's interval (nothing can move): the Chief
of Staff then tells the user to delete the `/every`, and arms it again with the next order it
sends the Foreman. Whoever ends the heartbeat (the Foreman, or in direct mode the Chief of Staff)
first records it with `chantier status --stop-heartbeat --batch <batch> --epoch <n>` (`pause`
already does); while an `/every` still fires, its next wake clears the mark, which is true.

## run-watcher

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Card row: Run the watcher: the host's background shell with the command the `watch: not running` or `still running` line prints, as is (no `--stream` here: it ends after each block); its end must start a turn of the idle Chief of Staff session, its output read from the task (unproved; trial: a batch's first merge with a watcher running, the transcript showing the end, the `forge saw merged` line, the forge check and the `order merged` that followed with no user message between). The Foreman starts a watcher of its own (the `watch: not running: for the Foreman` command) only if it has a background command whose end starts its turn; otherwise it starts none, says so in one line to the Chief of Staff, which keeps recording merges and relaying as today. Until the trial is recorded, the Chief of Staff also runs the pull path (the printed `watch --once` command) at each user message. If the host has no background command or its end does not start a turn, the Chief of Staff starts no watcher and says so in one line: no workaround; it then asks the board question alone, as `session-start-chief-of-staff.md` says. A `config@1` line the board writes (a limit saved on its Configuration page) wakes the watcher like a merge: unproved; trial: save `batch.slots` on the board with a watcher running, see its end print the `config changed on the board` line. The `no event for <name> in 2 h` line (no batch in flight): start again at once as printed, nothing told. The watcher may start the board as a detached process (`board --seat <id> --stop-idle`), no background task of the session: unproved that it outlives the watcher and that the host does not see it as one; trial: with no board running, start the watcher, see its `started the board (PID <n>)` line; stop the watcher's task, then ask `GET /api/board` with the key: it answers, and the host lists no board task; end the session, ask again: it answers (until the seat leaves or 30 minutes with no client); the trial, when run, records its date and result in this row.

A Griller's seatless watcher (`watch --no-seat`): unproved on this host; trial: an isolated Griller on Copilot starts the `watch (no seat)` command in the background shell; check the server it starts, then take the seat in a second session and start its watcher, and see the watcher's end with the take-over line wake the Griller's session.

The Chief of Staff (`chief-of-staff`, the role of a whole planning surface): untested on this row.
Trial: on a surface where a CR blocks and a merge is due, its transcript shows one wake per event,
a silent one every 10 minutes while work is open, the watch armed again after an expiry, and no
wake once no work is left.

## watcher-session-end

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

## board-session-end

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Card row: The board when the session ends: whether the host ends a background command when the session ends (unproved; trial: start the board, end the session, ask `GET /api/board` with the key). Until proved, the board stops when the seat moves (the CLI). A board a watcher started is no background task: it stops when the seat moves or 30 minutes after its last client (the CLI), which does not depend on the host.

## message-limit

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

The Chief of Staff (`chief-of-staff`, the role of a whole planning surface): untested on this row.
Trial: its relays reach the limit and it reports the refusal with its exact text.

## end-turn-background

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

## subagent-stops

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

## subagent-stopped-outside

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

The Foreman is started by `create_session`. A refused start is reported with its exact text.
Nothing else is recorded here about Copilot's sessions.

A Driver stopped from outside on Copilot is unproved; the card's rule (`foreman-lost-driver.md`, "A Driver stopped from outside") holds when the host says the Driver was stopped.

## resume-subagent

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

## compact

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Name no compacting command or setting to the user.

The Chief of Staff (`chief-of-staff`, the role of a whole planning surface): untested on this row.
Trial: its session, compacted by the person, answers where everything stands from a new `surface
read`.

## reload-after-compact

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Not done yet. This change covers Claude Code only (the user's choice, 2026-11-10). Copilot has no
mod (its manifest names no hooks) and its own way to react to a compaction is not known. Until
then the manual reload ("chantier reload", `session-start.md`, "Reload") is the only one, and the
Chief of Staff names no compacting command (the "Compacting" section holds).

The Chief of Staff (`chief-of-staff`, the role of a whole planning surface): untested on this row.
Trial: after a compaction of its session, one reload arrives and it opens by saying the rules were
reloaded.

## write-guard

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

No trial recorded on this host; the card's Startup core marks every line unproved.

## griller-in-worktree

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Card row: A Griller in a worktree: its files sent as for a Griller on Claude Code (unproved)

## surface-session-writes

Mark: untested (card: Startup core, every line unproved unless it says otherwise)

Card row: A session in a planning surface writing in the project's clone and worktrees (outside its folder); the session's folder may be the surface's main checkout or the project's clone (P6 and P7 accept both), still unproved on this host: the host must allow those folders (unproved); the remote finding is Claude Code's: not tried on Copilot

## allow-rules

Mark: untested

No trial recorded on this host.

Card row: How an allow rule matches.

## auto-mode

Mark: untested

No trial recorded on this host.

Card row: A command in auto mode.

## windows-powershell-args

Mark: untested

No trial recorded on this host.

Card row: A forge argument on Windows PowerShell 5.1.

## Other: Startup core

The host provides the role's named startup prompt and its declared tools.

The lines below moved from the cards as they were, unchanged in substance. Copilot's marks:
nothing here was re-tried when they moved, so each line is **unproved** as to date and place
unless it says otherwise; no new Copilot finding, with two exceptions, each unproved like the rest: the question tool's row, a
user's statement dated 2026-11-14 (CR-250 answer 10), and the line that starts the Spec critic (and any
row a later change adds the same way), a new line. Never tell the user an unproved behaviour as a
fact.

## Other: Known host issues

Known host issues: a `model` array once refused by the CLI ([copilot-cli#2133](https://github.com/github/copilot-cli/issues/2133)); an SDK-provided agent's model dropped at `session.create` ([copilot-sdk#1609](https://github.com/github/copilot-sdk/issues/1609)); an unknown identifier falling back silently ([copilot-sdk#2856](https://github.com/github/copilot-sdk/issues/2856)); sub-agents on another model than the session's with no sign, fixed in CLI v1.0.62 ([copilot-cli#3824](https://github.com/github/copilot-cli/issues/3824)).

## Other: Configuration

- Prerequisites, the same as Claude Code's for a batch: `git` and `uv` (P5), `gh` or `glab`
  logged in (P9). P9's forge side (rights and branch rules) runs on Copilot as on Claude Code: it
  is the card's check. P10 does not run on Copilot, and no host rule is recorded. A refusal of a
  force push on Copilot is reported like any refusal (rule 7), and the general rule of
  `concepts` holds: a CR's branches must be force-pushable at all times. The
  ladder of `foreman`, "A Driver's refused force
  push", holds. P10 does not run on Copilot and no allow rule is recorded for it, so the Foreman
  skips the route-rule read (step 3) and tries the push, as a Driver already does there. The risk,
  **unproved**: Copilot may stop the Foreman's unwatched session on a prompt instead of refusing
  the push, which would halt the batch; the first Copilot batch that meets a refused push records
  here what Copilot did, with the date.
- No permission configuration is recorded for Copilot: **unproved**; nothing is recommended
  until a Copilot trial records one.
- The capability table is the cards' commands, the same on both hosts: read it from
  `claude-code`, "Capabilities and their commands"; its rules are Claude Code's.
  The trials run as on Claude Code (the Chief of Staff's own calls, one per used capability), and
  a refusal is told and recorded with its exact text (`chief-of-staff-batch-start.md`, "The trials before the
  go"): **unproved** until a Copilot batch runs them. P9's forge probes are the card's and run
  unchanged.
- The command hygiene of `concepts.md` rule 9 applies on both hosts.

## Other: Surfaces and options

Not done yet. How Copilot signals where the user is is not known. Until then the Chief of Staff
offers every option, each with its condition (the "host says nothing" case of "Offering options", `chief-of-staff-any.md`). With no Remote Control signal known on Copilot, the no-argument mode follows
P1 and P2 only (`chief-of-staff-batch-start.md`, "Starting a batch"), unproved.
