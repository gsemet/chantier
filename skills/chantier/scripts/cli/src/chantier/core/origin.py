"""A repository's identity on the forge: its `origin` remote's URL, normalized, so the same
repository reached by https, by ssh or as `git@host:path` is one value (a profile tells the
surfaces of one machine apart by it). Also the `Remote:` line of a surface project's
`project.md`, which names that URL."""

from __future__ import annotations

import re
from pathlib import Path

from chantier.core.git import git

_URL = re.compile(r"^[a-z][a-z0-9+.-]*://(?:[^@/]*@)?([^/:]+)(?::\d+)?/(.*)$", re.I)
_SCP = re.compile(r"^(?:[^@/:\\]+@)?([^/:\\]{2,}):(?!//)(.*)$")
# the user info of every URL in a text, and the `user:password@host` written with no scheme
_URL_AUTH = re.compile(r"\b([a-z][a-z0-9+.-]*)://([^/?#]*)@", re.I)
_SCP_AUTH = re.compile(r"(?<![^\s\[\]()<>`'\"*])([\w.+-]*):[^\s/\\]*@(?=[\w.-])")


def normalize_origin(url: str | None) -> str | None:
    """`host/path` in lower-case host, with no scheme, user, port, `.git` or trailing `/`; None
    for an empty value. A local path is kept as it is, with `/`."""
    text = (url or "").strip()
    if not text:
        return None
    found = _URL.match(text) or _SCP.match(text)
    host, path = (found[1].lower(), found[2]) if found else ("", text.replace("\\", "/"))
    path = path.strip("/").removesuffix(".git").rstrip("/")
    return f"{host}/{path}" if host else path


def host_of(url: str) -> str | None:
    """The host of a URL or of a `host:path`; None for a local path."""
    text = url.strip()
    found = _URL.match(text) or _SCP.match(text)
    return found[1].lower() if found else None


def public_url(text: str) -> str:
    """A URL, or a line that holds some, with no credentials: an http(s) URL loses its user name
    and password, any other URL and a `user:password@host` their password."""

    def bare(found: re.Match[str]) -> str:
        scheme, auth = found[1], found[2]
        user = "" if scheme.lower() in ("http", "https") else auth.split(":", 1)[0]
        return f"{scheme}://{user}@" if user else f"{scheme}://"

    return _SCP_AUTH.sub(r"\1@", _URL_AUTH.sub(bare, text))


def has_credentials(url: str) -> bool:
    """Whether the URL holds what `public_url` takes away: it is neither written nor printed."""
    return public_url(url) != url


def remote_value(text: str) -> str | None:
    """What a `project.md` says on its first `Remote:` line, None with no such line."""
    found = re.search(r"^[^\w\n]*remote\b[ \t*_]*:?[ \t*_]*(\S.*?)[ \t]*$", text, re.I | re.M)
    return found[1] if found else None


def remote_url(value: str | None) -> str | None:
    """The URL of a `Remote:` line's value: a link's target (its parentheses balanced), else the
    first word; None for a value that holds no URL and no path."""
    if not value:
        return None
    if value.startswith("[") and (at := value.find("](")) >= 0:
        depth, start = 0, at + 2
        for i in range(start, len(value)):
            if value[i] == ")" and not depth:
                return value[start:i].strip("<>") or None
            depth += {"(": 1, ")": -1}.get(value[i], 0)
        return None
    word = value.split()[0].strip("<>`").rstrip(".,;")
    return word if any(c in word for c in "/:\\") else None


def origin_of_folder(folder: Path) -> str | None:
    """The normalized `origin` of the repository that holds `folder`; None with no such remote or
    no such folder. Nothing is fetched."""
    if not folder.is_dir():
        return None
    return normalize_origin(git("remote", "get-url", "origin", cwd=folder, check=False))
