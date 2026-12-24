"""The remote of `init` in a planning surface, and its two reads of the network: `git ls-remote`
on the project's remote and the forge tool's login status. Nothing here writes."""

from __future__ import annotations

import contextlib
import os
import re
import shutil
import subprocess
from pathlib import Path

from chantier.core.errors import EXIT_USAGE, ChantierError
from chantier.core.files import read_text
from chantier.core.git import git
from chantier.core.origin import (
    has_credentials,
    host_of,
    normalize_origin,
    remote_url,
    remote_value,
)
from chantier.core.repo import Repo

TIMEOUT_S = 20  # `git ls-remote` and the forge tool's login status
SHOWN_CHARS = 300


def project_text(path: Path) -> str:
    return read_text(path) if path.is_file() else ""  # direct: the project's folder


def clone_origin(clone: Path) -> str | None:
    """The clone's `origin`; None with no clone (git would answer for the surface above an empty
    folder)."""
    if not (clone / ".git").exists():
        return None
    return git("remote", "get-url", "origin", cwd=clone, check=False) or None


def repository(url: str | None, fallback: str) -> str:
    """The repository's name in the remote, else `fallback`."""
    name = (normalize_origin(url) or "").rsplit("/", 1)[-1]
    return fallback if name in ("", ".", "..") else name


def _named_remote(folder: Path) -> str:
    return remote_url(remote_value(project_text(folder / "project.md"))) or ""


def _clone_ahead(repo: Repo) -> Path:
    """The clone `checkout.yml` names, or, with no such file, the one it will name: `.repo`, else
    the folder beside the surface named as `project.md`'s repository, else as the project."""
    folder = repo.project_folder
    if (folder / "checkout.yml").is_file():
        return repo.clone
    if (folder / ".repo" / ".git").exists():
        return folder / ".repo"
    return repo.surface_root.parent / repository(_named_remote(folder), folder.name)


def find_remote(repo: Repo, asked: str | None) -> tuple[str | None, Path | None]:
    """(`--remote`, else the clone's `origin`, else `project.md`'s; the clone when the URL is its
    `origin`). A URL that cannot be written to `project.md` is refused, and never printed."""
    read = None
    if asked is not None:
        url, where = asked.strip(), "--remote"
    elif url := clone_origin(clone := _clone_ahead(repo)) or "":
        where, read = "the clone's origin", clone
    else:
        url, where = _named_remote(repo.project_folder), "project.md's Remote: line"
        if not url:
            return None, None
    if not url or url.startswith("-") or any(c < " " for c in url):
        raise ChantierError(
            f"init: {where} holds no repository URL or path: nothing written", EXIT_USAGE
        )
    if has_credentials(url):
        raise ChantierError(
            f"init: the remote's URL ({where}) holds a user name or a password, which project.md "
            "would publish: nothing written; run init with --remote <url> without them",
            EXIT_USAGE,
        )
    local = Path(url).expanduser()
    if host_of(url) is None and "://" not in url and local.is_dir():
        url = local.resolve().as_posix()  # read from any folder, as by the printed clone
    return url, read


def _git_env() -> dict[str, str]:
    """git's environment for a read that never prompts."""
    env = {
        **os.environ,
        "GIT_PAGER": "cat",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_ASKPASS": "",
        "SSH_ASKPASS_REQUIRE": "never",
        "GCM_INTERACTIVE": "never",
    }
    own = env.get("GIT_SSH_COMMAND") or env.get("GIT_SSH")
    if not (own or git("config", "--get", "core.sshCommand", check=False)):
        env["GIT_SSH_COMMAND"] = "ssh -oBatchMode=yes"
    return env


def _one_line(text: str) -> str:
    return re.sub(r"://[^/\s'\"]*@", "://", " ".join(text.split()))[:SHOWN_CHARS]


def remote_head(url: str) -> tuple[str | None, str | None]:
    """(the default branch, why the remote was not read), from one bounded `git ls-remote`; both
    None for a repository with no commit."""
    proc = subprocess.Popen(
        ["git", "-c", "credential.interactive=false", "ls-remote", "--symref", "--", url, "HEAD"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=_git_env(),
        start_new_session=True,  # no terminal for ssh to ask on
    )
    try:
        out, err = proc.communicate(timeout=TIMEOUT_S)
    except subprocess.TimeoutExpired:
        from chantier.board.griller_host import end_tree  # noqa: PLC0415 - a hang only

        end_tree(proc)  # git's helper holds the pipes too
        with contextlib.suppress(subprocess.TimeoutExpired):
            proc.communicate(timeout=5)
        return None, f"no answer in {TIMEOUT_S} s"
    if proc.returncode != 0:
        return None, _one_line(err) or f"git ls-remote exit {proc.returncode}"
    found = re.search(r"^ref: refs/heads/(\S+)\tHEAD$", out, re.M)
    return (found[1] if found else None), None


def forge_status(tool: str, host: str) -> str | None:
    """None when the forge tool is logged in on the host, else `absent` or `logged out`."""
    exe = shutil.which(tool)
    if exe is None:
        return "absent"
    try:
        p = subprocess.run(
            [exe, "auth", "status", "--hostname", host],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=False,
            timeout=TIMEOUT_S,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "logged out"
    return None if p.returncode == 0 else "logged out"
