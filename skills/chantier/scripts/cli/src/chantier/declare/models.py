"""The parser of the `models` command; the handler loads when it runs."""

from __future__ import annotations

from chantier.commands.registry import NO_BATCH, Subparsers, add_command
from chantier.plugin_files import HOSTS

USAGE = (
    "chantier models [<role>] [--host <host>]\n"
    "chantier models set <role> <model> [<model> ...] --host <host> [--escalation] [--surface]\n"
    "chantier models set <role> --reset --host <host> [--escalation] [--surface]"
)


def register(sub: Subparsers) -> None:
    """Declare this module's commands."""
    s = add_command(
        sub,
        "models",
        "chantier.commands.models:models",
        "each role's model lists and the layer that set them; `set` sets the user's configuration "
        "(one role's whole list on one host), run on the user's word only",
        NO_BATCH,
    )
    s.usage = USAGE
    s.add_argument(
        "words",
        nargs="*",
        metavar="[set] <role> [<model> ...]",
        help="a role to read, or `set <role>` then its models in order",
    )
    s.add_argument(
        "--host",
        choices=list(HOSTS),
        help="the host (default for a read: the detected one, else every host); required by set",
    )
    s.add_argument(
        "--escalation",
        action="store_true",
        help="set: the role's escalation list instead of its model list",
    )
    s.add_argument(
        "--reset",
        action="store_true",
        help="set: remove the key from the file, so the weaker layers apply again",
    )
    s.add_argument(
        "--surface",
        action="store_true",
        help="set: the planning surface root's chantier.yaml, for all its projects",
    )
