"""The stack driver's take: `take stack`, its block and its state lines."""

from __future__ import annotations

import argparse

from chantier.commands.context_size import record_limits
from chantier.commands.facts import stack_lines
from chantier.commands.permissions import project_remote
from chantier.core import leases
from chantier.core.batch import Batch
from chantier.core.errors import ChantierError
from chantier.core.records import BatchRecord
from chantier.core.repo import Repo
from chantier.driver_prompt import DriverBlock, driver_row, start_lines
from chantier.forge.autostart import not_running_line
from chantier.lifecycle.session import RenderedBatch
from chantier.playbook.lines import team_lines, timing_lines
from chantier.plugin_files import cli_command, recorded_timing, review_steps
from chantier.rails import check_budget
from chantier.stacks import stack_due


def reopen(b: Batch) -> list[str]:
    """A take on a paused batch sets it running again: its pause and cost to date are void."""
    if b.record.status != "paused":
        return []
    b.record.status = "running"
    b.record.unset("paused")
    b.record.unset("summary")
    b.log("reopen", None)
    return [f"{b.id} was paused: running again; `pause --epoch <n>` runs again at the end"]


def stack_block(
    repo: Repo, batch: str, d: BatchRecord, n: int, note: str
) -> tuple[DriverBlock, list[str]]:
    """The stack driver's block, with lease `n`, and the state lines `take stack` prints: the
    stack's chain line and one row per CR, then the timing lines."""
    head, *rows = stack_lines(repo, batch, d)
    rows += timing_lines(recorded_timing(d), d.host)  # after the CR rows, as `take <cr>` prints
    block = DriverBlock(
        {"<batch>": batch, "<root>": repo.root.as_posix()},
        f"{cli_command(repo)} <command> --batch {batch}",
        [head, *rows],
        team=team_lines(d),
        reviews=review_steps(repo, d.host),
        note=note,
        remote=project_remote(repo),
        number=n,
        lease=(
            f"lease: stack {n} (pass --lease {n} on stack <crs>, --out-of-draft, "
            f"--draft, forge-stack create|rebuild|unstack and push <cr> --unit stack, each "
            f"renews it; ship <cr>, gate <cr> and note <cr> run with no --lease; at a wake that "
            f"runs none: lease stack renew --lease {n}; before a long "
            f"gate and at each wake while it runs or waits: lease stack hold --lease {n} "
            f"--minutes 90)"
        ),
    )
    return block, [head, *rows]


def take_stack(
    repo: Repo, b: RenderedBatch, batch: str, args: argparse.Namespace, fresh: list[str]
) -> list[str]:
    """The stack's driver is taken: the batch must be a stack with no driver recorded."""
    d, note, reclaim = b.record, args.note, bool(args.reclaim)
    if d.mode != "stack":
        raise ChantierError(f"batch {batch} is not a stack")
    if d.stack_agent:
        raise ChantierError(
            f"a stack driver is recorded ({d.stack_agent}); one "
            "that ended: `agents set stack - --epoch <n>` first (a stack driver "
            "reads the stack with `stack`, which changes nothing)"
        )
    row = driver_row(d.host, "take stack")  # before any state changes
    check_budget(d)
    old = leases.check_free(repo, d, "stack", reclaim)
    reopened = reopen(b)
    leases.reclaim(b, "stack", old)
    lease = leases.start(d, "stack")
    record_limits(repo, d)  # the context limits apply from this take
    b.log("take", None, note=note, lease=lease.n, crs=[x.id for x in stack_due(d)])
    block, [head, *rows] = stack_block(repo, batch, d, lease.n, note)
    watch = not_running_line(repo) if reopened else []
    assert block.lease is not None
    start = start_lines(row.role, "stack", (lease.n, block.lease), cli_command(repo), batch)
    return [head, *reopened, *rows, *start, *fresh, *watch]
