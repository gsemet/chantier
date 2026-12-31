"""The session titles `brief` and `seat take` give, built in one place by the rule of
`references/topics/titles.md`."""

from __future__ import annotations

import socket

from chantier.board.projects import project_name
from chantier.core.batch import read_batch
from chantier.core.repo import Repo


def _upper_first(word: str) -> str:
    return word[:1].upper() + word[1:]


def _code(env: str | None) -> str:
    """The first label of the machine's name, its first 6 characters, first letter uppercase;
    `Remote` when `env` is."""
    machine = _upper_first(socket.gethostname().split(".", 1)[0][:6])
    return "Remote" if env == "Remote" else machine


def session_title(repo: Repo, icon: str, subject: str, env: str | None = None) -> str:
    """The code, the icon, the project, ` · <subject>`."""
    return f"[{_code(env)}] {icon} {_upper_first(project_name(repo))} · {subject}"


def surface_title() -> str:
    """The Chief of Staff's: the surface's every project, never a batch."""
    return f"[{_code(None)}] 💬 All projects · CoS"


def _of_batch(batch: str) -> str:
    return f" (Batch {batch.removeprefix('batch-')})"


def chief_title(repo: Repo, env: str | None = None) -> str:
    """The Site Manager's: it names the open or paused batch only when it steers it (direct)."""
    steered = (b for b in repo.batch_ids() if read_batch(repo, b).steering == "direct")
    batch = next(steered, None)
    return session_title(repo, "💬", "SM" + (_of_batch(batch) if batch else ""), env)


def foreman_title(repo: Repo, batch: str) -> str:
    return session_title(repo, "⚙️", "Foreman" + _of_batch(batch))
