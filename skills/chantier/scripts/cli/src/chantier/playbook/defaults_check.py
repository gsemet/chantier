"""What the shipped defaults must set: the limits, the `events` waits, the `issues` settings and
`surface.reservation`."""

from __future__ import annotations

from chantier.playbook import events_check, issues_check, limits_check, surface_check
from chantier.playbook.yaml_subset import Node


def lacking(tree: Node) -> list[str]:
    """One line per key every release sets and the shipped defaults lack."""
    return [
        *limits_check.missing_limits(tree),
        *events_check.missing(tree),
        *issues_check.missing(tree),
        *surface_check.missing(tree),
    ]
