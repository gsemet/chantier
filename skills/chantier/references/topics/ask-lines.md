# Asks: the lines

What you tell the user, or hand up for them, follows `help talk-to-user`.

`$CHANTIER asks "<text>"` records what the Site Manager must hear and prints the line to send:
send it (a lost line loses nothing). `judge` words a CR's ready asks, and `next` and `conflicts`
print theirs; word these in plain words, a CR named by its number and slug:

- `merged <cr> <link>`, `released <cr> <link>`;
- `started <cr> -> <environment>: <why>` and `<cr> waits for <environment>: <why>`, as `take` prints them;
- `blocked <cr> <reason>`, `question <cr> <text>`, `budget <text>`;
- `question batch repair <folder>: <check> red on <crs>: <cause>`, and `started <cr>: repair of <check>, decided without an answer to A-<k>` (`help repair-cr`);
- A CR `blocked rounds:`, blocked twice or whose Driver ended twice: beside more rounds, another approach or a drop, offer: "or you take it over: you work on it with its Driver paused, then give it back to a new one"; run `order handover <cr>` only on their word;
- `refused <cr> <text>`: first record `$CHANTIER note <cr> "refused: <the exact command> -> <the
  host's exact text>"`; but a refusal of your push of a Driver's refused force push is the `push`
  line (`help refused-push`).

A hand-back or note saying an image with the username or home folder was uploaded and replaced, or the user's screenshot was not uploaded, goes with that CR's ask.

`question` and `blocked` asks are never superseded; ready asks are (the CLI prints
`superseded by A-<k>`). Send the line `judge` or `asks` prints first, never an earlier ask again;
after a release finishes (`release done:`), judge and ask anew. On a QA's `qa done`: `order done`
and the ask `qa <folder> <n> findings`. On `qa blocked context`: no ask; relaunch the QA order
(a new QA driver, `agents set O-k <id>` anew, a new lease). Others: `stack-ready-to-merge` (`help stack-asks`),
`heavy-ci` (`help stack-drop`), `conflict` (`help conflict-check`).
