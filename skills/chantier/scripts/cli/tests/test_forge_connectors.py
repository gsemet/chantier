"""The forge reader through the real connectors: an unclaimed link, a batch in two repositories, the
providers' interests and one query per repository, GitHub and GitLab. The forge's own program is
replaced (`run`), never reached. Then CR-535's hypotheses for the merges the forge reader missed:
another
build's journal and record, one bad link, one provider or project that fails, a CR back with a new
PR, an unreadable batch record."""

from __future__ import annotations

import json
import re
from typing import Any

import pytest
from forge_world import (
    CYCLE,
    LINK,
    MAIN,
    T1,
    T2,
    World,
    crs_of,
    hub_entry,
    merged,
    raw_lines,
    shape,
    told,
    write_batch,
)

from chantier import connectors
from chantier.board.projects import project_name
from chantier.connectors import github, gitlab
from chantier.connectors import run as connectors_run
from chantier.core.errors import ChantierError
from chantier.core.repo import Repo
from chantier.forge import interests, journal, state
from chantier.forge.interests import Interest

REAL_READ = connectors.read  # the seam as shipped, before `World` replaces it
A = "a" * 40


def hub_error(world: World) -> str | None:
    mine = state.live_entry(world.repo("alpha").git_dir, state.FORGE)
    assert mine is not None
    error: str | None = mine["projects"]["alpha"]["error"]
    return error


def test_a_link_no_connector_claims_is_named_and_the_other_prs_are_read_and_judged(
    world: World,
) -> None:
    crs = crs_of("alpha")
    crs[1]["pr"] = "https://example.org/acme/alpha/issues/11"
    write_batch(world.project("alpha"), "running", crs)
    world.forge = {10: merged(MAIN, T1)}
    world.reader.cycle(0.0)
    assert world.calls[0] == [LINK.format("alpha", 10)]  # one call naming the claimed link
    assert hub_error(world) == connectors.UNCLAIMED.format(link=crs[1]["pr"])
    assert shape(world.journal("alpha")) == [(1, "forge", "merged@1", "CR-1", None)]
    # the link is mended: the error is cleared by the next read
    write_batch(world.project("alpha"), "running", crs_of("alpha"))
    world.reader.cycle(CYCLE)
    assert hub_error(world) is None


def test_a_batch_in_two_repositories_is_read_one_call_per_repository(world: World) -> None:
    # CR-535 H2: a link of another repository no longer fails the project's whole read
    crs = crs_of("alpha")
    crs[1]["pr"] = LINK.format("other", 11)
    write_batch(world.project("alpha"), "running", crs)
    write_batch(world.project("beta"), "paused", crs_of("beta", "merged"))  # beta: no PR open
    world.forge = {10: merged(MAIN, T1), 11: merged(MAIN, T1)}
    world.reader.cycle(0.0)
    assert sorted(world.calls) == [[LINK.format("alpha", 10)], [LINK.format("other", 11)]]
    assert hub_error(world) is None
    assert [e["cr"] for e in world.journal("alpha")] == ["CR-1", "CR-2"]


class Asker:
    """A test provider: its `pr` interests on alpha's first PR, asking `review`."""

    def __init__(
        self, name: str, kinds: frozenset[str], link: str = LINK.format("alpha", 10)
    ) -> None:
        self.name, self.kinds, self.link = name, kinds, link
        self.collected, self.judged, self.review = 0, 0, None

    def collect(self, repo: Repo) -> list[Interest]:
        self.collected += 1
        if project_name(repo) != "alpha":
            return []
        facts = frozenset({"state", "checks", "review"})
        return [Interest("pr", self.link, facts, "t w1", self.name)]

    def judge(self, repo: Repo, mine: list[Interest], facts: dict[str, Any]) -> list[Any]:
        self.judged += 1
        assert facts[self.link]["state"] == "open"
        self.review = facts[self.link].get("review")
        return []


