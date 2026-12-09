"""`triage <item> --done --note "<justification and explanation>"`: a CR whose grill answered the
request goes straight to `5-archives`, with no batch, on the user's word. A recorded PR or an
unmerged branch is a warning, never a refusal; no branch, worktree or batch record is touched."""

from __future__ import annotations

import re
from pathlib import Path

from chantier.commands.came_back import came_back
from chantier.core import no_pr
from chantier.core.batch import move_directory
from chantier.core.clock import now, stamp
from chantier.core.ended import ENDED
from chantier.core.errors import EXIT_CONFLICT, EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.files import rel_in
from chantier.core.git import branch_exists, default_branch, git
from chantier.core.records import read_batch_json
from chantier.core.repo import Repo
from chantier.lifecycle.filing import shown
from chantier.lifecycle.running_batch import clear_mark
from chantier.lifecycle.stages import PRIORITIES, changes_lock, cr_folder_arg, stage_layout
from chantier.status.write import write_dashboard

USAGE = 'triage <item> --done --note "<justification and explanation>"|@<file>'
_FORMERLY = re.compile(r"^formerly (CR-(\d+)) of (\S+)\s*$", re.M)


def _note_text(repo: Repo, note: str | None) -> str:
    """The justification: the text given, or the file `@<path>` names (UTF-8, a BOM read
    through)."""
    text = note or ""
    if text.startswith("@"):
        source = Path(text[1:]).expanduser()
        if not source.is_absolute():
            source = (Path.cwd() if repo.external else repo.root) / source
        try:
            text = source.read_bytes().decode("utf-8-sig")
        except (OSError, UnicodeError) as e:
            raise ChantierError(f"cannot read the note {source}: {e}", EXIT_USAGE) from e
    if not text.strip():
        raise ChantierError(f"{USAGE}: the note says why the CR ends with no batch", EXIT_USAGE)
    return text


def _check_stage(paths: dict[str, Path], source: Path) -> None:
    if source.parent in (paths["pending"], paths["actives"], paths["done"]):
        raise ChantierError(
            f"triage --done: {source.name} is a CR of a batch: `order accept` there (after a "
            "hand-back with no PR), or `order drop` first",
            EXIT_PRECONDITION,
        )
    in_backlog = source.parent.parent == paths["backlog"] and source.parent.name in PRIORITIES
    if source.parent not in (paths["inbox"], paths["ready"]) and not in_backlog:
        raise ChantierError(
            "triage --done takes an item of 1-inbox, 2-backlog/P1..P4 or 3-ready", EXIT_USAGE
        )


def _formerly(repo: Repo, source: Path) -> list[re.Match[str]]:
    """The folder's `formerly CR-n of batch-NN` lines (a CR that left a batch)."""
    store = repo.store
    found: list[re.Match[str]] = []
    for name in ("01-intent.md", "notes.md"):
        rel = rel_in(store.root, source / name)
        if store.is_file(rel):
            found += _FORMERLY.finditer(store.read_text(rel))
    return found


def _claimed(repo: Repo, source: Path) -> tuple[str | None, str | None]:
    """Refused when a batch claims the folder; else the branch and PR the open batch's record
    gives for it (a CR that left it): by its path, else, for a folder restored from `6-trash`
    (the record keeps the trash path), by its `formerly CR-n of batch-NN` line."""
    left: tuple[str | None, str | None] = (None, None)
    former = {(m[1], m[3]) for m in _formerly(repo, source)}
    for batch_dir in repo.batch_folders():
        record = read_batch_json(repo.store, batch_dir / "batch.json")
        for c in record.crs:
            here = c.path is not None and repo.planning_path(c.path, "recorded CR path") == source
            if here and c.status not in ENDED:
                raise ChantierError(
                    f"triage --done: {source.name} is {c.id} of {record.id}: `order accept` "
                    "there (after a hand-back with no PR), or `order drop` first",
                    EXIT_CONFLICT,
                )
            if here:
                return c.branch, c.shown_pr()
            if (c.id, record.id) in former and c.status in ENDED and left == (None, None):
                left = (c.branch, c.shown_pr())
    return left


