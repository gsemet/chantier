# T3 Code: what the user configures

- Prerequisites as for Claude Code: `git` and `uv` (P5), `gh` or `glab` logged in (P9, the card's
  check). P10 does not run on T3 Code; the thread's runtime mode (`full-access`, `auto`,
  `auto-accept-edits` or `approval-required`) controls tool approvals.
- Each T3 Code thread orchestrates one or more enabled providers (`orchestrator_capabilities`).
  Leave a role at `inherit` (the default) to run on the parent thread's provider and model, or set
  `hosts.t3code.roles.<role>.model` to `<model>` or `<provider>/<model>` in `chantier.yaml`.
- Install chantier's four skills into `~/.agents/skills/` (`just install-t3code-skills`, or
  symlinks to `skills/chantier`, `skills/chief-of-staff`, `skills/griller` and `skills/status`) so
  every provider running inside T3 Code discovers them.
- A refused force push is reported like any refusal (`help refused-push`); a CR's branches must
  stay force-pushable.
- Name no compacting command or setting to the user.

[Trials](../../../../docs/proofs/t3code.md#other-configuration)
