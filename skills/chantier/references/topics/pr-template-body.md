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
