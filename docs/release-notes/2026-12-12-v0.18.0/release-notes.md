<h1 align="center">chantier 0.18.0</h1>

<p align="center"><b>A feature release: a Pruning Driver, issue-driven grilling and cost shares</b></p>

<p align="center"><sub>41 changes since 0.17.0 · Claude Code, GitHub Copilot and T3 Code · MIT</sub></p>

<p align="center">
<a href="https://github.com/gsemet/chantier#install">Install</a> ·
<a href="https://github.com/gsemet/chantier/blob/v0.18.0/docs/tutorial-claude-code.md">Tutorial</a> ·
<a href="https://github.com/gsemet/chantier/blob/v0.18.0/docs/use-cases.md">Use cases</a> ·
<a href="https://github.com/gsemet/chantier/compare/v0.17.0...v0.18.0">Full changes</a>
</p>

---

Changed: a release Driver no longer waits for your go to push its release branch, open its pull request or attach its images; publishing still waits.

## 🌿 Prune a test suite with a Pruning Driver

A pruning change removes redundant tests and adds the obvious ones for what mutation testing shows is missed. It keeps the mutation score and coverage threshold, and a Verifier proves each lot.

## 💬 Let your GitHub issues start a grill

Turn on `chantier issues` and your `/chantier` comments on issues labelled `chantier` reach a Griller of their own. Each issue gets its own budget, its `P` label and a state comment.

## 💸 See who spends what

`chantier cost` now shows the share of the batch spent on orchestration and on the Chief of Staff, with a trend across batches.

<img src="cost-shares.png" alt="chantier cost listing each agent's share, then the orchestration and Chief of Staff shares">

## 🛠 Smaller changes

- **Study Driver and reviewer.** A study answers a question with prototypes and can end with a pull request.
- **Timeline and Gantt.** Rows are denser, bars take the agent's colour, and a button collapses the change column.
- **Batch views fill the window.** Pan and zoom them, and on a phone or touch tablet they take the whole screen.
- **Phone language button.** The phone's top bar now has one.
- **Open a pull request in one click** from the board's Home pages, which are reordered.
- **Recent activity.** A live card on the Notifications page.
- **Go to latest.** The batch navigator's pill now says so.
- **Newer data.** The board warns about data from a newer chantier and turns read-only.
- **A Griller with no writer.** An isolated Griller can file and grill unpublished, and start its own board.
- **A long gate shows as owed** until it has really run.
- **A factory alias** for the Chief of Staff.

<details><summary><b>🐞 All fixes</b></summary>

- Fixed: the board's views stay reachable on short windows.
- Fixed: a Gantt row's pull request link takes the link colour, and its identifier is never cut.
- Fixed: the board's process ends within a bounded time after it is asked to stop.
- Fixed: a long gate ends cleanly when its change's folder moves.
- Fixed: `note`, `log`, `handoff` and `asks` accept `--epoch`.
- Fixed: a stack lease number that is refused says what to run, and a stale stack lease can be taken over.
- Fixed: a study records no verdict.
- Fixed: one failing issue entry no longer hides the other issue reminders.

</details>

<details><summary><b>🛠 For contributors</b></summary>

- **Not exercised by an eval.**
  - Pushing the release branch and opening its pull request without a go. (proved by the scripted scenario)
  - A long gate ends cleanly when the change's folder moves. (proved by the scripted scenario)
  - The `--epoch` flag on `note`, `log`, `handoff` and `asks`. (proved by the scripted scenario)
  - Listening to `/chantier` comments on labelled issues. (proved by the scripted scenario)
  - Refusing a stack lease number with what to run, and taking over a stale lease. (proved by the scripted scenario)
  - A long gate shown as owed until it has run. (proved by the scripted scenario)
  - An isolated Griller that files and grills with no writer, and one that starts the board with its own watcher. (proved by the scripted scenario)
  - The factory alias of the Chief of Staff. (proved by the scripted scenario)
  - The study Driver and reviewer, a study ending with a pull request and no verdict for a study. (proved by the scripted scenario)
  - A Griller, budget, label and state comment for each listened issue, and the other reminders kept when one fails. (proved by the scripted scenario)
  - The board's one-click pull request, Home page order, Recent activity card, pan and zoom, denser Gantt, collapsible column, phone views, language button, "Go to latest" pill, newer-data warning and bounded stop. (proved by the scripted scenario)
  - The Gantt row's pull request link colour.
  - The cost shares of orchestration and the Chief of Staff, with their trend. (proved by the scripted scenario)
  - The Pruning Driver. (proved by the scripted scenario)
- Run 12 of the closing cost eval did not count: its audit failed on one check, and it brought none of these changes to the test.
- The cards' total size is held, the Driver's path is one help page of under 11,000 bytes, and the pages every worker reads are in its card.
- The pull request audit list is split out of the pull request template.
- The docs explain the prefixed and bare skill names and name the Pruning Driver in the Driver lists and the two full diagrams.
- Four scenario and test timing fixes, including the Chief of Staff share line and the `NO_COLOR` live-ready colour test.

</details>
