# Ticket summary, before posting

A CR with an `issue:` line has its reporter told what was accepted before any code; with none, skip the block (say so in a line only if asked). The Griller drafts, only the Chief of Staff posts. Steps:
1. When the user says it is grilled enough, in the turn of the spec-writer's start; offer a Griller's drafts when you next read the folder.
2. Can chantier write to that tracker? GitHub: `gh` reaching the issue (`gh issue view <link>`); GitLab: `glab` (`glab issue view <id>`); Jira or other: the project's rules say, else the capability the session has (MCP tool, CLI) provided it reads the ticket. None: skip and say in one line what is missing.
3. Read `$CHANTIER rules` for a tracker rule (access, key, closing keyword, language, template) and follow it; the defaults here apply only where it says nothing.
4. Draft in `work/` (UTF-8, no BOM): `issue-comment.md` (accepted or not, the scope in two to five bullets, what is left out, "No date yet; the pull request will be linked here.", one line linking a plan and demo posted apart, filled once posted; no CR number or slug, batch, round, role, cost, requirement ID or `.agents/changes/` path), `issue-plan.md` (the decisions for an outside reader), `issue-demo.html` only when the change is visible and imitable (self-contained, no external resource, an HTML comment and a visible line saying it imitates the result; not the batch's demo, which runs the real code).

The plan says what changes for the user, the limits, safety and what the docs will say. Say in a line why there is a demo or not; no script unless needed, the product's real colours and wording. The language is the ticket's (title and body; else English), whatever the chat's; a project rule ranks above. A Jira ticket's link is `https://<site>/browse/<KEY>-<n>`.
5. Check: the ticket named is the `issue:` line's, no private path (home folder, drive letter, `.agents/changes/`), no internal link (planning surface, CR, batch), no other person's data.
6. Show and ask in one step: the comment and plan as chat text, the demo as a file (absolute path, or the host's means to send one), each part's route and tool, the ticket's link and title, each project rule followed, quoted. Ask a yes for that ticket; the user may edit any part, drop the demo or plan, or decline. Record at once in the CR's `02-answers.md` (yes, edits, drop or no), dated, in their words. No yes, nothing posted; a "no" ends the step.
`help ticket-summary-post` for 7 to 9.
A reference built on this shape: [ticket-summary-example](../ticket-summary-example.md).
