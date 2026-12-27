<h1 align="center">chantier 0.20.0</h1>

<p align="center"><b>A feature release: Drivers on your other machines, taking a change over, and plan moves</b></p>

<p align="center"><sub>67 changes since 0.19.0 · Claude Code, GitHub Copilot and T3 Code · MIT</sub></p>

<p align="center">
<a href="https://github.com/gsemet/chantier#install">Install</a> ·
<a href="https://github.com/gsemet/chantier/blob/v0.20.0/docs/tutorial-claude-code.md">Tutorial</a> ·
<a href="https://github.com/gsemet/chantier/blob/v0.20.0/docs/use-cases.md">Use cases</a> ·
<a href="https://github.com/gsemet/chantier/compare/v0.19.0...v0.20.0">Full changes</a>
</p>

---

## ✨ Highlights

### 🖥 Run a change on another of your machines

You can now have a change's Driver (the agent that takes one change to a ready pull request) work on another computer you own, with its tests and push running there. There, clone the project and run `chantier login <private link> --environment <name> --project <id>`, then tell the Chief of Staff which change goes where. Describe your machines in Chantier Web (**Settings** > **Environments**) to let the Foreman choose, within a limit per machine. Only a T3 Code Foreman can start a Driver there, and only for a change or a fix.

### 🤝 Take a change over, then give it back

You can now take a change from its Driver and finish part of it yourself. Say "I take change 105 from here", work from the block chantier prints, then say "Give it back". A new Driver keeps your commits and checks everything again. The paused Driver can answer your questions on T3 Code only.

### 📦 Start on a planning surface, or move to one

You can now set up a new project on a planning surface (a separate repository that holds the plan of your projects) with `chantier init --project <surface>/projects/<name>`. A project that keeps its plan in its own repository can move it with `chantier migrate`. The first run only shows what would move and delete; `migrate --yes` does it.

### ⚙️ Set up every role on one page

The Configuration page of Chantier Web now shows the roles as flows of cards, with the models, effort, limits and timing on the same page. You can name `newest-opus` or another model family to follow its newest model.

## 🛠 Smaller changes

- Changed: a study now runs in a session of its own (`/chantier:researcher`), no longer in a batch.
- Changed: the `study-driver` settings are ignored; set those models under `researcher`.
- Changed: the default Claude models are now Opus 5.6 and Sonnet 5.6.
- Changed: the skills start the command line through a launcher script, which may need one permission rule.
- **Cost receipt.** Copy it as an image, short or whole.
- **Models.** `--surface` sets a role's models once for every project of a planning surface.
- **Costs** now count a Driver that runs on another machine.
- **Retro.** It is offered when a batch pauses, and only the points you pick are filed.
- **Project rules.** chantier offers to save a correction you give as a rule of your project.
- **Batch views.** The stack's delivery is named, and the view buttons stay in sight on narrow screens.

<img src="cost-receipt.png" alt="The Costs page of Chantier Web with the Copy as image menu open, offering a short image without the detail or a long one with the whole receipt">

<details><summary><b>🔎 More changes</b></summary>

- **Stricter reviews.** The Inspector tries to disprove a change; every numbered point needs a proof line.
- **Release notes** drafted by chantier are written for readers who do not know the feature.
- **Session titles.** The Chief of Staff and the Foreman print the exact title to use.
- **Planning surface.** chantier notices a declared surface when you forget to name it.
- **Lighter agents.** Commands print the next step, and agents read only the instructions that apply.
- **Faster starts.** A worker starts in one command; spec writers and critics cost less on T3 Code.
- **Help** also answers a command's name.

</details>

<details><summary><b>🐞 All fixes</b></summary>

- Fixed: environment edits made while a save is in progress are kept.
- Fixed: a described environment no longer breaks the configuration commands and page.
- Fixed: the Configuration page keeps its address and a pending change.
- Fixed: the board reports both outdated configuration files, and no first newest-model notice.
- Fixed: a handed-over change no longer asks you anything for its waits.
- Fixed: a study placed in a stack stays in it, and its overdue reminder stops repeating.
- Fixed: after a stack leaves drafts, every reason a change cannot is named.
- Fixed: `--print` and `--sync` work before or after the other launcher options.
- Fixed: the launcher passes `--project` only in a planning surface.
- Fixed: the skills say who updates the checkout, and in which argument order.
- Fixed: two test runs from another machine in one second are both recorded.
- Fixed: agents are told to record only the steps that need it.
- Fixed: a loosely typed command name still gets the closest match.
- Fixed: a repository address whose password could be published is refused.
- Fixed: the T3 Code thread is recorded and lease times are labelled UTC.
- Fixed: the Chief of Staff's command list includes the command that files a change.
- Fixed: a failed or interrupted release can be run again without raising the version twice.

</details>

<details><summary><b>🛠 For contributors</b></summary>

- **Not exercised by an eval.**
  - Drivers on other machines, environments and their costs. (proved by the scripted scenario)
  - Taking a change over and giving it back. (proved by the scripted scenario)
  - Setting up and moving to a planning surface, and noticing a declared one. (proved by the scripted scenario)
  - The Configuration page, newest model families and surface-wide models. (proved by the scripted scenario)
  - Studies in a Researcher session, the retro offer, project rules and numbered proof lines. (proved by the scripted scenario)
  - The launcher, the worker start, the Foreman's prompt, native spec writers, help answers and next steps. (proved by the scripted scenario)
  - The receipt image, the batch views and the default models. (proved by the scripted scenario)
  - The session titles, the release checks before the version change, and most fixes above. (proved by the scripted scenario)
  - The Inspector's attempt to disprove, the recorded steps, one command list and two internal fixes, which no check covers.
- Run 14 of the cost eval failed its audit (494 of 495 checks), so it proves none of these changes.
- The cost scorecard now targets model calls and text read.
- The checkout sync instructions are printed in development mode only.
- The handover code was brought back within the lint and test limits.
- A Claude Code host row was shortened to fit its line limit.
- macOS tests run in their own workflow, and several timing tests are steadier.

</details>
