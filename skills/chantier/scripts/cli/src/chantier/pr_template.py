"""The project's own PR or MR template, for the `template:` line of a CR's Driver."""

from __future__ import annotations

from pathlib import Path

from chantier.core.repo import Repo


def _named(folder: Path, *names: str) -> Path | None:
    """The entry `names` leads to under `folder`, each name compared without regard to case."""
    for name in names:
        try:
            found = sorted(p for p in folder.iterdir() if p.name.casefold() == name.casefold())
        except OSError:  # no such folder, or a file
            return None
        if not found:
            return None
        folder = found[0]
    return folder


def _templates(folder: Path | None) -> Path | None:
    """A folder of templates: its one Markdown file, itself when it holds several."""
    if folder is None or not folder.is_dir():
        return None
    found = [p for p in folder.iterdir() if p.suffix.casefold() == ".md" and p.is_file()]
    return (found[0] if len(found) == 1 else folder) if found else None


def project_pr_template(repo: Repo) -> Path | None:
    """The project's own PR or MR template, among the files a forge reads as one, in the code
    repository (with an external planning surface, the clone); None when there is none."""
    for at in ((".github",), (), ("docs",)):
        found = _named(repo.root, *at, "pull_request_template.md")
        if found is not None and found.is_file():
            return found
    if folder := _templates(_named(repo.root, ".github", "PULL_REQUEST_TEMPLATE")):
        return folder
    gitlab = (".gitlab", "merge_request_templates")
    default = _named(repo.root, *gitlab, "Default.md")
    if default is not None and default.is_file():
        return default
    return _templates(_named(repo.root, *gitlab))
