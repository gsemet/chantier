
# Chantier Web

Chantier Web is the web page of the Chantier Board (`chantier board`, which `chantier web` starts when none runs). It shows a planning folder, for this machine, and for any device on your network when you open it to the network: your laptop, or your phone while the batch runs somewhere else. It shows the batch and its CRs, the backlog, the costs and each CR's files, and it lets you triage the backlog. It never touches a batch. It reads your forge with your own `gh` or `glab`, read-only, for a batch's PRs. The page is one client of the Chantier Board's published API, [protocol 1](server-api.md): it talks to the Board over a WebSocket, which pushes each change to the page as it happens, and over HTTP with a long-poll when the socket does not open (the footer then says `(HTTP)`).

The pictures on this page are taken from the real Chantier Web by `just docs-screenshots`, on a made-up planning surface (`docs/demo/`, see [its README](demo/README.md)): three fictional projects, the clock fixed at 2026-06-18 10:30 UTC. Nothing in them is a real project.

For the other views, Chantier Pane in Claude Code and Chantier Live in the terminal, see [views](views.md). To start the Board, open it to the local network and stop it, see [Starting the Chantier Board](#starting-the-chantier-board).

## The views

The breadcrumb at the top names where you are, and stays in place when the page scrolls. The left bar lists the views and the project. The button at its top collapses it to a thin strip of icons (each view, the project's mark, the sync state and the language button keep their name as a tooltip, and Notifications shows a small mark while it has something for you) and expands it again; the browser remembers the choice, the same for every project. On a window of 1000px or less the bar becomes a bottom bar and the project picker sits at the top. A planning surface with several projects opens the picker's menu with the surface as its header: the grid icon, its name in bold and "overview · N projects" under it. A click on that header opens the overview from any page. A line follows, then the projects, slightly indented; a single project has no such header.

![The project picker, open](chantier-web/picker-pc.png)

The data updates live: the Board pushes a change within a few seconds, with no polling by the page. The line under the bar says how old the data is (`Data: 0 s ago`), or that the Board is unreachable; over the HTTP long-poll it adds `(HTTP)`.

### Home: the planning surface

![The planning surface: one line per project](chantier-web/home-pc.png)

With several projects, Home is the table of the surface (its name is the page's title): each project's line shows its folder in the surface and its code repository as its `checkout.yml` names it (`.repo` with no `repo:` line), then the batch (running or not), the CRs working, the PRs to review (ready to merge), a progress gauge, what was spent against the budget, and the numbers of the intake and the grill. A path too long for its place is cut, and shown whole when you hover it. A click on a project's line opens that project. Above the table, the surface's Project card shows its path and upstream. Under the table, **Recent activity** (left, wide) lists the 20 latest events across the projects (merged, dropped, PR opened, release), newest first, with a link to History, and **Open PRs** (right) lists every project's open PRs or MRs (the project's mark on each line; ready to merge, red CI and working, with the CR and its PR number; a click opens the PR or MR on the forge in a new tab, and a line with no web address opens the project). The surface's Home is read-only.

### Home: a project

![A project's Home](chantier-web/project-pc.png)

A project's Home answers "what needs me?": five tiles (**To review**, the PRs ready to merge; **Waiting for you**, the CRs that are blocked; **In grill**, the items being grilled or specified; **Next batch**; **Written by the board**), the batch with its progress gauge, the open PRs (a row opens its PR or MR on the forge, and its CR number opens the CR's folder), the pipeline of the backlog, the recent activity of the batch (with no batch running, it names the last closed one), the last merged CRs and the five latest closed batches, one line each, with a link to the costs. Under the tiles they sit in three rows, left (wide) and right: the Project card and the open PRs, the batch and the earlier batches, the recent activity and the pipeline with the last merged; a phone shows them in one column, in that order.

### Notifications

![Notifications](chantier-web/inbox-pc.png)

Notifications lists what waits for you, newest first, for the project chosen, or for every project on the surface's Home: a **question** (an open `answer` wait), an **approval** (an open `approval` wait, with its PR or MR), a PR or MR **to merge** (ready, with its place in the merge order) and a **blocked** CR. It is not the planning inbox: the requests to grill are in Triage. Each entry is a card with **Open** (the PR or MR on the forge, else the CR), **Snooze 1 h**, **Later** (next 08:00) and **Discard** (until the fact changes). Hidden entries stay in a closed list below, with **Restore**; they are kept in this browser only, so another device shows them again. Chips filter the kinds, and the bar's Notifications badge counts what is not hidden. **Notify me on this device** (off by default) asks your browser for a notification when a new entry arrives. Below the list, **Recent activity** shows what happens in the current batch, newest first and live, as `chantier live`'s Flow does, with a text filter; while you read further down, new lines wait behind a count. The page only shows: you answer, approve or merge in your session.

### Batches

![Batches: one column per running batch](chantier-web/batches-pc.png)

On All projects, **Batches** (between Notifications and History) puts the open batches of every project side by side: one column each, with the project and its batch (a click opens that project's Batch page), the state, the CRs merged of the total and what was spent, in a sticky head, and under it the batch's graph, drawn by the same view as the Batch page's Graph tab: three bands (Finished, In progress, Coming) with their counts, aligned from one project to the next, in one box that scrolls both ways. The page follows the batches: it puts the middle of the In progress band, empty or not, in the middle of what is visible, and does so again when a CR changes state. A vertical move of yours (wheel, key, finger, scrollbar or a drag of the background) stops that; a sideways one does not. **Recentre**, one for the page, shows only then and follows again. The `‹ ›` buttons move sideways, `−` and `+` (or Ctrl and the wheel) change the columns' width, **Narrow columns** takes them to a thin strip, and a soft shadow shows where the box can still scroll. A CR opens in the panel as it does on a project. On a phone the box snaps from one column to the next and shows whole columns only. It opens at the least zoom, as many projects in view as can be read (three on a phone): `+` widens them, up to one column filling the screen, and `−` narrows them again. Below the box, dots say which projects are in view, and **Legend** unfolds the legend; only **Narrow columns** is not shown. A project's own menu does not list the page.

### Batch

![The batch: the Kanban tab, PRs to review and PRs in draft](chantier-web/batch-pc.png)

The batch in four figures (the slots, the CRs working, the CRs handed back ready, what was spent; when the planning surface caps its Drivers, the slots figure adds the surface's "Surface 5 of 6", or "5 running, limit 3" above the limit, with the sentence the CLI gives for a slot it holds back, and the same figure sits beside the mode in the title row and on the project's Home card; the CR that slot is held from shows the sentence under its title), then four tabs on the CRs (below; the picture above is the Kanban, the default). The **Graph** tab draws the CRs as one column of cards in three bands by state, each under its heading with its count: **Finished** (merged, done, cancelled or abandoned), **In progress** (an open CR that is not queued) and **Coming** (the queued CRs). The three bands are always drawn; an empty one says so ("Nothing in progress", "Nothing queued"). Within a band a CR comes after the CRs it waits for, ties in the batch's order, so a CR keeps its place while the batch's waits do not change. The finished CRs are always shown, with no chip to fold them. Every declared wait is an arrow, finished CRs included: it leaves the waited-for CR's right edge, runs in a lane beside the column and enters the waiting CR's right edge, with a small ring where it starts and one arrowhead per waiting CR. An arrow from a merged or done CR is dashed and lighter (nothing left to wait for); one from a cancelled or abandoned CR stays solid. The Graph centres on the In progress band when it is first drawn and follows as the Batches page does, with its **Recentre** button. The state is a badge in the CR's top right corner, its icon and word in the state's colour: blocked, working, **ready to merge**, **PR in draft**, **ready locally** (done, no PR yet), waits, queued, merged; its legend is in the "States and arrows" tooltip. Hover a CR to see what it waits for and what waits for it; a click opens its folder. A CR that waits for several others takes all its arrows at one point of its right edge, under one arrowhead. Hover or focus a CR to light it, every CR it waits for, every CR that waits for it and the arrows that start or end at it; the rest of the column is dimmed, and the lit arrows are drawn above the cards so a long arrow can be followed from end to end. A legend line under the view gives the arrow, the dashed arrow and the states present.

![The batch's graph: the bands and the arrows between CRs](chantier-web/batch-graph-pc.png)

In the title row, beside the batch's name, sit the batch's mode and steering ("Stack · Foreman", its sentence in a tooltip), the legend pill and the Stack / Series / Parallel mode switch (hidden on a phone, with the legend's hint). A stack whose batch records its delivery is named by it, "Continuous stack" or "Final stack", and the tooltip adds when you are asked to merge (a closed batch's record does not keep it, so it reads "Stack"). On a running batch, hover a mode of the switch to see how to change it: ask the Site Manager to 'change the batch to series' (the board changes nothing itself). The tabs are the first line above the central view: six tabs show the same batch six ways: **Kanban** (first, and the default on a wide screen), **Graph** (the three bands above, the default on a phone), **DAG** (every wait of the batch as one arrow, the CRs in layers from top to bottom on small cards, the CRs with no wait on a free strip at the top; hover a card to light the CRs it waits for and those that wait for it; zoom 50 to 150 percent, in the address as `z=`; a past batch draws the same view from its record), **Timeline**, **Gantt** and **Time cards**. The Kanban has three columns, `1-pending`, `2-actives` and `3-done`, each holding the CRs whose folder is there. A card is a CR card, with no folder chip (the column says it), and opens its folder; nothing is dragged. A CR that runs, or ran, on another machine names it at the card's bottom right, after the state icon and the cost, the full name in its tooltip (the very small card does not); a card with no name runs on the Board's own machine. In `1-pending` and `2-actives` cards are in CR-number order, and in `3-done` the last merged is on top. A CR cancelled or dropped is in no column but stays on the Graph. On a past batch the Kanban tab shows a one-line note, its CRs being in `5-archives`, and the Graph tab shows them. The tab is in the address for every tab (`&t=kanban`, `&t=graph`, `&t=dag`, `&t=timeline`, `&t=gantt`, `&t=cards`), so a link opens the same tab. With no `t=`, the page opens the tab last shown on this device (kept across views, projects and reloads), and the first time the Kanban on a wide screen or the Graph on a phone. The legend pill (the "States and arrows" tooltip) sits in the title row, on every tab; the Graph also has its own legend line at the bottom of the view. A CR that changed state in the last ten minutes shows a small burst in its state's colour beside its badge (it plays once, and again when you come back to the Graph tab). When the batch is paused, a banner under the four figures, on every tab, says "batch-N is paused", that no CR is ready when none is (not when a CR is ready to merge or pending, or every CR has ended), and names the CRs that wait for you (an open `answer` or `approval`) with their reasons; a running batch and a closed batch's record have none. A CR's top row begins with the batch folder it is in (`1-pending`, `2-actives` or `3-done`), in a grey chip; a CR no longer in the batch's folders, or a closed batch's record, shows none.

**Closed batches** (Timeline, Gantt and Time cards): a past batch draws its CRs' times from its record, and from `batch.times` for what the record does not hold; the answer is asked when one of the three tabs opens and kept for the page load (the usual loading line shows meanwhile). Each CR is drawn from the first source it has, and one line above the view says which and what is missing. **Record** (batches closed since the times were kept): the live drawing, its lanes from the CR's runs with all their steps, the waits with the hand-back result, an end badge, the scale ending on the batch's `closed`; the line adds that the stack and QA drivers, the pauses, the steps' notes and the project slots are not kept. **Archived steps** (the CR's `STATUS.json`, for older batches): one bar from the first recorded step to the end with a dot per dated step ("PR opened" for the first `Shipped`, "New push" for each later one; a step dated after the end sits past it and says so), the Time card keeping each round's start and "Inspector's time not recorded". **Record dates** (the PR's opening and the CR's end): one bar, or the end mark alone with "Start not recorded". A CR with no time says "No time in this batch's record" on its Timeline and Gantt rows; its Time card is the live card (its rounds, PR and cost, no extra line), and one that never started is the usual "Not started" cross and card, with no lane. The Gantt's hint on a closed batch leaves out the arrows and the opening of a folder, and a start time is left off a bar too short to hold it beside the end time. A batch with no time for any CR draws its own bar from its opening to its close, or only the line above. The line also says when the step files are not on this machine, or could not be read. A closed batch has no "now" line or button, no hatching or pulse, no PR column and no link: a CR's name opens nothing, a PR number with a web address stays a link; hovering, the keyboard, panning, zooming and the CR column work as on a live batch.

**Timeline**: the agents the steering session started, on a time scale that ends at "now" (12 pixels a minute, the view opening on "now"). The first lane is the lead (the Foreman, or the Site Manager in direct mode), with a count of the agents started and returned. Above the lead's lane, on the same time scale, the **Project slots** line shows how full the batch was: one box per stretch of time during which the figures do not change, with the slots used over the slots the batch has (`3/4`). A grey box is nothing running (`0/4`), a light one has slots left, a solid one is full (`4/4`; `3/2` when a slot order lowered the total under what was in use). A `?` as the total (`2/?`) means the batch was opened before its slots were recorded and no slot order has set them since; hover a box for its times and how long it lasted. A legend under the view names the three looks. Each CR taken has a lane of its own, in one of six colours that say whose lane it is (never a state), then the stack driver and the QA drivers. A block is a step, as wide as it lasted (the Driver, each Coder round, the Inspector, the Verifier, a gate...), the running one hatched up to the "now" line, with a slowly pulsing point on it (still when your system asks for reduced motion); a very short step is a small pip. After a hand-back, a dashed line shows the wait, with the result and how long it lasted; a recorded pause is a hatched band, folded when it ran over 30 minutes. The hours and the lead's lane (with the slot lines) stay at the top of the view while the lanes scroll under them, so you can always read the time. Hover or focus a lane to light its curves and read its blocks on the line above the view; the arrows move between blocks, and Enter on a CR's name opens its folder. Click a block to keep its run lit, from its start line to its end line: its blocks are outlined, its two lines stay bright, and a light tint behind the hours shows when it started and ended (an open run's goes to now). Ctrl or Cmd + click adds or removes a run, a click on the background or Esc clears them, and hovering lights nothing more while one is kept. The view zooms from the whole batch to four times that scale. A closed batch draws its Timeline from its record (see "Closed batches" below): the scale ends on a "closed" line, with no lead lane, no "now", no slots line and no link.

![The batch's DAG: every wait as an arrow, the CRs in layers from top to bottom](chantier-web/batch-dag-pc.png)

![The batch's Timeline](chantier-web/batch-timeline-pc.png)

![The batch's Gantt](chantier-web/batch-gantt-pc.png)

**Gantt**: one line per CR on a real time scale, from the batch's start to now. The left of a line is two short lines, the CR, its state and its PR, then its title; it opens the CR's folder, and the PR number opens the PR. A CR's bar is cut into segments, one per period in a state, in the colour of the CR's lane on the Timeline; the open segment runs to the "now" line, hatched. Hover or tap a segment to see the CR, the state, its times and how long it lasted; the end mark and the cross answer too. A CR that has not started is a cross at the right edge, a finished one ends on a round mark (merged green, cancelled grey), with its start and end times above the bar. The arrows are the graph's, vertical at the start of the CR that waits; hover a CR to light what it waits for and what waits for it. The time area zooms from the whole batch to four times that width, the CR names staying at the left. The times come from the batch's events. A closed batch's Gantt and Time cards draw what its record keeps (see "Closed batches" below).

**The Graph tab** is the same view as the Batches page, with one column (a wide window fills like the Kanban; on a narrow one the title, the figures, the tabs, the view's line of buttons and the column's head stay in sight, and only what is under the head scrolls, as on the DAG tab; on a low window the page scrolls and the buttons and the head stay). It always draws the three bands, an empty one saying so; every declared wait is an arrow, dashed once the CR it waits for is merged or done, and hovering a card lights its own arrows and dims the others. The width steps, the centring and the shadows are the Batches page's.

**Moving around the Kanban, Timeline and Gantt**: on a live batch these three fill the window, so the page does not scroll, and each scrolls in its own box. Drag the background with the mouse (on the Timeline, from a block or a lane's name too: a press that moves under 5px is a click), swipe with a finger, press ‹ or › above the view, use Left and Right once the box has the focus, or hold Shift and turn the wheel (the wheel alone never goes sideways). On all three, − and + zoom, as do Ctrl and the wheel or a trackpad or two-finger pinch. On the Kanban the zoom scales the whole card, text included, from 50 % to 150 %, one level for the three columns; the button at the start of the bar draws the cards very small (one line: the CR number, the title and the state icon; a click opens the folder). The zoom and that choice are kept in your browser. On the Kanban, a soft shadow at the top or bottom of a column means there are more cards that way; it shows only while the column can still scroll there, and it never gets in the way of a click.

![The batch's time cards](chantier-web/batch-cards-pc.png)

**Time cards**: one paper card per CR, in the receipt's paper. Each round is one stamped line (the coder, then the inspector's first phase), then the verifier line with its verdict, the PR and the cost. A rubber stamp says merged, ready or working, and a CR at its third round or more also carries a "reworked" stamp.

The same navigator sits next to the title. On a closed batch the page draws the record: four figures (CRs merged out of the total, the dropped ones, the rounds, spent against the budget), the mode, and the graph of its CRs in the Finished band only, opened at its top, their recorded dependencies as dashed arrows, each CR carrying its badge (merged, cancelled or abandoned), its rounds, its cost and "PR"; there is no PR column and a click opens nothing. The crumb shows the batch's id with a grey "closed" chip. A batch closed since this change keeps each CR's `order` and `after` in its record, so its graph is complete. For an older batch the board reads the `depends.json` the archived CR folders still hold: a line above the graph says "Dependencies from the archived CR folders only" (those set during the batch were not kept) or, when nothing can be read, "Dependencies not recorded for this batch".

The right column is one column (on a page narrower than about 960px (the window less the sidebar) it is below the open tab, and above the Kanban, Timeline and Gantt of a live batch, folded under a "PRs to review" header that counts them), the PRs to review then the drafts, all in one framed block that holds at most 40 % of the window's height and scrolls in itself (Home's and the all-projects page's open PRs lists too), and follows the batch's mode (stack, series or parallel, named in the bar under the numbers):

- **PRs to review**: the PRs ready to merge now. In a stack, only a fix CR, which sits on the default branch outside the stack, is to review while the stack is not built and verified on the forge; the others are listed as **PRs in draft, not to merge yet**, with their place in the stack (1 is the bottom, not a merge order). A click on a PR opens it on the forge; the folder icon opens the CR's folder.

### PRs

The PRs of the batch as the forge says they are now, one row per CR that has a PR, in the merge order. A row shows the PR (a click opens it on the forge), the CR and its kind, the PR's state on the forge (open, draft, merged, closed), whether it conflicts, its checks (green, failing, running, none), and the CR's folder icon. The page only reads: it writes nothing on the forge and nothing in a batch, and in the planning folder only the signal below.

The batch navigator is on this page as on Costs and Batch: a past batch's PRs are read once on the forge when shown, and with no batch running the page shows the last closed batch. A row of chips filters by state (all, open, draft, merged; a closed PR shows under "all" only) and a second sorts (the batch's order, opened, last activity, CR number; dates newest first), and each row shows the date it is sorted by. The choice is in the address (`b=`, `st=`, `sort=`), so a copied address reopens the page the same way. On a GitLab project the board says "MR" wherever it says "PR" and writes a number `!n`; it knows GitLab from the project's MR links, or from the `origin` host while no MR exists.

- **Ready to merge now** is both at once: the record says the CR is to review, and the forge says the PR is open, not a draft, with no conflict and its checks green (or none to run). The forge alone never makes a PR ready.
- **Being checked by the forge**: the forge has not finished computing the PR's mergeability or has not started its checks yet. The page says so rather than "no checks".
- **Merged**: the row names the branch the PR went into, and the CR whose branch it is when it is one.
- **Merged on the forge, not recorded yet: tell the Site Manager**: the PR is merged but the record does not say so. Tell the Site Manager, who records it with `order merged`; the line goes once it is recorded. The same line style warns when the record says a CR is ready but the forge says draft, closed, conflicting or checks failing.
- **The signal**: when a read finds a PR merged that the record does not hold, the board appends one line to `forge-journal.jsonl` at the planning folder's root (once per batch, CR and PR; a cached read or a PR closed without a merge writes none). The file is local, never published, and is not the batch's: the board records nothing and messages no agent. `chantier status` prints the line (`forge saw merged: <cr> <pr> into <branch> at <time>; for the Site Manager: order merged <cr>`; for a PR merged into another CR's branch, `into <cr>'s branch at <time>; for the Site Manager: not landed, tell the user, record nothing until <cr> lands`), in the Site Manager's own `status` and in the Foreman's heartbeat alike, and the Site Manager records the merge with `order merged` at the `status` that shows it, in direct and Foreman mode alike. The Foreman does nothing with the line. The Configuration page writes a line of its own type (`config@1`, `source: board`) for each key whose effective value a save changes (a role's agent, model or escalation, `specifying.parallel`, `batch.slots`, `context.autocompact`, `context.maximum`); for the slots `status` prints `config changed on the board: batch.slots <old> -> <new>; <batch> keeps <n> until an order slots` (only the newest slots line of the running batch, until an `order slots` follows it), and for a context limit `config changed on the board: context.maximum <old> -> <new>; applies from each Driver's next take; tell the user, act on nothing`, and the watcher wakes on it. A PR merged into another CR's branch has landed when that CR's PR is merged on the forge, at the same time or later, into a branch that is no CR's (a chain of such CRs is followed to its end): the read then carries `landed_with` and `landed_at`, and the page writes one second line for that CR, once (the file holds at most one line per batch, CR, PR and landed-or-not). `status` prints the landed line instead of the first (`forge saw merged: <cr> <pr> into <other cr>'s branch at <time>, landed with <cr> at <time>; for the Site Manager: order merged <cr>`), and the Site Manager records it like any merge. Once the merge is recorded the line no longer prints. The forge reader (the board itself) writes the same lines to the same file (`source: forge`), by the same rules, so a merge is one line whichever of the two reads it first. A watcher that finds the forge reader idle or its read stale asks the server for this same read (`prs.get`), so its line lands here too, and prints the merge as `watch: forge check: ...`.
- **The signal is read only when a `status` runs**: when nothing runs (no heartbeat), the row's "merged on the forge, not recorded yet: tell the Site Manager" means just that: tell the Site Manager, who records it.
- **A PR merged into another CR's PR** (a stacked batch) is signalled too, with that CR's branch. It is a merge to record once the PR under it has landed (the line then says `landed with <cr>`); until then the line says not landed, and the Site Manager tells you and records nothing.
- **Refresh**: the page subscribes to the batch's PRs when it opens and on each change of the batch shown; the server reads the forge for the subscription at once, then every 10 s while a client watches and a PR of the batch is not done. The server keeps one read per project and batch for 10 s, however many pages or clients are open, a subscription's first read included. It stops when every PR is merged or closed (a closed PR counts as done), and starts again when a new PR joins the batch.
- **A forge error** (no login, no network, a hung call) shows as one line above the rows; the
  last good read stays on screen with its age. A PR link of a forge chantier has no connector for
  shows as `no connector reads <link>`, and the other rows are read.
- **A paused batch** says so in the header; with no batch running the page shows the last closed batch (read once), and says "No batch running" only when the project has no history at all.

### History

What was done, by day, week or month: every CR merged, done (ended with no PR, on your acceptance), dropped or abandoned, every PR opened and every release, grouped by local day (newest first) under six figures (CRs merged, CRs done, CRs dropped, PRs opened, releases, and the cost of the CRs that ended in the period). Three chips choose the period, previous and next move by one, and Today comes back to now; on **All projects** the page holds every project's events, each row carrying its project's mark, with two filters (the kinds of event and the projects; session-only, the figures follow them) and a click on a row opens its project's batch or CR; the choice is in the address (`hp=`, `hd=`), so Back, a reload and a shared link walk the same periods. Days are the browser's local days (the week runs Monday to Sunday), counted by the server in the browser's time zone. A row shows the time, what happened, the CR, its title, its batch (a click opens the Batch page), its rounds and cost, where a dropped CR went, a release's version and the PR (a link to the forge); a click on the row opens the CR's files in the side panel when the record kept its folder.

The page reads the closed batches' records, the archived CRs' steps and the running batch; it never reads the forge or git and writes nothing. A CR that ended with no recorded time is in no period: a quiet line at the foot counts them (the records written before this page do not hold the end time of a dropped CR, nor of most CRs before batch-20). A PR made ready (out of draft) is not shown, because no record keeps that time. The cost is that of the CRs, not the steering and grill costs of a batch, which are not spread over days (the Costs page has them). Today's period follows the board live; a past period does not move.

### Triage

![Triage: the inbox, the backlog by priority and 3-ready](chantier-web/triage-pc.png)

The place where you sort the backlog. Each item is a post-it, a card with the selection and the drag added: its folder name, where the request came from (an issue number, a Jira key or `verbal`), its labels, and a mark for how far it has been worked (raw, in grill, specified, automatable). A dashed post-it with a clock has a late summary: the CR changed after its summary was written. On a wide screen each priority shows its post-its side by side, as many per row as fit, each the width of an inbox post-it. The post-its of P1 to P4 carry the same teal shade of their priority, on their chip, as in the panel's head.

- Drag a post-it between **Inbox**, a priority (P1 more urgent than P4), **Current batch** and **Next batch** (`3-ready`), or up and down in a column.
- A card is drawn where its folder is, and nowhere else. Its top row has the priority chip, then a round dot for its grill stage (grey raw, amber in grill, green specified, violet automatable; the stage word is in the card's grey text, and the legend and the column counts use the same dot). A CR marked for the open batch stays in its Inbox or priority row, with a chip "→ batch-N".
- The last column has two halves, always shown. **Current batch** draws the cards of the open batch's `1-pending` CRs ("waiting for a slot"); its sub-line names the batch, its state and how many CRs are marked and wait for the order ("batch-36 · running · 2 marked, waiting for order"), and one line of small statistics under the cards counts the CRs in development, finished, blocked and waiting for you. A drop there writes only the mark (`work/running-batch`), at any stage of the CR's grill, or a journal line for a `3-ready` CR; the Site Manager adds the CR once its specification is final. Dropping a marked CR on its own column clears the mark. With no open batch the half is greyed and a drop goes to `3-ready`. **Next batch** is `3-ready`.
- Click a priority's head (or its chevron) to fold it: its post-its hide, its counts stay, and it still takes drops; the board remembers it on this device.
- Select several post-its for the bar that groups them under a theme (a group moves to the first post-it's column, **undo** takes it apart) or labels them (one lower-case word).
- **The next batch is ready** records that you said so (`next-batch.json`, the time and the CRs then in `3-ready`). It decides nothing and opens nothing: the next batch opens after the running one closes, on your word to the Site Manager.
- The button **✎ n writes since your last 'rescan'** lists what the board wrote, and its panel says what the count is and what to tell the Site Manager. The board does not talk to the Site Manager itself: a Site Manager whose watcher (or pull path) runs hears each write within about 20 s, and "rescan" stays for one that runs neither: tell it "rescan" in the chat, then press **I said 'rescan' to the SM**.

Each change is written at once, with the CLI's own file and triage commands, in the backlog only: the inbox, the priorities, `3-ready`, the labels, the groups, and the running-batch mark (`work/running-batch`, in the CR's own folder). The surface's Home and a running batch's CRs are never written.

### Costs

![The costs: the batch's receipt, the totals and one row per CR](chantier-web/costs-pc.png)

The page shows the cost of the batch the navigator chose as a supermarket receipt; by default the running batch's, and, with no batch running, the newest closed batch's. The navigator sits next to the title, on this page and on the Batch page: `‹ batch-04 ›` moves to the previous and the next batch (greyed on the first and on the last), and a **Latest** pill, shown when the page is not on the last batch, goes back to it. The batch shown is in the address (`&b=batch-04`), so a link opens the same batch; it stays between Costs and Batch, and any other view or project drops it. An unknown `b` shows the latest batch. A record that is neither closed nor the running batch (an abandoned one) is not in the navigator. On a wide screen the receipt (the ticket) stays on the left and the cards on the right; on a page narrower than about 960px (the window less the sidebar, so a phone, or a narrow window beside the sidebar) the ticket comes first, the Per CR table keeps the CR and its title and the figures follow.

The ticket prints the batch, its state and how long it lasted, then the steering (the Foreman or the Site Manager, with its wakes and its average context), one line per Driver with its workers, a bar of the split between the steering, the Drivers and the workers, and, after a cut line, the total in large figures, the budget used, the average per CR and what lies outside the budget (the grill and the specifications, and the Site Manager's steering outside its claim window, the same figure as `cost`'s line). Below a dashed rule come one line per CR, their sum and a barcode. The cards show the figures again (spent, budget, sum of the CRs, average), one row per CR of the batch, the last merged CRs of all the batches and **Earlier batches** (closing day, mode, CRs merged, cost against the budget; a click on a row unfolds its CRs). A figure the batch could not price reads "at least"; a record made after the fact shows a dash where it has no figure.

**Copy as image** (above the cards, next to Recompute) puts the ticket in the clipboard as a PNG, with the board's font and without the button; it works for a running and for a closed batch. Every click opens a small menu under the button with two versions: **Short, without the detail** (all that is above the per-CR list, then the barcode and the thanks) and **Long, the whole receipt**. Nothing is remembered: the next click asks again. Escape, a click outside the menu or a second click on the button closes it with nothing copied. A browser allows it on a secure origin only: on `127.0.0.1` or `localhost`. From another machine of the network, over plain http, the button is greyed and its tooltip (on hover and on focus) says so and links to the same page at the board's 127.0.0.1 address; a browser without the clipboard's image support greys it too. There is no download.

A closed batch's ticket is the `cost_receipt` its record kept at close: final, it never changes. A batch that is not closed carries a stamp on its ticket and on its copied image, so it is not taken for a final receipt: a green "READY TO CLOSE" when it is paused, has at least one CR and none is open (every CR merged, done, cancelled or abandoned; only the close is left), a red "NOT FINISHED" otherwise (running, a CR still open, or no CR). A closed record from before the receipt reads "roles not recorded". A running or paused batch with no live figure yet reads "not computed yet"; **Recompute** makes the server read the transcripts again, with no agent turn.

The first card on the right, **Where the money went**, shows where the shown batch's money went: by model by default, or by role with the switch at its top right. One bar runs from $0 to the batch's budget, one coloured segment per model (or per role: the steering, the Drivers, the workers) with the unspent rest hatched, and the line above it reads "$X of the budget left unspent" ("at most" when some calls have no price); over the budget the hatch goes, a thin mark shows the budget's place and the line reads "$X over the budget"; with no budget the bar spans the spend and the line reads "No budget: $X spent". Under the bar, one row per model gives its swatch (the segment's colour), its provider's logo, its name and version, its turns (model calls) and its cost; a model with no known provider shows its exact id and no logo. The Site Manager's spend outside the budget is one grey row under the rows, with no segment in the bar, and reads "unknown" where it cannot be measured. `close` records the per-model figures (`models` in `cost_receipt`) from now on: a batch closed before shows "not recorded for this batch". The providers' marks come from [Lobe Icons](https://github.com/lobehub/lobe-icons) (MIT; the licence sits beside them, in `js/ui/logos-LICENSE.txt`) and are their owners' trademarks, shown only to name the provider of a model.

### Dashboard

The closed batches as graphs, one point per batch, on two tabs (Productivity: CRs held and merged, rounds per merged CR, batch duration, model calls by part; Spending: cost per merged CR, spend per batch by model or by role, what lies outside the batches, the orchestration share of the spend, the ten most expensive CRs) and a range (the last 10, the last 20 or all batches; `dt=` and `dr=` in the address). The figures come from the server, computed from the closed batch records; a figure a record lacks is no point, never a zero. Hovering, focusing or tapping a point reads it in the line above the chart; the pale band that marks the point is drawn behind the lines, the marks and the bars, never over them.

**Orchestration share of the spend** draws, for each closed batch, the part of its spend that went to the Foreman and the CR Drivers, as recorded when the batch was closed. The Site Manager is not counted, except in a batch steered directly, which has no Foreman: there the steering done inside the batch counts in the Foreman's place. The headline is the share over the whole range, weighted by cost. "at least" marks a figure the real share may exceed, in the headline and in a point's reading. A batch closed before this share was recorded has no point.

The page also shows on **All projects**: the same graphs, one curve per graph, summed over the projects per batch number. A point's counts and costs are the sum of every project's closed record of that number (a project with none adds nothing), and the ratios are pooled so that they stay ratios: rounds per merged CR is the mean over all the merged CRs, and cost per merged CR is the summed cost over the summed merged CRs. The orchestration share of a point, and of the headline, is the mean of the batches' recorded shares weighted by their costs, to the whole percent. A batch's duration is not summed (two batches side by side do not last the sum of the two): a point is the mean of the projects' durations and the headline the median over all the projects' batches in the range. The models are ranked by their summed cost over every project. A point's reading names its batch number and how many projects it covers ("Batch 24, 3 projects: ..."), and shows no day when the records closed on different days. The ranking holds the ten most expensive CRs of all the projects, each with its project's mark, and a click opens its project. A line names each project with a running or paused batch and links to its Costs page, and under the head one link per project opens that project's own Dashboard, on the same tab and range. The page reads the closed batch records only: no forge, no write.

### Configuration

![The configuration: the team's flows and the focused role's choices](chantier-web/config-pc.png)

One page, for one host at a time: T3 Code, Claude Code or Copilot, chosen at the right of the title (the browser keeps the choice). Two links under it jump to **Team** and **Settings**; `#limits` in the address opens at Settings, `#timing` at Waiting.

**Team** shows the roles as flows of cards, in the order they work: **Specify** (your own session, the Spec writer, the Spec critic), **Build** (the CR driver, the Investigator, the Coder, the Inspector, the Verifier, and under "When something goes wrong" the Debugger and the Conflict resolver), **Study**, **Deliver** (up to the release, with your yes before the merge) and **Outside the flows**. A card gives the role's first model, the effort when one applies and the model that comes next. A card says "Generic agent, every tool" when the choice makes the role a generic agent on Copilot, and "Start refused" when the CLI refuses it.

A click on a card opens its editor under its flow (the Coder's is open at first): the models in order (**First choice**, **If not available**, **Then**), with **Move up**, **Remove** and **+ Add a choice**; the same under **If the task is hard** for the roles with an escalation; the **Effort** (**Default** removes the key); and **Details**, with the role's agent, how it starts, each layer's value and **use the inherited value**. A model is chosen from the families, such as **Newest Opus** ([`newest-<family>`](agents-and-models.md#newest-family)), or, on T3 Code and Copilot, as an exact version (**Pin an exact version…**). On T3 Code, **Parent's model** writes `inherit`. Editing starts from the list in the project's configuration file (`projects/<name>/chantier.yaml` in the planning surface), else from the list the weaker layers give, and the first change writes the whole resulting list into the project's file. **Everywhere, replace** *a model* **by** *another* changes every model and escalation list of the host that holds the first one, at once.

![The configuration: the settings](chantier-web/config-settings-pc.png)

**Settings** holds the numbers of a project, one row each, with its unit: under **Batches**, **Changes specified at once** (`specifying.parallel`, 1 or more, 4 by default) and **Drivers in a new batch** (`batch.slots`, 0 or more, 4 by default; a running batch keeps the slots it opened with until the Site Manager orders a change); under **Driver context**, **Compact at** (`context.autocompact`, 300 thousand tokens by default) and **Hand back at** (`context.maximum`, 400 thousand by default), past which a Driver hands back `blocked context`, with the context limits' warnings above the rows (see [the context limits](agents-and-models.md#the-drivers-context-limits)); under **All projects**, only with a planning surface, **Drivers at once, all projects together** (`surface.slots`, empty: no limit) and **Keep a freed slot for its project** (`surface.reservation`, `3m` by default), saved in the surface's root `chantier.yaml`. **Environments**, only with a planning surface too, lists the machines that can run Drivers, for every project, one row each in the file's order: **Name**, **Tags** (words with commas), **Slots** and an optional **Note**, with **Runs the Board** on one machine at most (ticking it on another row moves it), **Remove** (not on the machine that runs the Board) and **Add an environment**. It is the `environments` key of the surface's root `chantier.yaml` ([Describing your machines](configuring-a-project.md#describing-your-machines)); the planning surface publishes that file, so put no address, path or personal detail in it. A renamed machine must log in again under its new name (`chantier login … --environment <name>`). A refused list is said on its row and nothing of it is saved; a list that is wrong in the file is not shown, only where to correct it. **Waiting**, read-only, gives the host's steering wake, prompt cache TTL and CI re-runs (`hosts.<host>.timing`, changed in the file by hand), and warns when the wake is longer than the cache. An emptied field removes the key.

Each change is judged first (a dry run) and held until **Save**, in one bar at the bottom that counts and names the changes and says when they apply: a model, an escalation or an effort at the next agent start, in a running batch too (a running agent keeps its model); an agent at the next batch; a context limit from each Driver's next `take`. With changes for both files, **Save** writes the project's first; if the surface's is then refused, or its file changed since the page read it, the page says what was saved and why, and keeps that change pending; when both files changed, it says both. If the list of environments changed meanwhile, the page then shows the new list with your changes put on it: read it before you save again. A save keeps the file's comments and its other keys (an environment you change or remove loses the comments written inside it), and writes one `config@1` line per changed value in the signal (the PRs section above; for the environments, the machines' names only). A value the code repository's own `chantier.yaml` overrides is still written to the surface's file, and the page says "overridden by <path>". With no planning surface the whole page is read-only. When a `newest-` entry starts on a newer model, the page says since when and for which role. `chantier models` reads and sets the same lists from the command line ([the `models` command](agents-and-models.md#the-models-command)); `/chantier:configure` sets them from the chat.

## A CR's files

![A CR's folder in the side panel](chantier-web/panel-pc.png)

A click on a CR, a card, a row or a PR's folder icon opens its folder in a side panel: the tree of its files on the left (sub-folders such as `intake/`, `evidence/` and `work/` included), the file on the right. Markdown is drawn, other text is shown as text, images are shown, and a file the page cannot show (too large, or another type) offers a download. A web link or URL of the drawn Markdown opens in a new tab; the facts row links the CR's PR or MR and a backlog item's issue, and an MR's number is `!n`. The panel reads the planning folder only.

### Editing a Markdown file

![Editing a backlog item's specification](chantier-web/editor-pc.png)

A backlog item's Markdown file has an **Edit** button (never a batch CR's, never on the surface's Home). **Save** (or Ctrl+S) writes the file only if it is still the one you opened: if the Site Manager or another device changed it meanwhile, the board refuses and tells you, so that nothing is overwritten. Leaving the file, the item or the page with unsaved changes asks first.

## The Chantier Board's Griller

A backlog item (the inbox, `P1` to `P4`, `3-ready`) can have a **Grill** button in its side panel; the button is hidden for now (a constant of the web client, `GRILL_BUTTON`, is off), and what follows is what it does once it is on. It starts, on the Board's machine, the host's CLI (`claude`) with the plugin's `board-griller` agent and the model of that role (yours to set on the Configuration page; the agent is not: any other agent refuses the button, with the setting named), and it spends the tokens of the account signed in on that machine. A host the board cannot tell (a board started by hand, outside a session) or that is not proved disables the button, with the reason as its tooltip.

The conversation is shared by every page that has the item open, and kept while the Board runs. One turn runs at a time on a planning surface; a second is refused with the project and CR that hold it. Anyone may stop a turn or end the conversation. While a turn runs on an item, the board cannot move, edit, label or group it (another session still can; a folder moved that way ends the turn).

The Griller writes only in the CR's folder (`02-answers.md`, the summary) and runs only the four `chantier` commands its card names. Each turn that wrote appends a line to the project's journal, which the Site Manager's watcher shows as `board wrote (grill)`: it tells the user and acts on nothing.

The board speaks plain HTTP: on the network, the key (the link and its 30-day cookie) and every turn's text travel in clear. `chantier board --new-key` replaces both keys.

## Help

Help is the last entry of the bar, after Configuration (and after History on All projects). ![The Help page](chantier-web/help-pc.png)

The bar's **Help** opens the board's own help, in English or French like the rest of the page. It has two kinds of card: **concept cards** (the planning folder, a CR and its stages, the batch and its modes, the planning modes, the ways the record is shown) and **role cards** (the Site Manager, the Foreman, the Driver, the Griller and the other roles). A click on a card opens its detail, and each detail ends with a "read more" link to the page of these docs that holds the whole story. On a phone the cards stack in one column.

## A new idea

![The New dialog](chantier-web/new-pc.png)

**+ New** (at the top right of a project's views) files an idea in the project's `1-inbox/`: write it, optionally name its folder (lower case, dashes), press **File**. The folder holds an `intake/request.md` with your text. If the name is taken the dialog asks for another one.

## The surface's planning sync

![The planning sync pill, synced](chantier-web/plansync-pc.png)

On a planning surface, the bottom of the left bar shows a pill (a small icon in the state's colour when the bar is collapsed) with the state of the surface's planning sync, the part of the Chantier Board that commits and pushes the plan ([planning-modes](planning-modes.md#the-surfaces-planning-sync)): **synced** (green, with the time of the last push), **pending** and **syncing** (blue), **offline** (grey, the origin is out of reach), **conflict** and **blocked** (red, the Site Manager must integrate or fix it) or **off** (grey: no planning sync runs). A click opens a panel: the state and since when, the last push, the paths to commit, the commits to push, the conflict's files or the blocked reason with its way out, and one button, **Sync now**, that asks the planning sync for a cycle at once. There is no Start, Stop or Approve: the planning sync lives as long as the Board does. A Board on a project's own folder has no pill.

The Chantier Board is one process with two functions, the forge reader and the planning sync, and serves Chantier Web and Chantier Live; [the diagram](chantier-board.svg) shows what it reads, what it edits and what it never does.

## On a phone

A page lays itself out by the room it has, not by the window: a window of 1000px or less has no sidebar (the menu is at the bottom), and the page takes the window's width, in its stacked layout when that is 760px or less (columns stacked, the Costs receipt above the data, tables as blocks). Nothing is cut: a box that does not fit scrolls in itself.

Each view fits a phone: the bar is at the bottom, the project picker and **+ New** at the top, the planning sync pill is a dot beside the picker, and the tables and boards become lists and stacked cards. The Batch page shows its four figures in one row of small tiles (label and figure only), then the open tab, the Graph by default, then the PR column (above the Kanban, Timeline and Gantt, folded; under the drawing on the Graph and DAG, whose column head stays at the top, naming the project, the batch, its state, the CRs merged and the spend); the graph's cards drop their folder chip and their band, but a merged CR's age and gate.

| Batch | Triage | Triage, two selected | Picker | Planning sync |
| --- | --- | --- | --- | --- |
| ![The batch on a phone](chantier-web/batch-phone.png) | ![Triage on a phone](chantier-web/triage-phone.png) | ![Triage with two post-its selected and the bottom bar](chantier-web/triage-selection-phone.png) | ![The project picker on a phone](chantier-web/picker-phone.png) | ![The planning sync on a phone](chantier-web/plansync-phone.png) |

Batches on a phone is `chantier-web/batches-phone.png`, Notifications is `chantier-web/inbox-phone.png`, and Help is `chantier-web/help-phone.png`. The other views, each at both sizes, are in [`docs/chantier-web/`](chantier-web/): `<view>-pc.png` and `<view>-phone.png`.

## Language

The page is in English or French; a button at the bottom of the bar switches it (`?lang=en` or `?lang=fr` in the address does the same), and the board remembers your choice and your project. The pictures here are the English page; the French page is not captured.

## Retaking the pictures

`just docs-screenshots` copies `docs/demo/` to a temporary folder, as a git repository with a bare origin (the planning sync's pill shows `synced`), starts the real board on the copy (loopback, a free port, the clock fixed with `--clock`), takes every picture in Chromium (Playwright) at 1400x860 and 375x812, with a fixed time zone and language and no animation, and stops the board. The surface's path is a temporary folder of the machine, so the script shows a made-up one (`/home/demo/planning-surface`) in its place, rewriting it in the socket's `board.get` answers and `board` events. Twice in a row gives the same files. The first run downloads Chromium. It needs chantier's own checkout and `uv`.

The script also serves a PR's before and after ([the screenshot guideline](../.agents/guidelines/screenshots.guidelines.md)): `just docs-screenshots-pr <out> <checkout> <views>` runs the board and the demo of another checkout (the detached base worktree, then the PR's worktree) and writes only those views (for instance `config,editor`) into `<out>`, with the same file names both times.

## Starting the Chantier Board

The Board needs your own `gh` (GitHub) or `glab` (GitLab) login, and the network, for a batch's PRs only; every other view reads the planning folder.

The Site Manager starts the Chantier Board, `chantier board`, a small server of Chantier Web and Chantier Live, on this machine by default, and for
the phone or any device of the local network once you open it to the network. It serves the
batch with its CRs (state, round, cost, PR), the inbox, `3-ready` and the backlog, the merged and
trashed CRs, the costs, and each CR's files (text and images). Started by a session, it stops when
that session leaves the seat; started by hand, it serves until you stop it. With no Board running, a
Chief of Staff's watch of the surface may start one too, on your yes. It writes in the backlog only (the inbox, the priorities, `3-ready`), never in a batch:
file an idea, move items between those places or mark one for the running
batch (`work/running-batch`, in the CR's own folder), label and group them, edit an item's Markdown
files, and declare the next batch ready (`next-batch.json`, the time and the CRs then in
`3-ready`; it decides nothing). Every write lands in `board-journal.jsonl` (not committed); the
"rescan" button empties it, to tell the Site Manager the backlog changed. Each write also lands as one `board@1` line in the project's `forge-journal.jsonl`, which a Site Manager's watcher (or its pull path) reads: "rescan" is for one that runs neither. The surface's Home
(the overview of the projects) is read-only; it is also the Chief of Staff's overall view.

- **The link.** The Site Manager gives you one link, `http://<address>:<port>/?k=<key>` (the port is 8765
  unless it is held, then the next free one above it, as the start line prints). When the
  board listens on every address (`board.host: network`, or `--host 0.0.0.0`), it prints a second line,
  `on this machine: http://127.0.0.1:<port>/?k=<key>` (same key): open that one on the machine
  that runs the board, where the Costs page's image copy works (a browser allows it on a secure
  origin only). Open it
  once: the board keeps the key in a cookie, for 30 days (`SameSite=Lax`), and takes it out of the
  address. A browser with no cookie for the board (a home-screen web app on iOS, a private tab, an
  app's built-in browser, a cleared jar) shows a field: paste the key or the whole link there.
  Several boards, of one surface or of several, work side by side in one browser, each with its own
  cookie. The link is yours
  only; whoever has it reads the planning folder and acts on it. A second, **public read-only key** has its own
  link, the `read-only:` line of the start lines: it shows the board and acts on nothing (no write,
  no Grill, no configuration save, no command run through `cli.run`), so it can be shared; the page
  shows a read-only mark and hides what it cannot do. See [the Board's key](server-api.md#the-key). `chantier board --new-key` replaces the key
  while the board runs: the old link, the cookies and the open pages stop working at once. On T3
  Code, the session also gets a `progress link:` line, the read-only link of its project marked
  `#t3progress`, under a sentence that asks it to write that address alone on a line of its thread,
  where a T3 Code interface that shows the batch's progress finds it. It comes when a batch opens,
  when the Site Manager's seat or the steering is taken with a batch running or paused, and when
  the board starts, restarts, or has a new port or key (`board`, `web`, and a `watch` that starts
  it). It holds the read key, so it stays in the thread; `chantier board --new-key` revokes it, and
  the next such command prints the new one. The key lives in the repository's git folder
  (`chantier/board.json`), so it survives restarts and is never pushed. While the board runs,
  the same file holds its record next to the key (`board`: PID, address, port, version): one
  board serves a planning surface, on whatever port, so a second session finds it and gets its
  link instead of starting another. The board is also the surface's forge reader while it runs
  (the `forge` entry of the same file): while a page, a session's watcher or `chantier live` is
  subscribed, it reads the forge, read-only, every 20 s with your own
  `gh` or `glab` (only the PRs a running batch, or a paused one with open PRs, waits for; `chantier interests --kind pr` lists them; it never
  reads an issue), so it needs the network for that; with no client it reads nothing (`status`
  prints `forge reader: PID <n>, the Chantier Board, idle (no client subscribed)`). A board started
  with `--forge-always` (on a host that cannot run the watcher) reads every 20 s with or without a
  client.
- **Started by a watcher.** A session's watcher (`chantier watch`) starts the board, detached,
  when none runs and the session holds the seat, on the session's one yes for the watcher and the
  board (`board --seat <id> --stop-idle`). Such a board stops by itself when the seat leaves or 30
  minutes after its last client (no page, no watcher, no `chantier live`), after its planning sync's last
  cycle; its stop command (the watcher's start line names its PID) stops it sooner. A watcher ends
  by itself when the seat is another session's, and, while no batch is in flight (none running,
  none paused with a PR the record holds neither merged, done, cancelled nor abandoned), 2 h after the latest of its
  start, its last event and the last moment a batch was in flight, so a watcher an ended session
  left behind does not keep such a board running once the seat moves or its batch is done.
  An isolated Griller's seatless watcher (`chantier watch --no-seat`, on the user's yes) starts one
  too, with no seat (`board --stop-idle --seatless`); a seat holder's watcher, or `board --seat`,
  takes such a board over (a clean stop after its planning sync's last cycle, then its own start).
- **How it sees changes.** The board alone reads the planning files for its clients, told of a
  change by the system's file notifications (inotify, FSEvents, ReadDirectoryChangesW); where none
  works, it checks every 5 s. Its last start line names which: `board: watches the planning
  files`, or `board: no file notifications here; checks every 5 s`. A change shows about 1 s after
  the last write (up to 5 s in the check mode, or while writes never pause); on Windows, a file a
  program keeps open may show only once it is closed. Two things in a CR's folder are not followed,
  so a running CR's throwaway output costs the board nothing: what is under `work/scratch/`, which
  the CR's "N files" also leaves out (the file panel still lists those files, as they were when it
  read the folder), and the text a log under `work/gates/` gains (a log that appears or goes
  shows). Known limit: on a network share or a WSL `/mnt` folder (`/mnt/c`), the system may accept
  the watch and send no notification; the board then does not update there (keep the planning
  folder on a local disk).
- **The API.** The page talks to the server through the Board's published API, [protocol 1](server-api.md): a WebSocket (`/api/v1/ws`), or HTTP with a long-poll when the socket does not open, behind a proxy for instance (`?transport=http` in the address asks for it). The old `/api/...` routes are gone; `GET /api/board` stays, with fewer fields, as the probe a client finds a board with.
- **A client of your own.** A script, or a page served by another site, uses the same API with the key in a header (`X-Chantier-Board-Key`), which passes from any origin; the cookie counts only for the board's own page. See [the Board's API](server-api.md).
- **The planning sync.** On a planning surface the board also runs the surface's planning sync, one per surface
  and machine (the `plansync` entry of the same file), whether a session started the board or you
  did: it commits, rebases and pushes the plan, and prints its `planning sync:` line at the start. If it
  cannot start (another process holds its lock), the board prints `board: planning sync not started: ...`
  and serves anyway. Without a planning sync, chantier refuses every write in the surface. An older
  board still serving after an upgrade runs no planning sync: the refusal and the `planning sync:` line name its
  version, PID and stop command.
- **The local network.** By default the board listens on `127.0.0.1`, this machine only. To reach
  it from the phone, set `board.host: network` in `chantier.yaml`: the board listens on every
  address, finds this machine's local network address at each start and names it in its link, and
  keeps the `on this machine:` link for this machine (a shared `chantier.yaml` suits every
  machine, and a new address from DHCP is taken at the next start); it listens on every network
  this machine is on, a VPN's included, and with a VPN on the default route the link names the
  VPN's address while the local network address still answers; or pass `--host <address>` for one
  start (a fixed address in `chantier.yaml` is refused). The board then prints `board: listens on
  the local network (...) ...`. With no network at start, it listens on this machine only and
  prints `board: no local network address found; on this machine only`; once the network is back,
  stop it, then start it again (a second start while it runs only says it is already running).
  Plain HTTP: keep it off networks you do not trust; the Windows firewall prompt appears at the
  first start on a network address only.
- **Opening it to the local network.** Set it once in `chantier.yaml` (on your word, the Site
  Manager writes it):

```yaml
board:
  host: network     # this machine's local network address, found at each start; default: this machine only
  port: 8765        # default: 8765, or the next free port above it when held; a port set here is used as is
```

- **The link on demand.** `chantier web` prints Chantier Web's link with its key (and the read-only one) and starts the Board, detached, when none runs; typing it is the yes. A Board it starts holds no seat and stops by itself 30 minutes after its last client.
- **By hand.** `chantier board --host <address> --port <n>`. With no plugin and no agent, on a
  machine where only `uv` is installed, start it from a planning surface with
  `uvx --from git+https://github.com/gsemet/chantier@v<version> chantier --project <folder> board`
  (`<version>` is the release the surface's planners use). In chantier's own checkout, when the
  session's project is chantier, start it with `uv run --no-sync --project <checkout> chantier
  serve` after a `uv sync --locked --project <checkout>`; never `uvx --from <checkout>` for the
  chantier project; another project's session runs it in plugin mode
  (`uvx --from "<plugin root>" chantier --skill "<skill folder>" board`). From the surface's root, with no `--project`, the
  board serves every project of the surface; it runs until you stop it, so a scheduled task or a
  service may start it (the surface's own setup; chantier ships none).
- **Another UI.** `chantier board --ui <folder>` serves your own UI's static files in place of
  Chantier Web, and `--ui none` serves the API only; see [the Board's API](server-api.md).
- **When it stops.** With Ctrl-C. The planning sync first runs one final cycle, up to 30 s, that commits and pushes what is pending. A board a session started (`--seat`) also stops by itself once
  no session that registered a seat holds it any more; a board started by hand (no `--seat`)
  does not, even when sessions register a seat on it and leave. A second `chantier board` on the same address says the board is already running and
  prints the same link. Two refusals leave the board alone and tell you what to do
  yourself: a board of another chantier version already serves the surface, or one holds it and
  does not answer. Each prints one line with the version, the PID and the command that stops it
  (`taskkill /PID <pid> /T /F` on Windows, `kill <pid>` elsewhere); chantier never stops it for
  you. The record of a board that was killed is ignored once its process is gone. A port held by
  something else stops the start with the port named
  and the way out (the running board's link when it is chantier's behind the same key, else `--port`).
