"""What the batch records say: the line `status` prints, and the Markdown `close` writes
(`batch-NN.md`: the Completion table, the cost and the retro). Where the records live and how
they are read and written is in `chantier.core.batch_records`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from chantier.core.batch_records import Rec, open_record
from chantier.core.cr_times import ended, record_times
from chantier.core.ended import ABANDONED, DONE
from chantier.core.records import TRASH, BatchRecord, CrEntry, EventRecord
from chantier.core.releases import releases
from chantier.core.repo import Repo
from chantier.core.steering import NO_SESSION
from chantier.rails import group_usd, usd_text
from chantier.status.words import forge_word, shape_word, steering_word

if TYPE_CHECKING:
    from chantier.costs.endings import Ending

NO_RETRO = "No retro was written."


def last_closed_text(record: Rec | None) -> str:
    """The line `status` prints under its head line."""
    if record is None:
        return "last closed: none"
    crs = record.get("crs") or []
    counts = (
        f"{sum(c['result'] == 'merged' for c in crs)} merged, "
        f"{sum(c['result'] == 'dropped' for c in crs)} dropped"
    )
    if done := sum(c["result"] == DONE for c in crs):
        counts += f", {done} {DONE}"
    if abandoned := sum(c["result"] == ABANDONED for c in crs):
        counts += f", {abandoned} {ABANDONED}"
    when = f", closed {record['closed'][:10]}" if record.get("closed") else " (no close date)"
    cost = record.get("cost_usd")
    price = "" if cost is None else ", " + usd_text(cost, record.get("cost_unpriced"))
    return f"last closed: {record['batch']}{when}, {counts}{price}"


def archive_of(c: CrEntry) -> str | None:
    """A CR's folder after `close`, relative to the planning folder, in `/` form; None for a CR
    moved to the backlog or the next batch (`3-ready`), which stays there, out of the batch's
    archive."""
    path = c.path
    if c.moved_to():
        return None
    return str(path).replace("\\", "/") if path else None


def cr_entry(c: CrEntry, by_cr: Rec, events: list[EventRecord] | None = None) -> Rec:
    """A CR of the record. `events` are the batch's events, for the times it keeps; with none at all
    (no `events.jsonl`) the times are not known and the `times` key is left out, while a CR never
    taken in a batch that has events keeps empty lists."""
    own = [e for e in events or [] if e.cr == c.id]
    ship = next((e for e in own if e.kind == "ship"), None)
    cost = by_cr.get(c.id)
    result = c.status if c.status in {"merged", DONE, ABANDONED} else "dropped"
    return {
        "cr": c.id,
        "title": c.title,
        "result": result,
        "archive": archive_of(c),
        **_fate(c, result),
        "pr": None if result == DONE else c.shown_pr(),  # done: no PR delivered it
        "rounds": c.round,
        "cost_usd": group_usd(cost) if cost else None,
        "cost_unpriced": cost[2] if cost else {},
        "order": c.order,
        "after": list(c.after),
        "kind": c.kind,
        "ended": ended(own, c),
        "shipped": ship.t if ship else None,
        "version": c.released,
        **({"times": record_times(events, c)} if events else {}),
    }


def _fate(c: CrEntry, result: str) -> Rec:
    """What a record adds for a CR not merged: where a dropped one went; the user's words and
    what an abandoned release did, which stays done; the user's words and what the hand-back of
    a done CR saw."""
    if result == "dropped":
        return {"to": c.left_to or TRASH}  # an older drop: trash
    if result == ABANDONED:
        return {ABANDONED: {"words": c.abandoned, "actions": list(c.release_actions)}}
    if result == DONE and c.no_pr is not None:
        seen = c.no_pr
        return {
            DONE: {
                "words": seen.note,
                "findings": seen.findings,
                **({"verdict": seen.verdict} if seen.verdict else {}),  # a study has none
                "commits": list(seen.commits),
                "above": list(seen.above),
                "recorded_pr": seen.pr,
            }
        }
    return {}


def close_record(  # noqa: PLR0913, PLR0917 - the batch's figures, then its events
    d: BatchRecord,
    closed: str,
    total: float | None,
    unpriced: Rec,
    by_cr: Rec,
    events: list[EventRecord] | None = None,
    unknown: str | None = None,
) -> Rec:
    """`d` is the batch as it is at `close`, its CRs' `path` already the archives'. A `total` of
    None is a batch no session steered, or one closed by `close --unpriced` because its final
    cost cannot be priced (`unknown`, its cause, with no path or id): `cost_usd` is null, with
    `cost_cause` beside it."""
    crs = sorted(d.crs, key=lambda c: c.order)
    cause = unknown or NO_SESSION
    return {
        **open_record(d),
        "state": "closed",
        "closed": closed,
        "cost_usd": None if total is None else round(total, 4),
        **({"cost_cause": cause} if total is None else {}),
        "cost_unpriced": unpriced,
        "crs": [cr_entry(c, by_cr, events) for c in crs],
        "report": f"{d.id}.md",
    }


def _stopped_entry(e: Ending, no_path: bool) -> Rec:
    if not no_path:
        return {"agent": e.name, "transcript": str(e.path), "cause": e.cause}
    agent = "the current Foreman" if e.foreman else e.name
    return {"agent": agent, "cause": e.cause if e.state == "running" else e.public_cause()}


def stopped_agents(stopped: list[Ending], closed: str, unread_meta: bool = False) -> Rec:
    """The agents the user declared stopped (`close --stopped`), each `{agent, transcript, cause}`,
    kept in the record as `stopped_agents` with the close time; empty when there are none, so the
    key is there only when the flag was given. When one of their transcripts cannot be read, or
    the close passes an unread `.meta.json` (`unread_meta`) or more files than a name took before,
    no entry keeps a path, the current Foreman is named so and not by its session id, and an
    unreadable one's cause is a fixed wording."""
    no_path = unread_meta or any(e.hides_path for e in stopped)
    entries: list[Rec] = []
    for e in stopped:
        entry = _stopped_entry(e, no_path)
        if entry not in entries:
            entries.append(entry)
    return {"stopped_agents": [{**s, "declared": closed} for s in entries]} if stopped else {}


