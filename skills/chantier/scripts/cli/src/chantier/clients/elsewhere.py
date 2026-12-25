"""What a machine that logged in under a name sends with a command: its name and what git says of
the CR's worktree there (`core/observation.py`). Read only; a read that fails sends none and says
so on stderr."""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path
from typing import Any

from chantier.clients.profiles import Profile
from chantier.core import observation
from chantier.core.clock import now
from chantier.core.errors import ChantierError
from chantier.core.git import git
from chantier.core.ids import normalize_batch, normalize_cr
from chantier.rails_round import worktree_print

TIPS_MAX = 40  # the refs below the head, the newest first: the base is among them


def _folder(profile: Profile, batch: str | None, cr: str, tail: str = "") -> Path | None:
    """The CR's worktree on this machine (`tail` `-files`: its files folder), by the name `take`
    gives it; None when there is none."""
    root = Path(profile.worktrees)
    if batch:
        found = [root / f"{normalize_batch(batch)}-{cr}{tail}"]
    else:  # no batch named: the newest of the CR's
        found = sorted(root.glob(f"*-{cr}{tail}"), key=lambda p: p.stat().st_mtime, reverse=True)
    return next((p for p in found[:1] if p.is_dir()), None)


def _tips(wt: Path, head: str, own: str) -> list[observation.Tip]:
    """The branch tips below `head` but the CR's own, each with how far `head` is past it."""
    out = git(
        "for-each-ref",
        f"--merged={head}",
        "--sort=-committerdate",
        f"--count={TIPS_MAX}",
        "--format=%(refname) %(objectname)",
        "refs/remotes",
        "refs/heads",
        cwd=wt,
    )
    tips, distance = [], dict[str, int]()
    for row in out.splitlines():
        ref, _, sha = row.partition(" ")
        ref = ref.removeprefix("refs/remotes/")
        if ref.endswith("/HEAD") or (own and ref.endswith(f"/{own}")):
            continue
        if sha not in distance:
            distance[sha] = int(git("rev-list", "--count", f"{sha}..{head}", cwd=wt))
        tips.append(observation.Tip(ref=ref, sha=sha, distance=distance[sha]))
    return tips


def _observe(wt: Path, cr: str, remote: str) -> observation.Observation:
    head = git("rev-parse", "--verify", "HEAD", cwd=wt)
    branch = git("rev-parse", "--abbrev-ref", "HEAD", cwd=wt)
    branch = "" if branch == "HEAD" else branch
    lines = git("status", "--porcelain", "--untracked-files=normal", cwd=wt).splitlines()
    ref = f"refs/remotes/{remote}/{branch}"
    return observation.Observation(
        cr=cr,
        head=head,
        branch=branch,
        porcelain=lines[: observation.PORCELAIN_MAX],
        changed=len(lines),
        wt_state=str(worktree_print(wt).get("wt_state", "")),
        pushed=git("rev-parse", "--verify", "--quiet", ref, cwd=wt, check=False) if branch else "",
        tips=_tips(wt, head, branch),
    )


def _spend(args: argparse.Namespace, extra: list[str], root: Path) -> dict[str, Any]:
    """What a Driver on T3 Code adds to some commands, read from its own thread: its spend (with
    `round`, the gate's end, `ship` and `handback`) and its context (with a `context:` line)."""
    thread = os.environ.get("T3CODE_THREAD_ID")
    ending = args.cmd == "gate" and "end" in extra
    spending = args.cmd in ("round", "ship", "handback") or ending
    measuring = args.cmd in ("round", "note", "phase", "brief")
    if not thread or not (spending or measuring):
        return {}
    from chantier.commands.cost import sent  # noqa: PLC0415 - not at start-up

    return {
        **({"spend": sent.read(root, thread)} if spending else {}),
        **({"context": sent.context_size(root, thread)} if measuring else {}),
    }


def caller(
    args: argparse.Namespace, profile: Profile, remote: str, extra: list[str], root: Path
) -> dict[str, Any]:
    """The `caller` of a command's request: the machine's name, the observation of the CR the
    command names when its worktree is here, and what a Driver's thread spent (`_spend`)."""
    cr = getattr(args, "cr", None)
    if args.cmd == "brief" and (unit := normalize_cr(args.unit)) and re.fullmatch(r"CR-\d+", unit):
        cr = unit
    seen = None
    if cr and cr != "stack" and profile.worktrees:
        batch = getattr(args, "batch", None) or os.environ.get("CHANTIER_BATCH")
        wt = None
        try:
            wt = _folder(profile, batch, cr)
            seen = None if wt is None else _observe(wt, cr, remote)
        except (ChantierError, OSError, ValueError) as e:  # said: the Board's answer is older
            why = (str(e).strip().splitlines() or ["no message"])[0]
            print(
                f"warning: the worktree {wt.as_posix() if wt else 'of ' + cr} could not be read "
                f"({why}): the Board answers from what it was told before",
                file=sys.stderr,
            )
    found = observation.Caller(
        environment=profile.environment,
        observation=seen,
        at=now(),
        **_spend(args, extra, root),
    )
    return found.model_dump(mode="json")


def files_folder(args: argparse.Namespace, profile: Profile) -> Path | None:
    """The files folder of the CR a command names, on this machine; None when there is none."""
    cr = normalize_cr(getattr(args, "cr", None) or "")
    if not cr or not profile.worktrees:
        return None
    batch = getattr(args, "batch", None) or os.environ.get("CHANTIER_BATCH")
    return _folder(profile, batch, cr, "-files")
