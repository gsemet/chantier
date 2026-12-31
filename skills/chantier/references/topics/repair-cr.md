# A repair CR

For a small security update or a small fix found that delivery needs, the main case being one check red on several PRs for a cause outside their code, the Foreman may add and start one repair CR: one cause, one repair CR. Merging, publishing, dropping and deleting stay the user's, for it too.

1. Establish the cause from the hand-backs, the forge's checks and `diagnosis.md`; edit no code and no PR.
2. `$CHANTIER file "<the failing check, the PRs it blocks, the cause with its evidence, the fix, what proves it>" --title "<title>"`, then `$CHANTIER triage <folder> --ready`: the request serves as its specification.
3. `$CHANTIER asks "question batch repair <folder>: <check> red on <crs>: <cause>"`, send the line it prints, and keep filling the slots.
4. The Site Manager answers at once: yes, `$CHANTIER order add --note <folder> --repair`; no, or "I am asking the user", an `order note` on a CR it blocks, which the Foreman abides by.
5. No answer within 20 minutes, read or not: the Foreman runs `$CHANTIER order add --note <folder> --repair --asked A-<k> --epoch <n>` (`next` prints the line then).
6. Take it in the first free slot, before any queued CR: `--repair` places it below every CR not ended.
7. Tell the user through the Site Manager: `$CHANTIER asks "started <cr>: repair of <check>, decided without an answer to A-<k>"`; it asks for no approval.

Direct mode: you are the steering session, so no ask to yourself: add it (`order add --note <folder> --repair`) and tell the user.

Stack batch: once the repair CR has its PR and is handed back ready, `take stack --note "insert: <repair> below <lowest cr>" --epoch <n>`; the user merges it first.
