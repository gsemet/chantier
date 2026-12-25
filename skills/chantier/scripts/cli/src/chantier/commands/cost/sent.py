"""What a Driver's machine reads of its own T3 Code thread, to send the Chantier Board figures:
the thread it runs in and the agents it started, found as `t3rows.py` finds them on the main
machine. T3 Code's store is opened read-only and nothing is written. Only ids, types, model names
and numbers are kept: no message, path, title or prompt. A read that fails never fails the
command: its cause is sent instead."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from chantier.commands.cost.t3rows import MAX_DEPTH, T3_TASK, causes, claude_paths
from chantier.core.errors import ChantierError
from chantier.core.observation import Call, Figures, SentAgent
from chantier.costs.sessions import tail_context
from chantier.costs.t3code import T3Store, open_store
from chantier.costs.transcript_errors import subagent_meta
from chantier.costs.transcripts import calls_of

TOO_LARGE = 2_000_000  # bytes of figures in one request, well under its 4 MiB frame
DRIVER, WORKER = "a Driver's thread", "a worker's thread"


def _cause(e: Exception) -> str:
    """Why a part was not read, with no path or id."""
    if isinstance(e, ChantierError):
        return e.public or "cannot be read"
    return f"cannot be read ({type(e).__name__})"


@dataclass
class _Walk:
    """The figures read so far, from the Driver's thread down to the tasks it started."""

    root: Path
    models: list[str] = field(default_factory=list[str])
    agents: list[SentAgent] = field(default_factory=list[SentAgent])
    seen: set[str] = field(default_factory=set[str])
    priced: set[Path] = field(default_factory=set[Path])  # a transcript is read once

    def transcript(self, path: Path, agent: str, parent: str, kind: str) -> bool:
        """The calls of one transcript as `agent`'s; False when it has none."""
        calls, compactions = calls_of(path)
        sent: list[Call] = []
        for c in calls:
            if c["model"] not in self.models:
                self.models.append(c["model"])
            when = c["when"].timestamp() if c["when"] else None
            i, t = self.models.index(c["model"]), c["tokens"]
            sent.append((i, when, t[0], t[1], t[2], t[3], t[4], c["woke"]))
        if sent:
            self.agents.append(
                SentAgent(
                    agent=agent[:200],
                    parent=parent[:200],
                    type=kind[:200],
                    compactions=compactions,
                    calls=sent,
                )
            )
        return bool(sent)

    def unread(self, agent: str, parent: str, lines: list[str]) -> None:
        if lines:
            self.agents.append(
                SentAgent(agent=agent[:200], parent=parent[:200], type=T3_TASK, unread=lines)
            )

    def thread(  # noqa: PLR0913 - the store, then the thread and what it is
        self, store: T3Store, ident: str, agent: str, *, parent: str, whose: str, depth: int
    ) -> None:
        if agent in self.seen or depth > MAX_DEPTH:
            return
        self.seen.add(agent)
        paths, un = claude_paths(store, self.root, ident, whose)
        lines = causes(un).split("; ") if un else []
        found = False
        for path in [p for p in paths if p not in self.priced]:
            self.priced.add(path)
            try:
                found = self.transcript(path, agent, parent, T3_TASK) or found
                for f in sorted((path.with_suffix("") / "subagents").glob("agent-*.jsonl")):
                    meta = subagent_meta(f)
                    self.transcript(
                        f,
                        f.stem.removeprefix("agent-"),
                        str(meta.get("parentAgentId") or agent),
                        str(meta.get("agentType", "?")),
                    )
            except (ChantierError, OSError, ValueError) as e:
                lines.append(f"{whose}: {_cause(e)}")
        # the thread has a row of its own even with no call: a Driver is never left out
        if not found and not lines:
            self.agents.append(SentAgent(agent=agent[:200], parent=parent[:200], type=T3_TASK))
        self.unread(agent, parent, lines)
        for child in store.children(store.thread_of(ident) or ident):
            self.thread(
                store, child.thread, child.agent, parent=agent, whose=WORKER, depth=depth + 1
            )


def read(root: Path, thread: str) -> Figures:
    """The figures of the T3 thread `thread` and of the agents it started."""
    walk = _Walk(root)
    try:
        with open_store() as store:
            ident = store.thread_of(thread) or thread
            task = store.task(ident)  # the id `agents set` records, when this store has it
            walk.thread(
                store, thread, task.agent if task else ident, parent="", whose=DRIVER, depth=0
            )
    except Exception as e:  # whatever it is, the command goes on and the cause is sent
        walk.unread(thread, "", [f"{DRIVER}: {_cause(e)}"])
    figures = Figures(thread=thread[:200], models=walk.models, agents=walk.agents)
    if len(json.dumps(figures.model_dump(mode="json"))) <= TOO_LARGE:
        return figures
    why = f"{DRIVER}: its figures are too large to send"
    return Figures(thread=thread[:200], agents=[SentAgent(agent=thread[:200], unread=[why])])


def context_size(root: Path, thread: str) -> int | None:
    """The prompt size of the thread's last call, as `context_size.py` measures an agent; None
    when it cannot be read."""
    try:
        with open_store() as store:
            paths, _ = claude_paths(store, root, thread, DRIVER)
        for path in reversed(paths):
            if (found := tail_context(path)) is not None:
                return found
    except Exception:  # not measured, never a failed command
        return None
    return None
