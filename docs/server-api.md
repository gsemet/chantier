# The server's API, protocol 1

`chantier board` serves one published API, and a folder of static files (by default the web
board). Chantier Web is one client of it; a script, an editor
or a phone app is another. The API has two bindings of the same protocol: a **WebSocket**
(`/api/v1/ws`), and **HTTP** (`POST /api/v1/call/<op>`, `POST /api/v1/poll`), for a network where
a WebSocket does not pass, behind a proxy for instance. HTTP is not a fallback of the server: it
is the same ops and the same topics, with a long-poll in place of the push.

The schema of record is [`protocol.json`](../skills/chantier/scripts/cli/src/chantier/board/api/protocol.json),
the JSON Schema of every frame and of every op's and topic's arguments. `just protocol-schema`
rebuilds it from the code's models, and a test refuses a file that is not that output. This page
says what the schema cannot: the rules and the `data` of each answer.

## The key

The server's key is in the link the Site Manager gives you (`?k=<key>`). The API takes it from:

- a header, `X-Chantier-Board-Key: <key>`: from any origin, for any client;
- the cookie the web page keeps, **only from the server's own origin** (no `Origin`, or the
  server's own, and `Sec-Fetch-Site` absent or `same-origin`): the cookie of a page served by
  another site is refused, so such a page cannot ride on your browser's cookie;
- for a WebSocket, the `key` field of the first frame, `hello`.

