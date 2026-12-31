# T3 Code host proofs

Each heading matches a capability row in `skills/chantier/references/hosts/t3code.json`.
Capabilities marked `proved` were exercised directly in a live T3 Code session on macOS
(Antigravity provider, `gemini-4-neon`, 2026-11-29); every other row stays `untested` until a
real trial covers it.

## start-foreman

Untested: no start was seen to take a `modelSelection` (the model and effort of
`brief foreman`'s start block), which the row now asks for.

Seen without one (2026-12-02, Windows, T3 Code on the Claude provider, `claude-sonnet-5-5`; eval
real-foreman run 6):

- The operator's thread called `t3_thread_launch` with `title`, `message` and
  `workspaceStrategy: {"type": "root"}` (no `projectId`: the project of the calling thread was
  inherited). The result carried `threadId`, `link`, `projectId` and `status: "preparing"`.
- The Foreman claimed epoch 1, read its brief and sent `ready batch-01`; it steered the batch to
  `final` over about 2 h 30 min on that one thread.

## start-researcher

Untested: no start of a Researcher's session was seen. Intended path: `t3_thread_launch` on the root
workspace, its first message `/chantier:researcher <slug>`; whether that message loads the skill on
a launched thread is not known.

## own-session-id

Proved (2026-11-29, macOS, T3 Code on Antigravity):

- Shell check `printf 'T3CODE_THREAD_ID=%s\n' "$T3CODE_THREAD_ID"` printed
  `9433a14b-f369-423f-a727-accadbcb2335`.
- `t3_thread_configure` returned the exact same `threadId` together with `modelSelection`
  (`instanceId: "antigravity"`, `model: "gemini-4-neon"`), `runtimeMode: "full-access"` and
  `interactionMode: "default"`.
- `t3_thread_read` (`limit: 1`) returned `thread.title`, `thread.link`, `thread.branch`,
  `thread.providerInstanceId` and `thread.model`.

### The Chief of Staff

Mark: untested. No session of the role that follows a whole planning surface (`chief-of-staff`) was
run here. Trial: it reads its own id and a Site Manager answers it at that id.

## set-own-title

Proved (2026-11-29, macOS, T3 Code):

- `t3_thread_update(action="rename", title="[Rslmac] 💬 Chantier · t3code host")` succeeded and
  returned the updated `title` immediately.

### The Chief of Staff

Mark: untested. No session of the role that follows a whole planning surface (`chief-of-staff`) was
run here. Trial: started at a surface's root, it renames itself to its brief's `session title:` line
and the host shows it.

## skills

Proved (2026-11-29, macOS, T3 Code on Antigravity):

- `just install-t3code-skills` symlinked `skills/chantier`, `skills/chief-of-staff`,
  `skills/griller` and `skills/status` into `~/.agents/skills/`.
- A freshly delegated T3 Code child thread immediately listed all four skills (`chantier`,
  `chief-of-staff`, `griller`, `status`) in its Available skills without restarting T3 Code.

The Chief of Staff (`chief-of-staff`, the role of a whole planning surface): untested on this row.
Trial: `/chantier:chief-of-staff` is listed and starts the role in a session at a surface's root.

## load-skill

Untested in an automated router handoff. Reading `skills/chief-of-staff/SKILL.md` directly and
running `$CHANTIER brief chief-of-staff` worked in the session.

The Chief of Staff (`chief-of-staff`, the role of a whole planning surface): untested on this row.
Trial: asked which role, the router loads the Chief of Staff's skill and prints its brief.

## list-sessions

Proved (2026-11-29, macOS, T3 Code):

- `t3_thread_list(limit=3)` returned `projectId`, `currentThreadId`, and `threads[]` entries
  carrying `threadId`, `title`, `link`, `status` (`"running"`), `providerInstanceId`, `model`,
  `settled`, `archived`, and `parentThreadId`.

### The Chief of Staff

Mark: untested. No session of the role that follows a whole planning surface (`chief-of-staff`) was
run here. Trial: asked where everything stands, it says which Site Managers are alive and waiting,
checked against the host's own list.

## message-session

Proved (2026-12-02, Windows, T3 Code on the Claude provider; eval real-foreman run 6):

- `t3_thread_send(threadId=..., message=..., mode="auto")` was called 7 times by the operator to
  the Foreman (order lines `merged CR-<n>`, the budget raise, notes) and once to the Chief of
  Staff that launched the run. Every call returned `delivery: "started"` and the target answered in
  its next turn; none was refused. Not seen: a send to a thread that is mid-turn queueing instead
  of steering (the result's `mode` was not read).

### The Chief of Staff

Mark: untested. No session of the role that follows a whole planning surface (`chief-of-staff`) was
run here. Trial: it relays a go to a live Site Manager, which answers with a
`[site-manager→chief-of-staff]` line.

## session-link

Proved (2026-11-29, macOS, T3 Code):

- Both `t3_thread_list` and `t3_thread_read` returned `link` as a Markdown link of the form
  `[<title>](t3-thread://v2/<env>/<threadId>)`.

### The Chief of Staff

Mark: untested. No session of the role that follows a whole planning surface (`chief-of-staff`) was
run here. Trial: each Site Manager's session it names to the user carries a link that opens it.

## start-driver

Proved (2026-11-29, macOS, T3 Code):

- `delegate_task(mode="wait", role="research", title="T3 delegate_task trial", task=...)`
  launched a child thread, executed the shell check inside it (`$T3CODE_THREAD_ID` equalled its
  `childThreadId`), and returned `taskId`, `childThreadId`, `link`, `status: "completed"`,
  `workState: "result_available"`, `providerInstanceId`, `model` and `summary`.

Way `Agent` (a worker), proved (2026-12-03, Windows, T3 Code on the Claude provider; CR-575's own
Driver, batch-33), two native foreground starts from a Driver delegated by `delegate_task`:

- `Agent` with `subagent_type: "chantier:investigator"`, `run_in_background: false`, no `model`:
  its transcript's meta (`subagents/agent-a06e80bfadf841004.meta.json` of session `085e058f`)
  reads `agentType: "chantier:investigator"`, `requestShape: "foreground"`,
  `model: "claude-sonnet-5-5"` (the agent file's, which is also the parent Driver's) and
  `modelNotNamed: true`; its first tool call reads the CR-575 investigator brief.
- `Agent` with `subagent_type: "chantier:coder"` and `model: "opus"`: its meta reads
  `agentType: "chantier:coder"`, `requestShape: "foreground"`, `model: "opus"`, and the worker
  runs as `claude-opus-5-5`.

That a worker started with no `model` runs its agent file's model and not the parent's shows in an
earlier native start (2026-12-01, Windows, T3 Code on the Claude provider, entrypoint `t3-code`):
`Agent` with `subagent_type: "chantier:retro-critic"`, `run_in_background: false`, no `model`, from
a parent that ran `claude-sonnet-5-5`; its meta (`subagents/agent-ad9fdb1e6401a1b51.meta.json` of
session `41d73ddb`) reads `agentType: "chantier:retro-critic"`, `requestShape: "foreground"`,
`model: "claude-opus-5-5"` and `modelNotNamed: true`, and its replies all carry `claude-opus-5-5`,
the model of `agents/retro-critic.md`.

Not tried: passing an agent the user named, as printed. Both starts above used the plugin's
`chantier:<role>` types.

Way `delegate_task` (a worker), untested: no worker was started on another provider's model, on
an id of this provider that no `Agent` alias names, or from a provider with no native subagent tool.

A worker started from a provider other than Claude (no `chantier:<role>` type there), through that
provider's own subagent tool with the brief's prompt unchanged: never tried (CR-575, 2026-12-03).

A Driver's first call, the trials of CR-579 (2026-12-04, Windows, T3 Code on the Claude provider,
Claude Code 2.1.332, `claude-sonnet-5-5`). First-call tokens are input, cache write and cache read
of the first assistant record of the child's transcript; tool counts and characters come from its
`api-request-shape` record. For T0 and T1 the parent was a Driver, itself a `delegate_task` child
thread; each child had the same one-command task (`chantier --version`), `mode: "async"`,
`isolation: "shared"`, a `title`, and a `target` with that model and `effort: medium` unless said.
Every child ended by itself.

T0, the baseline (2026-12-04), and T1, `delegate_task`'s own settings (2026-12-04):

| Trial | Setting | First call (tokens) | Tools | Tool characters |
| --- | --- | --- | --- | --- |
| T0 | `role: implementation` | 68,589 | 20 | 92,147 |
| T1 | `role: research` | 68,585 | 20 | 92,147 |
| T1 | `role: review` | 62,169 | 26 | 73,360 |
| T1 | `role: design` | 68,587 | 20 | 92,147 |
| T1 | `role: test` | 62,172 | 26 | 73,360 |
| T1 | `role: general` | 68,574 | 20 | 92,147 |
| T1 | no `role` | 68,574 | 20 | 92,147 |
| T1 | `interactionMode: default` | 62,172 | 26 | 73,360 |
| T1 | `options.effort: low` | 62,170 | 26 | 73,360 |
| T1 | `options.ultracode: true` | 68,461 | 26 | 73,360 |

A real Driver start, with its brief's prompt, read 62,385 tokens and 26 tools. No setting makes the
start lighter. The two sizes follow whether the `claude-artifacts` MCP server had connected at the
first call, not `role`, `interactionMode` or `effort`: not connected, Claude Code's own `Artifact`
tool is sent (37,533 characters; 20 tools, about 68,600 tokens); connected, its seven MCP tools
take its place (26 tools, about 62,200 tokens). `ultracode: true` adds about 6,300 tokens.

Not tried: `interactionMode: plan` (a plan asks the user to approve it, and a Driver cannot write
in it); a `runtimeMode` narrower than the parent's (it pauses for the user's approval); `fastMode`
(not listed for `claude-sonnet-5-5`); effort values above `medium`; `isolation: "worktree"` and
`mode: "wait"` (a Driver is not started with them).

