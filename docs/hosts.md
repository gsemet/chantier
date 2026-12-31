# Supported hosts

The hosts Foreman and direct mode run on, the forges, and Windows.

For Foreman mode:

| Host | Nested session | Foreman heartbeat |
| --- | --- | --- |
| Claude Desktop | `start_session`, left linked | the configured steering wake (55 minutes by default) |
| Copilot SDK host | `create_session` + `send_message` | the configured steering wake (4 minutes by default, `/every`) |
| T3 Code | `t3_thread_launch` + `t3_thread_send` | the configured steering wake (30 minutes by default, `schedule_task`) |

The heartbeat stops on the first wake that sees no Driver run for 30 minutes or more, whatever the
wake's interval. On Claude Code the Foreman also runs a watcher of its own, which wakes it on a merge, a red CI, a conflict or a met wait, so the wake is the safety net. The settings are `hosts.<host>.timing` ([your agents and models](agents-and-models.md)).

Foreman mode refuses every other host (a VS Code tab, the terminal, ...): with no argument the
batches are direct mode there, and a forced `foreman` is refused with the reason. An unattended run and a linked worktree are refused in both modes, with no
fallback.

Direct mode runs on any Claude Code entry point (the Desktop app, the terminal, VS Code, a
Remote Control session), in a Copilot agent session and in a T3 Code thread, checked by
`chantier preflight --direct`.
With no argument it is the mode under Remote Control and on a host that cannot start a Foreman;
a forced `foreman` under Remote Control starts the Foreman in the Site Manager's folder;
`direct` forces it anywhere. The heartbeat is the same, run in the Site Manager's own
session: `chantier status` prints "heartbeat N min" (since its last wake) or "heartbeat stopped"
(a loop ended on purpose).

On Copilot, chantier runs in the Copilot App (on the Copilot SDK, like Claude Desktop: the
table's "Copilot SDK host", Foreman and direct mode) and in the Copilot CLI, in direct mode (a
Copilot agent session in the terminal; the user's statement of 2026-11-16, unproved until a run).
VS Code's local harness is not supported (it does not use the Copilot CLI or SDK); the Copilot
harness in VS Code, arriving, uses them (unproved until a run).

On Copilot, until `copilot-close-end-event` lands, `close` tells that a Driver, the stack driver or a
QA driver still runs by its live lease (10 minutes, renewed by its commands), and the Foreman by a
heartbeat younger than 10 minutes; it no longer sees a Driver's leftover background work after its
hand-back. On Claude Code it reads the transcripts, the lease only shown beside them.

On T3 Code (`t3code`), chantier detects the host automatically from `T3CODE_THREAD_ID` (ahead of
Claude and Copilot environment variables so threads running Claude or Copilot inside T3 Code use T3
Code's MCP orchestration; `CHANTIER_HOST` overrides it). Drivers run through `delegate_task` with
their `$CHANTIER brief <role>` prompt and no wrapper `.agent.md` directory, and their workers, like
the spec-writer, the spec critic and the retro critic, as native `Agent` subagents of the plugin's
agent types (`chantier:<role>`); each role has an ordered list of models in
`config/chantier.defaults.yml` (Claude first, then Gemini, then OpenAI), and a start takes
the first one the session says is offered ([the role's
list](agents-and-models.md#the-roles-list)). Under `hosts.t3code.roles` in `chantier.yaml` an entry is
`<model>` or `<provider>/<model>`, and `model: inherit` runs the parent's model, a worker's too. Expose the seven skills (the Chief of Staff's, for a planning surface, untried on every host) in `~/.agents/skills/` with
`just install-t3code-skills` so every T3 Code provider discovers them. `close` tracks liveness by
leases (like Copilot); the cost of a batch is read for threads on the Claude provider; a thread of
another provider is shown as unknown; the headless board Griller is not implemented on T3 Code
yet.

**A batch that changes host.** A batch follows its Foreman to another host at `foreman set`, between
Claude Code and T3 Code only: Copilot is neither a source nor a target, and the Site Manager's own
claim, in direct mode, does not move the batch. To resume a batch on the new host, have its next
Foreman started from a session there: until that Foreman claims the batch, `chantier brief foreman`
and `chantier host start-foreman` use that session's host (for a direct batch they keep the batch's).
From the claim, the host rows, the timing, the team (agents, skills and tools) and the models are
those of the new host, and the cost counts what each host spent. The new Foreman restarts the Drivers
left on the old host.

A change request's Driver can run on [another of your
machines](configuring-a-project.md#a-driver-on-another-machine). Only T3 Code starts one there;
Claude Code and Copilot start none.

**Recommended on Claude Desktop:** turn on "Connect new sessions to Remote Control" in the app's
settings, so the Foreman's session can be reached from your phone. A host classifier may refuse
the Foreman an action (starting a Release driver, say) until you allow it in that session: type
one line there saying so, from your phone if you are away, and it does that action once, except a
Driver's force push, which goes to the Site Manager, not to you.

| Forge | CLI | Connector | Where |
| --- | --- | --- | --- |
| GitHub | `gh` | `github` | github.com, or GitHub Enterprise when `gh` is logged in to its host |
| GitLab | `glab` | `gitlab` | gitlab.com, or a self-managed server `glab` is logged in to |

chantier's own reads of a forge (the forge reader, the PRs page) go through a connector, read-only
([forge connectors](forge-connectors.md)); a link of another forge is named in the forge reader's error and
on the PRs page, never read; issues of any tracker come from an outside poller
([forge connectors](forge-connectors.md#writing-an-outside-poller)).

The agents use the forge's CLI as it is logged in (`gh auth login`, `glab auth login --hostname
<host>`), on the batch's git remote (`origin`, or `--remote`). Nothing is configured in chantier.

On Windows, the CLI runs natively (no WSL). `chantier gate` runs the long gate in `cmd.exe`, so
write it for it. `chantier cancel` ends a CR's processes at once, with no grace period, and
finds stray ones by their command line only, since Windows does not expose another process's
current directory.

The trials behind each host row's mark are in [Claude Code](proofs/claude-code.md),
[Copilot](proofs/copilot.md) and [T3 Code](proofs/t3code.md); `chantier host <capability>` prints a
row.
