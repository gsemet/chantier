"""`migrate`: the whole plan of a project that plans in its clone's `.agents/changes/`, moved to
its folder in a planning surface. Without `--yes` it checks and lists, and changes no byte. Every
refusal comes before any write; the source is deleted only once everything that moves is in the
target, and only what has not changed since: the rest stays and is named. It runs no git write (it
counts the tracked files with `git ls-files`)."""

from __future__ import annotations

import argparse
import os
import stat
from pathlib import Path
from typing import NoReturn

from chantier.board.projects import project_name
from chantier.board.running import stop_command
from chantier.commands.surface_init import planning_proposal
from chantier.core.errors import EXIT_EXTERNAL, EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.files import is_link
from chantier.core.git import git
from chantier.core.records import read_batch_json
from chantier.core.repo import CHANGES, Repo
from chantier.forge import lock as forge_lock
from chantier.forge import state as forge_state
from chantier.lifecycle.plan_move import Left, copy, delete, delete_root, marks
from chantier.lifecycle.plan_survey import (
    ROOT_FILES,
    Survey,
    in_project,
    linked_structure,
    survey,
    traces,
)
from chantier.lifecycle.stages import STATE_FOLDERS, changes_lock, specifying_markers
from chantier.plansync import lines as sync_lines
from chantier.plugin_files import cli_command
from chantier.store.folder import LOCK_FILE, file_lock


def migrate(args: argparse.Namespace) -> tuple[list[str], int]:
    if not args.project:  # named even in a surface of one project: the source is deleted
        _refuse(
            "no --project names a project of a planning surface",
            "run migrate --project <surface>/projects/<name>",
            EXIT_USAGE,
        )
    repo = Repo.find(readonly=True, new_project=True)  # nothing is written before a refusal
    source = _source(repo)
    found = _check(repo, source)
    tracked = _tracked(source.root)
    if not args.yes:
        return _report(repo, source, found, tracked, None), 0
    repo.check_publish([repo.changes / "1-inbox"])  # the output says when it is not pushed yet
    lock = source.changes / LOCK_FILE
    had_lock = lock.exists()
    try:
        with file_lock(lock), changes_lock(repo):
            found = _check(repo, source)
            seen = marks(source.changes, found)
            copy(source.changes, repo.changes, found)
            left = delete(source.changes, repo.changes, found, seen, keep=lock)
    except BaseException:
        if not had_lock:
            lock.unlink(missing_ok=True)
        raise
    delete_root(source.changes, lock, left)
    lines = _report(repo, source, found, tracked, left)
    return lines, EXIT_EXTERNAL if left else 0


# --- before any write ----------------------------------------------------------------------------


def _refuse(why: str, way: str, code: int = EXIT_PRECONDITION) -> NoReturn:
    raise ChantierError(f"migrate: {why}: nothing written; {way}", code)


def _refuse_linked(repo: Repo, at: Path, way: str) -> None:
    """Refuse a linked worktree, naming its main checkout in `way`."""
    if not repo.session_checkout(at).linked:
        return
    common = git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=at)
    main = Path(common).resolve().parent.as_posix()
    _refuse(f"{at.as_posix()} is a linked worktree of {main}", way.format(main))


def _source(repo: Repo) -> Repo:
    """The clone `checkout.yml` names, as an in-project repository."""
    folder = repo.project_folder
    if not folder.is_dir():  # direct: the project's folder
        _refuse(
            f"no project folder {folder.as_posix()}",
            f'create it first: init --project "{folder.as_posix()}"',
            EXIT_USAGE,
        )
    _refuse_linked(repo, repo.surface_root, "pass --project <{}>/projects/" + folder.name)
    clone = repo.clone
    if not (clone / ".git").exists():
        _refuse(
            repo.missing_clone() or f"{clone.as_posix()} is not a git clone",
            f"clone the project there, or set repo: in {(folder / 'checkout.yml').as_posix()} "
            "to its checkout",
        )
    _refuse_linked(repo, clone, "set repo: in checkout.yml to the main checkout, {}")
    for at in (clone / CHANGES.parts[0], clone / CHANGES):
        if os.path.lexists(at) and is_link(os.lstat(at)):
            _refuse(
                f"{at.as_posix()} is a link, which migrate does not follow",
                "put the folder it points to in its place, then run migrate again",
            )
    return in_project(clone)


