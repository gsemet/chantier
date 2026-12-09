<h1 align="center">chantier 0.17.0</h1>

<p align="center"><b>A breaking release: ordered model lists, a batch timeline, earlier merge asks</b></p>

<p align="center"><sub>33 changes since 0.16.0 · Claude Code, GitHub Copilot and T3 Code · MIT</sub></p>

<p align="center">
<a href="https://github.com/gsemet/chantier#install">Install</a> ·
<a href="https://github.com/gsemet/chantier/blob/v0.17.0/docs/tutorial-claude-code.md">Tutorial</a> ·
<a href="https://github.com/gsemet/chantier/blob/v0.17.0/docs/use-cases.md">Use cases</a> ·
<a href="https://github.com/gsemet/chantier/compare/v0.16.0...v0.17.0">Full changes</a>
</p>

---

Removed: the per-host `fallback` list. Replace it with a model list for each role, or chantier refuses your `chantier.yaml`.

## 🎚 Give each role its models in order

A role's model is now an ordered list: when one is not offered or hits a limit, the next one is used. Set it with `chantier models` or on the Configuration page.

<img src="model-lists.png" alt="The coder's model setting, a single choice in 0.16.0 and an ordered list in 0.17.0">

## 📈 Follow a batch on a timeline

The board's Batch page has a Timeline tab: one lane per agent, one block per step, with the waits.

<img src="batch-timeline.png" alt="The Timeline tab of a demo batch, with one lane per change and the pull requests beside it">

## 🥞 Merge a stack sooner, or all at the end

In a stack, you are now asked to merge the first ready pull request at once. Choose the `final` delivery to be asked once, when the whole stack is ready.

<img src="stack-ask.png" alt="chantier next and status naming a first ready pull request to ask about">

Changed: on T3 Code, roles no longer take the parent's model by default; each has its own list.
Changed: the Foreman now defaults to Sonnet 5.5 on effort medium; on Copilot it was Opus 5.5.
Changed: agents may no longer start anything on another model without your explicit yes.

## 🛠 Smaller changes

- **Finish a change with no pull request.** It ends "done", with its findings and your justification, and is archived.
- **A stacked change hears its base early.** An `off chain:` line says what to rebase onto before the long checks.
- **Screenshots in pull requests.** A visible change shows before and after pictures where your project's guideline says how.
- **Pull request descriptions** are written for an outside reader from the first draft.
- **The retro critic drops points by default,** so fewer changes are proposed to you.

<details><summary><b>🐞 All fixes</b></summary>

- Fixed: the Foreman gets the command that reads your project rules, and lists it among its commands.
- Fixed: the board's finished column names done changes as well as merged ones, and a restored item keeps its pull request.
- Fixed: the board's add controls keep their height at phone width.
- Fixed: the timeline's running step ends with square corners at the now line.
- Fixed: two timing failures in chantier's own board tests, including a stale forge warning after the seat moved.
- Fixed: the eval audit accepts a help read with no epoch.

</details>

<details><summary><b>🛠 For contributors</b></summary>

- **Not exercised by an eval.**
  - Ask once at the end of a stack with the final delivery. (proved by the scripted scenario)
  - Ask to merge a stack's first ready pull request at once. (proved by the scripted scenario)
  - A stacked change hears its chain base before it pays checks on another. (proved by the scripted scenario)
  - The board's finished column says done as well as merged, and a restored item names its pull request. (proved by the scripted scenario)
  - A change with no pull request is finished and archived with its justification. (proved by the scripted scenario)
  - The timeline's running step has square right corners at the now line. (proved by the scripted scenario)
  - The Timeline tab of agents and steps on the board's Batch page. (proved by the scripted scenario)
  - The board's add controls keep their height at phone width.
  - The `chantier models` command and the ordered list editor on the board. (proved by the scripted scenario)
  - The eval audit accepts a help read with no epoch. (proved by the scripted scenario)
  - The two timing fixes in chantier's board tests. (proved by the scripted scenario)
  - Ordered model lists for each role. (proved by the scripted scenario)
  - The Foreman's configurable model, and the ask before any other model. (proved by the scripted scenario)
- The macOS and Windows CI checks run in two shards each.
- `just check-changed <base>` runs only the tests a change selects, and a project may let the pull request's CI be the pre-push gate; the eval dry run also runs on Windows.
- Workers leave the whole eval dry run to the Driver's pre-push run and to CI.
- The docs diagrams draw the retro critic loop and the missing roles.

</details>
