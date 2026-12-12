"""The last line of a role's start brief (`chantier brief`): the `next` form the role runs, whole,
then how to read help topics, several in one call."""

from __future__ import annotations

HELP_CLOSING = "`help <topic>...`: several in one call."
# The `next` form each role runs, whole; a role with none (a worker, a QA driver) is not told
# of `next`.
NEXT_FORMS = {
    "cr-driver": "next <cr> --lease <n>",
    "study-driver": "next <cr> --lease <n>",
    "pruning-driver": "next <cr> --lease <n>",
    "release-driver": "next <cr> --lease <n>",
    "stack-driver": "next stack --lease <n>",
    "foreman": "next --epoch <n>",
    "chief-of-staff": "next",
    "griller": "next",
}


def closing(role: str) -> str:
    """The brief's last line: the role's `next` form, then how to read topics."""
    form = NEXT_FORMS.get(role)
    return f"`$CHANTIER {form}` says what is due; {HELP_CLOSING}" if form else HELP_CLOSING