def _check(repo: Repo, source: Repo) -> Survey:
    """Every refusal of the source, the target and what runs; what the source holds."""
    at = source.changes.as_posix()
    for side in (source, repo):  # first: the store hides what is behind a link
        if linked := linked_structure(side):
            _refuse(
                f"{linked[0].as_posix()} is a link, which migrate does not follow",
                "put what it points to in its place, then run migrate again",
            )
    for folder in source.batch_folders():
        record = read_batch_json(source.store, folder / "batch.json")
        state = "paused" if record.status == "paused" else "running"
        _refuse(
            f"{record.id} is {state} in {at}",
            "end the batch and close it from a session in the clone, then run migrate again",
        )
    found = survey(source)
    under = tuple(f"4-batch/{s}/" for s in STATE_FOLDERS)
    if left := [c for c in found.crs if c.startswith(under)]:
        _refuse(
            f"CR folders left under 4-batch/ with no batch in {at}: {', '.join(left)}",
            "move each to 3-ready/ or 5-archives/ by hand, then run migrate again",
        )
    if not (found.crs or found.records):
        _refuse(f"no CR and no batch record in {at}", "there is nothing to migrate")
    target = repo.changes
    held = survey(repo)
    if there := traces(repo, held):
        more = f" and {len(there) - 1} more" if len(there) > 1 else ""
        way = "migrate merges nothing, and no command moves one plan into another"
        if _interrupted(source.changes, target, found, held):
            way = (
                "each of its files is the source's one or its start, as a migrate stopped while "
                f"copying leaves them: the source holds every byte of that plan, so remove "
                f"{target.as_posix()}, then run migrate again"
            )
        _refuse(f"{target.as_posix()} already holds a plan ({there[0]}{more})", way)
    if taken := _taken(target, found):
        _refuse(
            f"{taken.as_posix()} already exists",
            "remove or rename it, or the source's one, then run migrate again",
        )
    if sync_lines.refused(repo.git_dir):
        raise ChantierError(sync_lines.refusal("migrate", repo.git_dir), EXIT_PRECONDITION)
    _check_writers(source)
    return found


def _interrupted(source: Path, target: Path, found: Survey, held: Survey) -> bool:
    """Whether the target holds nothing but the source's CR folders and files, each file whole or
    cut short: removing it then loses no byte."""
    if held.links or (target / "4-batch" / "batch.json").exists():  # direct: beside the survey
        return False
    if not set(held.crs) <= set(found.crs):
        return False
    try:
        return all(
            (source / rel).read_bytes().startswith((target / rel).read_bytes())  # direct: a move
            for rel in held.files
        )
    except OSError:
        return False


def _taken(target: Path, found: Survey) -> Path | None:
    """The first path of the target that stands where a file or a folder would be written."""
    folders = ["", *found.folders]
    for rel in [*folders, *found.files]:
        path = target / rel
        if not os.path.lexists(path):
            continue
        st = os.lstat(path)
        if is_link(st) or rel not in folders or not stat.S_ISDIR(st.st_mode):
            return path
    return None


def _check_writers(source: Repo) -> None:
    """What could still write in the source: a Board or a watcher of the code repository, a
    specification being written. migrate stops none of them."""
    clone, at = source.root.as_posix(), source.changes.as_posix()
    if board := forge_state.live_entry(source.git_dir, forge_state.BOARD):
        pid = int(board["pid"])
        _refuse(
            f"a Chantier Board of {clone} runs (PID {pid}, {board['host']}:{board['port']})",
            f"stop it (Ctrl-C where it runs, or {stop_command(pid)} on the user's yes), then run "
            "migrate again",
        )
    if sessions := forge_lock.watchers(source.git_dir, project_name(source), seatless=True):
        _refuse(
            f"a watcher of {clone} runs (session {', '.join(sessions)})",
            "end that watcher or its session, then run migrate again",
        )
    if marked := specifying_markers(source):
        _refuse(
            f"a specification is being written in {at} (work/specifying: {', '.join(marked)})",
            "end it, or remove a marker no agent writes under, then run migrate again",
        )


