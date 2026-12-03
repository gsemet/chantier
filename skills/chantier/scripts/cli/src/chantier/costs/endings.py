"""The states of a batch's Claude transcripts, split for `close`: the agents the batch holds and
every other transcript."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass, field
from pathlib import Path

from chantier.costs.sessions import transcript_state
from chantier.costs.transcripts import transcript_path

NOT_FOUND = "no transcript found"  # a held agent with no file under any steering session
# `transcript_state`'s reasons (and `NOT_FOUND`) as a published record words them; any other
# reason is an error's own text, which may name a path
_PUBLIC = {
    NOT_FOUND: "not found",
    "the file is missing": "the file is missing",
    "its last line is not complete JSON": "its last line is not complete JSON",
    "it holds no user or assistant record": "it holds no user or assistant record",
}
# the reasons that leave the agent's calls out of every total, with no pricing error
_ABSENT = (NOT_FOUND, "the file is missing", "it holds no user or assistant record")


@dataclass(frozen=True)
class Ending:
    """One Claude transcript's state: `label` (`transcript <session>` plus ` agent-<id>` for a
    subagent), `name` as `close --stopped` takes it (the subagent's file stem, the session id of a
    main transcript, the recorded id of a held agent with no file), the file's `path`, and a
    `state`: `ended`, `running` (with its `cause`) or `unreadable` (with its reason in `cause`).
    A held agent's file also holds `agent` (its recorded id) and `unit` (the CR or order that
    holds it); `foreman` marks the current Foreman's main transcript."""

    label: str
    name: str
    path: Path
    state: str
    cause: str = ""
    missing: bool = False  # a held agent whose file is nowhere: no path to print
    agent: str = ""
    unit: str = ""
    foreman: bool = False
    # a running file one `--stopped` name passes only since it covers every file of an agent:
    # any but the first of that name, which alone it passed before
    widened: bool = field(default=False, compare=False)

    @property
    def hides_path(self) -> bool:
        """Declaring it keeps no path in the record: a close that was not possible while
        `--stopped` took only one running transcript for each name."""
        return self.state == "unreadable" or self.widened

    @property
    def key(self) -> str:
        """The agent the file belongs to: a held agent's files share it."""
        return self.agent or self.name

    def answers_to(self, name: str) -> bool:
        """Whether `close --stopped <name>` names this transcript: its name, with or without
        `agent-`; a held id with no file takes both spellings."""
        spellings = {self.name, self.name.removeprefix("agent-")}
        if self.missing:
            spellings.add(f"agent-{self.name}")
        return name in spellings

    def text(self) -> str:
        """The cause line `close` prints for a transcript that runs or cannot be read."""
        verb = "still runs" if self.state == "running" else "cannot be read"
        where = "" if self.missing else f" ({self.path})"
        return f"{self.label} {verb}: {self.cause}{where}"

    def public_cause(self) -> str:
        """Why an unreadable one cannot be read, with no path, id or error text."""
        why = _PUBLIC.get(self.cause, "it cannot be opened or decoded")
        return f"its transcript cannot be read: {why}"

    @property
    def absent(self) -> bool:
        """Unreadable in a way that leaves its calls out of the cost with no pricing error."""
        return self.state == "unreadable" and self.cause in _ABSENT


def _key(stem: str, ids: Collection[str]) -> str | None:
    """The recorded id a subagent file stem stands for (the stem or without its `agent-`)."""
    return next((k for k in (stem, stem.removeprefix("agent-")) if k in ids), None)


def _missing(agent: str, unit: str) -> Ending:
    """A held id with no transcript file anywhere: it cannot be read."""
    label = f"transcript of {agent} ({unit})"
    return Ending(
        label, agent, Path(), "unreadable", NOT_FOUND, missing=True, agent=agent, unit=unit
    )


def transcript_endings(
    root: Path,
    sessions: list[str],
    own: list[str] | None = None,
    held: dict[str, str] | None = None,
    record_only: set[str] | None = None,
) -> tuple[list[Ending], list[Ending]]:
    """Claude: (the held agents' states, the other transcripts' states), each read once (see
    `transcript_state`). Held: the current Foreman's main transcript (the last session) and each
    `subagents/agent-<id>.jsonl` whose stem is, or minus its `agent-` prefix is, a key of `held`
    (a recorded id -> the label that names its owner, a CR or an order: the same two spellings
    `close --stopped` takes); a held id with no file under any session is `unreadable` ("no
    transcript found"). Other: every other subagent file, and the main transcript of each earlier
    session (a replaced Foreman). `record_only` (recorded ids): a recorded stack agent, a record
    cause alone, its transcript is not read. `own`: the sessions that ask (a direct batch's Chief
    of Staff): their main file is skipped, their subagents are read."""
    own, held, record_only = own or [], held or {}, record_only or set()
    mine: list[Ending] = []
    others: list[Ending] = []
    seen: set[str] = set()
    for i, session in enumerate(sessions):
        main = transcript_path(root, session)
        if session not in own:
            current = i == len(sessions) - 1
            label = f"transcript {session}"
            ending = Ending(label, session, main, *transcript_state(main), foreman=current)
            (mine if current else others).append(ending)
        for f in sorted((main.with_suffix("") / "subagents").glob("agent-*.jsonl")):
            if _key(f.stem, record_only):
                continue
            found = _key(f.stem, held)
            if found:
                seen.add(found)
            ending = Ending(
                f"transcript {session} {f.stem}",
                f.stem,
                f,
                *transcript_state(f),
                agent=found or "",
                unit=held[found] if found else "",
            )
            (mine if found else others).append(ending)
    mine += [_missing(agent, owner) for agent, owner in held.items() if agent not in seen]
    return mine, others
