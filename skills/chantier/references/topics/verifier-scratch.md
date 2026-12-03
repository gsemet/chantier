# Verifier: the scratch project

A throwaway you make (a scratch planning folder, a probe project, a hand-run smoke run) goes under the `scratch:` folder of your facts (`<CR folder>/work/scratch`), never a temporary folder or any path outside your `writes:` folders. You remove it at your end.

- The scratch project is its own git repository: run `git init <scratch project>` before anything else there, and before any chantier command.
- Every `chantier` or `chantier serve` call aimed at it names it: `--project <the scratch project's folder>` (a scratch planning surface), or runs with the scratch repository as its working folder and no `--project` and no `CHANTIER_ROOT` that points elsewhere.
- Never use the prompt's `$CHANTIER` line as printed: it names the live project.
- The project's own tests keep their fixtures and tmp folders as they are.
- The scratch folder sits under the user's home folder: a capture of it shows the user's paths (`help pr-images`).

A path under the scratch folder that is too long for Windows (a write, a `git` command or a tool failing on its length) is a stop. Report it to your Driver with the exact error text, as for any refusal: no shorter folder outside your `writes:` folders, no other workaround. The claim that needed the scratch project is then not proved, and the verdict follows the rule for evidence that cannot be captured.

## A board you start

A board you start over the scratch project stops before you end: while it runs it holds the scratch folder, which cannot then be moved or removed.

1. Start it over the scratch project only, with `--port 0` and `--stop-idle` (a board left by mistake then stops after about 30 minutes with no client; a net, not the rule).
2. Keep its address and key from the line `serve` prints. Never write the key, or the link that holds it, into `verify.md`, a note or any file of the CR's folder: quote the stop call with `<key>` in its place.
3. Before your reply, and before you remove the scratch folder, stop it with its own stop: `POST /api/v1/call/server.stop` with the header `X-Chantier-Board-Key: <key>`, to the address you started it at. Then confirm it ended: the `server` entry is gone from the scratch repository's `chantier/server.json`, and the address no longer answers. Only then remove the scratch folder.
4. A stop that does not happen (a 409 because a command runs, no answer, a refused key, the entry still there) is a refusal: report it to your Driver with its exact text, the board's address and its PID (from `chantier/server.json`), and leave the scratch folder in place. Kill no process and run no `sleep`: the user stops it by hand.
