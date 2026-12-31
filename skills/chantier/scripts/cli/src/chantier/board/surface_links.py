"""The link of a thing of the surface, for the surface read and the surface watch, in one order:
the forge's page (a PR), else the Board's page, else the folder's path. A Board link never holds
a key."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from chantier.board import address
from chantier.board.crs import link_of


def base_of(entry: dict[str, Any]) -> str:
    """The recorded board's address for a client of this machine."""
    return address.loopback_base(str(entry["host"]), int(entry["port"]))


def all_projects(base: str) -> str:
    return f"{base}?p=*"


def batch_page(base: str, project: str, batch: str) -> str:
    return f"{base}?p={quote(project)}&v=batch&b={quote(batch)}"


def link(pr: str | None, base: str | None, project: str, batch: str | None, folder: str) -> str:
    """`pr` when it is a web address, else the Board's page of `batch`, else `folder`."""
    if found := link_of(pr):
        return found
    return batch_page(base, project, batch) if base and batch else folder
