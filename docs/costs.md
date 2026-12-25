# Costs and budgets

How chantier measures what a batch costs, and the budget.

`chantier cost` reports what the Foreman's session and its subagents cost, in total and in one
line for the Foreman, one per Driver type and one per worker type (or by CR), and the lines add up
to the total. `chantier cost --explain` adds what explains each figure: the agents, the calls, the
model, the shares of cost in cache reads, cache writes and output, the calls made after the cache
expired and the Drivers restarted. The reports show them as a table with two shares: orchestration
(steering and the CR Drivers' own work over the batch's spend) and the Chief of Staff's (grill and
steering outside the budget over the total), the figures as printed. The board shows both on the
receipt, the Costs page and Home, each with its change in points since the previous closed batch. On Claude, chantier
prices the transcripts with its own rates for the models the host offers; on Copilot, it reads
per-call costs from
[copilot-session-usage](https://github.com/gsemet/copilot-session-usage), which uv fetches from
PyPI, and flags calls that were estimated rather than billed. On T3 Code, chantier reads the
transcripts of the Claude provider's threads, found through T3 Code's store (opened read-only),
and prices them as on Claude; a thread of another provider, or one the store does not name, is
`unknown` with its cause, and a Driver thread the record ties to no CR is on the line
`agents not tied to a CR`, each CR's figure then a floor. In direct mode the steering is one
`Chief of Staff, steering the batch` line, counted in the batch's spend and budget as a Foreman's is; the
Chief of Staff's grill and specifications with you (its spec-writer's and spec critic's calls included), and the rest of its session, stay apart on their own lines (a part that
cannot be measured says `unknown`, and the compactions are counted, not priced). A missing
transcript is an error, never a guess. The calls of a model with no price are counted and
named, the figure is a floor (`at least`), and you add the price under `prices:` in
`chantier.yaml`. The Foreman records the spend at each
heartbeat (`chantier status --refresh`); past the batch budget it starts nothing new.

A CR Driver on another machine, on T3 Code, is counted too. That machine reads the Driver's thread,
its workers' included, and sends figures to the Chantier Board with `round`, `gate`, `ship` and
`handback`: models, token counts and times, never a session's text. The Board prices them on the
CR's line, which reads `at least $4.10 (Mac, figures of 14:32)`: the time of the last figures, and
a floor, since what the Driver spends after sending them is not seen, the end of its hand-back
included. A machine that sent none reads `unknown: a Driver's thread: no figures from Mac`, never
$0.00. The budget counts these figures, and `close` does not wait for more.

An example of the report's cost tables, for a batch that is done: the cost by role with the
orchestration share, the spend outside the batch and the cost notes.

![A status report of a done batch, with its cost tables](status-report-done.png)

You get the cost without asking: the Chief of Staff adds a CR's line when it tells you the CR is
ready to merge or merged, and the batch's `STATUS.md` (its exit report) ends with the total, the budget,
the split between Foreman, Drivers alone and workers alone, the costliest CRs and the Foreman's
wakes and context (`chantier cost --summary`). The Chief of Staff's own session is priced apart:
its line shows two figures (since the batch opened, the whole session) and its context size; the whole-session figure covers the whole session and,
in a direct batch, names its part in the batch's spend; and
it is never in the batch's spend nor in its budget.

`close` also keeps the same figures as data, `cost_receipt`, in the batch's record (`batch-NN.json`): the steering, one entry per Driver, the split (each part with its priced `calls`), the `models` (one entry per model of the batch's spend: `model`, priced `calls`, `usd` apportioned in cents to add up to the total, `unpriced`; a record without `models` was closed before it existed) and what is outside the budget. Chantier Web's Costs page prints them as a receipt. A batch closed with `close --unpriced --yes`, on the user's yes, keeps `cost_usd: null`, its `cost_cause`, an unread receipt (`unknown`, with the cause) and `closed_unpriced` (`cause`, `declared`: the close time); its causes name what failed and whose transcript it was, with no path or id, and its archived CR pages say the final cost is unknown. Each CR of the record also carries its `order` and its `after` list (the CR ids it waited for at close), from which the board's Batch page draws a closed batch's graph.
