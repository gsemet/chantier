"""The main checkout's lag behind its remote's default branch, as `status` and `order merged`'s
`next:` line state it (`help main-checkout`). Reads only: no fetch, no network, no write."""

from __future__ import annotations

from chantier.core.errors import ChantierError
from chantier.core.git import default_branch, git
from chantier.core.records import BatchRecord, BatchSettings
from chantier.core.repo import Repo

LINE = "main checkout: {n} behind {ref} (as of the last fetch)"


def main_checkout_lag(repo: Repo, d: BatchRecord) -> tuple[int, str] | None:
    """How many commits the main checkout (the project's clone in external mode, else the
    repository) is behind the batch's `<remote>/<default>` tracking ref (as `open` recorded them,
    the default branch else the remote's HEAD), and that ref's name; None when it is level, or
    when the folder, the remote, the branch or git cannot be read."""
    try:
        checkout = repo.clone if repo.external else repo.root
        opened = d.settings or BatchSettings()
        remote = opened.remote or repo.config.get("remote")
        if not remote or not checkout.is_dir():
            return None
        branch = (
            opened.default_branch
            or repo.config.get("default_branch")
            or default_branch(checkout, remote)
        )
        if not branch:
            return None
        ref = f"{remote}/{branch}"
        if not git(
            "rev-parse", "--verify", "--quiet", f"refs/remotes/{ref}", cwd=checkout, check=False
        ):
            return None
        count = git("rev-list", "--count", f"HEAD..{ref}", cwd=checkout, check=False)
    except (ChantierError, OSError):
        return None
    n = int(count) if count.isdigit() else 0
    return (n, ref) if n > 0 else None


def main_checkout_line(repo: Repo, d: BatchRecord) -> list[str]:
    """`main checkout: <n> behind <remote>/<default> (as of the last fetch)`, or nothing."""
    lag = main_checkout_lag(repo, d)
    return [LINE.format(n=lag[0], ref=lag[1])] if lag else []
