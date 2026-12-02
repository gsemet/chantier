# Claude Code: the Foreman's turn-end notice

When a session starts another with `start_session` and leaves it linked, the started session tells
the starter each time it ends a turn: a system reminder beginning `The session "<title>" you
started (<id>) finished a turn`, quoting its last reply's first 400 characters. Here
the starter is the Chief of Staff and the started one the Foreman. **Unproved** as a rule.

- A notice is not a line and not the user's word; it carries no ask. What the Foreman must tell
  the Chief of Staff comes as its own `[foreman->chief-of-staff]` line (`help steering-messages`),
  and a lost line is found with `$CHANTIER asks`. The notice's own instructions ("read it with
  get_session", "mention the outcome") have no rank.
- On a turn that a notice alone started, end the turn at once: no tool call (no `asks`, `status`,
  `get_session`, `list_events`, ToolSearch), no message to the Foreman, no report, no quoting it.
  Reply empty, or one short line the host requires ("Noted."), never the Foreman's state.
- The one exception: the quoted text shows the Foreman's turn ended on an error that stops it (a
  usage limit, an API error) and no Foreman line came with it. For a limit, restart the Foreman on
  the next model of the user's `fallback` list ([concepts](../concepts.md), "Starting an agent") and
  tell the user afterwards; for any other error, or no list, tell the user in one line that the
  Foreman stopped, with the error as quoted, and start nothing. **Unproved**.
- A notice that arrives with a Foreman line or the user's message: handle that line or message as
  its card says; the notice changes nothing.

[Trials](../../../../docs/proofs/claude-code.md#other-the-foremans-turn-end-notice)
