# Your own agents and models

How to run your own agents in a role, which models each role runs, in what order, and the rule on any other model.

## Your own agents

Any role can run one of your agents, with a model of your choice and the skills it needs. Tell
the Site Manager, and it writes them in an optional `chantier.yaml` at your project's root,
shared with your team (with none, every role runs the plugin's agent). Every role setting is per
host: it goes under `hosts: claude: roles:`, `hosts: copilot: roles:` or `hosts: t3code: roles:`,
never for all hosts:

```yaml
hosts:
  claude:
    roles:
      coder:
        agent: rust-coder
        model: [opus, sonnet]
        skills: [jira]
      cr-driver:
        agent: my-driver
prices:                    # a model chantier has no price for yet, in $/MTok
  claude-example-6-0:
    input: 3
    cache_write_5m: 3.75
    cache_write_1h: 6
    cache_read: 0.30
    output: 15
```

### The layers

The configuration is read in four layers, weakest to strongest, and merged node by node:

| Layer | File | When |
| --- | --- | --- |
| defaults | `config/chantier.defaults.yml` in the plugin (never edit it: a release changes it) | always |
| surface | `chantier.yaml` at the [planning surface](planning-modes.md)'s root, for all its projects | external planning surface |
| surface project | `projects/<name>/chantier.yaml` in the surface | external planning surface |
| repository | `chantier.yaml` at the code repository's root | always |

Each file may be `chantier.yaml` or `chantier.yml`, never both in one place (refused, with both
paths). A layer carries only what it changes: a mapping merges key by key with the layers below, a
value (a scalar, or a list such as `skills` or a role's `model` list) replaces the weaker one whole,
and a `prices` entry is replaced whole. For example, the surface root sets the Coder's `model: opus` for every project, and
one project's code repository sets `model: sonnet`: that project runs Sonnet, the others Opus.

A stronger layer takes a weaker value back by writing `default` (`~` and `null` read the same) as
the value. The surface root names `agent: my-coder`, one project's `chantier.yaml` writes
`agent: default`, and that project runs the plugin's Coder. `model: default` brings back the
shipped list, and `prices: <id>: default`, `board: default`, `ci: default`, `long_gate: default`
and `hosts: copilot: roles: coder: default` do the same for what they name; so does a timing
setting's `default` (`hosts: claude: timing: session: cache_ttl: default`, or `timing: default`
for the whole block), which brings back the shipped value. No model and no agent
can be named `default` (a quoted `"default"` is refused), and an empty value (`agent:` with nothing
after it) is not a reset: it is refused. `chantier playbook` prints each value with its layer in
brackets, and `[reset in <layer>]` for a value taken back. A top-level `roles` key is refused in
every layer: move it under `hosts.<host>.roles`.

`model` is one model or an ordered list of them, first choice first; `escalation` takes the same,
and names the models a new agent of that role starts on after a named trouble. Only `coder`,
`debugger` and `conflict-resolver` carry one. A list is not empty, names each model once, and on
T3 Code holds `inherit` only alone. The former `hosts.<host>.fallback` key is refused, with the line
that says what to write instead.
`skills` and `tools` list what the role needs, which preflight checks; they restrict nothing.

### How a role starts

A role starts one of four ways, from its `agent` and the model chosen from its list (on Copilot, a
model equal to the one the plugin agent's file names counts as none):

| You set | Claude Code | Copilot |
| --- | --- | --- |
| nothing | the plugin's agent, its file's model | the same |
| `agent` only | your agent, its file's model | the same |
| `model` only | the plugin's agent, with the chosen model, its own tools | a generic agent with the role's contract in its prompt and that model |
| `agent` and `model` | your agent, with that model | refused, with the reason: name the model in your agent's own file |

A generic agent has the caller's tools, not restricted (`chantier playbook` says so); a role's tools
change only by naming your own agent. Copilot starts a named agent with a model only once its eval
probe shows it does (`evals/copilot/RUNBOOK.md`, "Models"). A Spec-writer or Spec critic started
generic, or as your own agent, is counted with the Site Manager's steering, not on the grill line
of `chantier cost` (`cost --explain` says so).

On T3 Code a Driver starts through `delegate_task` with its `brief` prompt, with no agent file of
the plugin, on the model the start block prints. A worker, the Spec-writer, the Spec critic and the
Retro critic start as the plugin's agent (`chantier:<role>`) through the native `Agent` tool when
the `Agent` tool's or the session's model list gives the printed model an alias, else (another
provider's model, or an id no listed alias names) through `delegate_task` with that model. The
session that starts one of the last three through `Agent` waits for its reply. `model: inherit` runs
the parent's model for every role: a worker, or one of those three, then starts through
`delegate_task` with no model. One that runs your own agent with no model of yours runs your agent
file's model. On a provider with no `chantier:<role>` type, a worker starts through that provider's
own subagent tool with its brief's prompt unchanged, else through `delegate_task`; neither was tried
([supported hosts](hosts.md)).

### The file's keys

`hosts.<host>.timing` sets three settings: `steering_wake` (how often the Foreman, or the Site
Manager in direct mode, wakes to refresh the status), `cache_ttl` (how long the host's prompt cache
keeps a prefix; the CLI warns when a wake is longer than it, as each wake then starts cold) and
`ci_reruns` (how many times a Driver re-runs a CI job that failed on the infrastructure, 0 or
more). Durations are `<n>s`, `<n>m` or `<n>h`, at least one minute. Written directly under
`timing:`, a setting is the general value; under a column it is that column's. Claude Code's
columns are `subagent` (a Driver: reads `cache_ttl` and `ci_reruns`) and `session` (the Foreman or
the Site Manager: reads `steering_wake` and `cache_ttl`), and T3 Code's the same two; Copilot's are `claude` and `gpt`, the
model family, each reading all three, and the general value serves every other model. A setting
under a column that does not read it is refused. Bounds: on Claude Code `steering_wake` is at most
60 minutes; on Copilot a duration is whole minutes. The shipped defaults are today's behaviour:
Claude Code `steering_wake` 55m, `cache_ttl` 1h for a session and 5m for a subagent, `ci_reruns` 1;
Copilot `steering_wake` 4m, `cache_ttl` 5m, `ci_reruns` 1; T3 Code `steering_wake` 30m, `cache_ttl` 5m,
`ci_reruns` 1. A column's value beats the general one
within a layer, and a stronger layer beats a weaker one, whatever the key. `chantier playbook`
prints the result as `timing:` lines; a running batch keeps the timing it opened with until it
moves to another host ([hosts](hosts.md)). The
[Chantier Web](chantier-web.md)'s Configuration page shows it, for the host chosen, under Settings.

The file's other keys are `prices`, `board` (where [Chantier Web](chantier-web.md) listens: `host`
and `port`), `specifying` (`parallel`: the most CRs specified at once on the project, 4 by default), `batch` (`slots`: the slots `open` gives a batch when no `--slots` is given, 4 by default), `events` (`wake_every`: a session's watcher tells its events no sooner than this after its start or its last telling, 20 s by default), `ci` (`beside_gate: true`: a CR's CI runs while its local long gate runs; it spends CI
minutes on every approved round, off by default) and `long_gate` (`parallel`: how many long gates may run at once; `commands`: the long gate's names and their commands, read only from the code repository's root `chantier.yaml`; [your gates](gates.md)). Only the `chantier` CLI reads these files: it refuses an unknown role or key, a model it cannot take on
that host, and an incomplete price entry, with the line, and turns a model name into an exact
identifier (`chantier playbook` shows the result); the agents pass it as printed. On Claude Code a
model outside the names it knows is refused. On Copilot a well-formed identifier outside GitHub's
tables is accepted as written, so a typo shows only at the start, and a short name that matches
several models stays refused. The names it knows there are GitHub's own tables (`github/docs`, refreshed by `just copilot-models`): the identifier is
the display name with each footnote marker (`[^...]`) and `(preview)` dropped, every other
parenthetical kept, in lower case, each run of spaces made one `-`, dots kept, ends trimmed. An
identifier the CLI reference does not list is derived by that rule, unproved until `listModels()`
(for example `claude-opus-5.6`; one that keeps a parenthetical, such as a fast mode's, is likely not
what Copilot takes,
[copilot-session-usage#67](https://github.com/gsemet/copilot-session-usage/issues/67)). A short
name such as `opus` can match several Copilot models and is then refused as ambiguous, with the
matching identifiers: write the identifier. A required skill the Site Manager's session lacks is warned about, and the role works
without it. The role's contract is its card in the skill, so your agent only needs the tools the
role uses. Extra review steps stay in a `chantier` section of your `AGENTS.md`:

```markdown
## chantier

- security-review: `sec-reviewer`, after the Inspector: OWASP top 10 on the diff
```

A name that is not a built-in role becomes an extra review step: it runs after the Inspector
approves and answers with the same verdict. A running batch keeps the agents, skills and tools it
started with until it moves to another host; models and efforts are read again at each start
([When a change applies](#when-a-change-applies)).

## The role's list

Each role has an ordered list of models per host. A start takes the first one the starting session
can start; the ones after it are there when it cannot:

```yaml
hosts:
  t3code:
    roles:
      coder:
        model: [claude-sonnet-5-6, gemini-4-carbon, gpt-6.1-sol]
      retro-critic:
        model: [claudeAgent/claude-fable-5-2, antigravity/gemini-4-neon]
```

At each start the agent that starts another runs `chantier brief`, which prints the prompt and, below
it, a `=== start` block: the agent, the chosen model, `next=` (the ones after it), `skipped=` (the
ones the host does not offer), the escalation models and the effort. On T3 Code it passes what the
host offers (`--offered <provider>/<model>`) and its own provider (`--provider`), which is kept when
it offers the model; an entry written without a provider matches any, and a `.` and a `-` in a
version are the same. With none of the list offered, the start stops and says which models it
tried; `model: inherit` there runs the parent's model. On Claude Code and Copilot every entry counts
as available, and a refused start moves along the list. A Driver's brief carries these values for
its workers: on T3 Code its `workers:` line holds the `--provider` and `--offered` options to copy.

The agent's parent moves along the list only when the host does not offer the model, or when the
exact text of a refusal or of the host failure says the model or its provider is unavailable, that
the identifier is unknown or refused, or that a limit of your account or plan was reached. Any other
refusal stops. It writes a note, and you are told afterwards, never asked first. An agent already
running keeps its model until it ends; the next start takes the first model again. On Copilot a role
that runs your own agent has no list of its own (your agent cannot start with a model). Your own
sessions (the Chief of Staff, the Site Manager, a Griller) never switch.

An escalation walks its own list. When none of it can start, that unit stops: chantier says which
models failed and asks you.

### `newest-<family>`

An entry of a `model` or `escalation` list may name a family instead of a version: `newest-opus`,
`newest-sonnet`, `newest-fable`, `newest-terra` and so on. It is kept as written and resolved each
time the configuration is read to the family's newest model in the catalogue chantier ships, so a
new release of chantier moves it with no edit of your file, and with no network. On Claude Code a
family is `opus`, `sonnet`, `fable` or `haiku`, and Claude Code picks the version. `chantier models`
and `playbook` print the entry with the model it is now.

Writing it is your yes, by family, to the newer models it resolves to. When a start reads a newer
model than the last one recorded, `brief` says so on stderr and records a `newest@1` line: the Site
Manager tells you and acts on nothing, and the Configuration page shows it (not on Claude Code). A
`newest-` entry that resolves to a model the same list already names is told by a warning. A version
of chantier without this feature refuses `newest-` on Claude Code and Copilot, and takes it for a
model's name on T3 Code: update every machine that reads the file first.

### When a change applies

The lists and the efforts are read from your files at each start, so a change applies at the next
start, in a running batch too. A running agent keeps its model. Agents, skills, tools and timing stay
those the batch opened with until it moves to another host.

To set the lists from the chat, with recommendations from what your host offers, run
`/chantier:configure`: it asks, restates every change, and writes `chantier.yaml` only after your yes.
With a planning surface it also asks whether the change is for this project or for all of them.

### The `models` command

`chantier models` prints, for the detected host (every host when none is detected, T3 Code
included), each role's `model` list and, for the roles that have one, its `escalation` list, with
the layer that set it, one line each:

```text
models (claude)
coder: claude-opus-5-6, claude-sonnet-5-6 (defaults)
coder escalation: claude-opus-5-6 (defaults)
```

`chantier models <role>` prints that role only. A role running your own agent with no model shows
`(its file's)`. An invalid configuration prints its problems and exits 2; a read writes nothing.

`chantier models set <role> <model>… --host <host>` writes that role's whole list on that host,
first choice first, a `newest-<family>` entry kept as typed; `--escalation` writes its escalation list instead; `--reset` removes the key,
so the weaker layers' list applies again. `--host` is always required. `--reset` is not the model
`inherit`: `models set coder inherit --host t3code` writes `model: inherit` (the parent's model),
which `--reset` would remove. No model is named `default`: the command refuses it and names
`--reset`. It writes, with the same checks as the board, a single file:

- with an external planning surface, the project's `projects/<name>/chantier.yaml` in the surface,
  which the surface's planning sync commits and pushes; it is refused while that planning sync is not running;
- with none, the `chantier.yaml` (or `chantier.yml`) at the code repository's root in the main
  checkout, which chantier neither commits nor pushes: commit it yourself, since until it is
  committed the main checkout may not be fast-forwarded after a merge.

With `--surface` (`models set <role> <model>… --host <host> --surface`, with `--escalation` and
`--reset` too), the file is the planning surface root's `chantier.yaml` (`chantier.yml` when that is
the one present), created when absent, and the list is for all the surface's projects. It is refused
on a read, while the planning sync is not running, and for a project that plans in its own
repository, which has no planning surface. The output names the root file, then the list in effect
for the current project, with `overridden by <file>` when that project's file or the code
repository's holds the same key (the strongest is named); other projects' files are not read. A
setting meant for every project goes in the root file, never copied into each. To drop a project's
copy, run `models set <role> --reset --host <host>` in that project (with `--escalation` for its
escalation list): the weaker layers, the surface root's first, apply again.

It keeps the file's comments, its BOM if it has one, and writes LF line endings, a list of several
as a block sequence. It prints `wrote <file>`, the list now in effect with its layer, `overridden by
<file>` when a stronger layer (the code repository's file; with `--surface`, the project's too)
holds the same key, and `applies at the next start`. `--reset` on a key the file does not hold writes nothing and says so. It appends no
journal line. A list you set replaces the shipped one: later releases' changes to that role's list
no longer reach it until you `--reset` it. Agents run `models set` only on your word.

## The Drivers' context limits

Two settings say how large a Driver's context grows (the CR, stack, release, QA and pruning Drivers alike):

```yaml
context:
  # The window at which the host compacts a Driver (Claude Code: autoCompactWindow).
  autocompact: 300000
  # Safety net for a missing or badly configured autocompact: a Driver past it hands back.
  maximum: 400000
```

- `context.autocompact` (300,000 tokens shipped): the window at which the host compacts a Driver,
  which then reads its brief again and carries on in the same session.
- `context.maximum` (400,000 tokens shipped): the safety net for a missing or badly configured
  autocompact. Past it, the Driver's `context:` line says `; maximum reached:` and then the step
  its unit takes, by which the Driver ends itself (`blocked context`); the steering session stops
  nothing.

Each is a whole number of 1 or more, set in any layer ([The layers](#the-layers)) or on the board's
Configuration page (Settings), and `default` takes it back. `chantier playbook --context` lists both with their value
and source file, the Driver agents' windows and any warning; plain `chantier playbook` prints one
`context:` line after `limits:`. A change applies from each Driver's next `take`: a Driver at work
keeps the values its `take` recorded.

On Claude Code the autocompact's limit is stated wherever the field appears: "On Claude Code this
value acts only through your own Driver agent's file; the plugin's Drivers carry the shipped
value." chantier writes no agent file: the plugin's five Driver files carry
`autoCompactWindow: 300000`, so a value you set reaches a Driver only when its role runs your own
agent (its `agent:` key), whose file you set.

| Host | Who compacts | Window set by | `context:` line | Maximum applies |
| --- | --- | --- | --- | --- |
| Claude Code, plugin's Drivers | The host | The agent files, 300000 shipped; your value does not reach them | Measured | Yes |
| Claude Code, your own Driver agent | The host | Your agent file, which carries the value | Measured | Yes |
| Copilot | The host's own, unproved | Not set by chantier | `not measured` alone for a Driver's round, note and phase; `playbook --context` gives the limits | No (not measured) |
| T3 Code | The host's own, unproved | Not set by chantier | `not measured` alone for a Driver's round, note and phase; `playbook --context` gives the limits | No (not measured) |

A setting that looks wrong is warned about, never refused, by `playbook --context`, plain
`playbook`, `open` (after its `next:` line), the board's Configuration page and the reply to a save:

- the autocompact is at or above the maximum (the maximum would end a Driver before its host
  compacts it);
- on Claude Code, a Driver role runs the plugin's agent and the autocompact differs from that
  agent file's window (silent for a role that runs your own agent);
- on Claude Code, the autocompact is outside 100,000 to 1,000,000 (the host's documented range,
  capped at the model's window).

Known gaps:

- Not measured: that the Drivers' model and host accept a 300,000 or 400,000 window. Both may be
  above the model's window (agents set to 300000 were measured compacting near 165k to 170k), so
  the maximum may never be reached: a Driver ends at the maximum or at the window, whichever comes
  first. The trial: a Driver past 200k on Claude Code, its compaction point read from its session
  file ([the proof page](proofs/claude-code.md#compact)).
- Not proved: that a compacted Driver notices its compaction and reads its brief again.
- The autocompact moves no compaction on Claude Code for the plugin's Drivers: it acts through
  your own agent file.
- Not proved: Copilot's and T3 Code's own compaction.

## Models

The default lists are in the plugin's `config/chantier.defaults.yml`. On Claude Code and Copilot
the first model of a role's list is the one its agent file names; the Foreman is a session, with no
agent file. `chantier playbook` prints each role's line, the Foreman's as `foreman:`; the start
itself takes `brief`'s start block. `hosts.<host>.roles.foreman` sets its `model` and `effort`, and no
other key.

Claude Code ships the first column below, T3 Code the three columns in this order (identifiers with
no provider name), Copilot its own column, a list of one. The three critics have longer lists, given
under the table:

| Role | Claude Code and T3 Code, first | T3 Code, second | T3 Code, third | Copilot |
| --- | --- | --- | --- | --- |
| Chief of Staff | your session | | | your session |
| Site Manager | your session (Opus 5.6 recommended) | | | your session |
| Foreman | Sonnet 5.6, effort medium | Gemini 4 Carbon | GPT-6.1 Terra | Claude Sonnet 5.6 |
| Stack and release drivers | Sonnet 5.6 | Gemini 4 Carbon | GPT-6.1 Terra | Claude Opus 5.6 |
| CR driver | Sonnet 5.6 | Gemini 4 Carbon | GPT-6.1 Terra | Claude Sonnet 5.6 |
| QA driver | Sonnet 5.6 | Gemini 4 Carbon | GPT-6.1 Terra | Claude Sonnet 5.6 |
| Pruning driver (mutation testing) | Sonnet 5.6, effort medium | Gemini 4 Carbon | GPT-6.1 Terra | Claude Sonnet 5.6 |
| Demo driver | Sonnet 5.6, effort medium | Gemini 4 Carbon | GPT-6.1 Terra | Claude Sonnet 5.6 |
| Coder | Sonnet 5.6 | Gemini 4 Carbon | GPT-6.1 Sol | GPT-6.1 Sol |
| Investigator | Sonnet 5.6 | Gemini 4 Hydrogen | GPT-5.6 Luna | GPT-5.6 Luna |
| Inspector | Sonnet 5.6 | Gemini 4 Carbon | GPT-6.1 Sol | GPT-6.1 Sol |
| Verifier, Debugger, Conflict resolver | Sonnet 5.6 | Gemini 4 Carbon | GPT-6.1 Terra | GPT-6.1 Terra |
| Researcher (a study's session) | Opus 5.6, effort high | Gemini 4 Neon | GPT-6.2 Astra | Claude Opus 5.6 |
| Spec-writer | Opus 5.6 | Gemini 4 Neon | GPT-6.2 Astra | Claude Opus 5.6 |
| Spec critic | Fable 5.2 | Gemini 4 Neon | GPT-6.2 Astra | Claude Fable 5.2 |
| Retro critic | Fable 5.2, effort medium | Gemini 4 Neon | GPT-6.2 Astra | Claude Fable 5.2 |
| Study reviewer | Fable 5.2, effort medium | Gemini 4 Neon | GPT-6.2 Astra | Claude Fable 5.2 |
| Board's Griller | Opus 5.6 | Gemini 4 Neon | GPT-6.2 Astra | Claude Opus 5.6 |
| Escalation (Coder, Debugger, Conflict resolver) | Opus 5.6 | Gemini 4 Neon | GPT-6.2 Astra | Claude Opus 5.6 |

The Spec critic, the Retro critic and the Study reviewer share one list, so that a critic still runs where the dearest
models are not available (an organisation may disable them):

- Claude Code: Fable 5.2, then Opus 5.6.
- T3 Code and Copilot: Fable 5.2, Gemini 4 Neon, GPT-6.2 Astra, Opus 5.6, GPT-6.1 Sol. All five are in
  GitHub's tables; on Copilot every entry after the first starts a generic agent.

The board's Griller runs only the plugin's own agent: its models are yours to set, its agent is not (see [Chantier Web](chantier-web.md#the-chantier-boards-griller)). It runs on Claude Code only, so its T3 Code list has no effect today.

**Effort** is a key beside the model, per role and per host:
`hosts.<host>.roles.<role>.effort`, one of `low`, `medium`, `high`, `xhigh` or `max`; `default`
takes a layer's value back and passes none. The shipped defaults set `medium` for the Foreman, the
five Drivers (CR, stack, QA, pruning and release), the Retro critic and the Study reviewer on Claude Code and T3 Code, and `high` for the
Researcher there; every other role keeps its host's default. The effort applies to whichever model of the list runs. `brief`'s
start block prints each worker's effort, that default included, for the Driver to pass, so its own
effort does not lower its workers. Claude Code and T3 Code apply it at the agent's start
(`chantier host effort-at-start`), and the board's Griller run gets it too. Copilot refuses the key.
The board's Configuration page shows and changes the effort of each role.

By default the Spec-writer, the board's Griller and a Researcher another session starts run Opus 5.6 on Claude Code, the Spec critic and
the Retro critic and the Study reviewer run Fable 5.2, and every other role Sonnet 5.6. On Claude Code
the shipped Claude models need Claude Code 2.1.354 or later. The roles that judge
keep cards with goals and boundaries, not procedures. On a named trouble a coding task goes to a new
agent on the role's `escalation` list (first Opus 5.6 by default, set per role in the
configuration), once per CR and then the user, and the report says so. The two rounds after
`max_rounds` (3 by default) run their Coder on that list too. On Copilot the agent files' models run when no
model is passed; a model you set starts a generic agent until Copilot is proved to start a named
agent with a model (the eval's probe). The agent files set `model-policy: required`, except the
Coder's, which leaves it out for that probe: with the policy, the file's model wins over a model
passed at the start
([CLI command reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference#command-line-options));
seen in the Copilot App in CR-296 (a Coder started with GPT-6.1 Sol ran on its file's GPT-5.6
Luna).

**No model outside the list without your yes:** chantier's agents start the Foreman, an agent or a
session on a model outside the role's list only after asking you directly, naming the role, the model
and the effect on cost, and getting an explicit yes for that role and model. What you wrote in a
`chantier.yaml` and the shipped lists already count as that yes. It is a rule of the agents' cards:
the CLI does not check the model a session runs on.

**No look-alike:** if a host refuses a tool or an agent, or a model for another reason than the ones
above ([The role's list](#the-roles-list)), chantier stops and says so; it never picks a look-alike or
a workaround.
