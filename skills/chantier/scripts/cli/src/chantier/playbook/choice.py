"""The one choice of a model from a role's list: the first entry the starting session can start,
the ones after it and the ones it cannot, and how they read. `brief`, `playbook` and the board's
Griller all choose here. Only on T3 Code can the session say what is offered (`--offered`); without
that, every entry is available and a host's refusal is what moves a start along the list."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.playbook.models import HOST_NAMES, OPEN_MODEL_HOSTS

NOT_TOLD = "offered: not told (pass --offered <provider>/<model>)"
NONE_MODEL = (
    'role "{role}": none of its models is available: {entries}; add one under '
    "hosts.t3code.roles.{role}.model, or set model: inherit there to run the parent's model"
)
NONE_ESCALATION = "escalation: none of its models is available: {entries}"
NONE_WORD = "(none available)"


@dataclass(frozen=True)
class Offered:
    """What the starting session sees: the `(provider, model)` pairs of its enabled providers and
    its own provider instance."""

    pairs: tuple[tuple[str, str], ...]
    provider: str | None = None


@dataclass(frozen=True)
class Choice:
    chosen: dict[str, Any] | None
    following: list[dict[str, Any]]  # the available entries after the chosen one, in order
    skipped: list[str]  # the entries not offered, as written


def read_offered(host: str, offered: Sequence[str] | None, provider: str | None) -> Offered | None:
    """`--offered` and `--provider` as given, None when no pair was told. Refused on a host whose
    sessions cannot say what they offer."""
    if not offered and not provider:
        return None
    if host not in OPEN_MODEL_HOSTS:
        raise ChantierError(
            f"--offered and --provider are for T3 Code only: this host is {HOST_NAMES[host]}",
            EXIT_PRECONDITION,
        )
    pairs: list[tuple[str, str]] = []
    for text in offered or []:
        name, _, model = text.partition("/")
        if not name or not model:
            raise ChantierError(f'--offered "{text}" is not <provider>/<model>', EXIT_PRECONDITION)
        pairs.append((name, model))
    return Offered(tuple(pairs), provider) if pairs else None


def _version(model: str) -> str:
    """A model identifier with the `.` and `-` of its version read as one."""
    return re.sub(r"(?<=\d)[.-](?=\d)", ".", model)


def same_as(written: str) -> tuple[str, str]:
    """An entry as the choice tells it apart: its provider, if it names one, and its model."""
    provider, _, model = written.rpartition("/")
    return provider, _version(model)


def matches(written: str, pair: tuple[str, str]) -> bool:
    """Whether a written entry can start on the offered `(provider, model)` pair."""
    wanted, slash, model = written.rpartition("/")
    name, held = pair
    return (not slash or name == wanted) and _version(held) == _version(model)


def _pair(written: str, offered: Offered) -> tuple[str, str] | None:
    """The offered pair a written entry starts on: on the session's own provider when it offers
    the model, else the first one that does."""
    found = [pair for pair in offered.pairs if matches(written, pair)]
    own = next((pair for pair in found if pair[0] == offered.provider), None)
    return own or (found[0] if found else None)


def choose(entries: Sequence[dict[str, Any]], offered: Offered | None = None) -> Choice:
    """The choice from a role's list. An offered entry reads in its provider's own spelling;
    `inherit` is always available."""
    available: list[dict[str, Any]] = []
    skipped: list[str] = []
    for entry in entries:
        if offered is None or entry["id"] == "inherit":
            available.append(entry)
        elif pair := _pair(entry["id"], offered):
            text = "/".join(pair)
            available.append({**entry, "id": text, "name": text, "start": text})
        else:
            skipped.append(entry["id"])
    return Choice(available[0] if available else None, available[1:], skipped)


def entry_text(entry: dict[str, Any]) -> str:
    """One model as printed: its start value, with its identifier and name when they say more (and
    the `newest-` alias the user wrote, when it did), and `(generic)` when a start on it is a
    generic agent."""
    start, ident, name = entry["start"], entry["id"], entry["name"]
    alias = entry.get("alias")
    if start == ident == name:
        text = f"{start} ({alias})" if alias else start
    else:
        text = f"{start} ({alias + ': ' if alias else ''}{ident}, {name})"
    return f"{text} (generic)" if entry.get("mode") == "generic" else text


def choice_text(choice: Choice) -> str:
    """The chosen model, then `next=` and `skipped=`."""
    parts = [entry_text(choice.chosen) if choice.chosen else NONE_WORD]
    if choice.following:
        parts.append("next=" + ", ".join(entry_text(e) for e in choice.following))
    if choice.skipped:
        parts.append("skipped=" + ", ".join(f"{s} (not offered)" for s in choice.skipped))
    return " ".join(parts)


def none_model(role: str, choice: Choice) -> str:
    return NONE_MODEL.format(role=role, entries=", ".join(choice.skipped))


def none_escalation(choice: Choice) -> str:
    return NONE_ESCALATION.format(entries=", ".join(choice.skipped))