T3, the parts of the prefix (2026-12-04), from T0's transcript (68,589 tokens, 197,581 characters):
the 20 tool definitions are 92,147 characters (47 %), the largest single tool being `Artifact`,
37,533 (19 %); the first user message (project instructions and memory, context and attribution
reminders, task) 51,867 (26 %); the skills list (38 skills) 20,301 (10 %); the agent types list
(26) 10,198 (5 %); deferred tool names (107), environment and the rest 7,630 (4 %); the system
prompt 15,438 (8 %), of which T3 Code's orchestration text 4,589 (2 %). The project's own
instructions there are about 17,000 tokens, not the host's. They come off the first calls of 62,172
and 68,589 tokens, leaving about 45,000 to 52,000 tokens of host text. chantier's own entries (5 skills and
15 agent types) are 6,605 characters, 3.3 % of T0's first call (about 2,300 tokens): under a tenth,
so no follow-up request is written.

T2, the native background subagent (2026-12-04), measured and never applied, as T3 Code's
orchestration text says "Background agent: `delegate_task`, never a background `Agent`". Each
parent was a `delegate_task` child thread, which started the child with `Agent`,
`subagent_type: "chantier:cr-driver"`, `run_in_background: true`. First calls: 35,283 tokens for
the child that was messaged and stopped, 35,848 for the child that tried the abilities, and 35,698
for an earlier run of it that the agent file refused, its prompt not starting with
`chantier cr-driver` ("I run inside a chantier batch only. [...]"); 12 tools, 43,515 characters
each. That saves 26,300 to 33,300 tokens on the first call against a thread, and is still above
25,000, the project's instructions included. The four abilities:

