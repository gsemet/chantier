"""`validate`: check a whole planning folder, read-only. Errors are what chantier or the board
misreads (exit 3); gaps are to fix and pass (exit 0); a folder it cannot find is exit 1."""

from __future__ import annotations

import argparse
from pathlib import Path

from chantier.core.errors import EXIT_CONFLICT, EXIT_USAGE, ChantierError
from chantier.core.no_pr import STUDY_OUT, says_pr, says_pruning, says_study
from chantier.core.repo import Repo
from chantier.lifecycle.layout_check import Finding, Severity, placement, shape, stage_crs
from chantier.lifecycle.links import broken_links
from chantier.lifecycle.stages import PRIORITIES, cr_stage, stage_layout
from chantier.playbook.long_gate import load_long_gate
from chantier.summaries.format import summary_findings
from chantier.summaries.gaps import gap_line, gap_of
from chantier.summaries.title import title_findings


def _planning_folder() -> Repo:
    """The planning folder's repository, written nowhere; whatever stops it is exit 1, so a
    caller never takes a refusal for a pass or a gap."""
    try:
        repo = Repo.find(readonly=True)
    except ChantierError as e:
        raise ChantierError(str(e), EXIT_USAGE) from e
    if not repo.changes.is_dir():
        raise ChantierError(f"no planning folder at {repo.changes}", EXIT_USAGE)
    return repo


def _pr_line_findings(repo: Repo, cr: Path, past: bool) -> list[Finding]:
    """A `kind: study` line, which no batch takes, and a `pr: yes` line, which has no effect;
    both kinds on one specification are a gap. A `past` CR (done, archived or trashed) keeps the
    study lines it was recorded with."""
    spec = repo.rel(cr / "03-change-spec.md")
    if not repo.store.is_file(spec):
        return []
    text = repo.store.read_text(spec, errors="replace")
    study, pruning = says_study(text), says_pruning(text)
    found = []
    if study and pruning:
        found.append(Finding("gap", spec, "`kind: pruning` and `kind: study` on one specification"))
    if study and past:
        return found
    if study:
        found.append(Finding("gap", spec, "`kind: study`: " + STUDY_OUT.format(folder=cr.name)))
    if says_pr(text):
        why = (
            "with a `kind: pruning` line (a pruning CR opens its PR without it)"
            if pruning
            else "on any CR"
        )
        found.append(Finding("gap", spec, f"`pr: yes` has no effect {why}"))
    return found


def findings(repo: Repo) -> tuple[list[Finding], int]:
    """Every finding, and the number of CR folders found in every stage."""
    live, closed = stage_crs(repo)
    paths = stage_layout(repo)
    trash = paths["trash"]
    found = [*placement(repo), *shape(repo), *broken_links(repo)]
    unbatched = {paths["inbox"], paths["ready"], *(paths["backlog"] / p for p in PRIORITIES)}
    for cr in [*live, *closed]:
        found += summary_findings(repo.store, repo.rel(cr), cr, cr.parent == trash)
        # a CR not yet in a batch must have a short title; later ones are history
        severity: Severity = "error" if cr.parent in unbatched else "gap"
        for f in title_findings(repo, cr, severity):
            # `summary set` and the files' edits are refused in `6-trash`: no closing hint there
            text = f.text.partition(" → ")[0] if cr.parent == trash else f.text
            found.append(Finding(f.severity, f.path, text))
    for cr in live:
        gap = gap_of(repo.store, cr)  # None for a folder with no covered file
        if gap and gap.kind not in ("unreadable", "no heading", "long title"):
            path, _, text = gap_line(repo, gap).partition(": ")
            found.append(Finding("gap", path, text))
        past = cr_stage(paths, cr) in ("done", "archives", "trash")
        found += _pr_line_findings(repo, cr, past)
    for shown in load_long_gate(repo).ignored:  # a surface's file: the root file alone names it
        found.append(
            Finding(
                "gap",
                shown,
                "long_gate.commands ignored: only the code repository's root chantier.yaml "
                "names a long gate's command",
            )
        )
    return found, len(live) + len(closed)


def validate(args: argparse.Namespace) -> tuple[list[str], int]:
    """The counts line, then every error and every gap, each group sorted by path."""
    found, crs = findings(_planning_folder())
    errors = sorted((f for f in found if f.severity == "error"), key=lambda f: (f.path, f.text))
    gaps = sorted((f for f in found if f.severity == "gap"), key=lambda f: (f.path, f.text))
    if errors:
        head = f"{len(errors)} error(s), {len(gaps)} gap(s) in {crs} CRs"
    elif gaps:
        head = f"{len(gaps)} gap(s) in {crs} CRs"
    else:
        head = f"no error, no gap ({crs} CRs)"
    return [head, *(f.line() for f in [*errors, *gaps])], EXIT_CONFLICT if errors else 0
