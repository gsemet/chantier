"""The external planning folder (`projects/<name>/changes/` of a planning surface), as a store."""

from __future__ import annotations

from pathlib import Path

from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.files import write_bytes
from chantier.plansync import lines
from chantier.store.base import (
    CONFIG_FILES,
    LOCAL_FILES,
    PUBLISHES,
    REFUSES_WITHOUT_PUBLISHER,
    is_local_stage,
    is_published,
)
from chantier.store.folder import FolderStore


class SurfaceStore(FolderStore):
    """The same files as `FolderStore`, the project's configuration file beside them, and the
    refusal of a published write while the planning sync does not run (its `plansync` entry in
    the surface's git folder), but a write of the inbox or the backlog asked with
    `--unpublished`."""

    features = frozenset({PUBLISHES, LOCAL_FILES, REFUSES_WITHOUT_PUBLISHER})

    def __init__(self, changes: Path, project: Path, git_dir: Path):
        super().__init__(changes)
        self.project = project
        self.git_dir = git_dir
        self.unpublished: bool | None = None  # None: the command declares no `--unpublished`
        self.init_paths: frozenset[str] = frozenset()  # what `init` creates

    def take_unpublished(self, asked: bool) -> None:
        self.unpublished = asked

    def take_init(self, rels: list[str]) -> None:
        self.init_paths = frozenset(rels)

    def check_publish(
        self, rels: list[str], *, config: bool = False, command: str | None = None
    ) -> None:
        """The paths stay in the folder; a published path, or the configuration, needs a live
        planning sync: with none, exit 2 and nothing changes, but with `--unpublished` and every
        path in
        the inbox or the backlog, and for what `init` creates. One look at the entry per call."""
        super().check_publish(rels, config=config, command=command)
        published = [rel for rel in rels if is_published(rel)]
        if not (config or published):
            return
        if not lines.refused(self.git_dir):
            lines.wrote(
                self.git_dir
            )  # the command's output says whether the planning sync pushed it
            return
        local = not config and all(is_local_stage(rel) for rel in published)
        if (local and self.unpublished) or (not config and set(published) <= self.init_paths):
            lines.wrote_unpublished(self.git_dir)
            return
        raise ChantierError(
            lines.refusal(
                command or "chantier", self.git_dir, hint=local and self.unpublished is False
            ),
            EXIT_PRECONDITION,
        )

    @property
    def config_path(self) -> Path:
        """`chantier.yaml`, or `chantier.yml` when only that one exists."""
        yaml, yml = (self.project / n for n in CONFIG_FILES)
        return yml if yml.is_file() and not yaml.is_file() else yaml

    def write_config(self, data: bytes) -> None:
        write_bytes(self.config_path, data)
