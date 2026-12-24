"""The session titles `brief` and `seat take` give, built in one place by the rule of
`references/topics/titles.md`."""

from __future__ import annotations

import socket

from chantier.board.projects import project_name
from chantier.core.batch import read_batch
from chantier.core.repo import Repo


def _upper_first(word: str) -> str:
    return word[:1].upper() + word[1:]


def session_title(repo: Repo, icon: str, subject: str, env: str | None = None) -> str:
    """The code (the first label of the machine's name, its first 6 characters, first letter
    uppercase; `Remote` when `env` is), the icon, the project, ` · <subject>`."""
    machine = _upper_first(socket.gethostname().split(".", 1)[0][:6])
    code = "Remote" if env == "Remote" else machine
    return f"[{code}] {icon} {_upper_first(project_name(repo))} · {subject}"


def _of_batch(batch: str) -> str:
    return f" (Batch {batch.removeprefix('batch-')})"


def chief_title(repo: Repo, env: str | None = None) -> str:
    """The Chief of Staff's: it names the open or paused batch only when it steers it (direct)."""
    steered = (b for b in repo.batch_ids() if read_batch(repo, b).steering == "direct")
    batch = next(steered, None)
    return session_title(repo, "💬", "CoS" + (_of_batch(batch) if batch else ""), env)


def foreman_title(repo: Repo, batch: str) -> str:
    return session_title(repo, "⚙️", "Foreman" + _of_batch(batch))
