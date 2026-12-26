"""The cost scorecard of one sandbox run: what each role read, asked, did and cost.

    uv sync --locked --check --project <this checkout>
    uv run --no-sync --project <this checkout> python evals/kit/cost_scorecard.py <workspace>
        [--projects <dir>] [--against <file>...] [--save] [--note <text>]
        [--report <report.md> [--audit <passed> <checks> <exit>] [--judge <name>=<result>...]]

Reads a sandbox workspace (its `<workspace>.run.json`, its batch in `.agents/changes/4-batch/`)
and the batch's Claude transcripts, found as the audit finds them (`audit.load_agents`,
`audit.load_t3_agents`). A role is the one the agent's prompt names; calls
are read and priced by `chantier.costs.transcripts` with its built-in prices; cards, briefs, help
texts, usage errors and refusals are classified as `behaviour.py` does, with one addition: the calls
of a shell function a command defines for the CLI count as chantier calls. An agent's `text read` is the
characters of the briefs, help texts and cards it read (a brief it prints for a worker it starts is brief
text it read). It reads; the one file it writes is `--save`'s. `audit.py --sandbox` prints the same block
with its result and the judge's, which read `unknown (run by the audit)` here.

A closed batch (no `4-batch/batch.json`) is read from its closed record,
`.agents/changes/5-archives/batches/batch-NN.json` (the last one), and the results say
`record: closed`. That record names no steering transcript: the steering sessions are the sessions
of the workspace's own transcript folder (`<projects>/<the workspace's path>`) that ran `foreman
transcript … --epoch` between the batch's open and close. A figure that needed `batch.json` or
`events.jsonl` (rounds, NOT VERIFIED verdicts, wall-clock minutes) reads `unknown`. The audit cannot
run on it: `--audit` and `--judge` (`CR-101=pass`, `main=not-run`: pass, fail or not-run) give its
result and the judge's as read in the run's committed report, which `--report` names
(`<campaign>-<date>-run<n>.md`, the run record's); the results mark them as given, not computed. The
three are accepted for a closed record only, `--audit` and `--judge` with `--report` only. A closed
batch steered in direct mode is not read (its claim's time is gone).

Prints, in Markdown, a block headed `## Cost scorecard`, then the lines of `cost-targets.json`
(`met`, `missed` or `unknown`; a missed target fails nothing). A figure that cannot be computed
reads `unknown` with why: never estimated, never 0. `--save` writes the figures to
`evals/results/cost-<campaign>-<date>-run<n>.json`: counts, role and CR names, scrubbed message
templates (their task and session ids written `<id>`) and each Driver's transcript id; no prompt, transcript text or path. `--against` compares
with saved files, a column each.

Exit codes: 0 whatever the targets say, 1 a privacy refusal (the home folder's path or the login
name in the results: nothing printed or written), 2 a usage error or an unreadable workspace.
POSIX and Windows.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import audit  # noqa: E402  (the agents, as the audit finds them)
import behaviour  # noqa: E402  (the classification, and the privacy guard)

OK, PRIVACY, USAGE = 0, 1, 2
RESULTS = ROOT / "evals" / "results"
TARGETS = HERE / "cost-targets.json"
BY_AUDIT = "unknown (run by the audit)"
WORKER_ROLES = audit.WORKERS | {"retro-critic"}
BOOKKEEPING = ("note", "phase", "lease")
EFFORT_HERE = "assistant record, top level"
# printed in every block, which the run's report pastes: measured figures, not computed here
EVAL_COST = ("This eval does not show what a real CR costs: run 13 cost $2.19 per CR, batch-37 $8.82 as measured "
             "on 2026-12-24 while it was running. The eval has no long wait, a small `AGENTS.md` and no "
             "spec-writer.")
CLOSED = "closed"  # the results of a batch read from its closed record
NO_EVENTS = "the batch's events.jsonl holds no event"
NO_EVENTS_CLOSED = "`close` removed the batch's events.jsonl (the record is the closed one)"
NOT_GIVEN = "not given (the audit cannot run on a closed batch)"
JUDGED = ("pass", "fail", "not-run")
# a task or session id left in a message template, whole or in part
TEMPLATE_ID = re.compile(r"[\w:%.<>-]*(?:delegated-task|%3[Aa]|\b[0-9a-f]{8}-[0-9a-f]{4}-)[\w:%.<>-]*")
# a shell function an agent defines for the CLI in its command: `C() { uvx … chantier … "$@"; }`
FUNCTION = re.compile(r"(?<![\w$])(?:function\s+)?([A-Za-z_]\w*)\s*\(\)\s*\{\s*([^\n]*?)\s*(?:;|\n)\s*\}")
# the figures of one scope (the run, a role), in the order printed
FIGURES = (
    ("agents", "agents"),
    ("first_call_lowest", "first-call tokens, lowest"),
    ("first_call_median", "first-call tokens, median"),
    ("first_call_highest", "first-call tokens, highest"),
    ("effort", "effort (agents by value)"),
    ("card_chars", "characters read, cards"),
    ("brief_chars", "characters read, briefs"),
    ("help_chars", "characters read, help text"),
    ("instruction_chars", "characters read, help and cards"),
    ("text_read_highest", "characters read, briefs, help and cards, highest agent"),
    ("help_requests", "help requests (topics and --help)"),
    ("help_topic_calls", "`help <topic>` calls"),
    ("dash_help_calls", "`--help` calls"),
    ("chantier_commands", "chantier commands"),
    ("chantier_commands_highest", "chantier commands, highest agent"),
    ("shell_calls", "shell calls"),
    ("usage_errors", "usage errors"),
    ("refusals", "refusals"),
    ("calls", "model calls"),
    ("calls_highest", "model calls, highest agent"),
    ("usd", "dollars"),
    ("output_tokens", "output tokens"),
    ("cache_read_tokens", "cache-read tokens"),
    ("worker_threads", "workers started as threads"),
)


class Unreadable(Exception):
    """A usage error or a workspace that cannot be read: exit 2, with the text."""


def unknown(why: str) -> str:
    return f"unknown: {why}"


def is_unknown(value) -> bool:
    return value is None or isinstance(value, str) and value.startswith("unknown")


# ---- one agent -----------------------------------------------------------------------------------

def unfold(command: str) -> str:
    """The command with the calls of its own chantier function written `chantier`, for
    `behaviour.cli_calls`, which reads no function."""
    names = [m[1] for m in FUNCTION.finditer(command)
             if '"$@"' in m[2] and behaviour.cli_calls(m[2], set())]
    for name in names:
        command = FUNCTION.sub(lambda m: "" if m[1] == name else m[0], command)
        command = re.sub(rf"(^|[;&|\n]\s*){name}(?=\s)", r"\1chantier", command)
    return command


def without_ids(templates: Counter) -> Counter:
    """The message templates with the task and session ids they kept written `<id>`."""
    out: Counter = Counter()
    for text, n in templates.items():
        out[TEMPLATE_ID.sub("<id>", text)] += n
    return out


def read_agent(agent, role: str) -> dict:
    """One transcript, from the agent's `since` on."""
    from chantier.costs import transcripts as costs  # the CLI's reader and price table

    scan = costs._Scan(agent.path, None, lambda when: False)
    run = behaviour.Run(False, "", None)
    since = str(getattr(agent, "since", "") or "")[:19]
    efforts: set[str] = set()
    chars: Counter = Counter()
    topics: Counter = Counter()
    count: Counter = Counter()
    for number, line in enumerate(costs._transcript_lines(agent.path), 1):
        record = costs._record(line, agent.path, number)
        if record is None:
            continue
        stamp = str(record.get("timestamp") or "")
        inside = not since or not stamp or stamp[:19] >= since
        scan.feed(record, costs._when(record.get("timestamp"), agent.path, number), number, inside)
        if not inside:
            continue
        message = record.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        blocks = [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
        if record.get("type") == "assistant":
            if isinstance(record.get("effort"), str) and record["effort"]:
                efforts.add(record["effort"])
            for block in blocks:
                args = block.get("input")
                shelled = block.get("name") in behaviour.SHELLS and isinstance(args, dict)
                if shelled and isinstance(args.get("command"), str):
                    args["command"] = unfold(args["command"])  # this record's own copy
                if block.get("type") == "tool_use" and block.get("id") not in run.calls:
                    shell_call(block, run.names, count, topics)
        elif record.get("type") == "user":
            for block in blocks:
                info = run.pending.get(block.get("tool_use_id")) if block.get("type") == "tool_result" else None
                if not info or not info["cards"] or block.get("is_error"):
                    continue
                text = behaviour.text_of(block.get("content"))
                if not behaviour.denial_kind(text):
                    first = info["cards"][0]
                    kind = "brief" if first == "brief" else "help" if first.startswith("help:") else "card"
                    chars[kind] += len(text)
        behaviour.on_record(run, record, [], "")
    priced = [c["parts"] for c in scan.calls]
    return {
        "role": role,
        "cr": agent.what if agent.what and re.fullmatch(r"CR-\d+", agent.what) else "batch",
        "id": agent.id,
        "type": agent.type,
        "first_call": sum(scan.calls[0]["tokens"][:4]) if scan.calls else None,
        "calls": len(scan.calls),
        "usd": sum(sum(p) for p in priced if p is not None),
        "unpriced": sum(p is None for p in priced),
        "output_tokens": sum(c["tokens"][4] for c in scan.calls),
        "cache_read_tokens": sum(c["tokens"][3] for c in scan.calls),
        "effort": "+".join(sorted(efforts)) or "unknown",
        "chars": chars,
        "topics": topics,
        "count": count,
        "dash_help": sum(run.help_commands.values()),
        "usage": without_ids(run.usage),
        "refusals": without_ids(run.refusals),
    }


def shell_call(block: dict, names: set, count: Counter, topics: Counter) -> None:
    """A shell call: the chantier calls in it, its help requests and its bookkeeping."""
    args = block.get("input") if isinstance(block.get("input"), dict) else {}
    if block.get("name") not in behaviour.SHELLS:
        return
    count["shell"] += 1
    command = args.get("command")
    if not isinstance(command, str):
        return
    for call in behaviour.cli_calls(command, names):
        count["chantier"] += 1
        words = behaviour.words_of(call)
        if not words:
            continue
        if words[0] in BOOKKEEPING:
            count[words[0]] += 1
        if words[0] != "help":
            continue
        count["help"] += 1  # one request, whatever the number of topics it names
        plain = [behaviour.unquote(t) for t in call]
        named, skip = [], False
        for token in plain[plain.index("help") + 1:]:
            if ">" in token:
                break
            if skip:
                skip = False
            elif token == "--for" or token in behaviour.GLOBAL_VALUE:
                skip = True
            elif not token.startswith("-"):
                named.append(token if behaviour.TOPIC.fullmatch(token) else "other")
        topics.update(named or ["(none)"])


# ---- one scope -----------------------------------------------------------------------------------

def text_read(agent: dict) -> int:
    """The characters of the briefs, help texts and cards one agent read."""
    return agent["chars"]["brief"] + agent["chars"]["help"] + agent["chars"]["card"]


def dollars(agents: list[dict]):
    lost = sum(a["unpriced"] for a in agents)
    if lost:
        return unknown(f"{lost} calls of a model with no price")
    return round(sum(a["usd"] for a in agents), 4)


def scope(agents: list[dict], host: str) -> dict:
    first = [a["first_call"] for a in agents if a["first_call"] is not None]
    none = unknown("no priced call")
    total = lambda get: sum(get(a) for a in agents)  # noqa: E731
    cards, helps = total(lambda a: a["chars"]["card"]), total(lambda a: a["chars"]["help"])
    return {
        "agents": len(agents),
        "first_call_lowest": min(first) if first else none,
        "first_call_median": statistics.median(first) if first else none,
        "first_call_highest": max(first) if first else none,
        "effort": dict(sorted(Counter(a["effort"] for a in agents).items())),
        "card_chars": cards,
        "brief_chars": total(lambda a: a["chars"]["brief"]),
        "help_chars": helps,
        "instruction_chars": cards + helps,
        "text_read_highest": max((text_read(a) for a in agents), default=none),
        "help_requests": total(lambda a: a["count"]["help"] + a["dash_help"]),
        "help_topic_calls": total(lambda a: a["count"]["help"]),
        "dash_help_calls": total(lambda a: a["dash_help"]),
        "chantier_commands": total(lambda a: a["count"]["chantier"]),
        "chantier_commands_highest": max((a["count"]["chantier"] for a in agents), default=none),
        "shell_calls": total(lambda a: a["count"]["shell"]),
        "usage_errors": total(lambda a: sum(a["usage"].values())),
        "refusals": total(lambda a: sum(a["refusals"].values())),
        "calls": total(lambda a: a["calls"]),
        "calls_highest": max((a["calls"] for a in agents), default=none),
        "usd": dollars(agents),
        "output_tokens": total(lambda a: a["output_tokens"]),
        "cache_read_tokens": total(lambda a: a["cache_read_tokens"]),
        # on Claude a worker is a native subagent by construction: it has no thread to be
        "worker_threads": 0 if host == "claude" else
        sum(a["role"] in WORKER_ROLES and a["type"] == audit.T3_TASK for a in agents),
    }


def counted(agents: list[dict], key: str) -> dict:
    total: Counter = Counter()
    for a in agents:
        total.update(a[key])
    return {k: total[k] for k in sorted(total, key=lambda k: (-total[k], k))}


def transcript_figures(loaded: tuple, host: str, lost: list[str]) -> dict:
    """Figures 1 to 8 and the Drivers' lines. A transcript that was not found or read leaves every
    one of them `unknown`: a total without it would be an estimate."""
    steering, agents = loaded[0], loaded[1]
    why = ""
    read: list[dict] = []
    if lost:
        why = f"{len(lost)} of the loader's checks failed, so a transcript is missing"
    elif not steering:
        why = "no steering transcript"
    else:
        try:
            read = [read_agent(a, a.role or a.type) for a in steering]
            read += [read_agent(a, a.role or "other") for a in agents]
        except Exception as e:  # the reader's own error names a path: only its kind is kept
            why = f"a transcript cannot be read ({type(e).__name__})"
    if why:
        gone = unknown(why)
        return {"run": {key: gone for key, _ in FIGURES}, "roles": gone, "crs": gone, "help_topics": gone,
                "usage_templates": gone, "refusal_templates": gone, "drivers": gone}
    roles = {r: [a for a in read if a["role"] == r] for r in dict.fromkeys(a["role"] for a in read)}
    crs = sorted({a["cr"] for a in read}, key=lambda c: (c == "batch", len(c), c))
    return {
        "run": scope(read, host),
        "roles": {r: scope(group, host) for r, group in roles.items()},
        "crs": {c: {"calls": sum(a["calls"] for a in read if a["cr"] == c),
                    "usd": dollars([a for a in read if a["cr"] == c])} for c in crs},
        "help_topics": counted(read, "topics"),
        "usage_templates": counted(read, "usage"),
        "refusal_templates": counted(read, "refusals"),
        "drivers": [{"role": a["role"], "cr": a["cr"], "transcript": a["id"],
                     "effort_record": "none" if a["effort"] == "unknown" else EFFORT_HERE,
                     "first_call_tokens": a["first_call"] if a["first_call"] is not None
                     else unknown("no priced call"),
                     "calls": a["calls"], "chantier_commands": a["count"]["chantier"],
                     "text_read": text_read(a),
                     **{word: a["count"][word] for word in BOOKKEEPING}}
                    for a in read if a["role"] in audit.DRIVERS],
    }


# ---- the record: quality and time ----------------------------------------------------------------

def quality(data: dict, events: list[dict], loaded: tuple, lost: list[str], result: dict | None,
            judged: list[list[str]] | None) -> dict:
    closed = data.get("record") == CLOSED
    empty = unknown(NO_EVENTS_CLOSED if closed else NO_EVENTS)
    absent = unknown(NOT_GIVEN) if closed else BY_AUDIT
    crs = [c["id"] for c in data["crs"]]
    rounds = Counter(e.get("cr") for e in events if e.get("kind") == "round")
    out = {
        "audit": absent if result is None else result,
        "audit_failed": absent if result is None else result["checks"] - result["passed"],
        "judge": absent, "judge_fails": absent,
        "rounds": {c: rounds[c] for c in crs} if events else empty,
        "not_verified": sum(e.get("kind") == "verdict" and e.get("result") == "NOT VERIFIED"
                            for e in events) if events else empty,
    }
    if judged is not None:
        out["judge"] = {row[0].split()[0]: "pass" if row[-1] == "pass" else
                        "fail" if row[-1].startswith("fail") else "not run" for row in judged}
        out["judge_fails"] = sum(v == "fail" for v in out["judge"].values())
    for key, role in (("inspector_passes", "inspector"), ("verifier_passes", "verifier")):
        passes = Counter(a.what for a in loaded[1] if a.role == role)
        out[key] = unknown("a transcript is missing") if lost else {c: passes[c] for c in crs}
    return out


def minutes(events: list[dict], closed: bool = False):
    times = []
    for e in events:
        try:
            times.append(datetime.fromisoformat(str(e.get("t")).replace("Z", "+00:00")))
        except ValueError:
            continue
    if len(times) < 2:
        return unknown(NO_EVENTS_CLOSED if closed else "the batch's events.jsonl holds no two timed events")
    return round((max(times) - min(times)).total_seconds() / 60, 1)


def collect(run: dict, data: dict, events: list[dict], loaded: tuple, lost: list[str],
            result: dict | None = None, judged: list[list[str]] | None = None,
            note: str | None = None) -> dict:
    """The results of one run, as `--save` writes them."""
    figures = transcript_figures(loaded, data["host"], lost)
    figures["quality"] = quality(data, events, loaded, lost, result, judged)
    figures["wall_clock_minutes"] = minutes(events, data.get("record") == CLOSED)
    chantier = run.get("chantier") or {}
    out = {"schema": 1, "campaign": run.get("campaign"), "run": run.get("run"), "date": run.get("date"),
           "host": data["host"], "chantier": {k: chantier.get(k) for k in ("version", "commit", "dirty")},
           "mode": data.get("mode"), "audit": figures["quality"]["audit"], "figures": figures}
    if data.get("record") == CLOSED:
        out["record"] = CLOSED
    if note:
        out["note"] = note
    return out


# ---- the baselines and the targets ---------------------------------------------------------------

def load_baselines(files: list) -> list[dict]:
    found = []
    for name in files or []:
        try:
            data = json.loads(Path(name).read_text(encoding="utf-8"))
            if not (isinstance(data, dict) and data.get("schema") == 1 and isinstance(data.get("figures"), dict)):
                raise ValueError("not a cost scorecard file")
        except (OSError, ValueError) as e:
            raise Unreadable(f"--against {Path(name).name}: not read ({type(e).__name__})") from None
        found.append(data)
    return found


def look(figures: dict, path: str):
    """The value at a dotted path of the figures; `unknown` when any step is."""
    value = figures
    for key in path.split("."):
        if is_unknown(value):
            return value
        if not isinstance(value, dict) or key not in value:
            return unknown(f"no {path} in the figures")
        value = value[key]
    return value


def shown(value) -> str:
    if isinstance(value, dict):
        return ", ".join(f"{k} {shown(v)}" for k, v in value.items()) or "none"
    if isinstance(value, float):
        return f"{value:.2f}".rstrip("0").rstrip(".")
    return str(value).replace("\n", " ")


def beside(now, before) -> str:
    """A baseline's cell: its figure and this run's difference from it."""
    if isinstance(before, dict):
        return shown(before)
    if is_unknown(now) or is_unknown(before):
        return f"{shown(before)} (difference unknown)"
    delta = round(now - before, 4)
    return f"{shown(before)} ({'+' if delta > 0 else ''}{shown(delta)})"


def compare(op: str, now, limit) -> bool:
    return {"<": now < limit, "<=": now <= limit, "==": now == limit}[op]


def judge_target(target: dict, results: dict, baselines: list[dict]) -> tuple[str, str]:
    """(`met`, `missed` or `unknown`, what was seen) for one entry of `cost-targets.json`."""
    figures, op, base = results["figures"], target["op"], None
    if want := target.get("baseline"):
        base = next((b for b in reversed(baselines)
                     if b.get("campaign") == want["campaign"] and b.get("run") == want["run"]), None)
        if base is None:
            return "unknown", f"the baseline {want['campaign']} run {want['run']} is not given"
    paths = target["figure"] if isinstance(target["figure"], list) else [target["figure"]]
    pairs: list[tuple[str, object, object]] = []  # (name, this run's, the limit)
    left_out: list[str] = []
    for path in paths:
        if path.startswith("workers.*."):  # each role a Driver starts, against its host's value
            roles = figures["roles"]
            if is_unknown(roles):
                return "unknown", roles
            limit = target["value"].get(results["host"]) or unknown(f"no value for host {results['host']}")
            pairs += [(role, look(figures, path.replace("workers.*", f"roles.{role}")), limit)
                      for role in roles if role in audit.WORKERS]
        elif path.startswith("roles.*."):
            roles = figures["roles"]
            if is_unknown(roles):
                return "unknown", roles
            for role in roles:
                there = look(base["figures"], "roles")
                if not is_unknown(there) and role not in there:
                    left_out.append(role)
                    continue
                key = path.replace("*", role)
                pairs.append((role, look(figures, key), look(base["figures"], key)))
        else:
            pairs.append((path.split(".")[-1], look(figures, path),
                          look(base["figures"], path) if base else target["value"]))
    seen, verdicts = [], []
    for name, now, limit in pairs:
        text = f"{name} {shown(now)}" + (f" (baseline {shown(limit)})" if base else "")
        seen.append(text)
        if is_unknown(now) or is_unknown(limit):
            verdicts.append(None)
        elif op == "only":  # every agent of the scope carries this one value
            other = set(now) - {limit, "unknown"}
            verdicts.append(False if other else None if "unknown" in now or not now else True)
        else:
            verdicts.append(compare(op, now, limit))
    verdict = "missed" if False in verdicts else "unknown" if None in verdicts or not verdicts else "met"
    said = ", ".join(seen) or "nothing to compare"
    if left_out:
        said += f"; not in the baseline, not compared: {', '.join(left_out)}"
    if base and base.get("note"):
        said += f"; baseline note: {base['note']}"
    return verdict, said


def target_lines(results: dict, baselines: list[dict]) -> list[str]:
    targets = json.loads(TARGETS.read_text(encoding="utf-8"))["targets"]
    lines = []
    for target in targets:
        verdict, said = judge_target(target, results, baselines)
        line = f"- `{verdict}` {target['id']} ({target['cr']}): {said}; target: {target['text']}"
        if verdict == "missed" and target.get("or"):
            line += f"; or: {target['or']}"
        lines.append(line)
    return lines


# ---- the Markdown --------------------------------------------------------------------------------

def label(base: dict) -> str:
    return f"{base.get('campaign')} run {base.get('run')}"


def audit_words(value) -> str:
    if isinstance(value, dict):
        return f"{value['passed']}/{value['checks']} checks passed, exit {value['exit']}"
    return str(value)


def described(results: dict) -> str:
    chantier = results.get("chantier") or {}
    text = (f"{label(results)} ({results.get('date')}), host {results.get('host')}, mode {results.get('mode')}, "
            f"chantier {chantier.get('version')} at commit `{chantier.get('commit')}`"
            f"{' with uncommitted changes' if chantier.get('dirty') else ''}, audit: "
            f"{audit_words(results.get('audit'))}")
    if results.get("record") == CLOSED:
        text += ", read from the closed batch's record"
    return text + (f", note: {results['note']}" if results.get("note") else "")


def block(results: dict, baselines: list[dict]) -> str:
    figures = results["figures"]
    lines = ["## Cost scorecard", "", f"This run: {described(results)}.", ""]
    for base in baselines:
        other = "" if base.get("host") == results["host"] else \
            " Other host: a point, not a line-by-line comparison."
        lines += [f"Against: {described(base)}.{other}", ""]
    names = [label(b) for b in baselines]

    def rows(first: list, path: str, now=None) -> list:
        now = look(figures, path) if now is None else now
        return [*first, shown(now), *(beside(now, look(b["figures"], path)) for b in baselines)]

    def every(key: str) -> list[str]:
        """The names under `key` here and in each baseline."""
        found: dict = {}
        for source in (figures, *(b["figures"] for b in baselines)):
            value = source.get(key)
            found.update(dict.fromkeys(value) if isinstance(value, dict) else {})
        return list(found)

    def counts(title: str, head: str, key: str) -> None:
        nonlocal lines
        mine = figures.get(key)
        keys = every(key)
        lines += [f"### {title}", ""]
        if is_unknown(mine) and not keys:
            lines += [str(mine), ""]
        elif not keys:
            lines += ["none", ""]
        else:
            table = []
            for name in keys:
                now = mine if is_unknown(mine) else mine.get(name, 0)
                before = [b["figures"].get(key) for b in baselines]
                table.append([name, shown(now), *(beside(now, x if is_unknown(x) else x.get(name, 0))
                                                  for x in before)])
            lines += behaviour.table([head, "this run", *names], table)

    scopes = [("run", "run")] + [(r, f"roles.{r}") for r in every("roles")]
    lines += [EVAL_COST, "", "### Figures", ""]
    if is_unknown(figures["roles"]):
        lines += [f"By role: {figures['roles']}", ""]
    lines += behaviour.table(["figure", "scope", "this run", *names],
                             [rows([title, name], f"{path}.{key}") for key, title in FIGURES
                              for name, path in scopes])
    lines += ["### Model calls and dollars by CR", ""]
    if every("crs"):
        lines += behaviour.table(["CR", "figure", "this run", *names],
                                 [rows([cr, key], f"crs.{cr}.{key}") for cr in every("crs")
                                  for key in ("calls", "usd")])
    else:
        lines += [shown(figures["crs"]), ""]
    counts("Help calls by topic", "topic", "help_topics")
    counts("Usage errors", "message", "usage_templates")
    counts("Refusals", "message", "refusal_templates")
    lines += ["### Drivers", ""]
    drivers = figures["drivers"]
    if isinstance(drivers, list) and drivers:
        keys = ["role", "cr", "transcript", "effort_record", "first_call_tokens", "calls", "chantier_commands",
                "text_read", *BOOKKEEPING]
        lines += behaviour.table(["role", "CR", "transcript id", "record holding effort", "first-call tokens",
                                  "model calls", "chantier commands", "text read", "`note`", "`phase`",
                                  "`lease`"],
                                 [[d[k] for k in keys] for d in drivers])
    else:
        lines += [shown(drivers) if drivers else "none", ""]
    lines += ["### Quality and time", ""]
    quality_rows = []
    for key, title in (("audit", "audit"), ("audit_failed", "audit checks failed"), ("judge", "judge per CR"),
                       ("judge_fails", "judge fails"), ("rounds", "rounds per CR"),
                       ("inspector_passes", "inspector passes per CR"),
                       ("verifier_passes", "verifier passes per CR"), ("not_verified", "NOT VERIFIED verdicts")):
        path = f"quality.{key}"
        if key == "audit":
            quality_rows.append([title, audit_words(figures["quality"][key]),
                                 *(audit_words(look(b["figures"], path)) for b in baselines)])
        else:
            quality_rows.append(rows([title], path))
    quality_rows.append(rows(["wall-clock minutes, first to last event"], "wall_clock_minutes"))
    lines += behaviour.table(["figure", "this run", *names], quality_rows)
    lines += ["### Targets", "", *target_lines(results, baselines)]
    return "\n".join(lines) + "\n"


# ---- printing and saving -------------------------------------------------------------------------

def publish(results: dict, baselines: list[dict], save: bool) -> int:
    """Prints the block and, with `save`, writes the results; or the privacy refusal."""
    text = block(results, baselines)
    leaks = behaviour.leak_checker()
    bad = behaviour.leaking_paths(results, leaks)
    bad += [f"markdown line {i}" for i, line in enumerate(text.splitlines(), 1) if leaks(line)]
    if bad:
        print("cost_scorecard.py: refused, nothing written: the results would hold the home folder's path or "
              "the login name, at: " + ", ".join(bad), file=sys.stderr)
        return PRIVACY
    print(text, flush=True)
    if save:
        name = f"cost-{results['campaign']}-{results['date']}-run{results['run']}.json"
        if not re.fullmatch(r"[\w.-]+", name):
            print("cost_scorecard.py: the run record's campaign, date or run makes no file name", file=sys.stderr)
            return USAGE
        RESULTS.mkdir(parents=True, exist_ok=True)
        with open(RESULTS / name, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(results, indent=2, ensure_ascii=False) + "\n")
        print(f"saved evals/results/{name}")
    return OK


def closed_record(ws: Path) -> dict | None:
    """The last closed batch's record of a workspace, `None` when it holds none."""
    found = []
    for path in (ws / ".agents" / "changes" / "5-archives" / "batches").glob("batch-*.json"):
        m = re.fullmatch(r"batch-(\d+)\.json", path.name)
        kept = json.loads(path.read_text(encoding="utf-8")) if m else None
        if m and kept.get("state") == "closed":
            found.append((int(m[1]), kept))
    return max(found, key=lambda pair: pair[0])[1] if found else None


def records_itself(command: str) -> bool:
    """Whether a shell command runs `foreman transcript … --epoch`, the steering session's own."""
    for call in behaviour.cli_calls(unfold(command), {"CHANTIER"}):
        plain = [behaviour.unquote(t) for t in call]
        if behaviour.words_of(call)[:2] == ["foreman", "transcript"] and "--help" not in plain \
                and any(t.split("=")[0] == "--epoch" for t in plain):
            return True
    return False


def steering_sessions(folder: Path, opened: str, closed: str) -> list[str]:
    """The ids of the transcripts in `folder` that recorded themselves as the steering session
    between `opened` and `closed`: a closed record holds no `foreman_transcripts`."""
    found = []
    for path in sorted(folder.glob("*.jsonl")):
        for record in audit.records(path):
            stamp = str(record.get("timestamp") or "")[:19]
            message = record.get("message")
            content = message.get("content") if isinstance(message, dict) else None
            if record.get("type") != "assistant" or not isinstance(content, list) \
                    or not opened[:19] <= stamp <= closed[:19]:
                continue
            if any(isinstance(b, dict) and b.get("name") in behaviour.SHELLS and isinstance(b.get("input"), dict)
                   and records_itself(str(b["input"].get("command") or "")) for b in content):
                found.append(path.stem)
                break
    return found


def closed_batch(ws: Path, projects: Path) -> dict:
    """The batch the loaders read, made from the closed record: what `close` kept, and no more."""
    kept = closed_record(ws)
    if kept is None:
        raise Unreadable("no batch in 4-batch/ and no closed record in 5-archives/batches/")
    if kept.get("steering") == "direct":
        raise Unreadable("a closed batch steered in direct mode: its claim's time is gone with batch.json")
    folder = projects / re.sub(r"[^A-Za-z0-9]", "-", str(ws))
    steering = steering_sessions(folder, str(kept["opened"]), str(kept["closed"]))
    if not steering:
        raise Unreadable("closed batch: no transcript of the workspace's folder ran `foreman transcript … "
                         "--epoch` during the batch")
    return {"record": CLOSED, "id": kept["batch"], "host": kept["host"], "steering": kept.get("steering"),
            "mode": kept.get("mode"), "created": kept["opened"], "foreman_transcripts": steering,
            "crs": [{"id": c["cr"], "status": c.get("result")} for c in kept["crs"]]}


def read_workspace(ws: Path, projects: Path):
    """(run record, batch, events, agents, the loader's failed checks) of a sandbox workspace."""
    record = ws.with_name(ws.name + ".run.json")
    folder = ws / ".agents" / "changes" / "4-batch"
    if not record.is_file():
        raise Unreadable(f"not a sandbox workspace: no {record.name} next to {ws.name}")
    try:
        from chantier.costs import transcripts  # noqa: F401  (the reader and its prices)
    except ImportError:
        raise Unreadable("run it in this checkout's environment: `uv sync --locked --check --project "
                         "<checkout>` exits 0, then `uv run --no-sync --project <checkout> python "
                         "evals/kit/cost_scorecard.py ...`") from None
    try:
        run = json.loads(record.read_text(encoding="utf-8"))
        if (folder / "batch.json").is_file():
            data = json.loads((folder / "batch.json").read_text(encoding="utf-8"))
            events = list(audit.records(folder / "events.jsonl"))
        else:
            data, events = closed_batch(ws, projects), []
        host = data["host"]
        if host not in audit.TRANSCRIPT_HOSTS:
            raise Unreadable(f"a batch on {host}: no transcript reader")
        check = audit.Checks(scored=True)
        loaded = audit.load_agents(data, projects, check) if host == "claude" \
            else audit.load_t3_agents(data, events, projects, check)
    except SystemExit as e:  # the T3 Code store cannot be read: the loader's own cause
        raise Unreadable(str(e)) from None
    except (OSError, ValueError, KeyError) as e:
        raise Unreadable(f"the workspace cannot be read ({type(e).__name__})") from None
    return run, data, events, loaded, [text for ok, text, _ in check.items if ok is False]


def given_results(args, run: dict, closed: bool) -> tuple[dict | None, list | None, dict | None]:
    """(the audit's result, the judge's rows, what was given from which report) from `--report`,
    `--audit` and `--judge`: for a closed record, whose audit cannot run; `Unreadable` otherwise."""
    if args.report is None and args.audit is None and args.judge is None:
        return None, None, None
    if not closed:
        raise Unreadable("--report, --audit and --judge are for a closed batch: the audit computes them")
    if args.report is None:
        raise Unreadable("--audit and --judge need --report: the committed report they are read from")
    if args.audit is None and args.judge is None:
        raise Unreadable("--report gives nothing without --audit or --judge")
    name = f"{run.get('campaign')}-{run.get('date')}-run{run.get('run')}.md"
    if args.report.name != name or not args.report.is_file():
        raise Unreadable(f"--report: this run's report is a file named {name}")
    result = rows = None
    fields = []
    if args.audit is not None:
        passed, checks, code = args.audit
        if not 0 <= passed <= checks or code < 0:
            raise Unreadable("--audit takes <passed> <checks> <exit>, passed at most checks")
        result = {"passed": passed, "checks": checks, "exit": code}
        fields.append("audit")
    if args.judge is not None:
        rows = [item.rsplit("=", 1) for item in args.judge]
        if any(len(row) != 2 or not re.fullmatch(r"CR-\d+|main", row[0]) or row[1] not in JUDGED for row in rows):
            raise Unreadable(f"--judge takes <CR-n or main>=<{'|'.join(JUDGED)}>")
        fields.append("judge")
    return result, rows, {"report": name, "fields": fields}


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="cost_scorecard.py", description=__doc__.splitlines()[0])
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--projects", type=Path, default=Path.home() / ".claude" / "projects")
    parser.add_argument("--against", nargs="+", default=[], help="saved results to compare with")
    parser.add_argument("--save", action="store_true", help="write the results in evals/results/")
    parser.add_argument("--note", help="a line kept with the results")
    parser.add_argument("--report", type=Path, help="closed batch: the run's report --audit and --judge are from")
    parser.add_argument("--audit", nargs=3, type=int, metavar=("PASSED", "CHECKS", "EXIT"),
                        help="closed batch: the audit's result, as the report says it")
    parser.add_argument("--judge", nargs="+", metavar="NAME=RESULT",
                        help="closed batch: the judge's results, as the report says them")
    args = parser.parse_args(argv)
    try:
        baselines = load_baselines(args.against)
        run, data, events, loaded, lost = read_workspace(args.workspace.resolve(), args.projects)
        result, judged, given = given_results(args, run, data.get("record") == CLOSED)
    except Unreadable as e:
        print(f"cost_scorecard.py: {e}", file=sys.stderr)
        return USAGE
    note = args.note
    if given:
        said = f"{' and '.join(given['fields'])} given from {given['report']}, not computed"
        note = f"{note}; {said}" if note else said
    results = collect(run, data, events, loaded, lost, result, judged, note)
    if given:
        results["given"] = given
    return publish(results, baselines, args.save)


if __name__ == "__main__":
    sys.exit(main())
