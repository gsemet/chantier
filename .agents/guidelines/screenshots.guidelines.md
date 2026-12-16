# Screenshots of a change

Rules for every agent of this project (Verifier, QA Driver, demo-explorer, Coder) that takes or
reads a screenshot. `AGENTS.md` cites this file.

## When a PR carries screenshots

Only when its change can be seen: a board page, a docs diagram, a command's coloured output. Such
a PR shows a before and an after of what it changes:

- the before on the base (the default branch, or the PR below in a stack), the after at the PR's
  head;
- variants (phone and desktop) only when the change touches them; otherwise one capture. The
  Verifier judges whether the change can be seen and which variants matter;
- a PR whose change cannot be seen says nothing about screenshots and is not refused for it.

Where they go: the PR's Deliverables section, not Impacts. Each pair is captioned with its before
and after SHAs (seven characters each).

When a visible change cannot be captured (the Claude mod's Chantier Pane pane, a tool missing), the PR
carries one line in Deliverables, `No screenshot: <reason>`, which the Verifier accepts or not. The
pane is the standing example: no screenshot of it is taken; the hooks' tests are its proof.

Every capture is made on the fictional demo folder (`docs/demo/`) or on made-up paths, with the
clock fixed, so no image shows the username or the home folder (`help pr-images`: look at each
image before keeping or uploading it).

The Verifier keeps the images in `<work folder>/verifier/evidence/` and lists each pair in
`before-after.md`.

## The technique, by need

- **Chantier Web**: `scripts/docs_screenshots.py` (Chromium driven by Playwright, on the demo, clock
  fixed at `2026-06-18T10:30:00Z`, light theme, laptop 1400x860 and phone 375x812). For a PR:
  `just docs-screenshots-pr <out> <checkout> <views>`, once on the detached base worktree (the
  before) and once on the PR's worktree (the after), with the views the change touches (file names
  without the size, for instance `config,editor`; the names are in the script). The same file
  names come out of both runs. Two runs on one machine give the same bytes for most images but not all (3 of 31 differed in one pair of runs: a few animated pixels, one page by sub-pixel shifts), so a before and an after of a view the PR did not touch can differ slightly; the Verifier compares what the PR changes. Without argument,
  `just docs-screenshots` retakes the whole set of `docs/chantier-web/`. The script rewrites the
  paths the board shows (surface, repository, plan folder) to made-up ones: a new field of the
  board that shows a local path must be added to its `fix_board`. The dark variant is added to the
  script with the first dark theme of the board, which has none today.
- **Terminal interface (`chantier live`) or a command's coloured output**: a still image of the
  terminal. VHS (charmbracelet) is the means to bring a terminal to a known state before the
  capture, used only when it is needed. A short clip only when the change moves; the Verifier
  chooses. No demo `.tape` file is kept. VHS is not a dependency of the plugin or of `just check`;
  an agent asks the user before installing it.
- **Docs SVG diagram**: Chromium renders the SVG alone at 2x and the screenshot is the diagram's
  box; the SVG of each side is read from git (`git show <rev>:<path>`), so no worktree is needed.

## What was tried (CR-598, Windows 11, 2026-12-09)

- **Board script**: ran with `--checkout`, `--out` and `--views config,editor` (4 files, two runs
  with the same bytes), and with no argument (the 31 files of `docs/chantier-web/`). Trying it showed
  that the Home view of a project printed the plan folder's real path (`plan_path`); the script now
  replaces it.
- **VHS on Windows**: not tried for real: VHS was not installed (neither `vhs` nor `ttyd` on the
  path; `ffmpeg` is), and installing it needs the user's yes. It is offered by `scoop install vhs`
  (main bucket, 0.12.1) and `winget install charmbracelet.vhs` (0.12.1); it also needs `ttyd` and
  `ffmpeg`. Until it runs here, a still of a terminal is taken by showing the command's output as
  an image of the terminal with the means the Verifier has (the host terminal's own capture, with
  made-up paths).
- **Docs diagram**: `docs/cr-lifecycle-simple.svg` at `8c929973^` and at `8c929973`, rendered by
  Playwright's Chromium at 2x: two PNG of 2080x1972 where the added lines of the diagram are
  visible ("answered: done", "or no PR: findings ready", "no PR: you accept, done"). The emoji are
  drawn by the machine's own emoji font, so a diagram's look can differ from another machine's;
  both sides of a pair are taken on the same machine.

## How an image reaches a PR

The images are uploaded to the forge as attachments with the forge's own means. No role pushes a
side or assets branch, and a link into a commit of the branch is lost at a restack.

- **GitHub**: `gh` 2.103.3 (2026-10-26) has `gh pr edit <pr> --attach <file>[#<alt text>]` (and
  `gh pr create --attach`): its help says it uploads an image or video, up to 50 files per call.
  Proved (2026-12-09, gh 2.103.3, PR 610): `gh pr edit 610 --attach "<file>#<alt>"` uploaded two
  PNG and appended `![alt](https://github.com/user-attachments/assets/<id>)` lines to the end of
  the body; the links answer HTTP 200 `image/png` and the images show in the PR. A Driver then
  moves the lines into Deliverables with captions, or passes `--body-file` after the attach. An
  older `gh` without `--attach` has no image upload: say so in the PR's `No screenshot: <reason>`
  line rather than pushing a branch.
- **GitLab**: `glab`'s upload through the API (`glab api projects/:id/uploads`) is the generic
  route; not tried here.
