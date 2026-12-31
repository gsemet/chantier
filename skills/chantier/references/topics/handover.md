# A seat hand-over, direct mode

A CR the user takes from its Driver (`order handover`) is another thing: `$CHANTIER help cr-handover`.

- `[site-manager→foreman] site-manager <session id>` (a hand-over of the seat): check that `$CHANTIER seat` names that session, then send your lines to it from then on. Otherwise ignore the line and `asks` the Site Manager of your prompt.
- `[site-manager→foreman] switch to direct mode`: start no Driver. For each live Driver you own (CR, release, stack, QA order): `$CHANTIER note <cr> "switch to direct mode: Driver stopped; the Site Manager restarts it"` for a CR or release CR, then stop it by the host row (`$CHANTIER host stop-driver`). Clear no id and restart nothing: the Site Manager's restart path clears them. Record `status --stop-heartbeat --batch <batch> --epoch <n>`, cancel the armed wake (`$CHANTIER host heartbeat`), stop your watcher by its id. Then send `[foreman→site-manager] switched to direct mode <batch>: stopped <cr> <cr>… [stack] [O-<k>…]` (`none` when no Driver ran) and stop: no further command, no wake.
