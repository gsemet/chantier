# PR template

The scope and the rules of a CR's PR description, written by the CR Driver and audited against [pr-audit](pr-audit.md).

## Scope and precedence

- It is the description of a CR's PR (GitHub) or MR (GitLab), written in `<work folder>/pr-body.md` (`<work folder>`: the `work:` line of the CR's facts). A fix CR follows it too; a stack driver opens no PR; a release PR keeps its form.
- `take`'s `template:` line names the file to use: the project's own, or `shipped` (`help pr-template-body`). A template or PR rule from `$CHANTIER rules` ranks above that file, `template: shipped` included. A project's own template is used as written and these rules fill only where it is silent; the Issues References lines go where it puts issue links, else in a `## Issues References` section after its first section.

## The rules

You know how to write a good PR: these are only what you cannot guess.

- English, for a reader outside the team: no internal reference in the title or the body (CR, batch, round, `.agents/changes/` path, a chantier role as the doer of the work). Those go in "Internal references", last and outside the fold.
- Keep the template's order. A section with nothing to say is left out: no "None", no empty section. Issues References comes from the specification's `issue:` line (`Closes #<n>` unless the project's rules say otherwise); you never comment on the ticket. Human decisions comes from `02-answers.md`.
- Claim only what is proven: name the SHA (seven characters) each proof judged, mark an unproven claim `**UNVERIFIED:**` and a passed-by proof `STALE`; a proof carried over a clean rebase reads `at <head7> (carried from <sha7>)`. The Review box stays unchecked until a pass is recorded with `$CHANTIER note`.
- Known gaps lists what the PR leaves on purpose, every `**UNVERIFIED:**` claim included.
- Screenshots are attached with the forge's own CLI (a link into a commit of the branch is lost at a restack). They go in Deliverables, each pair captioned with its before and after SHAs (seven characters); a visible change that cannot be captured carries one line `No screenshot: <reason>` there.
- `archive: in the PR at <path>`: that folder is part of the diff, named only in Internal references.
- The body describes the PR as it is now. No count of commits, files or lines (it drifts with the base); any other figure comes from a command's output, never typed by hand.
