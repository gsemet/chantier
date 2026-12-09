# A stack delivered final: one merge ask

`final` changes only when the user is asked to merge (`status`: `stack delivery: final …`); the stack is made, restacked and handed back as ever. The CLI holds the ask until it is due; `next` lists it once, `judge` words it.
- Not due: no partial or lone ask. `judge` prints `no ask:`; `asks` records one marked `delivery final, not due` and says to send it only on the user's word or a `deliver by` time. Before calling the batch stopped, take back what you can (an `unheld:` CR, an answer, a cleared wait).
- Due: complete, or nothing more can move. Send the one ask as `judge` words it, with its `left out: <cr> <why>; …` clause: tell the user each CR left out and why.
- Releases: one ask; one per part only when what stands above a release cannot start without the user's merge.
- `after <release> is published: <cr>=<link> …`: those PRs are not for merging yet; the ask names them, so no second ask is due. Once `status`'s `stack:` line gives `merge <cr> <pr>` again, say in one line of your next report that they can be merged now, after `forge-stack show` and the local run the rules ask: a report line, not a question.
- A partial ask that reaches the Chief of Staff (marked, or sent before the switch and unread while CRs are to come): do not ask the user to merge; one information line in your next report (which part is ready, delivery `final`); tell the Foreman (`order note - --note "delivery is final"`, the printed line sent). Relay it as an ordinary ask when the user asked for it or a `deliver by` time has come. A due ask that names only PRs already asked: one line, no new ask.
- A report's `partial stack mergeable below <sha7>` is information, not an invitation to merge, except for PRs already named in an ask. `deliver by <time>` still applies: at that time the stack is asked as it stands.
- Back to the default on the user's word: `order delivery --note continuous-stack`.