1. It starts a worker, and the worker's end reaches it: yes. A `chantier:inspector` started with
   `run_in_background: false` (27,675 tokens, 6 tools) returned "trial ok: # Inspector"; it was
   asked only to read the first line of its brief.
2. Its `msg steering` line reaches the steering session's watcher: yes. "msg: seq 277 note from
   CR-579 to the Foreman (batch-33): delivered to its watcher, told at its next wake", exit 0.
3. Its end reaches a parent whose turn has ended: yes, in this trial. The parent ended its turn at
   01:29:29 UTC; at 01:40:39 its thread received the `<task-notification>`
   (`<status>completed</status>`, `Agent "trial child A" finished`) and answered it in a new run.
   `SendMessage`: `{"success":true,"message":"Message queued for delivery to ab4f7e34e4b4d1c48 at
   its next tool round. [...]"}`, and the child's next shell call printed "got message: trial
   message M1". `TaskStop`: `{"message":"Successfully stopped task: ab4f7e34e4b4d1c48 (trial child
   B)",[...]}`, then a notification with `<status>killed</status>`.
4. A command longer than 10 minutes, as a bounded poll inside the turn: yes. A 660 s foreground
   wait with `timeout: 600000` returned "Command did not complete within its 600s timeout and was
   moved to the background (ID: blclesztl). [...]"; `TaskStop` on that id succeeded; the same
   command run again returned "checks done".

Not tried in T2: a top-level thread as the parent; a `SendMessage` or `TaskStop` sent from a later
turn of the parent; T3 Code restarted meanwhile; the long gate itself.

