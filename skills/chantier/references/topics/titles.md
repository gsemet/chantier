# Session titles

As soon as the role is set and whenever it changes, rename the session by the host's means (`$CHANTIER host set-own-title`); a host that cannot rename: nothing, no workaround. Give `seat take --title` the current title, and take the seat again (same session, no `--over`) when it changes. `brief` and `seat take` print the exact title. A phone shows about 25 characters.
Parts: `[<code>]` first: the machine's name (first label of `hostname`) when it has 6 letters or fewer, else its first 6 letters, first letter uppercase (`Mac`, `Battle`); the user's word renames it for the session; `Remote` in a cloud session (host reference). Then, after a space, an icon: `💬` for a session the user talks to (Chief of Staff, Site Manager, Griller, Researcher), `⚙️` for one they do not (Foreman). Then the project (the repository folder, or the project's folder in a surface, capitalised), then ` · ` between project, role and a Griller's subject; the role `CoS`, `SM`, `Griller`, `Researcher`, `Foreman`; a Griller or a Researcher adds a few of the user's words, not a slug, once known; a session that steers a batch ends with ` (Batch <nn>)` on two digits.
- `[<code>] 💬 All projects · CoS`: the Chief of Staff, of the whole surface, never with a batch (`brief chief-of-staff` prints it).
- `[<code>] 💬 Project · SM`; steering a direct batch (from `open --direct`, the hand-over or a switch until the close): `[<code>] 💬 Project · SM (Batch <nn>)`
- `[<code>] 💬 Project · Griller` and `... · Griller · <subject>`
- `[<code>] 💬 Project · Researcher` and `... · Researcher · <subject>` (`brief researcher` prints it)
- `[<code>] ⚙️ Project · Foreman (Batch <nn>)`, given in the Foreman's prompt; a later Foreman of that batch has the same one.
- `[<code>] ⚙️ Project · Issue #<n>`, an issue Griller (`brief issue-griller` prints it).
Examples: `[Battle] 💬 Chantier · SM (Batch <nn>)`, `[Remote] 💬 Chantier · SM`.
