"""The Foreman's brief with a batch: its facts, the fills of its prompt's first line and the title
lines. The prompt is the Foreman's whole start prompt, passed unchanged, so what the Foreman needs
beyond it is in the file."""

from __future__ import annotations

from dataclasses import dataclass

from chantier.commands.session_title import chief_title, foreman_title
from chantier.core.records import BatchRecord, read_events
from chantier.core.repo import Repo
from chantier.core.seat import read_seat
from chantier.driver_prompt import needs_line
from chantier.playbook.lines import team_lines, timing_lines, timing_warnings
from chantier.plugin_files import recorded_timing, review_steps
from chantier.stack_final import shape


@dataclass(frozen=True)
class ForemanFacts:
    """`lines`: the facts after the CLI and repository lines; `fill`: the first line's number and
    session; `title`: the one title line of the prompt."""

    lines: list[str]
    fill: dict[str, str]
    title: str


def _title_lines(repo: Repo, d: BatchRecord, foreman: str) -> list[str]:
    """The brief file's titles; in direct mode the reader may be the Chief of Staff steering the
    batch or about to start a Foreman, so both are labelled."""
    if d.steering != "direct":
        return [f"session title: {foreman}"]
    return [
        f"session title (the Chief of Staff, steering): {chief_title(repo)}",
        f"session title (a Foreman you start): {foreman}",
    ]


def _lines(repo: Repo, batch: str, d: BatchRecord, epoch: int) -> list[str]:
    timing = recorded_timing(d)
    return [
        "project rules (above this card): $CHANTIER rules",
        f"batch: {batch}",
        f"epoch: {epoch}",
        *shape(d, read_events(repo.store, repo.batch_dir(batch))),
        *team_lines(d),
        *(f"team: review step {step}" for step in review_steps(repo, d.host)),
        *timing_lines(timing, d.host),
        *timing_warnings(timing, d.host),
        *(ln.strip() for ln in needs_line(d.playbook, "foreman")),
    ]


def foreman_facts(repo: Repo, batch: str, d: BatchRecord, epoch: int | None) -> ForemanFacts:
    """The first line takes the number on the `epoch:` line and the Chief of Staff's session from
    the seat (no seat: the line names none); the prompt holds only the title of the Foreman one
    starts."""
    number = epoch if epoch is not None else d.foreman_epoch
    seat = read_seat(repo)
    title = foreman_title(repo, batch)
    fill = {"<n>": str(number), " <session>": f" {seat.session}" if seat else ""}
    lines = [*_lines(repo, batch, d, number), *_title_lines(repo, d, title)]
    return ForemanFacts(lines, fill, f"session title: {title}")