The server has two keys, both in `chantier/board.json`. The **private key** (`key`, the link the
Site Manager gives the user) reads and acts. The **public read-only key** (`read_key`, the
`read-only:` link of the start lines) can be shared: it shows the board and acts on nothing. Either
passes in the header, the cookie or `hello`. The page keeps the private key in `chantier_board_<id>`
and the read key in `chantier_board_<id>_read`, so neither overwrites the other; a request carrying
both is `write` (the private one wins). The cookies are `HttpOnly`, `Path=/`, kept 30 days,
`SameSite=Lax`: Lax adds only the cookie on a cross-site top-level `GET` or `HEAD` (a link from
another site or app, followed by the `?k=` exchange's `303`), and the board's `GET`s only read; the
API counts a cookie from the server's own origin only, and a write is a `POST` that
`Sec-Fetch-Site` and `Origin` guard, as before.

Every `/api/v1/` answer carries `X-Chantier-Access: read|write` (exposed to other origins by
`Access-Control-Expose-Headers: X-Chantier-Access`), and the `welcome` frame carries
`access: "read" | "write"`, kept for the connection. Under the read key, only these ops answer:
`board.get`, `project.state`, `project.tree`, `project.file`, `costs.get`, `prs.get`,
`dashboard.get`, `batch.times`, `journal.get`, `config.get`; and only the topics `board`, `project`, `costs`,
`prs`, `journal`, `events`. Any other op or topic, present or added later, and any write route,
answers HTTP 403 (over a WebSocket, a `result` or `error` frame) with `refused: the read-only key
acts on nothing: use the private link`, and runs nothing. `board.get` and the `board` topic give the
read key a link holding the read key. `--new-key` replaces both keys.

A T3 Code session declares its batch's progress to its thread with one line holding only
`http://<address>:<port>/?k=<read key>&p=<project id>#t3progress`: `p` is the project's id,
URL-encoded, `#t3progress` comes last, and the last such line of a thread wins. A client reads the
address, port, key and project from it; a `GET` of it, without the fragment, answers `303` to
`./?p=<project id>` with the read key's cookie.

No key, a wrong one, or a cookie from another origin: HTTP 401, and on a WebSocket the error
`key` and the close code 4401. A body is `application/json` (415 otherwise). A page load (`GET` or
`HEAD`, outside `/api/`, with `Accept: text/html`) gets the HTML refusal page instead of the 401
text: a field to paste the key or the whole link, sent to the `?k=` exchange (which reads a bare
key, a link, `?k=...` or `k=...`); every other request gets the 401 text.

Every answer allows any origin (`Access-Control-Allow-Origin: *`), never credentials, and
`OPTIONS` passes before the key check, so a page served elsewhere can call the API with the key in
a header. Behind a proxy that sets `X-Forwarded-Host`, the server's own origin is that host.

`GET /api/board` stays outside the protocol, as the probe a client finds a board with: it
answers `board`, `version`, `pid`, `served`, `surface` and `protocols` (the list of protocol
numbers the server speaks, `[1]` today).

## Data from a newer chantier

A server that finds data written by a higher chantier version than its own is read-only until its
process ends. It finds it in its own build's `chantier/__init__.py` (read at most every 60 s), in a
journal line's `v`, the open `batch.json`'s `version` or the `schema` of a closed batch's record,
`waits.json`, `issues.json` or `summary.json` above what it reads, or in a client let in with the
private key that declares a higher `chantier-<word>/<version>` (a WebSocket's `hello` `client`, an
HTTP `User-Agent`). A change at the same version is not seen.

`board.get` and the `board` topic carry `newer`: `null`, or `{since, running, cause}` (the time it
was found, the server's version, and the first cause), given to the read key too. While it is set,
only the read key's ops, `history.get`, `griller.get`, `griller.stop`, `griller.end`,
`seats.register`, `costs.recompute`, `plansync.sync` and `board.stop` answer. Any other op, present
or added later, answers HTTP 409 (over a WebSocket, a `result` frame) and runs nothing, with
`refused: data written by a newer chantier; this board (<running>) is read-only until it is
restarted on the newer build (chantier board --restart)`; `cli.run`, reads included, with `refused:
data written by a newer chantier; this board (<running>) is read-only: restart it on the server's
machine (chantier board --restart there)`.

## The frames

Every frame is a JSON object with a `t`. All times (`now`) are ISO 8601 UTC.

From the client:

| `t` | Fields | Meaning |
| --- | --- | --- |
| `hello` | `protocol` (1), `client` (a name, 100 characters at most), `key` (when no header or cookie carried it) | The first frame, within 5 s. Unknown fields are ignored, so a newer client may say more. |
| `call` | `id`, `op`, `args` | Run an op. `id` is yours (64 characters at most), unique among your open calls. |
| `sub` | `id`, `topic`, `args` | Watch a topic. The first event comes at once. |
| `unsub` | `id` | Stop watching what `sub` `id` asked. |

From the server:

| `t` | Fields | Meaning |
| --- | --- | --- |
| `welcome` | `protocol`, `server` (`version`, `pid`, `served`, `surface`), `ops`, `topics`, `now` | The answer to a good `hello`. |
| `result` | `id`, `ok`, `status`, `data`, `error`, `now` | The answer to a `call` (and to a refused `sub`). `status` is the HTTP status the op's HTTP binding would give; `error` is a sentence when `ok` is false. |
| `event` | `sub`, `topic`, `rev`, `data`, `now` | A watched value, when it changed (and once at first). |
| `tick` | `now` | Every 5 s, so a client sees a stalled link. |
| `error` | `code`, `error` | A fault of the connection; the server then closes it. Codes: `protocol`, `key`, `busy`, `frame` (a missed `hello` only closes, 4408). |

A frame of a kind the server does not know, or with a field it does not know (but `hello`'s),
is an `error` and the close 4400.

Close codes: 1001 the server stops, 1009 a frame over 4 MiB, 1013 the server is busy (a 65th
welcomed socket), 4400 bad frame, 4401 key, 4408 no `hello` within 5 s, 4426 protocol (a `hello`
whose `protocol` is not 1). A 17th socket still waiting for `hello` gets no close code: the upgrade
itself is refused, HTTP 503 `too many clients`. The server pings every 20 s.

## The ops

An op takes `args` (an object) and answers a `result`. Over HTTP, `POST /api/v1/call/<op>` takes
the same object as its body and answers `{ok, status, data, error?, now}` with `status` as the
HTTP status. An unknown op is 404, bad arguments 400, an unreadable project 500. The `project`
of an argument is the project's id, as `board.get` lists it. An argument not in the table is
refused (400).

| Op | Arguments | Data |
| --- | --- | --- |
| `board.get` | none | `board`, `version`, `surface`, `pid`, `served`, `served_origin`, `origin`, `home`, `local_url`, `seats`, `projects`, `planning sync`, `newer` (see Data from a newer chantier, above), `protocols`, `now`. Each line of `projects` carries `needs_you`, the list of what needs the user (kinds `question`, `approval`, `merge` and `blocked`, each with `key`, `kind`, `cr`, `item`, `title`, `folder`, `pr`, `text`, `note`, `since`, `session`, `merge_place`, `merge_total`, newest first), built from the record and the planning folder, read-only, and `open_prs` (the open PRs of the running batch, one `{cr, title, pr, state}` per CR with `state` `ready`, `red` or `working`, ready and red first in merge order; red is a `checks-red@1` journal line later than the CR's hand-back, never a forge read). `board.get` also carries `activity`, the 20 newest events across the surface's projects (`project`, `kind`, `at`, `cr`, `title`, `batch`, `pr`, newest first; no cost). Each line of `projects` also carries `surface_events`, the events the Chief of Staff's surface watch tells beside those four kinds (see [below](#surface_events)) |
| `project.state` | `project`, `rev`? | the project's state, with `rev` and `now`; with `rev` equal to the current one, `{"changed": false, "rev": ...}`. `batch.slots` is `{taken, total, surface, reason}`: `surface` is `null` with no limit, else `{running, limit, others: {<project>: <n>}, above, reserved_for, until}` (the surface's workers over `surface.slots`; `above` when more run than the limit; the project and end of a live reservation), and `reason` the sentence that says why the project's free slot is not filled (the one `status` and `next` print), or `null`. A queued CR row has `held_back`, the sentence, on the CR `next_to_start` names when the surface holds it back, else `null`. `batch.timeline.slots` is `{project, surface}`: `project` the slots used over time `[{from, to, used, total, held_back}]`, `surface` the surface's `[{from, to, used, total, others, capped}]` or `null` with no cap at any moment (`to` null on the open last stretch). Each CR row of `batch.crs` has `environment`, the name of the other machine the CR runs on, or ran on once finished, else `null`. Each CR row of `batch.crs` has `lease`, and the batch `stack_lease`: `null` when the unit never had a lease, else `{n, renewed, expires, ended, gate}`, facts only (`gate`: `"gate running"`, `"gate queued"` or `null`); a client compares `expires` with `now` itself |
| `project.tree` | `project`, `path`? | `{path, files, now}`: the files and folders of the planning folder at `path` |
| `project.file` | `project`, `path` | a text file as `{text, cut, sha256}` (`cut` is true when the text was shortened); a binary file is 415 (read it over HTTP, below) |
| `costs.get` | `project` | `recorded`, `live`, `now` |
| `costs.recompute` | `project` | `202`: the recorded costs are being recomputed |
| `prs.get` | `project`, `batch`? | the batch's PRs as the forge says they are now (`all_done`, `closed`, the rows, `now`) |
| `dashboard.get` | `project`, `range`? | the Dashboard's figures over the project's closed batch records (range "10", "20" or "all", default "10"): points, productivity, spending, closed_total, now; read-only, computed from the records the server already reads |
| `batch.times` | `project`, `batch` | a closed batch's CRs' times, each CR by the first source it has (`source`): `record` (its `times` in the batch record: `segments`, `rounds`, `verifier_at`, `verdict`, `verdict_at`, `runs` with each run's `start`, `end`, `result` and its steps' `kind`, `round`, `start`), `archive` (the dated steps of its archived `STATUS.json` that are not notes, in time order, each `{name, at, round, result}`; `ended` is the record's, else the `Merged` step's), `record_dates` (its `shipped` and `ended`) or `none`. Each CR also carries `file`: `ok`, `missing` (no archived folder or no `STATUS.json` on this machine: these files are never published) or `unreadable` (`null` for `record`, which reads no file); the answer carries `opened`, `closed`, `files_missing` and `unreadable`, the counts of CRs, and `now`. A step's `result` is one word of `VERIFIED`, `NOT VERIFIED`, `pass`, `fail`, `stopped`, `moved`, `exempt`, `waived` or `carried`, taken from the start of its verdict, else `null`; a step's note and the rest of the file (agent, paths, a gate's sentence) never leave. An unknown batch, or one that is not closed, is 404. Read-only, kept until the planning folder changes. `project.state`'s `history` holds the records without each CR's `times`: this op gives them |
| `history.get` | `project`, `period`, `date`?, `tz` | the period's events by local day (`days`), its `totals`, `undated`, `unreadable`, `now`; `period` is `day`, `week` or `month`, `date` a `YYYY-MM-DD` (default: today), `tz` an IANA time zone name; `project` `*` answers for every project of the surface, each event then carrying its `project`, the totals summed |
| `seats.register` | `session`, `project`? | the seat of a session is recorded for the board |
| `environments.register` | `project`, `name`, `clone`, `worktrees`, `launch`?, `system`?, `version`?, `remove`? | a machine that logs in under a name (`login --environment`) is kept, with its own paths, in `chantier/environments.json` of the board's git folder: `{registered}`; with `remove`, dropped: `{removed}` (private key only) |
| `backlog.new` | `project`, `text`, `slug`?, `title`? | the item filed in the inbox |
| `backlog.move` | `project`, `to`, `items`?, `group`? | the items moved to `to` (the inbox, a priority, `3-ready`), or `running-batch`: marked for the open batch (at any stage of the CR's grill), or, from `3-ready`, a journal line only; with no open batch, moved to `3-ready` |
| `backlog.labels` | `project`, `items`, `add` | labels added to the items |
| `backlog.group` | `project`, `items`, `name` | the items put in a group |
| `backlog.ungroup` | `project`, `name` | the group dissolved |
| `backlog.file` | `project`, `item`, `path`, `text`, `base_sha256` | an item's Markdown file written; 409 when `base_sha256` is not the file's |
| `backlog.next_batch` | `project` | `next-batch.json` written from `3-ready` |
| `journal.get` | `project` | the board's journal, as `rescan` reads it |
| `journal.rescan` | `project` | the board's journal emptied |
| `config.get` | `project` | the configuration page's data: each role's description, agent, model, escalation and effort, per host (`model` and `escalation` carry `list`, the models in order as `[{id, name}]`, with `alias` on an entry written `newest-<family>`, and `effective`, the first of it; `layers[<layer>]` is a list when that layer holds several; `effort` is `{layers, effective, layer, inherited, allowed}`, `effective` counting the shipped and the host's default), each host's `families` (`[{alias, id, name}]`, the `newest-<family>` choices and the model each one is now) and `words` (`{<written>: {id, alias}}`, what each word a list of its roles writes means: the exact model, with `alias` for a family, on Claude Code a bare family word included) and `timing_warnings`, `newest` (the last move to a newer model of each family still in a list: `{host, family, old, new, role, generic, at}`), each host's `fallback` (kept for the protocol, always empty), the limits (`specifying.parallel`, `batch.slots`, `context.autocompact`, `context.maximum`), `surface` (`null` with no planning surface, else `{file, sha256, slots, reservation, environments}`: the surface root's file as the user types it, its own hash, for each of `slots` and `reservation` `{value, effective, layer, default}`, and `environments`, the machines as `[{name, slots, tags, about, main}]` in the file's order, `null` when the file's list is wrong or cannot be shown; a `config.put` of `surface.slots`, `surface.reservation` or `environments` writes that file against `surface.sha256`, alone, and appends its `config@1` line to the saving project's journal; a raised `surface.slots` reserves the freed slots and appends the `surface-slot@1` line, its text in the reply's `lines`), `context_warnings` (the context limits' warnings, one line each, never a refusal), `gone_warnings` (one line for each entry of a role the plugin no longer has, which is ignored), and the file's `sha256` |
| `config.put` | `project`, `changes`, `base_sha256`?, `dry_run`? | the configuration saved (or only checked, with `dry_run`); a change is `{host, role, key, value}` (`key` is `agent`, `model`, `escalation` or `effort`; `value` one text, a list of one or more texts for `model` or `escalation`, a `newest-<family>` entry written as typed, or `null` to inherit; an empty list is a bad request, and the text or entry `default` is refused, `inherit` being the model `inherit`) or `{key, value}` for a limit or for `environments` (`value` the whole list, each entry `{name, slots, tags?, about?, main?}`, or `null` to remove the key); a refused list also carries `rows`, `[{row, text}]`, the lines about one entry by its place in the list sent; 409 when `base_sha256` is stale, or for a change `{host, key: "fallback", value}`, a key that is gone; a save's `lines` say when each changed limit applies (a context limit: `applies from each Driver's next take`) and end with the `context_warnings` |
| `plansync.sync` | none | the planning sync's state after one sync round |
| `board.stop` | none | `{stopping, pid}`, then the board stops by Ctrl-C's path (its planning sync's last cycle runs first). It ends within a bounded time after that cycle, even with clients connected: a held long-poll answers at once, and a client that does not take its close is waited for at most 5 s a time; refused while a client's `cli.run` command runs (private key only); a Board older than this name answers `server.stop` instead, which `chantier board --restart` asks once when `board.stop` is an unknown op |
| `cli.run` | `argv`, `project`?, `env`?, `stdin`?, `caller`? | one chantier command run on the server's machine: `code`, `stdout`, `stderr`, `version`, `launch` (private key only; see Remote commands, below) |
| `griller.get` | `project`, `item` | `available`, `reason` (when not), `host`, `machine` (the board's machine), `model`, `cli`, `running` (the project and item whose turn runs on the server, and since when, or null), `conversation` (null, or its `started` and `turns`: each `n`, `from`, `user`, `answer`, `state` `running`, `done`, `stopped`, `timed-out` or `failed`, `error`, `wrote`, `started`, `ended`, `grilled`), `now` |
| `griller.send` | `project`, `item`, `text` (1 to 8,000 characters), `from` (an opaque client id, 64 characters at most) | 202 `{turn}`; the answer comes through the `griller` topic or the next `griller.get` |
| `griller.stop` | `project`, `item` | 200 `{stopped}` (false when no turn ran) |
| `griller.end` | `project`, `item` | 200 `{ended}`; 409 while a turn runs ("stop the turn first") |

The Griller ops start a run of the host's CLI on the board's machine and spend the tokens of the
account signed in there. `griller.send` refuses, in this order: no such project or item (404); an
item outside the inbox, `P1` to `P4` and `3-ready` (409); a host not proved or not told, a role
whose start is refused, or an agent other than the plugin's (409, the reason); in a planning
surface, the planning sync not running or stopped (409, the `planning sync:` line); a turn already running on
the server (409, naming its project and CR); a text empty or too long, or a `from` too long (400).
While a turn runs on an item, `backlog.move`, `backlog.file`, `backlog.labels`, `backlog.group`
and `backlog.ungroup` refuse that item (409, "a Griller turn runs on <project>/<slug>: stop it
before moving the item", or "... before changing the item"); the other items of the same call are
written and the busy one is listed in `results` as refused. Another session's writes are not
refused.

The writes are the ones Chantier Web always had, through the same role-free commands, and they
refuse what those refuse. Each backlog write appends its `board@1` line, and each `config.put`
its `config@1` lines, to the project's `forge-journal.jsonl`, as before (a list's `old` and `new`
are its whole entries joined by ", ", so a reorder is a change; for `environments`, the machines'
names only). A `running-batch` write
appends a `board@1` line with the action `running-batch`.

A backlog item (`project.state`'s `backlog`) carries `running_batch`: the open batch's id when the
item's `work/running-batch` names it, else `null` (a stale mark, or no open batch, gives `null`).

Example, over HTTP:

```sh
curl -s -X POST http://127.0.0.1:8765/api/v1/call/costs.get \
  -H "X-Chantier-Board-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"project": "chantier"}'
```

```json
{"ok": true, "status": 200, "data": {"recorded": {}, "live": {}, "now": "2026-11-20T10:00:00Z"}, "now": "2026-11-20T10:00:00Z"}
```

A file of a project, binary or not, is also `GET /api/v1/projects/<project>/file?path=<path>`,
served with its own type (an image, for the web page's `<img>`).

## Remote commands

`cli.run` runs one chantier command for a client logged in with `chantier login`, on the server's
machine, in its planning folder, and answers what the command printed. It needs the private key:
the read-only key is refused (403). `board.get` carries what a login stores: `origin` (the
normalized fetch URL of the `origin` remote of the repository that holds the served planning
folder, `null` with none, so a client tells surfaces apart) and `home` (the project the server
opens on).

| Argument | Meaning |
| --- | --- |
| `argv` | the command line, at least one item, with no `--project`, `--profile` or `--skill` (the server names the project from `project`) |
| `project` | the project's id; omitted, the server's `home` |
| `env` | the client's `CHANTIER_BATCH`, `CHANTIER_HOST`, `CLAUDE_CODE_SESSION_ID`, `CLAUDE_CODE_ENTRYPOINT`, `COPILOT_AGENT_SESSION_ID`, `COPILOT_CLI` and `AI_AGENT`, and no other name |
| `stdin` | text for the command's standard input (`journal add --json -`); omitted, empty |
| `caller` | from a machine logged in under a name, else omitted: `environment` (its name), `observation` (what git says of the CR's worktree there), `files` (the CR's files the command carries, base64), `at` (that machine's UTC time) and, from a T3 Code thread, `spend` (with `round`, `gate` at its end, `ship` and `handback`: `thread`, `models` and `agents`, each with `agent`, `parent`, `type`, `compactions`, `calls` as `[model index, time, input, 5-minute cache write, 1-hour cache write, cache read, output, woke]`, and `unread`, the causes) and `context` (with `round`, `note`, `phase` and `brief`: the thread's prompt size in tokens); figures and ids only, no text of the session |

The answer (200, whatever the command's exit code) is `{code, stdout, stderr, version, launch}`:
`launch` is the server's own form of the command line that runs chantier, which a client replaces
in the output with its own. The command runs as a child process of the server's own build
(`python -m chantier --profile local ...`), never forwarded again, with the server's environment
minus the names above, then the client's, and `CHANTIER_VIA_SERVER=1`; a command run so prints no
`watch: not running` line. It edits the batch and the planning folder as it does when run locally.
While one runs, the server counts a client for its idle stop.

With `caller`, the answer may also carry `given`: the brief's text, the CR's files and the step a
`gate` or a `push` runs, all written or run by that machine. It runs `gate` and `push` itself,
between two calls, `--step begin` and `--step end` (the result on `stdin`): the server checks and
records. A `gate` also calls `--step queued` or `--step running` while it waits or runs, which renews
the CR's lease, and `--resend` sends the `--step end` of a result not yet recorded again.

Refusals, each with nothing run: 400 for an argument error from the CLI's own parser, a command
that does not run through the server (`board`, `web`, `watch`, `live`, `login`, `logout`,
`gate`, `push`, but the `--step` calls of a named machine), an `argv` that holds `--project`, `--profile` or `--skill` (or an argparse prefix of one),
an `env` name outside the list, a NUL character; 404 for an unknown project; 504 for a command
that ran past 600 s (it is stopped).

```sh
curl -s -X POST http://127.0.0.1:8765/api/v1/call/cli.run   -H "X-Chantier-Board-Key: $KEY" -H "Content-Type: application/json"   -d '{"argv": ["status"], "project": "chantier"}'
```

### surface_events

A field of each line of `projects` in `board.get` and the `board` topic, never part of
`needs_you` (the Notifications page, its count and the browser notifications keep their four
kinds) and not in a `project` topic's data. It is read from the batch's record and the closed
batches' records, and written nowhere. Each entry has `kind`, `key` (one per occurrence) and
`batch`, and, when its `cr` is a CR of the batch, `forge_page`: the web address of the CR's PR, else
of the issue its `issue:` line names, else null (an entry of `needs_you` holds it too):

| `kind` | When | `key` | Other fields |
| --- | --- | --- | --- |
| `end` | a batch with at least one CR has every CR ended and is paused or closed (the newest three closed batches) | `end:<batch>:<CR ids>` | `closed` |
| `budget` | the batch's spend, or a release's own amount, is over its limit | `budget:<batch>:<amount>`, `budget:<batch>:<release>:<amount>` | `amount`, `spent` (the record's figures, US dollars), `cr` for a release |
| `ask` | an ask of the batch needs the user (one that only informs, or is not yet due, is left out) | `ask:<batch>:<ask>` | `ask`, `cr`, `read`, `repeat` (it says again what another event of the line says), `over` (nothing is left of what it speaks of: its CRs or its batch ended, or, once read, its event is gone), `text` |

A public key reads an `ask` entry without its `text`.

## The topics

A topic is a value the server watches and pushes when it changes. Each event carries `rev`, a
token of the value: equal revs, equal values. The server is told of a change of the planning
files by the system's file notifications (or checks every 5 s where it cannot), and publishes 1 s
after the last change; it looks every 2 s, and only at what a client watches, at the values that
are not files (the live cost, the seats, the planning sync, the PRs). The protocol is the same either way.
A client that prints the `events` lines (as `chantier watch` does) prints each line's `text`, the
finished sentence the server tells it by; a line with no `text` is told by its type alone.

| Topic | Arguments | `data` of an event |
| --- | --- | --- |
| `board` | none | what `board.get` gives |
| `project` | `project` | what `project.state` gives |
| `costs` | `project` | what `costs.get` gives |
| `prs` | `project`, `batch`? | what `prs.get` gives; the forge is read at most once every 10 s per project and batch |
| `history` | `project`, `period`, `date`?, `tz` | what `history.get` gives (`project` `*` included); read only from the records and the archived CRs' steps, never the forge |
| `journal` | `project` | what `journal.get` gives |
| `griller` | `project`, `item` | what `griller.get` gives; pushed at each change of the conversation, and at the push loop's regular pass |
| `events` | `project`, `after`? | `{"lines": [...]}`: the new lines of the project's `forge-journal.jsonl`, 200 at most (but a `newest-` family's first record, `newest@1` with `wakes` false, which is not sent: an event may hold no line), each with its `seq`, and `text`, its type's sentence, when the type is published and its payload accepted (no `text` otherwise); that `text` replaces, in the answer only, a payload's own `text` key (`board@1`, `issue@1`, `issue-comment@1`, an owner's `/chantier` comment on a GitHub issue of a [listening project](configuring-a-project.md#listening-to-github-issues), and `sync-*@1`), which the sentence quotes and the journal file keeps; with no `after`, the lines after the last one at the time of `sub` |

A `sub` for an unknown topic is a `result` with 404, for bad arguments 400, for an unknown
project 404, and the 33rd subscription of a connection 429.

Example, over a WebSocket (`>` is sent, `<` is received):

```text
> {"t": "hello", "protocol": 1, "client": "my-script", "key": "<key>"}
< {"t": "welcome", "protocol": 1, "server": {...}, "ops": [...], "topics": [...], "now": "..."}
> {"t": "sub", "id": "s1", "topic": "project", "args": {"project": "chantier"}}
< {"t": "event", "sub": "s1", "topic": "project", "rev": "9f2c...", "data": {...}, "now": "..."}
> {"t": "call", "id": "c1", "op": "backlog.move", "args": {"project": "chantier", "to": "P2", "items": ["an-idea"]}}
< {"t": "result", "id": "c1", "ok": true, "status": 200, "data": {...}, "error": null, "now": "..."}
```

## The long-poll

`POST /api/v1/poll` is the push for a client with no WebSocket. The body lists at most 32 subs:

```json
{"subs": [{"key": "p", "topic": "project", "args": {"project": "chantier"}, "rev": "9f2c..."}]}
```

`key` is yours, to tell the events apart; `rev` is the last one you saw (null for none). The
server answers at once with an event for each sub whose value is not at `rev`, and otherwise
holds the request for 20 s (under a proxy's usual idle limit) for a change, then answers
`{"events": [{"key", "topic", "rev", "data", "now"}...], "now": ...}`, with no event after a quiet
hold. Poll again with the revs you were given. Past 16 long-polls held at once, the server
answers 429 at once.

## Limits

| What | Limit | Beyond |
| --- | --- | --- |
| A frame, or an HTTP body | 4 MiB | close 1009 (HTTP 413) |
| Subscriptions of a connection, subs of a poll | 32 | 429 |
| Long-polls held at once | 16 | 429 |
| WebSockets past `welcome` | 64 | close 1013 |
| WebSockets before `hello` | 16 | HTTP 503 at the upgrade |
| Time to say `hello` | 5 s | close 4408 |
| A Griller message (`griller.send`'s `text`) | 8,000 characters | 400 |

## Behind a proxy

Pass the upgrade (`Upgrade` and `Connection` headers, HTTP/1.1) for the WebSocket, and set
`X-Forwarded-Host` to the host the browser used, so the server's own origin is the page's. The
long-poll holds 20 s: keep the proxy's read timeout above that (nginx's `proxy_read_timeout`
defaults to 60 s). For a client that cannot upgrade, use the HTTP binding; nothing else changes.
The server speaks plain HTTP: put TLS on the proxy, and keep the key out of logs.

## Serving another UI

`chantier board` serves a folder of static files at `/`: the shipped web client by default, your
own with `--ui <folder>`, none with `--ui none`. The shipped client's folder
(`skills/chantier/scripts/cli/src/chantier/clients/web/`) is the example of such a folder.

- `chantier board --ui <folder>` serves that folder's files, `index.html` for `/`, behind the same
  key: the link's `?k=` sets the cookie, and the page then calls the API from the same origin
  (the cookie counts there, as the key section says). The folder must hold an `index.html`, or the
  command refuses to start (the usage exit, 1).
- The server sends only files of the folder, by the types it knows: `.html`, `.js`, `.css`,
  `.svg`, `.json`, `.ico`, `.png`, `.woff2`; any other answers 404 (a type is added only when a
  real UI needs it). Each answer carries `Cache-Control: no-cache` and an `ETag`. An HTML page
  carries the server's Content Security Policy (`default-src 'none'; script-src 'self'; style-src
  'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; ...`): no inline script or
  style, nothing loaded from another origin, the API on the same origin only.
- Its addresses must be relative to stay working behind a proxy with a path prefix (the proxy
  rules below hold for any served folder).
- `--ui none`: the API only; `/` answers 404 with the line `this server serves no UI: see
  docs/server-api.md`. A UI served elsewhere (another origin) or a native app uses the key in a
  header or in the WebSocket's first message, as the key section says; it needs no `--ui`.
- A board already running keeps what it was started with: `--ui` on a second `chantier board`
  prints `--ui not applied: a board already serves this surface; stop it to change what it
  serves`, and nothing else changes.

## A terminal client

`chantier live` is the API's second client: a terminal view of one to four running boards (the
counts, the projects, the agents, the flow of events, the PRs ready to review or to merge, the
tasks with their lease time left), read-only toward them; the one file it writes is its own
`live.json`, the column widths, on a drag's release. It sends `hello`, `sub`, `unsub` and the
poll, and nothing else, over the WebSocket first and the HTTP long-poll when the WebSocket does
not open. Besides `board`,
`project` and `events`, it watches `prs` for each project with a batch in `4-batch/` (the key
names the batch); the server's read of the forge for it is the one it makes for the web page, at
most once every 10 s per project and batch while a client asks, and it may append the same
`merged@1` line to the project's `forge-journal.jsonl` when it finds a merge the record does not
hold (the server's write, never the client's). Its package,
[`clients/tui/`](../skills/chantier/scripts/cli/src/chantier/clients/tui/), is the example of a
client in Python: it imports nothing of chantier but itself, the version and the error type, so
everything it shows comes through this API. See [views.md](views.md#chantier-live).

## Versions

The protocol is numbered; this page is protocol 1. A change that only adds (an op, a topic, a
field of a `data`, an optional argument) stays protocol 1: a client ignores the fields it does
not know. A removal or a change of meaning is protocol 2. A `hello` with another protocol number is the error `protocol` and the
close 4426, and `/api/board`'s `protocols` lists what the server speaks.