A Driver's first call in a real batch (batch-35, 2026-12-10 10:20 UTC to 2026-12-12 19:52 UTC,
before the shorter `AGENTS.md` of CR-650): 69,888 tokens, the average of 35 Drivers' first calls
(input, cache read and cache write tokens of a session's first assistant message in its Claude Code
transcript). It is the baseline for the next real batch, and the 2026-12-04 figures above stay as
that trial's. It was measured with `experiments/context.py` in the folder of CR-650 on the planning
surface, which gives the same figure for the other roles and the average context per session. No
`delegate_task` setting removes the host's own text, tools, skills or agents from a Driver's start.
The figure with the shorter `AGENTS.md` does not exist yet: a Driver's start loads the main
checkout's file, so it can only be measured after the merge, on the next real batch.

## start-driver-elsewhere

Untested: no Driver was started on another machine through `delegate_task` with `target.environmentId`
(CR-681; the trial on two machines is owed).

The figures of a Driver there (CR-684) are untested on a real second machine: what its T3 Code store
holds for a thread delegated across environments, and that its figures reach a Board and match
`cost` run there, were not seen (made-up stores only).

## model-at-start

Untested across providers. `orchestrator_capabilities` lists `canRunCrossProviderChildTask: true`
on enabled providers (`antigravity`, `claudeAgent`, `acpRegistry_github_copilot`), while disabled
providers (`codex`, `cursor`, `grok`, `opencode`, `fx`, `kiro`, `muse`, `pi`) report
`canRunChildTask: false`. Cross-provider `delegate_task` `target` override not yet trialled.

A worker's `Agent` `model` (CR-575, 2026-12-03): seen only for `opus`, and for no `model` (the
agent file's model ran, not the parent's: the `chantier:retro-critic` start of session `41d73ddb`,
see `start-driver`). Not tried: `sonnet`, `haiku`, `fable`,
an explicit `inherit`, and an id that no alias names. The row says an alias stands for an id only
when the `Agent` tool's or the session's model list names that id for it; that rule itself was not
tried. That `opus` ran as `claude-opus-5-5` rests on that one start's transcript (its replies all
carry `claude-opus-5-5`), not on a read of the alias table.

Model spellings (CR-584, 2026-12-08, T3 Code; three `delegate_task` trials by the Chief of Staff):

- `claudeAgent` with `claude-sonnet-5.5` started and ran `claude-sonnet-5-5` (`executedModel`).
- `antigravity` with `claude-sonnet-5.5` was refused with `model_unavailable`: "Model
  claude-sonnet-5.5 is not advertised by provider antigravity. Advertised models: ...".
- `claudeAgent` with `gpt-6.2-astra` was refused the same way, the advertised models named.

So a provider cannot be relied on to take another spelling: chantier prints the spelling the host
offers. Not tried: a Copilot or an OpenAI provider on T3 Code (none enabled there).

## effort-at-start

Mark: untested (2026-12-04: a Driver that was a `delegate_task` child at `effort: medium` started a native worker with none, which ran at `medium`; no chantier batch has started an agent with a configured effort)

Card row: Effort at an agent's start. Default: `high` for `claude-sonnet-5-5`, as `orchestrator_capabilities` lists it.

`thought_level`, as `orchestrator_capabilities` listed it on the Antigravity provider (CR-584,
2026-12-08): `gemini-4-neon` and `gemini-4-hydrogen` take `low`, `medium`, `high` and `xhigh`;
`gemini-4-carbon` takes `low`, `medium` and `high`; all default to `high`. No start was read back to
show which value applied.

## start-generic-agent

Untested beyond the `start-driver` trial (`delegate_task` uses no separate `.agent.md` wrapper).
No generic worker was started as a native `Agent` (CR-575, 2026-12-03): `general-purpose` is the
generic type of Claude Code's `Agent` tool, not read from that tool's list on this host.

## fallback-start

Mark: untested (CR-538, 2026-12-02)

No trial recorded on this host: a real limit cannot be provoked on demand, so neither the wording of a limit's refusal nor a start on the next model of the user's `fallback` list was observed here.
A worker's next model through `Agent`'s `model`, and another provider's through `delegate_task`,
were not tried either (CR-575, 2026-12-03).

## model-ran-on

Proved (2026-11-29, macOS, T3 Code):

- The `delegate_task` result and `t3_thread_read` `recentRuns[]` both returned
  `providerInstanceId: "antigravity"`, `model: "gemini-4-neon"`, and `executedModel: null`
  (provider-dependent).