def closed_unpriced(cause: str | None, closed: str) -> Rec:
    """`close --unpriced --yes`: the cause the final cost cannot be priced and the close time,
    kept in the record as `closed_unpriced`; empty without the flag, so the key is there only
    when it was given."""
    return {"closed_unpriced": {"cause": cause, "declared": closed}} if cause else {}


def unpriced_line(cause: str) -> str:
    """The line under Cost in `batch-NN.md`, and printed by `close --unpriced --yes`."""
    return f"Closed with its final cost unknown, on the user's word: {cause}"


def link_to(archive: str | None) -> str:
    """A folder of the planning folder, as a link from `5-archives/batches/`."""
    if not archive:
        return ""
    if archive.startswith("5-archives/"):
        return f"../{archive.removeprefix('5-archives/')}/"
    return f"../../{archive}/"


def table_lines(crs: list[Rec]) -> list[str]:
    """The Completion report's table: CR, subject, result, PR, rounds, cost."""
    forge = forge_word([c.get("pr") for c in crs])
    lines = [
        f"| CR | Subject | Result | {forge} | Rounds | Cost |",
        "| --- | --- | --- | --- | ---: | ---: |",
    ]
    for c in crs:
        cr = f"[{c['cr']}]({link_to(c.get('archive'))})" if c.get("archive") else c["cr"]
        cost = c.get("cost_usd")
        price = "-" if cost is None else usd_text(cost, c.get("cost_unpriced"))
        rounds = "-" if c.get("rounds") is None else c["rounds"]
        title = str(c.get("title") or "-").replace("|", "/")
        lines.append(
            f"| {cr} | {title} | {c['result']} | {c.get('pr') or '-'} | {rounds} | {price} |"
        )
    return lines + _words_lines(crs)


def _words_lines(crs: list[Rec]) -> list[str]:
    """Under the table, each abandoned release: the user's words and what stays done; each done
    CR: the user's words and its findings."""
    lines = []
    for c in crs:
        if left := c.get(ABANDONED):
            done = "; ".join(str(x) for x in left.get("actions") or []) or "-"
            words = str(left.get("words") or "-")
            lines.append(f'- {c["cr"]} abandoned, "{words}". Stays done: {done}')
        if accepted := c.get(DONE):
            words = str(accepted.get("words") or "-")
            findings = str(accepted.get("findings") or "-")
            verdict = f"; verdict: {v}" if (v := accepted.get("verdict")) else ""
            lines.append(f'- {c["cr"]} done with no PR, "{words}". Findings: {findings}{verdict}')
    return ["", *lines] if lines else []


def head_line(record: Rec) -> str:
    budget = record.get("budget_usd")
    cost = record.get("cost_usd")
    price = (
        record.get("cost_cause") or "no cost recorded"
        if cost is None
        else usd_text(cost, record.get("cost_unpriced"))
    )
    return (
        f"Opened {record['opened']}, closed {record['closed']}, "
        f"{shape_word(record['mode'])}, steered by {steering_word(record['steering'])}, "
        f"{f'budget ${budget:g}' if budget else 'no budget'}, final cost {price}. "
        f"[{record['batch']}.json]({record['batch']}.json)"
    )


def release_retro_line(repo: Repo, d: BatchRecord) -> str | None:
    """One line per release CR with its own `work/retro.md`, linked where it is archived, never
    copied."""
    lines = []
    for c in releases(d.crs):
        archive = archive_of(c)
        if archive and repo.store.is_file(f"{archive}/work/retro.md"):
            lines.append(f"Release retro: {link_to(archive)}work/retro.md")
    return "\n\n".join(lines) or None


def close_markdown(record: Rec, summary: list[str], retro: str | None, release: str | None) -> str:
    """`batch-NN.md`: the title, the head line, the Completion table, the cost, the retro."""
    head = [
        f"# {record['batch']}",
        "",
        head_line(record),
        "",
        "## Completion",
        "",
        *(table_lines(record["crs"]) if record["crs"] else ["This batch held no CR."]),
        "",
        "## Cost",
        "",
        *(f"- {s.strip()}" for s in summary),
        *(
            f"- Declared stopped on the user's word: {s['agent']} ({s['cause']})"
            for s in record.get("stopped_agents", [])
        ),
        *(
            [f"- {unpriced_line(record['closed_unpriced']['cause'])}"]
            if record.get("closed_unpriced")
            else []
        ),
        "",
        "## Retro",
        "",
    ]
    # the retro's own bytes, whole
    body = retro if retro else (NO_RETRO if record["crs"] else f"{NO_RETRO[:-1]}: no CR.")
    return (
        "\n".join(head)
        + "\n"
        + body
        + ("" if body.endswith("\n") else "\n")
        + (f"\n{release}\n" if release else "")
    )
