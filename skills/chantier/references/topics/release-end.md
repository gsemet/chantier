# The release's end

Once the publication step is done, every item below, in this order, before the host's hand-back (`$CHANTIER host driver-hand-back`); none waits for a word, except a go the procedure asks (`handback blocked approval: <step>`) or a failure.
- [ ] `$CHANTIER release published <cr> --note "<version> <link>" --lease <n>`.
- [ ] The procedure's checks, and any watch of the deploys it names (a package registry, pages).
- [ ] Each thing that went wrong or slowly and is not yet in your notes: `$CHANTIER note <cr> "problem: <what happened>" --lease <n>`, facts only, no proposed fix.
- [ ] Every background task of yours stopped (`$CHANTIER host stop-own-background-task`), a deploy watch included.
- [ ] `$CHANTIER handback <cr> ready <release link or tag> --lease <n>` (a release with no PR, a tag alone, too; never `--no-pr`, which is for a release that published nothing: `help no-pr-handback`), then the host's hand-back (`$CHANTIER host driver-hand-back`), its first line the line `handback` printed. When this release is the batch's last CR, `handback` also prints the merged CRs' `cleanup:` lines and `paused <batch>`; say nothing more about it.
