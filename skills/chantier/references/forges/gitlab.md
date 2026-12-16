# GitLab

The forge reference: the startup cards say "a forge" and name no tool. The mechanism, and how to
add a forge, are in [docs/forge-connectors.md](../../../../docs/forge-connectors.md).

- **Tool:** `glab`, the user's own, logged in by them; the connector's `program`
  (`connectors/gitlab.py`).
- **Its word for a change:** MR (merge request).
- **Used for:** the Chantier Board's forge reader reads only the MRs a running batch waits for, read-only, every 20 s while
  a client is subscribed (always with `--forge-always`), and needs the network for that. A Driver
  opens the MR and reads its CI with it.
- **A stack (unproved):** an MR stack merges one MR at a time from the bottom up to the commit named, never "in one action from that MR"; each next MR is mergeable once GitLab shows it so (a needed rebase is chantier's restack); only the bottom MR can join a merge train, the next once retargeted after that merge; an MR on a merge train or set to auto-merge is recorded only once `glab` reads it merged.