def _tracked(clone: Path) -> int:
    """How many files of the clone's `.agents/changes/` git tracks."""
    listed = git("ls-files", "-z", "--", CHANGES.as_posix(), cwd=clone)
    return len([name for name in listed.split("\0") if name])


# --- what it prints ------------------------------------------------------------------------------


def _per_stage(crs: list[str]) -> str:
    counts: dict[str, int] = {}
    for cr in crs:
        stage = cr.rpartition("/")[0]
        counts[stage] = counts.get(stage, 0) + 1
    if not counts:
        return "no CR"
    head = f"{len(crs)} CR{'s' if len(crs) > 1 else ''}"
    return f"{head}: " + ", ".join(f"{stage} {n}" for stage, n in sorted(counts.items()))


def _report(repo: Repo, source: Repo, found: Survey, tracked: int, left: Left | None) -> list[str]:
    """What moved and what is left; `left` is None for a dry run, else what stays in the
    source."""
    done = left is not None
    cli = cli_command(repo)
    at, to = source.changes.as_posix(), repo.changes.as_posix()
    moved = "moved" if done else "would move"
    head = [] if done else [f"dry run: nothing changed; on the user's yes: {cli} migrate --yes"]
    lines = [*head, f"from {at}", f"to   {to}", f"{moved} {_per_stage(found.crs)}"]
    records = len(found.records)
    also = [f"{records} batch record{'s' if records > 1 else ''}"] if records else []
    also += [name for name in ROOT_FILES if name in found.files]
    if also:
        lines.append(f"{moved}: {', '.join(also)}")
    if found.unknown:
        lines.append(f"{moved}, unknown to chantier: {', '.join(found.unknown)}")
    if found.state:
        gone = "deleted" if done else "would delete"
        lines.append(f"{gone}, not moved: {', '.join(found.state)}")
    for link in found.links:
        lines.append(f"link {link}: not followed and not moved; its target is untouched")
    for folder in found.repositories:
        lines.append(f"git repository in {folder}: it blocks the planning sync while it is there")
    if left:
        lines += _not_complete(left, at, to)
    else:
        lines.append(f"deleted {at}" if done else f"would delete {at}")
    return lines + [f"left: {x}" for x in _left(repo, source.root, tracked, done)]


def _not_complete(left: Left, at: str, to: str) -> list[str]:
    lines = [f"not complete: the plan is in {to}, but {at} is not empty"]
    if left.changed:
        lines.append(
            "kept, changed or new since the copy (not in the target as it is): copy there what "
            "you want of it, then delete:"
        )
        lines += [f"  {path}" for path in left.changed]
    if left.held:
        lines.append("could not delete, do it by hand:")
        lines += [f"  {path}" for path in left.held]
    return lines


def _left(repo: Repo, clone: Path, tracked: int, done: bool) -> list[str]:
    cli, at = cli_command(repo), clone.as_posix()
    wait = f"wait for `planning sync: synced` (`{cli} sync now`) before the removal's PR"
    out = [
        f"publication: the planning sync publishes the plan: {wait}"
        if done
        else "publication: the planning sync will publish the plan on the surface, what was kept "
        f"only on this machine until now included: {wait}"
    ]
    if tracked:
        out.append(
            f"removal: git tracks {tracked} file{'s' if tracked > 1 else ''} of .agents/changes/ "
            f"in {at}: commit the removal on a branch, from a worktree of the clone, and open a "
            "PR; until it is merged and pulled the checkout shows them deleted: restore none"
        )
    else:
        out.append(
            f"removal: git tracks no file of .agents/changes/ in {at}: there is nothing to commit"
        )
    if proposal := planning_proposal(repo):
        out.append(f"declaration: {proposal}")
    return out