## start-spec-writer

Way `Agent`, proved (2026-12-16, Windows, T3 Code on the Claude provider, Claude Code 2.1.347; read
from the session's transcripts): from session `b3be5b00`, which ran `claude-opus-5-5`, `Agent` with
`subagent_type: "chantier:spec-writer"`, `run_in_background: false`, no `model` and no `effort`, at
15:32 UTC. The meta (`subagents/agent-a8101c5517bf12a7f.meta.json`) reads
`agentType: "chantier:spec-writer"`, `requestShape: "foreground"`, `model: "claude-opus-5-5"` and
`modelNotNamed: true`; the transcript's records carry entrypoint `t3-code`, its replies
`claude-opus-5-5` and effort `medium`. The reply came back to the parent after 170 s; the parent
then resumed the agent with `SendMessage`, and the transcript ends 248 s after the start. The parent
and the agent ran the same model, so this start does not tell which of the two an unnamed model
takes.

The chantier project's transcripts on that machine, as read on 2026-12-24, hold 4 foreground
spec-writers, 2 spec critics and 3 retro critics on T3 Code.

Not seen: a spec-writer on `claude-opus-5-6`; an `effort` passed at the start (the row's `high`);
several starts in one message, on T3 Code; an agent the user named.

Way `delegate_task`, untested: no spec-writer was seen to start through it.

## start-spec-critic

Way `Agent`, proved (2026-12-13, Windows, T3 Code on the Claude provider, Claude Code 2.1.340; read
from the session's transcripts): two starts from session `ff244635`, which ran `claude-sonnet-5-5`,
each `Agent` with `subagent_type: "chantier:spec-critic"`, `model: "fable"`,
`run_in_background: false` and no `effort`:

- at 01:04 UTC (`subagents/agent-a47f404ca070d5b90.meta.json`), 160 s;
- at 01:30 UTC (`subagents/agent-aa9c52a0e9db62ba2.meta.json`), 207 s.

Each meta reads `agentType: "chantier:spec-critic"`, `requestShape: "foreground"` and
`model: "fable"`; each transcript's records carry entrypoint `t3-code`, its replies
`claude-fable-5-2`, not the parent's model, and effort `medium`.

Not seen: an `effort` passed at the start (the row's `high`); an agent the user named.

Way `delegate_task`, untested: no spec critic was seen to start through it.

## start-retro-critic

Way `Agent`, proved (2026-12-04, Windows, T3 Code on the Claude provider, Claude Code 2.1.336; read
from the session's transcripts): from session `6a961e37`, which ran `claude-sonnet-5-5`, `Agent`
with `subagent_type: "chantier:retro-critic"`, `run_in_background: false`, no `model` and no
`effort`, at 10:31 UTC, 51 s. The meta (`subagents/agent-af52c7e515931148d.meta.json`) reads
`agentType: "chantier:retro-critic"`, `requestShape: "foreground"`, `model: "claude-opus-5-5"` and
`modelNotNamed: true`; the transcript's records carry entrypoint `t3-code`, its replies
`claude-opus-5-5`, the model `agents/retro-critic.md` named then, and effort `medium`. An earlier
native start of a retro critic (session `41d73ddb`) is told under `start-driver`.

Not seen: a native retro critic on Fable 5.2 on this host; a `model` or an `effort` passed at the
start; an agent the user named.

Way `delegate_task`, untested: no retro critic was seen to start through it.

## start-study-reviewer

Untested. Intended path: `delegate_task(role="review", mode="wait", isolation="shared", ...)`.

## start-issue-griller

Untested. Intended path: `t3_thread_launch` at the project's root, as `start-foreman`, with the
brief's session title and the model and effort of `brief issue-griller`'s start block.

## message-driver

Untested. Intended path: `t3_thread_send(threadId=<childThreadId>, message=..., mode="auto")`.

## message-paused-driver

Untested. Intended path: `t3_thread_send(threadId=<childThreadId>, message=..., mode="auto")` from
the user's session, a thread that did not start the Driver, and the Driver's answer the same way.

## message-site-manager

Untested. Intended path: `t3_thread_send(threadId=<chiefThreadId>, message=..., mode="auto")`.

## driver-hand-back

Proved (2026-11-29, macOS, T3 Code):

- The `delegate_task` trial returned the child's final reply verbatim in `summary` with
  `status: "completed"` and `workState: "result_available"`.

## driver-messages-steering-direct

Untested end-to-end with a running watcher.

## stop-driver

Untested. Intended path: `task_cancel(taskId=..., reason=...)`.

## stop-woken-driver

Untested.

## driver-start-folder

Proved (2026-11-30, macOS, T3 Code direct-mode eval `delete-item` on `gsemet/chantier-eval-sandbox`):

- Delegated with `isolation: "shared"`, the CR-101 Driver started in the parent workspace, created
  the CR git worktree `t3code-2026-11-29.worktrees/batch-01-CR-101`, delegated Investigator, Coder,
  Inspector and Verifier, passed the long gate, opened PR #24 (CI green), and handed back ready.

## stop-own-background-task

Untested in a Driver session.

## name-env-holders

Proved (2026-11-29, macOS, T3 Code):

- Shell inspection (`ps` / `lsof`) ran cleanly from the T3 Code session shell without error.

## stop-session

Untested. Intended path: `t3_thread_interrupt(threadId=..., stop=True)` on a top-level thread.

## agent-ids

Untested in a batch run; T3 Code uses `roles.yaml` directly, with no wrapper file for a Driver; a
worker runs as the plugin's agent type `chantier:<role>`.

## models

Untested since CR-584 (2026-12-08): no start was made from an `--offered` list built from this read.

The read itself was seen (2026-11-29, macOS, T3 Code):

- `orchestrator_capabilities` returned `parentThreadId`, `inheritedProviderInstanceId`,
  `inheritedModel`, `runtimeMode`, `interactionMode`, all configured providers with enabled/disabled
  state, model ids, labels and per-model options, plus `features`.

Not tried (CR-575, 2026-12-03): a worker's `<provider>/<model>` on the parent's own provider,
passed as `Agent`'s `model` by its `<model>` part. No worker was started that way.

## session-skills-tools

Untested in a full `playbook` skill-check run.

## preflight-p2

Proved (2026-11-29, macOS, T3 Code):

- `orchestrator_capabilities` returned `features: {"appOwnedSubagents": true, "asyncPolling": true, "cancellation": true, "batchThreadCreation": true, "threadManagement": true, "incrementalThreadRead": true, "scheduledTasks": true, "maxBatchThreads": 20}`.

## ask-questions

Proved (2026-11-29, macOS, T3 Code):

- `send_to_user` showed the full Markdown text first (observed hard limit: 4,000 characters;
  longer payloads fail validation with `maxLength: ... want 4,000`).
- `ask_question` presented a 5-question multiple-choice card and returned both selected options
  and a free-text "Other" answer cleanly, as well as a single-question card.

`AskUserQuestion` asked one question in a Claude session on T3 Code (2026-12-16) and the user answered it. Several questions in one call of that tool were not tried.

### The Chief of Staff

Mark: untested. No session of the role that follows a whole planning surface (`chief-of-staff`) was
run here. Trial: with no Board running, it asks its one start question by the host's tool.

## show-visual

Proved (2026-12-16, T3 Code, a Claude session):

- `trial-html-render.html`, a card in three states built with Chantier Web's real tokens: checked with `html_preview`, shown with `html_render`. The user confirmed the page is visible while a question is open and that its A/B/C buttons work.
- On T3 Code's dark theme, the product's white look holds in a box with its own background.
- `trial-wide.html`, a 1400 px page: it scrolls sideways in the chat's 728 px, as the user confirmed.
- The real Board opened in the T3 browser tab with `preview_open`, and `preview_snapshot` captured it (seen by the agent).

Not proved:

- The recap staying visible while a question is open was not tested separately.
- "Reads as the real page" was judged by the user on the trial card only, not on a mock of a whole page.

## run-board

Untested in a live T3 Code session.

## board-griller

Untested. Headless runs are not implemented on T3 Code yet; `board/griller_host.py` refuses
cleanly with a one-line message pointing to the Griller skill in a T3 Code thread.

## workspace-trust

Proved for the project folder, its `.agents/changes` planning folder and the sibling folder of the
CR worktrees (2026-12-02, Windows, T3 Code on the Claude provider; eval real-foreman run 6): the
workspace sits inside the trusted eval root; T3 Code asked nothing at the operator's start, at the
Foreman's start or at any Driver's, and no read or write of the Foreman, the Drivers or the
workers was refused for trust (the audit's J13 and J21 read the writes). Untested for paths outside
the attached workspace folders.

## move-session

Untested. `t3_worktree_handoff` is exposed by the T3 MCP server for moving into a new git worktree.

## prompt-cache-ttl

Untested. Varies by underlying provider; shipped default is `5m`.

## steering-wake-bound

Untested. Shipped default is `30m`.

## heartbeat

Untested. Intended path: `schedule_task` / `delete_scheduled_task` (or native `schedule`).

## run-watcher

The row and its ways stay untested; no issue Griller's way was run. A Chief of Staff in Foreman mode ran its watcher under
`Monitor` for a whole run (Windows, Claude provider, 2026-12-02, eval real-foreman run 6): the
printed command with ` --stream`, timeout 1,800,000 ms. Seen: each event block woke the thread; at
each of the 5 expiries ("Monitor expired after 30m with N events delivered") the command was run
again with the cursor of the last `still watching` line, and each start printed `started the board
(PID ...)`, a new PID every time: the board and its forge reader were down between an expiry and the
re-arm, and the Foreman saw "forge reader: none running" for that gap. The row's `schedule_task`
fallback was not armed in that run. What was seen of the tools they name:

- `Monitor`: offered by the Claude Code harness on the Claude provider, not by the `t3-code`
  server; capped at 30 minutes (5 by default) by its description there. Its expiry was tried with a
  probe, not with the watcher (Claude provider, Windows, 2026-12-01): the probe's first line woke
  the thread; at the expiry the thread got "Monitor expired after 15s with 1 event delivered.
  Re-arm it if you still need the watch."; the process `uv run` had started (a Python child)
  stopped at the expiry. Not seen: the watcher itself under `Monitor`, a 30-minute expiry, macOS,
  Linux, Claude Code outside T3 Code. Hence way 1 runs the command again at the expiry rather than
  counting on a watcher still running.
- The board across a `Monitor` expiry (Windows, T3 Code on the Claude provider, 2026-12-02, base
  `ee292cad`): the job the `Monitor` runs its command in had the limits
  `SILENT_BREAKAWAY_OK | KILL_ON_JOB_CLOSE` (0x3000), so the processes the command starts are not
  in it. Under `Monitor`, a process started a throwaway child with `feed.spawn`'s flags of then
  (`CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW`) and another with `CREATE_BREAKAWAY_FROM_JOB`
  added: both died with their live parent at the expiry. Two grandchildren whose parent had
  already exited, with and without the breakaway, lived (stopped afterwards by their PIDs). So the
  host ends the command's process tree by parent PID, and a breakaway changes nothing; since then
  `feed.spawn` starts the board through a launcher that exits at once, so the board has no live
  parent at the expiry. Under a 30-minute `Monitor` (Windows, 2026-12-02), a stand-in for the
  watcher, kept alive as the board's parent, started the real board (`chantier board`, no
  `--stop-idle`) through `feed.spawn`: the board started with the spawn of base `ee292cad` was
  dead after the expiry; the one started with the new spawn (`5d8fb4e`) was alive after it and
  answered `chantier web` (`board already running`). `chantier web` under the `Monitor` showed
  nothing either way: its board stops by itself 30 minutes after its start with no client, the
  same minute as the expiry. Not seen: the real watcher itself across an expiry. The row and
  its `Monitor` way turn proved only by an eval's report that shows the board up across an expiry.
- The background command: its end was seen waking the Antigravity agent (`gemini-4-neon`) and the
  Claude provider's thread; a printed line did not wake the Antigravity agent; the 2-hour stop of a
  background shell was seen on the Claude provider.
- The scheduled task: `schedule_task`, `delete_scheduled_task`, `list_scheduled_tasks` and
  `run_scheduled_task_now` are T3 Code's tools, declared to the agent on the Claude and the
  Antigravity providers. `bindToCurrentThread` (a parameter), the interval schedule and
  `scheduledTaskId` (in the result, beside `boundThreadId` and `nextRunAt`) were seen in the Chief
  of Staff's own T3 Code thread on the Claude provider, 2026-12-01, when it ran `schedule_task`
  (every 55 minutes then; the row says 30). Observed: the task fired during a turn and its prompt
  arrived once the turn had ended, headed as sent by the scheduled task; it found the watcher
  stopped and started it again; `list_scheduled_tasks` showed `lastRunStatus: succeeded` and the
  next run. Not observed: `delete_scheduled_task` was not run; nothing was run on another provider.

### Adding a way

Adding a way for another agent is one JSON object in the row's `ways` list of
`references/hosts/t3code.json` and one paragraph in this section; no code changes. A way names the
`tool` the session must see in its own tool list, its `means` (1 to 4 lines) and its `mark`
(`proved` or `untested`). The order counts: a session uses the first way whose tool it has, and the
last way is the one for any agent.

A Griller's seatless watcher (`watch --no-seat`): unproved on this host; trial: an isolated Griller on T3 Code starts the `watch (no seat)` command by the row's way; check the server it starts, then take the seat in a second thread and start its watcher, and see the take-over line wake the Griller's thread.

### Monitor, for the Chief of Staff

Mark: untested. No session of the role that follows a whole planning surface (`chief-of-staff`) was
run here. Trial: on a surface where a CR blocks and a merge is due, its transcript shows one wake
per event, a silent one every 10 minutes while work is open, the watch armed again after an expiry,
and no wake once no work is left.

## watcher-session-end

Untested in a live watcher run. (Observed during the session: a server restart posted a system
notice that all subagents and background tasks were stopped.)

## board-session-end

Untested.

## message-limit

Untested for `t3_thread_send`. Observed on `send_to_user`: 4,000-character hard validation cap.

The Chief of Staff (`chief-of-staff`, the role of a whole planning surface): untested on this row.
Trial: its relays reach the limit and it reports the refusal with its exact text.

## end-turn-background

Untested. The bounded in-turn poll the row names has not been run on T3 Code. Observations only,
none a proof:

- Seen (eval run 6, T3 Code): a Driver that ended its turn on a background CI wait was not woken
  when the command ended; the notice "Background shell command didn't finish before the previous
  session ended" was lost, three times in one Driver.
- Not tried: another T3 Code version; a background task that ends while its parent is still in a
  turn.
- Not tried: `t3_background_wait`. The cards do not name it; they say to poll only.

## subagent-stops

Proved (2026-11-30, macOS, T3 Code direct-mode eval `delete-item`):

- Async `delegate_task` completion woke both the CR-101 Driver (after its delegated Investigator
  finished) and the steering session (delivering the Driver's `[driver CR-101→foreman] hand-back
  ready to merge` message verbatim).

## subagent-stopped-outside

Proved (2026-11-30, macOS, T3 Code direct-mode eval `delete-item`):

- When the first CR-101 Driver failed on quota and across a server restart, T3 Code delivered the
  failure/restart notice to the parent thread and `t3_thread_read` reported `status: "failed"`,
  allowing a clean reclaim (`take --reclaim`) and restart on lease 2.

## resume-subagent

Untested.

## compact

Untested.

The Chief of Staff (`chief-of-staff`, the role of a whole planning surface): untested on this row.
Trial: its session, compacted by the person, answers where everything stands from a new `surface
read`.

## reload-after-compact

Untested. Chantier ships no compaction hook for T3 Code; manual "chantier reload" applies.

The Chief of Staff (`chief-of-staff`, the role of a whole planning surface): untested on this row.
Trial: after a compaction of its session, one reload arrives and it opens by saying the rules were
reloaded.

## write-guard

Untested: one refusal reported on an older plugin is no proof of the whole row.

- Seen on 2026-12-19 on a Mac, plugin 0.15.0, as reported by the session of a trial run (the Griller
  did not see it): a Coder was refused with the guard's own text, `refused: <path> is outside the
  folders this agent may write in (…); write there`, on the paths of the Board's Windows machine.
- Read from `hooks/register.tsx` only, not seen run: the guard is the plugin's mod and hooks
  `agent.spawn`, so it covers a worker started with `Agent`, not a `delegate_task` child, which is a
  thread of its own.

## griller-in-worktree

Untested.

## surface-session-writes

Untested in a live Driver run. Both the project checkout (`chantier`) and its tracked planning
surface (`gsemet-foss-planning-surface`) were writable in the same T3 Code thread during this
session.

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

## Other: configuration

- Observed 2026-11-29 on macOS T3 Code (Antigravity): `T3CODE_THREAD_ID`, `T3CODE_CLI_PATH`,
  `T3CODE_DESKTOP_HOST_SCOPE`, `T3_ACP_MCP_ENDPOINT` and `T3_ACP_MCP_NODE` are set in the shell
  environment. `CLAUDE_AGENT_SDK_VERSION` may also be present even on non-Claude providers, while
  `CLAUDE_CODE_ENTRYPOINT` is only set when Claude Code itself is active.
- Checking `T3CODE_THREAD_ID` ahead of Claude and Copilot environment variables ensures threads
  running inside T3 Code resolve to `t3code` unless `CHANTIER_HOST` explicitly overrides it.
