# A newer readiness ask

A readiness ask (`ready-to-merge`, `pr-in-draft`, `ready-locally` for a CR, `stack-ready-to-merge` for the stack) marks the earlier unread one of the same CR (or of the stack) read, printed `superseded by A-<k>`. Send the line `judge` or `asks` prints first, never an earlier ask again. `question` and `blocked` asks are never superseded.
A CR held from its merge (`do not merge:`) is not asked. When a release finishes (released, dropped or abandoned), `next` shows the readiness item again, for a CR and for the stack (in a stack once the held PRs left draft): judge and ask anew.
