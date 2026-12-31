# The orders

Orders are the user's word. Each is one `$CHANTIER order`, applied to the state at once and printed as the line to send the Foreman (by your host's means, `$CHANTIER host message-session`), who does what needs its hands and marks it done; in direct mode, do what it needs yourself. For `order qa`, send the order's line with the `lease:` and `brief:` lines it printed, together, as printed. `status` lists the open ones, those the CLI applied apart from those nothing has touched. A CR is named `CR-<n>` or `<n>`; a second drop of a dropped CR, and a note on a cancelled one, are refused (exit 2).
- `order add --note <prepared-folder or a release's fix file> [--fix-for <release-cr> | --release | --repair]`: `--repair`, a repair CR, below every CR not ended (`help repair-cr`)
- `order after <cr> --note "<cr>,<cr>"`: what a queued CR, or a release that has not acted, waits for, `-` for none. `--add <cr>`: one more wait, the rest kept; `--remove` takes one out. A ref is an id, slug or path. Refusals on a release: `help chain`.
- `order drop <cr> --note trash|ready|P1..P4`: where it goes, with its work; never the inbox; a release or fix CR too (`help order-drop`)
- `order abandon <release-cr> --note "<the user's words>"`: on the user's explicit word, a release that did what cannot be undone ends as abandoned, in the batch; refused while it works (`help order-drop`)
- `order note <cr> --note "<one line: a change, an answer, a priority>"`
- `order handover <cr> [--note "<why>"]`: on the user's word only, they take a `working` or `blocked` CR from its Driver to work on it; print them the block to paste in their session. `--unreachable` marks a Driver that cannot answer (`help cr-handover`)
- `order return <cr>`: on their word, they give it back, proofs all owed again

- `order merged <cr>`: the user merged its PR, to `3-done`; on a CR already merged nothing is recorded and there is no line to send
- `order accept <cr> --note "<the user's words>"`: a CR handed back `findings ready` (no PR) ends done, to `3-done`, after the user saw its verdict and warnings (`help no-pr-accept`); `order merged` and `order accept` each refuse the other's CR
- `order slots --note <n>`: 0 holds, a number resumes; the Foreman's `--epoch`: one more for one step, then back
- `order rounds <cr> --note <n>`: on the user's word
- `order budget --note <usd>`
- `order mode --note parallel|series|stack`: any mode to any other, on the user's word
- `order qa --note "<what to test>"`: a QA driver on the project's head; takes a slot
- `order waive stack --note "<the user's words>"`: a stack, one long gate on the top PR only, on each part's top with releases; `order waive <cr> --note "<the user's words>" --follow-up <backlog folder>`; `--note -` withdraws it (the stack's, or a CR's own)
- `order approve <release-cr> --note "<the action>"`
- `order grant <release-cr> --note "releases=<n> fixes=on|off budget=<usd>"`: that release's grant; `budget` is its own amount, for it and its fixes; a grant needs it or the batch's budget
- `order confirm <release-cr> --note "<the user's word to run the release procedure>"`, once the CRs it waits for are merged
- `order delivery --note continuous-stack|final`: when a stack batch asks the user to merge, on the user's word ("passe en continu" is `continuous-stack`; "une seule fois à la fin" is `final`); a value already in force records nothing (`help stack-final`)
