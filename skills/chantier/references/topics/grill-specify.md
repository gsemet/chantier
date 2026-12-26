# Starting the spec-writer

- The specification is the spec-writer's. On "grilled enough", write `work/specifying` with the time before the start, and add the agent id when the host gives it (a foreground start: with the reply); a CR bound for the running batch first gets `triage <folder> --running-batch`. Start the spec-writer by `$CHANTIER host start-spec-writer`, which says whether it runs in the background: run `$CHANTIER brief spec-writer <CR folder>`, start it with the agent and model of the `=== start` block, its prompt the output above that block, passed unchanged.
- One spec-writer per CR while `work/specifying` exists. `specifying.parallel` (default 4) is the most CRs specified at once, read in the `limits:` line of `playbook` (`specifying <n>, markers <m>`); at the limit start none, name the CRs being specified, start when one is shown or dropped. A critic or a next run on a marked CR is not counted twice.
- A refused first line ends that agent: replace the line with `<time> <new id> restart: refused first line`, run `brief` again and start one new writer with its output, passed unchanged, and no message to the refused one. A host failure: the same, once, `restart: host failure: <text>`. Remove the marker when the last agent ends.
- Review `03-change-spec.md` against `02-answers.md` before showing it: nothing dropped, nothing invented. Open questions go to the user; record the answers, run the writer again.
- A release CR's or a fix's specification stays yours; judge the critic once written and say the critic line in the message that shows it (the user may flip it), apply the fixes yourself.
- The writer and critic take no slot or budget. `3-ready` keeps no priority: `triage <3-ready-folder> --priority Pn` puts it back. A CR marked for the running batch with no live Chief of Staff: tell the user the next one finds it on `status`'s `running batch:` line.

`help grill-critic` for the critic.
