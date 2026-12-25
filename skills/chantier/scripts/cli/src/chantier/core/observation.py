"""What a machine that holds a CR tells the Board with a command: the name it logged in under and
what git says of the CR's worktree there. The server hands it to the command's process on stdin,
never the command line; this module keeps it for the one command that runs. What the command
gives back beside its output (the brief's text, the CR's files) is a marked line of that output,
which the server takes out."""

from __future__ import annotations

import io
import json
import os
import sys
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

ENVELOPE = "CHANTIER_ENVELOPE"  # set by the server alone: stdin is then the envelope
PORCELAIN_MAX = 200
GIVEN = "\x1echantier-given "  # starts a line of the output that the server takes out


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class Tip(_Model):
    """A branch tip below the CR's head, and how many commits the head is ahead of it."""

    ref: str
    sha: str
    distance: int


class Observation(_Model):
    """A CR's worktree as its machine sees it: the head, the branch, `git status --porcelain`
    (cut at `PORCELAIN_MAX`; `changed` counts them all), the round's fingerprint, the branch's
    remote-tracking head (empty: never pushed) and the tips below the head."""

    cr: str
    head: str
    branch: str = ""
    porcelain: list[str] = Field(default=[], max_length=PORCELAIN_MAX)
    changed: int = 0
    wt_state: str = ""
    pushed: str = ""
    tips: list[Tip] = Field(default=[])


# one call of a sent agent: the model (its place in `Figures.models`), the time (epoch seconds, None
# when the record has none), the tokens (input, 5-min write, 1-h write, cache read, output) and
# whether it woke the agent
Call = tuple[int, float | None, int, int, int, int, int, bool]


class SentAgent(_Model):
    """One transcript of an agent, as figures: ids, a type and numbers, never a text of it."""

    agent: str = Field(max_length=200)
    parent: str = Field(default="", max_length=200)  # empty: the sending thread's own
    type: str = Field(default="", max_length=200)
    compactions: int = 0
    calls: list[Call] = []
    unread: list[str] = []  # `<whose thread>: <cause>`, with no path or id


class Figures(_Model):
    """The spend of a Driver's thread and of the agents it started, read on its machine."""

    thread: str = Field(min_length=1, max_length=200)
    models: list[str] = []
    agents: list[SentAgent] = []


class Caller(_Model):
    """The machine a command comes from, when it logged in under a name."""

    environment: str = Field(min_length=1, max_length=64)
    observation: Observation | None = None
    files: dict[str, str] = {}  # the CR's files carried with the command: base64, by place
    at: str = ""  # the machine's UTC time, to compare the clocks: no record or lease uses it
    spend: Figures | None = None  # with `round`, `gate` (its end), `ship` and `handback`
    context: int | None = None  # the Driver's context, in tokens, with a `context:` command


_caller: Caller | None = None
_cr: str | None = None


def envelope(caller: Caller, stdin: str | None) -> str:
    """The stdin of the server's child for a command of a named machine."""
    return json.dumps({"caller": caller.model_dump(mode="json"), "stdin": stdin or ""})


def receive(cr: str | None) -> None:
    """Start a command on `cr` (None: it names none): take the caller from the envelope on stdin,
    when the server made one; stdin is then what the client sent."""
    global _caller, _cr  # noqa: PLW0603 - one command's state
    _caller, _cr = None, cr
    if os.environ.pop(ENVELOPE, None) is None:  # popped: no process the command starts has it
        return
    data: dict[str, Any] = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    _caller = Caller.model_validate(data["caller"])
    inner = str(data.get("stdin") or "").encode("utf-8")
    sys.stdin = io.TextIOWrapper(io.BytesIO(inner), encoding="utf-8")


def give(name: str, value: object) -> None:
    """Give the caller a named value beside the command's output."""
    if _caller is not None:
        sys.stdout.write(f"{GIVEN}{json.dumps({name: value})}\n")


def environment() -> str | None:
    """The name of the machine the command comes from; None for the main machine."""
    return None if _caller is None else _caller.environment


def carried() -> dict[str, str]:
    """The CR's files this command's caller sent with it."""
    return {} if _caller is None else _caller.files


def figures() -> Figures | None:
    """The spend this command's caller sent with it."""
    return None if _caller is None else _caller.spend


def sent_context() -> int | None:
    return None if _caller is None else _caller.context


def command_cr() -> str | None:
    return _cr


def told(cr: str) -> Observation | None:
    """What this command's caller says of `cr`'s worktree."""
    found = None if _caller is None else _caller.observation
    return found if found is not None and found.cr == cr else None
