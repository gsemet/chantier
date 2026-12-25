"""What `status` and `next --epoch` say of a Driver on another machine: when it was last heard,
that it said it waits, or that it is silent. Every time is the Board's."""

from __future__ import annotations

from chantier.core import environments, leases, waits
from chantier.core.clock import hm
from chantier.core.records import BatchRecord, CrEntry, read_events
from chantier.core.repo import Repo
from chantier.forge import journal

WAIT_TEXT_MAX = 70


def _unread_blocked(repo: Repo, d: BatchRecord, cr: str) -> tuple[str, str] | None:
    """The CR's last `msg steering blocked` the steering session has not read, and its time."""
    mine = [
        e
        for e in journal.read(repo.store, repo.changes)[0]
        if journal.listed(e)
        and (e.get("type"), e.get("batch"), e.get("unit"), e.get("kind"))
        == ("msg@1", d.id, cr, "blocked")
    ]
    if not mine:
        return None
    read = {
        int(s)
        for e in read_events(repo.store, repo.batch_dir(d.id))
        if e.kind == "inbox-read"
        for s in e.seqs or []
    }
    unread = [e for e in mine if e["seq"] not in read]
    if not unread:
        return None
    return str(unread[-1].get("text", ""))[:WAIT_TEXT_MAX], str(unread[-1]["t"])


def waiting(repo: Repo, d: BatchRecord, c: CrEntry) -> tuple[str, str] | None:
    """What the CR's Driver said it waits for, and since when: an open `wait`, else a
    `msg steering blocked` not read yet."""
    if open_waits := waits.open_counted(c):
        w = open_waits[0]
        return f"{w['type']} {w['ref']}"[:WAIT_TEXT_MAX], str(w["since"])
    return _unread_blocked(repo, d, c.id)


def _heard(repo: Repo, c: CrEntry) -> str | None:
    return environments.last_heard(repo, c.environment or "", c.id)


def row_words(repo: Repo, d: BatchRecord, c: CrEntry) -> str:
    """What the row of a working CR held elsewhere adds after `on <name>`."""
    if not c.environment or c.status != "working":
        return ""
    if leases.not_confirmed(repo, c.id, c.lease) and (found := waiting(repo, d, c)):
        what, since = found
        return (
            f", waiting: {what}, since {hm(since)}; lease not confirmed: it said it waits, "
            "it is not lost"
        )
    heard = _heard(repo, c)
    return f", heard {leases.minutes_ago(heard)} min ago" if heard else ", not heard yet"


def silent_item(repo: Repo, c: CrEntry) -> str:
    """The item of `next --epoch` for a Driver elsewhere whose lease ran out and that said of no
    wait."""
    lease = c.lease
    assert lease is not None  # its lease ran out
    since = _heard(repo, c) or lease.renewed
    return (
        f"{c.id}'s Driver on {c.environment}: not heard for {leases.minutes_ago(since)} min, "
        f"lease not confirmed since {hm(lease.expires)}: message it; refused or no answer at the "
        "next wake: help remote-driver"
    )
