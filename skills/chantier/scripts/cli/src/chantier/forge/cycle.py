"""The forge reader's cycle: for every project of the surface that the interest registry holds a PR
for,
one forge read through the connector of its forge, the providers judging what it shows, and the
events appended to the project's journal. For a project that listens to issues, it reads the
labelled issues too, every `issues.every` (`issue_comments.py`). It runs no git command but the
read of a listening project's `origin` URL, records nothing in a batch, messages no agent and
writes nothing but the journals, the `read_at` of `issues.json` and the `forge` entry of
`board.json`.

`connectors.read` is the one seam: tests replace it."""

from __future__ import annotations

import contextlib
import re
from pathlib import Path
from typing import Any

from chantier import __version__, connectors, plugin_files
from chantier.board.projects import project_name
from chantier.connectors.base import OPTIONAL_FACTS
from chantier.core import clock
from chantier.core.errors import ChantierError
from chantier.core.repo import Repo, surface_projects
from chantier.forge import (
    batch_prs,
    interests,
    issue_comments,
    journal,
    listening,
    state,
    waits,
)
from chantier.forge import times as forge_times


class ForgeReader:
    """What the Chantier Board does as the forge reader, the forge reader lock held (`loop.py`; no
    other process
    takes that lock, a watcher included): its cycle and its `forge` entry. An entry that cannot be
    written is written again at the next cycle; the lock is kept."""

    def __init__(self, repo: Repo, version: str = __version__) -> None:
        self.repo = repo
        self.git_dir: Path = repo.git_dir
        self.record = state.forge_record(version)
        self.last: float | None = None  # the monotonic time of the last cycle
        self._repos: dict[str, Repo] = {}
        self._issues_at: dict[str, float] = {}  # the last read of each listening project's issues
        self.publish()

    def publish(self) -> None:
        """Write the `forge` entry; a failed write is left to the next cycle."""
        with contextlib.suppress(OSError):
            state.write_forge(self.git_dir, self.record)

    def set_idle(self, idle: bool) -> None:
        """No client observes (`idle`): the entry says so once, and the next cycle comes at once
        when one does."""
        if idle and not self.record.get("idle"):
            self.record["idle"] = True
            self.last = None
            self.publish()

    def due(self, now: float) -> bool:
        return self.last is None or now - self.last >= forge_times.cycle_s()

    def projects(self) -> list[Repo]:
        """Every project of the surface, read again at each cycle (a project is built once: it
        costs two git calls); the one project of a repository."""
        if not self.repo.external:
            return [self.repo]
        root = self.repo.surface_root
        found = {}
        for name in surface_projects(root):
            if name not in self._repos:
                self._repos[name] = Repo._external(root, str(root / "projects" / name))
            found[name] = self._repos[name]
        return list(found.values())

    def cycle(self, now: float) -> None:
        """One cycle: each project in turn. A failure is named in that project's entry (`error`,
        beside its `read_at`) and never stops the other projects, providers or PRs: a provider
        that cannot collect or judge, a forge read that fails (each PR of a failed read is then
        read alone, so one PR the forge does not show hides no other) and a fault of the code. An
        event its type's model refuses (from what the forge returned) is set aside, the others are
        written, and the error says `skipped: <message>`."""
        self.last = now
        self.record.pop("idle", None)
        for repo in self.projects():
            try:
                self._issues(repo, now)  # first: it needs no PR to read, and never raises
                self._project(repo)
            except Exception as e:  # one project's fault never stops the others
                self._fail(self._entry(project_name(repo)), _first(e))
        self.publish()

    def _entry(self, name: str) -> dict[str, Any]:
        entry: dict[str, Any] = self.record["projects"].setdefault(
            name, {"read_at": None, "error": None, "error_at": None, "waits_unseen": []}
        )
        entry.setdefault("merged", [])
        return entry

    def _issues(self, repo: Repo, now: float) -> None:
        """The labelled issues of a project that listens, at most once every `issues.every`; a
        failure is named in `issues_error` and never stops the read of the PRs."""
        name = project_name(repo)
        try:
            record, unreadable = listening.read(repo)
            if record is None or not record.listening:
                self._issues_at.pop(name, None)  # turned on again: read at once
                if unreadable:
                    self._issues_failed(name, unreadable)
                elif name in self.record["projects"]:
                    self.record["projects"][name].pop("issues_error", None)
                    self.record["projects"][name].pop("issues_error_at", None)
                return
            settings = plugin_files.read_issues(repo)
            last = self._issues_at.get(name)
            if last is not None and now - last < settings.every_s:
                return
            self._issues_at[name] = now
            if settings.owner is None:
                said: str | None = "set issues.owner in chantier.yaml (help issues)"
            else:
                said = issue_comments.read(repo, settings.owner, record)
        except Exception as e:  # a failed read, or a fault of the code: named
            said = _first(e)
        if said:
            self._issues_failed(name, said)
        else:
            entry = self._entry(name)
            entry["issues_error"] = entry["issues_error_at"] = None

    def _issues_failed(self, name: str, said: str) -> None:
        self._entry(name).update(issues_error=said, issues_error_at=clock.now())

    def _project(self, repo: Repo) -> None:
        """One project: what the registry holds, read by repository, judged by each provider."""
        wanted, failed = interests.collect_each(repo, kinds={interests.PR})
        name = project_name(repo)
        problems = [f"{who} not read: {text}" for who, text in failed]
        if not wanted and not problems:
            if name in self.record["projects"]:  # no wait is open and no batch is followed
                self.record["projects"][name].update(
                    waits_unseen=[], merged=[], error=None, error_at=None
                )
            return
        entry = self._entry(name)
        links = list(dict.fromkeys(i.ref for i in wanted))
        claimed = [x for x in links if connectors.connector_for(x) is not None]
        problems += [connectors.UNCLAIMED.format(link=x) for x in links if x not in claimed]
        facts = frozenset().union(*(i.facts for i in wanted)) & OPTIONAL_FACTS
        read, unread = self._read(claimed, facts)
        problems += _unread_text(unread, every=not read)
        if claimed and not read:  # nothing read: nothing judged, the last read's facts stay
            self._fail(entry, "; ".join(problems))
            return
        if read:
            entry["read_at"] = clock.now()
        events = self._judged(repo, wanted, read, problems)
        waiting = [i for i in wanted if i.provider == waits.PROVIDER.name]
        entry["waits_unseen"] = waits.unseen(waiting, read)  # replaced at each successful read
        if not any(who == batch_prs.PROVIDER.name for who, _ in failed):
            entry["merged"] = batch_prs.merged_seen(repo, read) if read else []
        accepted, refused = journal.set_aside(events)
        journal.append(repo, accepted, "forge")
        if said := journal.skipped(refused):
            problems.append(said)
        if problems:
            self._fail(entry, "; ".join(problems))
        else:
            entry["error"] = entry["error_at"] = None

    @staticmethod
    def _judged(
        repo: Repo, wanted: list[Any], read: dict[str, Any], problems: list[str]
    ) -> list[dict[str, Any]]:
        """Each provider's events; one that cannot judge is named in `problems`, the others'
        events stay."""
        events: list[dict[str, Any]] = []
        for provider in interests.PROVIDERS:
            mine = [i for i in wanted if i.provider == provider.name]
            if not mine:
                continue
            try:
                events.extend(provider.judge(repo, mine, read))
            except Exception as e:  # a record it cannot read, or its code's fault: named
                problems.append(f"{provider.name} not judged: {_first(e)}")
        return events

    def _read(
        self, links: list[str], facts: frozenset[str]
    ) -> tuple[dict[str, Any], dict[str, str]]:
        """The read of `links`, one call per repository, by link; and the error of each link not
        read. A call that fails for several links with an error that names one of them (`#<n>`,
        or the query's alias `p<n>` or `m<n>`: not shown, a GraphQL error) is made again for
        each link alone, so that link leaves the others read; a failure that names none (the
        program missing, the network down) costs that one call."""
        places: dict[Any, list[str]] = {}
        for x in links:
            connector = connectors.connector_for(x)
            assert connector is not None, x
            places.setdefault(connector.place(x), []).append(x)
        read: dict[str, Any] = {}
        unread: dict[str, str] = {}
        for group in places.values():
            try:
                read.update(self._call(group, facts, unread))
            except (ChantierError, OSError) as e:
                if len(group) == 1 or not self._names_one(str(e), group):
                    unread.update(dict.fromkeys(group, _first(e)))
                    continue
                for x in group:
                    read.update(self._alone(x, facts, unread))
        return read, unread

    def _names_one(self, text: str, links: list[str]) -> bool:
        """The error names one of `links`' PRs: `#<n>`, or the alias `p<n>` (GitHub) or `m<n>`
        (GitLab) the connectors' query gives it."""
        named = {int(n) for n in re.findall(r"(?:#|\b[pm])(\d+)\b", text)}
        return any(self._number(x) in named for x in links)

    def _alone(self, link: str, facts: frozenset[str], unread: dict[str, str]) -> dict[str, Any]:
        """One link read alone; its error goes in `unread`."""
        try:
            return self._call([link], facts, unread)
        except (ChantierError, OSError) as e:
            unread[link] = _first(e)
            return {}

    def _call(
        self, links: list[str], facts: frozenset[str], unread: dict[str, str]
    ) -> dict[str, Any]:
        """One forge call; a link its answer does not hold goes in `unread`."""
        got = connectors.read(links, facts)
        out: dict[str, Any] = {}
        for x in links:
            if (n := self._number(x)) in got:
                out[x] = got[n]
            else:
                unread[x] = f"the forge does not show #{n}"
        return out

    @staticmethod
    def _number(link: str) -> int:
        connector = connectors.connector_for(link)
        assert connector is not None, link
        return connector.number(link)

    @staticmethod
    def _fail(entry: dict[str, Any], text: str) -> None:
        entry["error"] = " ".join(text.split()) or "error"
        entry["error_at"] = clock.now()

    def note_error(self, e: Exception) -> None:
        """A cycle that raised outside a forge read: every project's entry carries the error."""
        for entry in self.record["projects"].values():
            entry["error"] = " ".join(str(e).split()) or type(e).__name__
            entry["error_at"] = clock.now()
        self.publish()

    def close(self) -> None:
        with contextlib.suppress(OSError):  # an entry left behind names a dead process
            state.remove_entry(self.git_dir, state.FORGE, self.record["pid"])


def _first(e: BaseException) -> str:
    """An error's first line, or its type's name."""
    return (str(e).splitlines() or [""])[0].strip() or type(e).__name__


def _unread_text(unread: dict[str, str], every: bool) -> list[str]:
    """The links not read: one error alone when every link failed with it (`gh` not found, the
    network down), else `<link>: <error>` each."""
    texts = set(unread.values())
    if every and len(texts) == 1:
        return [next(iter(texts))]
    return [f"{link}: {text}" for link, text in unread.items()]