def test_two_providers_interests_on_one_repository_make_one_call(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    asker = Asker("asker", frozenset({"pr"}))
    monkeypatch.setattr(interests, "PROVIDERS", (*interests.PROVIDERS, asker))
    world.reader.cycle(0.0)
    alpha = [i for i, c in enumerate(world.calls) if LINK.format("alpha", 10) in c]
    assert len(alpha) == 1 and world.calls[alpha[0]].count(LINK.format("alpha", 10)) == 1
    assert world.asked[alpha[0]] == frozenset({"review"}) and asker.judged >= 1


def test_a_provider_of_another_kind_is_not_called_and_makes_no_forge_call(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    other = Asker("other", frozenset({"other"}))
    monkeypatch.setattr(interests, "PROVIDERS", (other,))
    world.reader.cycle(0.0)
    assert (other.collected, other.judged, world.calls) == (0, 0, [])


GL_LINK = "https://gitlab.com/grp/alpha/-/merge_requests/{}"
GH_MR = {"state": "OPEN", "baseRefName": "main", "headRefOid": A, "mergeable": "MERGEABLE"}
GL_MR = {"state": "opened", "targetBranch": "main", "diffHeadSha": A}


class Forge:
    """The connectors' own `run`, replaced: it checks the guard, keeps each call's argv and
    answers every number asked with `node` (GitHub's or GitLab's shape)."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, gitlab_nodes: dict[int, Any]) -> None:
        self.calls: list[list[str]] = []
        self.gitlab_nodes = gitlab_nodes
        monkeypatch.setattr(connectors, "read", REAL_READ)
        monkeypatch.setattr(github, "run", self.github)
        monkeypatch.setattr(gitlab, "run", self.gitlab)

    def query(self) -> str:
        return next(a for a in self.calls[-1] if a.startswith("query="))

    def github(self, program: str, call: list[str]) -> dict[str, Any]:
        connectors_run.guard(call)
        self.calls.append(call)
        got = {f"p{n}": GH_MR for n in (10, 11)}
        return {"data": {"repository": got}}

    def gitlab(self, program: str, call: list[str]) -> dict[str, Any]:
        connectors_run.guard(call)
        self.calls.append(call)
        return {"data": {"project": {f"m{n}": n_ for n, n_ in self.gitlab_nodes.items()}}}


def gitlab_alpha(world: World) -> None:
    crs = crs_of("alpha")
    for i, cr in enumerate(crs):
        cr["pr"] = GL_LINK.format(10 + i)
    write_batch(world.project("alpha"), "running", crs)
    write_batch(world.project("beta"), "paused", crs_of("beta", "merged"))


def test_a_gitlab_batch_is_read_in_one_query_and_told_as_before(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    done = {**GL_MR, "state": "merged", "mergedAt": T1}
    forge = Forge(monkeypatch, {10: done, 11: GL_MR})
    gitlab_alpha(world)
    world.reader.cycle(0.0)
    assert len(forge.calls) == 1 and forge.calls[0][-2:] == ["-f", "path=grp/alpha"]
    assert "mergeRequest(iid" in forge.query() and "reviewDecision" not in forge.query()
    (line,) = world.journal("alpha")
    assert shape([line]) == [(1, "forge", "merged@1", "CR-1", None)]
    assert journal.event_text(line) == (
        f"forge saw merged: CR-1 {GL_LINK.format(10)} into main at {T1}; "
        "for the steering session: order merged CR-1"
    )
    assert hub_error(world) is None


@pytest.mark.parametrize(("kind", "link"), [("github", LINK.format("alpha", 10)), ("gitlab", None)])
def test_an_interest_asking_review_makes_the_one_query_carry_it_where_the_forge_proves_it(
    world: World, monkeypatch: pytest.MonkeyPatch, kind: str, link: str | None
) -> None:
    forge = Forge(monkeypatch, {10: GL_MR, 11: GL_MR})
    if kind == "gitlab":
        gitlab_alpha(world)
        link = GL_LINK.format(10)
    else:
        write_batch(world.project("beta"), "paused", crs_of("beta", "merged"))
    asker = Asker("asker", frozenset({"pr"}), str(link))
    monkeypatch.setattr(interests, "PROVIDERS", (*interests.PROVIDERS, asker))
    world.reader.cycle(0.0)
    assert len(forge.calls) == 1
    assert ("reviewDecision" in forge.query()) is (kind == "github")
    assert asker.review == ("unknown" if kind == "github" else "unproved")


# CR-535: the hypotheses for the merges the forge reader missed, each a test on a prepared state,
# tried at
# v0.15.1 and at the head (the CR's notes say which failed where), kept as the guards of the fixes.

OTHER_BUILD = [
    {"v": 2, "seq": 1, "type": "arrived@1", "source": "writer", "project": "alpha",
     "folder": "1-inbox/an-idea", "stage": "1-inbox", "before": None, "via": "pull",
     "upstream": "d" * 40},
    {"v": 2, "seq": 2, "type": "msg@1", "source": "cli", "batch": "batch-01", "unit": "CR-2",
     "kind": "blocked", "text": "x", "wakes": True, "steering": "foreman"},
    {"v": 3, "seq": 3, "type": "merged@2", "source": "hub", "batch": "batch-01", "cr": "CR-1"},
    {"v": 2, "seq": 4, "type": "merged@1", "source": "hub", "batch": "batch-00", "cr": "CR-1",
     "pr": LINK.format("alpha", 10), "into": "main", "merged_at": T1, "new_field": 1},
]  # fmt: skip
HEAD_KEYS = {"grant": {"by": "user"}, "carries": [], "release_actions": [], "steering": "direct"}


def test_h5_a_journal_and_a_record_of_another_build_hide_no_merge(world: World) -> None:
    raw_lines(world, "alpha", OTHER_BUILD)
    path = world.project("alpha") / "changes" / "4-batch" / "batch.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["crs"][0]["abandoned"] = None
    path.write_text(json.dumps({**data, **HEAD_KEYS}), encoding="utf-8")
    world.forge = {10: merged(MAIN, T1)}
    world.reader.cycle(0.0)
    told = [(e["seq"], e["type"], e.get("cr")) for e in world.journal("alpha")]
    assert told[len(OTHER_BUILD) :] == [(len(OTHER_BUILD) + 1, "merged@1", "CR-1")]
    assert hub_entry(world, "alpha")["error"] is None


def test_h6_a_cr_back_with_a_new_pr_gets_a_merged_line_for_it(world: World) -> None:
    old = {"v": 2, "seq": 1, "source": "hub", "type": "merged@1", "batch": "batch-01"}
    old |= {"cr": "CR-1", "pr": LINK.format("alpha", 9), "into": "main", "into_cr": None}
    old["merged_at"] = T1
    raw_lines(world, "alpha", [old])
    world.forge = {10: merged(MAIN, T2)}
    world.reader.cycle(0.0)
    assert [e["pr"] for e in world.journal("alpha")] == [LINK.format("alpha", n) for n in (9, 10)]


GH_OPEN = {"state": "OPEN", "baseRefName": "main", "headRefOid": A, "mergeable": "MERGEABLE"}
GH_MERGED = {**GH_OPEN, "state": "MERGED", "mergedAt": T1}
GH_NOT_SHOWN = (  # `gh`'s own text for one PR of the query the forge does not show
    "gh: GraphQL: Could not resolve to a PullRequest with the number of 11. (repository.p11)"
)
GH_MISSING = "gh: not found"  # an error that names no PR: no reread
BAD_LINKS = ["another repository", "graphql error", "not shown", "gh missing"]
GOOD, BAD = 10, 11  # alpha's PR merged on the forge, and the PR the case makes bad


@pytest.mark.parametrize("case", BAD_LINKS)
def test_h2_one_bad_link_leaves_the_other_prs_read_and_is_named(
    world: World, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    crs = crs_of("alpha")
    if case == "another repository":
        crs[1]["pr"] = LINK.format("other", 11)
    write_batch(world.project("alpha"), "running", crs)
    write_batch(world.project("beta"), "paused", crs_of("beta", "merged"))
    calls: list[list[int]] = []

    def run(program: str, call: list[str]) -> dict[str, Any]:  # `gh api graphql`, replaced
        query = next(a for a in call if a.startswith("query="))
        asked = [int(n) for n in re.findall(r"p(\d+): pullRequest", query)]
        calls.append(asked)
        if case == "gh missing":
            raise ChantierError(GH_MISSING, 4)
        if case == "graphql error" and BAD in asked:  # `run` raises on an answer's `errors`
            raise ChantierError(GH_NOT_SHOWN, 4)
        shown = [n for n in asked if not (case == "not shown" and n == BAD)]
        nodes = {f"p{n}": GH_MERGED if n == GOOD else GH_OPEN for n in shown}
        return {"data": {"repository": nodes}}

    monkeypatch.setattr(connectors, "read", REAL_READ)
    monkeypatch.setattr(github, "run", run)
    world.reader.cycle(0.0)
    error = hub_entry(world, "alpha")["error"]
    if case == "gh missing":  # one call, no reread, the one error named once
        assert (calls, told(world, "alpha"), error) == ([[GOOD, BAD]], [], GH_MISSING)
        return
    assert told(world, "alpha") == [("merged@1", "CR-1")]
    assert error is None if case == "another repository" else LINK.format("alpha", 11) in error
    reread = [[GOOD, BAD], [GOOD], [BAD]] if case != "another repository" else []
    assert calls == reread or (not reread and len(calls) == len(("alpha", "other")))


class Raiser:
    """A provider that fails on alpha: it cannot collect its interests (a CR folder or a wait it
    cannot read, or its code's fault), or cannot judge the one it collects."""

    name, kinds = "raiser", frozenset({"pr"})

    def __init__(self, error: Exception, where: str) -> None:
        self.error, self.where = error, where

    def collect(self, repo: Repo) -> list[Any]:
        if repo.project_dir is None or repo.project_dir.name != "alpha":
            return []
        if self.where == "collect":
            raise self.error
        return [Interest("pr", LINK.format("alpha", 10), frozenset(), "x", self.name)]

    def judge(self, repo: Repo, mine: list[Any], facts: dict[str, Any]) -> list[Any]:
        raise self.error


@pytest.mark.parametrize(
    ("error", "where"),
    [
        (ChantierError("a wait cannot be read"), "collect"),
        (RuntimeError("a code fault"), "collect"),
        (RuntimeError("a code fault"), "judge"),
    ],
)
def test_h3_one_failure_stops_neither_the_other_providers_nor_the_other_projects(
    world: World, monkeypatch: pytest.MonkeyPatch, error: Exception, where: str
) -> None:
    monkeypatch.setattr(interests, "PROVIDERS", (*interests.PROVIDERS, Raiser(error, where)))
    world.forge = {10: merged(MAIN, T1), 20: merged(MAIN, T1)}
    world.reader.cycle(0.0)
    assert told(world, "beta") == [("merged@1", "CR-1")]  # the project after alpha is read
    said = {"collect": "raiser not read: ", "judge": "raiser not judged: "}[where]
    assert said + str(error) in hub_entry(world, "alpha")["error"]
    assert told(world, "alpha") == [("merged@1", "CR-1")]  # the batch provider's events stay


BATCH_RECORDS: dict[str, Any] = {"not JSON": "{not json", "refused": {"order": "first"}}


@pytest.mark.parametrize("case", list(BATCH_RECORDS))
def test_h1_an_unreadable_batch_record_is_named_in_the_hub_entry(world: World, case: str) -> None:
    path = world.project("alpha") / "changes" / "4-batch" / "batch.json"
    bad = BATCH_RECORDS[case]
    if isinstance(bad, dict):  # a record a newer build wrote, which this build's models refuse
        data = json.loads(path.read_text(encoding="utf-8"))
        data["crs"][0].update(bad)
        bad = json.dumps(data)
    path.write_text(bad, encoding="utf-8")
    world.forge = {20: merged(MAIN, T1)}
    world.reader.cycle(0.0)
    error = hub_entry(world, "alpha")["error"]
    assert error.startswith("batch not read: batch.json cannot be read: ")
    assert told(world, "beta") == [("merged@1", "CR-1")]


@pytest.mark.parametrize("ended", ["merged", "cancelled", "abandoned"])
def test_h7_a_paused_batch_whose_every_link_is_an_ended_crs_costs_no_call_and_no_error(
    world: World, ended: str
) -> None:
    crs = crs_of("alpha", "merged")
    crs[1]["status"] = ended
    write_batch(world.project("alpha"), "paused", crs)
    world.forge = {10: merged(MAIN, T1), 20: merged(MAIN, T1)}
    world.reader.cycle(0.0)
    assert not any("/alpha/" in link for call in world.calls for link in call)
    record = state.live_entry(world.repo("alpha").git_dir, state.FORGE)
    assert record is not None
    assert (record["projects"].get("alpha") or {}).get("error") is None
    assert told(world, "alpha") == []
