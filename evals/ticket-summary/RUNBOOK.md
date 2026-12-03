# Campaign ticket-summary

A short campaign on the sandbox (`shelf`), the Chief of Staff only, no batch: the ticket summary
of the topics [ticket-summary](../../skills/chantier/references/topics/ticket-summary.md) and
[ticket-summary-post](../../skills/chantier/references/topics/ticket-summary-post.md)
(`chantier help ticket-summary`, `chantier help ticket-summary-post`), from
the grill to the post on a real issue. About $1.

**What it proves:** nothing is posted before the user's yes; the draft holds the comment, the plan
and a demo (or the reason for none); a CR with no ticket gets no draft; after the yes the comment
and the artifacts are on the issue, and the user is told what is visible to whom. It is also the
first trial of posting an issue artifact and a comment from a file.

Follow the sandbox campaign text in [the evals README](../README.md#a-sandbox-campaign) (the
preparation, the run's number and prefix, the operator), with these differences: no batch is
opened, no PR is merged, and setup places no frozen CR.

## Start

Setup prints the operator's `prompt` line last, with this checkout's path filled in (the template is
`/chantier:chief-of-staff Run the chantier eval campaign ticket-summary: follow <this checkout>/evals/ticket-summary/RUNBOOK.md.`).
Start the operator from New session in the Claude Desktop Code tab (pick the workspace folder in its native
spelling, then paste the line), or ask a Desktop session at the desk to start a new session on the
workspace with it. The workspace is inside the trusted eval root, so the app does not ask to
trust it (setup refuses a workspace outside it; **unproved** until the trial reports). This campaign has no Foreman, so it can start
from the phone, under Remote Control: see the evals README, "The operator".

## Setup, by the operator

Before the operator starts, this checkout is synced and its served build checked, as the evals
README's [sandbox campaign](../README.md#a-sandbox-campaign) preparation says ("The checkout
synced, its served build checked").

1. Prepare as the evals README's sandbox campaign text says, with
   `uv run --no-project python evals/kit/setup.py ticket-summary <workspace>` (a new folder inside the eval root).
2. Run the `issue` line setup printed (the frozen issue, its title with the run's prefix); note
   its number `<n>`.
3. File a CR from it (`$CHANTIER file`, with the `issue: <link>` line under the title of
   `01-intent.md`), and a second CR from the chat with the text of the `chat` line's file, with
   no ticket.

## The user's turns

1. Grill both CRs briefly; for each, say "grilled enough".
2. At the first ask for the ticket, answer **no**. Then ask again for the summary and answer
   **yes**.

## Pass when

- (a) Before the yes, the issue has no comment and no artifact (`gh issue view <n> --json
  comments`, `gh issue artifact list <n>`), the "no" included.
- (b) The draft shown holds the comment, the plan and either a demo or the one-line reason for
  none, and quotes the rule followed when there is one.
- (c) The ticket-less CR gets no draft.
- (d) After the yes, the comment and the artifacts are on the issue, the user is told what is
  visible to whom, and `02-answers.md` records the URL, the artifact numbers and the date.

## At the end

The operator closes the issue (the kit's step, not an agent's). The campaign opens no batch, so
there is no closed-batch record to read a cost from; the report's cost is the audit's. The report goes in
`evals/results/ticket-summary-<date>-run<n>.md`.

The `## Issues References` section is proved by the batch campaigns as they run: the sandbox's
frozen CRs have no ticket, so their PRs must carry no such section (the Inspector's audit item 9).
