"""Expose chantier's seven skills in `~/.agents/skills/` for T3 Code sessions.

Creates symlinks pointing into this checkout's `skills/<name>` folders so each skill's
`<skill>/../..` still resolves cleanly to the plugin root.
"""

from __future__ import annotations

import argparse
from pathlib import Path

SKILLS = (
    "chantier",
    "chief-of-staff",
    "configure",
    "griller",
    "researcher",
    "site-manager",
    "status",
)
PLUGIN_ROOT = Path(__file__).resolve().parents[1]


def install_skills(
    dest: Path, *, source_root: Path = PLUGIN_ROOT, uninstall: bool = False, dry_run: bool = False
) -> list[str]:
    """Install or remove symlinks for chantier's seven skills in `dest`."""
    lines: list[str] = []
    if not uninstall and not dry_run:
        dest.mkdir(parents=True, exist_ok=True)
    for name in SKILLS:
        src = (source_root / "skills" / name).resolve()
        link = dest / name
        if uninstall:
            lines.append(_remove(link, src, dry_run))
        else:
            lines.append(_link(link, src, dry_run))
    return lines


def _remove(link: Path, src: Path, dry_run: bool) -> str:
    if not link.is_symlink():
        return f"skip {link} (not a symlink)"
    if link.resolve() != src:
        return f"skip {link} (points to {link.resolve()})"
    if not dry_run:
        link.unlink()
    return f"{'would remove' if dry_run else 'removed'} {link}"


def _link(link: Path, src: Path, dry_run: bool) -> str:
    if not (src / "SKILL.md").is_file():
        raise SystemExit(f"error: missing skill at {src}")
    if link.is_symlink():
        if link.resolve() == src:
            return f"ok {link} -> {src}"
        if not dry_run:
            link.unlink()
    elif link.exists():
        raise SystemExit(f"error: {link} already exists and is not a symlink")
    if not dry_run:
        link.symlink_to(src, target_is_directory=True)
    return f"{'would link' if dry_run else 'linked'} {link} -> {src}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dest",
        type=Path,
        default=Path.home() / ".agents" / "skills",
        help="Target skills directory (default: ~/.agents/skills)",
    )
    parser.add_argument("--uninstall", action="store_true", help="Remove chantier symlinks")
    parser.add_argument("--dry-run", action="store_true", help="Print actions without writing")
    args = parser.parse_args(argv)
    for line in install_skills(
        args.dest.expanduser(), uninstall=args.uninstall, dry_run=args.dry_run
    ):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
