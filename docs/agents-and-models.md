# Your own agents and models

How to run your own agents in a role, which model each role runs, the fallback models you list for a limit, and the no-fallback rule.

## Your own agents

Any role can run one of your agents, with a model of your choice and the skills it needs. Tell
the Chief of Staff, and it writes them in an optional `chantier.yaml` at your project's root,
shared with your team (with none, every role runs the plugin's agent). Every role setting is per
host: it goes under `hosts: claude: roles:`, `hosts: copilot: roles:` or `hosts: t3code: roles:`,
never for all hosts:

```yaml
hosts:
  claude:
    roles:
      coder:
        agent: rust-coder
        model: opus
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
value (a scalar, or a list such as `skills`) replaces the weaker one whole, and a `prices` entry is
replaced whole. For example, the surface root sets the Coder's `model: opus` for every project, and
one project's code repository sets `model: sonnet`: that project runs Sonnet, the others Opus.

A stronger layer takes a weaker value back by writing `default` (`~` and `null` read the same) as
the value. The surface root names `agent: my-coder`, one project's `chantier.yaml` writes
`agent: default`, and that project runs the plugin's Coder. `model: default` brings back the
shipped model, and `prices: <id>: default`, `board: default`, `ci: default`, `long_gate: default`
and `hosts: copilot: roles: coder: default` do the same for what they name; so does a timing
setting's `default` (`hosts: claude: timing: session: cache_ttl: default`, or `timing: default`
for the whole block), which brings back the shipped value. No model and no agent
can be named `default` (a quoted `"default"` is refused), and an empty value (`agent:` with nothing
after it) is not a reset: it is refused. `chantier playbook` prints each value with its layer in
brackets, and `[reset in <layer>]` for a value taken back. A top-level `roles` key is refused in
every layer: move it under `hosts.<host>.roles`.

`escalation` names the model a new agent of that role starts on after a named trouble.
Only `coder`, `debugger` and `conflict-resolver` carry one.
`skills` and `tools` list what the role needs, which preflight checks; they restrict nothing.

### How a role starts

A role starts one of four ways, from its `agent` and `model` (a model equal to the role's default
counts as none):

| You set | Claude Code | Copilot |
| --- | --- | --- |
| nothing | the plugin's agent, its file's model | the same |
| `agent` only | your agent, its file's model | the same |
| `model` only | the plugin's agent, with that model, its own tools | a generic agent with the role's contract in its prompt and that model |
| `agent` and `model` | your agent, with that model | refused, with the reason: name the model in your agent's own file |

A generic agent has the caller's tools, not restricted (`chantier playbook` says so); a role's tools
change only by naming your own agent. Copilot starts a named agent with a model only once its eval
probe shows it does (`evals/copilot/RUNBOOK.md`, "Models"). A Spec-writer or Spec critic started
generic, or as your own agent, is counted with the Chief of Staff's steering, not on the grill line
of `chantier cost` (`cost --explain` says so).

On T3 Code a Driver starts through `delegate_task` with its `brief` prompt, with no agent file of
the plugin, and its model is `inherit` (the thread's own) by default. A worker starts as the
plugin's agent (`chantier:<role>`) through the native `Agent` tool: with `inherit` or no model it
runs its agent file's model, not the parent's; a model you set under `hosts.t3code.roles` is passed
as `Agent`'s `model` when the `Agent` tool's or the session's model list gives it an alias, else
(another provider's model, or an id no listed alias names) the worker starts through
`delegate_task` with that model. On a provider with no `chantier:<role>` type, a worker starts
through that provider's own subagent tool with its brief's prompt unchanged, else through
`delegate_task`; neither was tried ([supported hosts](hosts.md)).

### The file's keys

`hosts.<host>.timing` sets three settings: `steering_wake` (how often the Foreman, or the Chief of
Staff in direct mode, wakes to refresh the status), `cache_ttl` (how long the host's prompt cache
keeps a prefix; the CLI warns when a wake is longer than it, as each wake then starts cold) and
`ci_reruns` (how many times a Driver re-runs a CI job that failed on the infrastructure, 0 or
more). Durations are `<n>s`, `<n>m` or `<n>h`, at least one minute. Written directly under
`timing:`, a setting is the general value; under a column it is that column's. Claude Code's
columns are `subagent` (a Driver: reads `cache_ttl` and `ci_reruns`) and `session` (the Foreman or
the Chief of Staff: reads `steering_wake` and `cache_ttl`), and T3 Code's the same two; Copilot's are `claude` and `gpt`, the
model family, each reading all three, and the general value serves every other model. A setting
under a column that does not read it is refused. Bounds: on Claude Code `steering_wake` is at most
60 minutes; on Copilot a duration is whole minutes. The shipped defaults are today's behaviour:
Claude Code `steering_wake` 55m, `cache_ttl` 1h for a session and 5m for a subagent, `ci_reruns` 1;
Copilot `steering_wake` 4m, `cache_ttl` 5m, `ci_reruns` 1; T3 Code `steering_wake` 30m, `cache_ttl` 5m,
`ci_reruns` 1. A column's value beats the general one
within a layer, and a stronger layer beats a weaker one, whatever the key. `chantier playbook`
prints the result as `timing:` lines; a running batch keeps the timing it opened with. The
[web board](web-board.md)'s Configuration page has a Timing tab for it.

The file's other keys are `prices`, `board` (where [the web board](web-board.md) listens: `host`
and `port`), `specifying` (`parallel`: the most CRs specified at once on the project, 4 by default), `batch` (`slots`: the slots `open` gives a batch when no `--slots` is given, 4 by default), `events` (`wake_every`: a session's watcher tells its events no sooner than this after its start or its last telling, 20 s by default), `ci` (`beside_gate: true`: a CR's CI runs while its local long gate runs; it spends CI
minutes on every approved round, off by default) and `long_gate` (`parallel`: how many long gates may run at once; `commands`: the long gate's names and their commands, read only from the code repository's root `chantier.yaml`; [your gates](gates.md)). Only the `chantier` CLI reads these files: it refuses an unknown role, key or model, and an
incomplete price entry, with the line, and turns a model name into an exact identifier
(`chantier playbook` shows the result); the agents pass it as printed. On Copilot the names it
knows are GitHub's own tables (`github/docs`, refreshed by `just copilot-models`): the identifier is
the display name with each footnote marker (`[^...]`) and `(preview)` dropped, every other
parenthetical kept, in lower case, each run of spaces made one `-`, dots kept, ends trimmed. An
identifier the CLI reference does not list is derived by that rule, unproved until `listModels()`
(for example `claude-opus-4.8-(fast-mode)`, likely not what Copilot takes,
[copilot-session-usage#67](https://github.com/gsemet/copilot-session-usage/issues/67)). A short
name such as `opus` can match several Copilot models and is then refused as ambiguous, with the
matching identifiers: write the identifier. A required skill the Chief of Staff's session lacks is warned about, and the role works
without it. The role's contract is its card in the skill, so your agent only needs the tools the
role uses. Extra review steps stay in a `chantier` section of your `AGENTS.md`:

```markdown
## chantier

- security-review: `sec-reviewer`, after the Inspector: OWASP top 10 on the diff
```

A name that is not a built-in role becomes an extra review step: it runs after the Inspector
approves and answers with the same verdict. A running batch keeps the team it started with.

## Fallbacks

When a limit of your account or plan (a usage, weekly, daily, session or rate limit, a quota)
refuses a role's model, chantier can start the same role again on the next model of a list you
wrote, one list per project and host, for every role:

```yaml
hosts:
  claude:
    fallback: [sonnet, haiku]
```

Each entry is a model of that host, as `model` takes it, listed once; `inherit` is refused on T3
Code. A list in a stronger layer replaces a weaker layer's list whole, and `default` takes it back
([The layers](#the-layers)). chantier ships no list: with none, a limit stops the agent and is
reported, as before. The list is read live, never recorded in a batch: a change applies to the
agents started afterwards. The agent's parent makes the switch, only on a refusal or a host
failure whose exact text names a limit, on the first model not yet refused for that start, and
writes a note; you are told afterwards, never asked first. An agent already running stays on its
fallback until it ends; the next start takes the role's preferred model again. On Copilot a role
that runs your own agent cannot fall back (your agent cannot start with a model), and
`chantier playbook` says so on its `fallback:` line. Your own sessions (the Chief of Staff, a
Griller) never switch: the Chief of Staff names the first model of the list for you to resume on.

To set the models and this list from the chat, with recommendations from what your host offers, run
`/chantier:configure`: it asks, restates every change, and writes `chantier.yaml` only after your yes.

## The Drivers' context limits

Two settings say how large a Driver's context grows (the CR, stack, release and QA Drivers alike):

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
  autocompact. A Driver whose `context:` line ends `; maximum reached` ends itself by a
  `blocked context` hand-back; the steering session stops nothing.

Each is a whole number of 1 or more, set in any layer ([The layers](#the-layers)) or on the board's
Limits tab, and `default` takes it back. `chantier playbook --context` lists both with their value
and source file, the Driver agents' windows and any warning; plain `chantier playbook` prints one
`context:` line after `limits:`. A change applies from each Driver's next `take`: a Driver at work
keeps the values its `take` recorded.

On Claude Code the autocompact's limit is stated wherever the field appears: "On Claude Code this
value acts only through your own Driver agent's file; the plugin's Drivers carry the shipped
value." chantier writes no agent file: the plugin's four Driver files carry
`autoCompactWindow: 300000`, so a value you set reaches a Driver only when its role runs your own
agent (its `agent:` key), whose file you set.

| Host | Who compacts | Window set by | `context:` line | Maximum applies |
| --- | --- | --- | --- | --- |
| Claude Code, plugin's Drivers | The host | The agent files, 300000 shipped; your value does not reach them | Measured | Yes |
| Claude Code, your own Driver agent | The host | Your agent file, which carries the value | Measured | Yes |
| Copilot | The host's own, unproved | Not set by chantier | `not measured`, with the limits | No (not measured) |
| T3 Code | The host's own, unproved | Not set by chantier | `not measured`, with the limits | No (not measured) |
| A host that measures but cannot compact (none today) | Nobody | - | `does not compact` | Yes, and the autocompact acts as the hand-back point |

A setting that looks wrong is warned about, never refused, by `playbook --context`, plain
`playbook`, `open` (after its `next:` line), the board's Limits tab and the reply to a save:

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

The default model of each role is in the plugin's `config/chantier.defaults.yml`, equal to its
agent file's; the Foreman is a session, with no agent file to be equal to. On T3 Code every role's
default is `inherit` (for a Driver, the model of the thread that starts it; for a worker, started as
the plugin's agent, its agent file's model), except the Foreman's: `claude-sonnet-5-5`, effort
`medium`. `chantier playbook` prints the Foreman's `foreman:` line, which its start takes;
`hosts.<host>.roles.foreman` sets its `model` and `effort`, and no other key.

| Role | Claude | Copilot |
| --- | --- | --- |
| Chief of Staff | your session (Opus 5.5 recommended) | your session |
| Foreman | Sonnet 5.5, effort medium | Claude Sonnet 5.5 |
| Stack and release drivers | Sonnet 5.5 | Claude Opus 5.5 |
| CR driver | Sonnet 5.5 | Claude Sonnet 5.5 |
| QA driver | Sonnet 5.5 | Claude Sonnet 5.5 |
| Coder | Sonnet 5.5 | GPT-6.1 Sol |
| Investigator, Demo explorer | Sonnet 5.5 | GPT-5.6 Luna |
| Inspector | Sonnet 5.5 | GPT-6.1 Sol |
| Verifier, Debugger, Conflict resolver | Sonnet 5.5 | GPT-6.1 Terra |
| Spec-writer | Opus 5.5 | Claude Opus 5.5 |
| Spec critic | Opus 5.5 (Fable on request) | Claude Opus 5.5 |
| Retro critic | Opus 5.5 | Claude Opus 5.5 |
| Board's Griller | Opus 5.5 | Claude Opus 5.5 |

The board's Griller runs only the plugin's own agent: its model is yours to set, its agent is not (see [the web board](web-board.md#the-boards-griller)).

**Effort** is a key beside the model, per role and per host:
`hosts.<host>.roles.<role>.effort`, one of `low`, `medium`, `high`, `xhigh` or `max`; `default`
takes a layer's value back and passes none. The shipped defaults set `medium` for the Foreman and
the four Drivers (CR, stack, QA and release) on Claude Code and T3 Code; every other role keeps its
host's default.
The Driver's `Team:` line prints each worker's effort, that default included, for the Driver to pass,
so its own effort does not lower its workers. Claude Code and
T3 Code apply it at the agent's start (`chantier host effort-at-start`), and the board's Griller
run gets it too. Copilot refuses the key. A running batch keeps the efforts it opened with; the
board's Configuration page neither shows nor changes them.

By default every role but the Spec-writer, the Spec critic, the Retro critic and the board's Griller runs Sonnet 5.5 on Claude Code. The roles that judge
keep cards with goals and boundaries, not procedures. On a named trouble a coding task goes to a new
agent on the role's `escalation` model (Opus 5.5 by default, set per role in the configuration),
once per CR and then the user, and the report says so. On Copilot the agent files' models run when no
model is passed; a model you set starts a generic agent until Copilot is proved to start a named
agent with a model (the eval's probe). The agent files set `model-policy: required`, except the
Coder's, which leaves it out for that probe: with the policy, the file's model wins over a model
passed at the start
([CLI command reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference#command-line-options));
seen in the Copilot App in CR-296 (a Coder started with GPT-6.1 Sol ran on its file's GPT-5.6
Luna).

**No other model without your yes:** chantier's agents start the Foreman, an agent or a session on a
model other than the configured one only after asking you directly, naming the role, the model and
the effect on cost, and getting an explicit yes for that role and model. What you wrote in a
`chantier.yaml`, the escalation model and your `fallback` list already count as that yes. It is a rule
of the agents' cards: the CLI does not check the model a session runs on.

**No fallback but your own list:** if a host refuses a model, a tool or an agent, chantier stops
and says so; it never picks a look-alike or a workaround. The one exception is a limit and your
`fallback` list ([Fallbacks](#fallbacks)): the next model you listed starts, and nothing else.
