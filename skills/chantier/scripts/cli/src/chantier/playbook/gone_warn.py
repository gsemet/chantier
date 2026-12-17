"""The warning for each entry of a gone role (`gone.py`) in a user's configuration file."""

from __future__ import annotations

from chantier.core.repo import Repo
from chantier.playbook import config
from chantier.playbook.gone import GONE_TEXT, drop_gone
from chantier.playbook.layers import display, places


def gone_warnings(repo: Repo, roles_by_host: dict[str, list[str]]) -> list[str]:
    """One warning for each entry of a role the plugin no longer has, in any user file present:
    `config warning: <file>:<line>: role "<old>" is gone, ignored: set its models under "<new>"`.
    The files are read again for it (the layers hold them without those entries); a file that
    cannot be read says its problem elsewhere."""
    out: list[str] = []
    for _, folder in places(repo):
        for name in config.FILES:
            path = folder / name
            tree = config.read_tree(path, "")[0] if path.is_file() else None
            if tree is None:
                continue
            shown = display(repo, path)
            for line, role, now in sorted(drop_gone(tree, roles_by_host)):
                out.append(
                    f"config warning: {shown}:{line}: " + GONE_TEXT.format(role=role, now=now)
                )
    return out