def _formerly_branches(repo: Repo, source: Path, cwd: Path) -> list[str]:
    """A folder restored from `6-trash` with only its `formerly CR-n of batch-NN` line: the local
    `chantier/batch-NN/cr-n-*` branches."""
    found: list[str] = []
    for m in _formerly(repo, source):
        pattern = f"refs/heads/chantier/{m[3]}/cr-{m[2]}-*"
        out = git("for-each-ref", "--format=%(refname:short)", pattern, cwd=cwd, check=False)
        found += out.split()
    return found


def _origin(repo: Repo, source: Path, cwd: Path) -> tuple[list[str], str | None]:
    """The branches and the PR a former batch CR left: its `formerly.json`, the open batch's
    record, else its `formerly` line."""
    branch, pr = _claimed(repo, source)
    try:
        came = came_back(source)
    except ChantierError:
        came = None  # a `formerly.json` that cannot be read: the other sources still speak
    if came is not None:
        branch, pr = branch or came.branch, pr or came.pr
    branches = [branch] if branch else _formerly_branches(repo, source, cwd)
    return list(dict.fromkeys(branches)), pr


def _unmerged(repo: Repo, cwd: Path, branch: str) -> str | None:
    """The warning for a branch holding commits not in the remote default branch; None for a
    branch that is gone or holds none."""
    if not branch_exists(branch, cwd):
        return None
    remote = repo.config["remote"]
    ref = f"{remote}/{repo.config['default_branch'] or default_branch(cwd, remote) or 'HEAD'}"
    head = git("rev-parse", "--verify", "--quiet", f"refs/heads/{branch}", cwd=cwd, check=False)
    if git("rev-parse", "--verify", "--quiet", ref, cwd=cwd, check=False):
        count = git("rev-list", "--count", head, "--not", ref, cwd=cwd, check=False)
        if count.strip() in ("", "0"):
            return None
        held = f"holds {count.strip()} commit(s) not in {ref}"
    else:
        held = f"cannot be compared with {ref}"
    return (
        f"branch {branch} at {head[:7]} {held}: it is kept; check that nothing in it is still "
        "wanted (a branch merged by rebase can read as unmerged) before removing it by hand"
    )


def triage_done(repo: Repo, item: str, note: str | None) -> list[str]:
    """Archive the item with `delivery.md`; the warnings it prints are also kept there."""
    words = _note_text(repo, note)
    paths = stage_layout(repo)
    source = cr_folder_arg(repo, item)
    if not repo.store.is_dir(rel_in(repo.store.root, source)):
        raise ChantierError(f"triage --done: no CR folder {item}", EXIT_USAGE)
    _check_stage(paths, source)
    cwd = repo.clone if repo.external else repo.root
    with changes_lock(repo):
        branches, pr = _origin(repo, source, cwd)
        target = paths["archives"] / f"{stamp()}-{source.name}"
        if repo.store.exists(rel_in(repo.store.root, target)):
            raise ChantierError(
                f"triage --done: {shown(repo, target)} exists: try again in a minute", EXIT_CONFLICT
            )
        warnings = [w for b in branches if (w := _unmerged(repo, cwd, b))]
        if pr:
            warnings.insert(
                0,
                f"a PR is recorded: {pr}; chantier does not read its state: check it on the "
                "forge, and close or merge it there if it is still open",
            )
        repo.check_publish([source, target, target / "delivery.md"])
        move_directory(repo, source, target)
        clear_mark(repo, target)
        trace = [f"Warning: {w}" for w in warnings]
        repo.store.write_text(
            repo.rel(target / "delivery.md"), no_pr.delivery_text(now(), words, pr, trace)
        )
        write_dashboard(repo, paths)
    return [
        f"archived {shown(repo, target)}: done with no PR, no batch",
        *(f"{no_pr.WARNING}{w}" for w in warnings),
    ]
