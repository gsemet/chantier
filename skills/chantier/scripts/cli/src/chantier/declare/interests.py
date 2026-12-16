"""The parser of the `interests` command; the handler loads when it runs."""

from __future__ import annotations

import argparse

from chantier.commands.registry import NO_BATCH, Subparsers, add_command

HELP = (
    "what the CRs of this project wait for: the PRs or MRs of the batch that runs or is paused "
    "with open PRs, which the forge reader reads, and the issues the CRs' issue: lines name, which "
    "only an outside poller reads; --json is the poller's input"
)


def register(sub: Subparsers) -> None:
    """Declare `interests`."""
    options(add_command(sub, "interests", "chantier.forge.interests:show", HELP, NO_BATCH))


def options(s: argparse.ArgumentParser) -> None:
    """`interests`' options, on it and on `journal interests`."""
    s.add_argument("--kind", choices=("pr", "issue"), help="only this kind of interest")
    s.add_argument("--json", action="store_true", help="one JSON object, one line")
