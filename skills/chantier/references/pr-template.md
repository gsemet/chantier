# PR template

The default description of a CR's PR, written by the CR Driver and checked by the Inspector.

## Scope and precedence

- It is the description of a CR's PR (GitHub) or MR (GitLab), written in `<work folder>/pr-body.md` (`<work folder>`: the `work:` line of the CR's facts). A fix CR follows it too; a stack driver opens no PR; a release PR keeps its form.
- The project ranks above it: a template file the forge reads (GitHub `pull_request_template.md` in the root, `docs/` or `.github/`, or `.github/PULL_REQUEST_TEMPLATE/`; GitLab `.gitlab/merge_request_templates/`, `Default.md` when several), or a template or PR rule from `$CHANTIER rules`. Then that template is used as written and this file fills only where it is silent; the Issues References lines go where it puts issue links, else in a `## Issues References` section after its first section.

## The rules

You know how to write a good PR: these are only what you cannot guess.

- English, for a reader outside the team: no internal reference in the title or the body (CR, batch, round, `.agents/changes/` path, a chantier role as the doer of the work). Those go in "Internal references", last and outside the fold.
- Keep the template's order. A section with nothing to say is left out: no "None", no empty section. Issues References comes from the specification's `issue:` line (`Closes #<n>` unless the project's rules say otherwise); you never comment on the ticket. Human decisions comes from `02-answers.md`.
- Claim only what is proven: name the SHA (seven characters) each proof judged, mark an unproven claim `**UNVERIFIED:**` and a passed-by proof `STALE`; a proof carried over a clean rebase reads `at <head7> (carried from <sha7>)`. The Review box stays unchecked until a pass is recorded with `$CHANTIER note`.
- Known gaps lists what the PR leaves on purpose, every `**UNVERIFIED:**` claim included.
- Screenshots are attached with the forge's own CLI (a link into a commit of the branch is lost at a restack). They go in Deliverables, each pair captioned with its before and after SHAs (seven characters); a visible change that cannot be captured carries one line `No screenshot: <reason>` there.
- `archive: in the PR at <path>`: that folder is part of the diff, named only in Internal references.
- The body describes the PR as it is now.

## The template

To copy into `pr-body.md`:

```markdown
## Summary

<!-- Why: the problem solved, in a few sentences. -->

## Issues References

<!-- One line per source ticket, with its closing verb. -->

## Deliverables

<!-- What the reader gets, with a small visual or screenshots when they help, and the impactful choices. -->

## Blast radius

<!-- One grade, what could break and how to roll back. -->

- **1**: local and isolated; a plain `git revert` restores the previous behaviour.
- **2**: several features or shared code; revert is possible but needs checks or follow-ups.
- **3**: wide impact (data, formats, CI, release, public API); rollback is complex or partial.

Grade: <!-- 1 | 2 | 3 -->

## Autonomous decisions

<!-- Decisions taken without the user, with the reason -->

## Known gaps

<!-- What this PR leaves on purpose, with why -->

<details>
<summary>Details</summary>

## Changes

<!-- The key mechanisms and files. -->

## Human decisions

<!-- The user's decisions that shape the change -->

## Impacts

<!-- What users and developers will notice. -->

## Test plan

- [ ] New or changed tests (they fail on the previous code) <!-- or "No behaviour change" -->
- [ ] Local gates at `<sha7>`: <!-- the commands run and their results; never deleted. Where the project's rules make the PR's CI the pre-push gate: only what did run locally at that SHA (a local long gate, a check still asked before the push), else "None: the PR's CI is the pre-push gate"; CI's results stay in the "CI green at" box -->
- [ ] Evidence: before at `<sha7>`, after at `<sha7>` <!-- or why there is none -->
- [ ] Review: approved at `<sha7>` <!-- the SHA of the pass recorded in the CR's notes; unchecked until it is -->
- [ ] Verified at `<sha7>` <!-- a claim carried from an earlier SHA reads `at <head7> (carried from <sha7>)` -->
- [ ] CI green at `<sha7>` <!-- or, checked, "No CI: no check listed at <sha7>" when the forge lists no check at the head after two looks; never deleted, never "CI green" then -->

</details>

## Internal references

<!-- The CR's name and anything only maintainers need. -->
```

## The audit

The Inspector checks:

1. English, written for a reader outside the team.
2. No section missing that has something to say, and none empty or "None".
3. No internal reference or chantier role as the doer, outside Internal references.
4. With an `issue:` line: each ticket is there with the right closing verb.
5. Changes, Impacts and Deliverables match the diff: nothing claimed that is not done, nothing done left out; a structural change has a visual.
6. Blast radius has one grade, explained.
7. Autonomous decisions and Human decisions match the notes and `02-answers.md`: nothing dropped or invented.
8. Known gaps holds every unproven claim and every gap left on purpose.
9. Internal references is last, outside the fold.

Blocking: a false or unproven claim, a delivered change or a gap left out, a decision invented or dropped, a missing ticket, the Review box checked with no recorded pass. The rest is a fix you name, never blocking. With a project template or PR rules, check its sections as it asks.

## A customised version

On the user's request the Chief of Staff files it as a CR (`$CHANTIER file`), grilled and specified like any CR; a CR Driver delivers it by PR. The CR writes a guideline (the rules) and a template in the user's project, starting from this file and the user's wishes, at the place the agent judges right unless the user's answers name one, and links the guideline from the project's instruction file so `$CHANTIER rules` lists it. Once merged, the project's version ranks above this file.
