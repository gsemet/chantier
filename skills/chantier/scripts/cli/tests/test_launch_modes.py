"""The launch's two modes: the dev mode only in chantier's checkout for the chantier project, the
plugin mode in every other case; the shipped texts that state the rule."""

import json
import shlex
from pathlib import Path

import pytest
from conftest import PLUGIN_ROOT, SKILL

from chantier.core.repo import Repo
from chantier.host_rows import load_rows
from chantier.launch import is_chantier_project, launcher_line
from chantier.launcher import IN_SYNC, PENDING, SYNCED
from chantier.plugin_files import cli_command, sync_check_command, sync_command


def _repo_for(tmp_path: Path, cell: str) -> Repo | None:
    """A prepared session project: chantier or another, in-project or in a planning surface."""
    if cell == "none":
        return None
    if cell.startswith("surface-"):
        surface = tmp_path / f"surface-{cell}"
        folder = surface / "projects" / cell.removeprefix("surface-")
        folder.mkdir(parents=True)
        return Repo(folder / ".repo", surface / ".git", {}, folder, surface)
    root = tmp_path / f"repo-{cell}"
    root.mkdir(parents=True)
    manifests = {
        "claude": (".claude-plugin/plugin.json", "chantier"),
        "copilot": (".github/plugin/plugin.json", "chantier"),
        "other-name": (".claude-plugin/plugin.json", "studio"),
        "broken": (".claude-plugin/plugin.json", None),
    }
    if cell in manifests:
        rel, name = manifests[cell]
        (root / rel).parent.mkdir(parents=True)
        body = json.dumps({"name": name}) if name else "{not json"
        (root / rel).write_text(body, encoding="utf-8")
    return Repo(root, root / ".git", {})


# cell -> (the session's project is chantier, the `--project` folder's name in a surface)
LAUNCH_CELLS = {
    "claude": (True, None),
    "copilot": (True, None),
    "surface-chantier": (True, "chantier"),
    "plain": (False, None),
    "other-name": (False, None),
    "broken": (False, None),
    "surface-studio": (False, "studio"),
    "none": (False, None),
}


def test_one_launch_two_modes_one_text(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def command_for(
        root: Path,
        *,
        git: bool,
        sync: bool = False,
        check: bool = False,
        repo: Repo | None = None,
    ) -> str | None:
        skill = root / "skills" / "chantier"
        skill.mkdir(parents=True, exist_ok=True)
        (skill / "SKILL.md").write_text("x\n", encoding="utf-8")
        if git:
            (root / ".git").mkdir(exist_ok=True)
        monkeypatch.setenv("CHANTIER_SKILL_DIR", str(skill))
        if check:
            return sync_check_command(repo)
        return sync_command(repo) if sync else cli_command(repo)

    for cell, (chantier, surface) in LAUNCH_CELLS.items():
        repo = _repo_for(tmp_path, cell)
        assert is_chantier_project(repo) is chantier, cell
        option = f' --project "{repo.project_folder.as_posix()}"' if repo and surface else ""
        for git in (True, False):
            root = tmp_path / f"{'dev' if git else 'plugin'}-{cell}"
            skill = (root / "skills" / "chantier").as_posix()
            launch = command_for(root, git=git, repo=repo)
            sync = command_for(root, git=git, sync=True, repo=repo)
            check = command_for(root, git=git, check=True, repo=repo)
            if git and chantier:
                assert launch == f'uv run --no-sync --project "{root.as_posix()}" chantier{option}'
                assert sync == f'uv sync --locked --project "{root.as_posix()}"'
                assert check == f'uv sync --locked --check --project "{root.as_posix()}"'
            else:
                assert launch == (
                    f'uvx --from "{root.as_posix()}" chantier --skill "{skill}"{option}'
                ), cell
                assert sync is None and check is None, cell
    d, p = tmp_path / "with space" / "dev", tmp_path / "with space" / "plugin"
    mine = _repo_for(tmp_path / "with space", "claude")
    uv = ["uv", "run", "--no-sync", "--project", d.as_posix(), "chantier"]
    assert shlex.split(command_for(d, git=True, repo=mine) or "") == uv
    uvx = ["uvx", "--from", p.as_posix(), "chantier", "--skill", f"{p.as_posix()}/skills/chantier"]
    assert shlex.split(command_for(p, git=False, repo=mine) or "") == uvx


SIX_SKILLS = ("chantier", "chief-of-staff", "configure", "griller", "researcher", "status")

LAUNCH_PARAGRAPH_PHRASES = (
    "once at the session's start",
    # the written command ends at the flag: a session outside a planning surface copies it whole
    f"`{launcher_line(Path('<plugin root>'))} --print`",
    'In a planning surface only, add `--project "<the project\'s folder>"` after the flag; '
    "elsewhere never.",
    "`<plugin root>` is the folder two above the real path of this file's folder, absolute, "
    "with forward slashes, quoted, the same path as P10's rule holds",
    "Only the steering session (Chief of Staff or Foreman) first runs the command with `--sync` "
    "in place of `--print`, never at a reload",
    "a Griller, a Researcher, `status`, `configure` and the router run `--print` only",
    "On `sync pending: held by <holders>`, go on unsynced, read `sync-checkout.md`",
    "never stop or kill a process for a sync, nor ask anyone to",
    "Run it with `--print`, again when the line is lost",
    "the line it prints is `$CHANTIER`, carried verbatim into every brief and command",
    "Any failure of the launcher or of `$CHANTIER`, at any call, is a stop: report its exact "
    "error (floor 4). `sync pending` is not a failure.",
)


def test_the_six_skills_hold_one_launch_paragraph() -> None:
    """The paragraph that defines `$CHANTIER`, the same text in the six SKILL.md files: it calls
    the launcher, and no skill spells out the dev or the plugin form."""
    paragraphs = []
    for name in SIX_SKILLS:
        text = (PLUGIN_ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        for form in ("uv run --no-sync --project", "uvx --from", "uv sync", "--skill", "`.git`"):
            assert form not in text, f"{name}/SKILL.md spells out `{form}`"
        assert "git+https" not in text, f"{name}/SKILL.md hard-codes a ref"
        paragraphs.append(
            next(ln for ln in text.splitlines() if ln.startswith("`$CHANTIER` is the CLI"))
        )
    assert len(set(paragraphs)) == 1, "the six SKILL.md launch paragraphs differ"
    for phrase in LAUNCH_PARAGRAPH_PHRASES:
        assert phrase in paragraphs[0], phrase
    shell = _flat(SKILL / "references" / "topics" / "session-shell.md")
    assert "never in a shell variable" in shell


CHECKOUT_BUILD = (
    "Another project runs chantier from its checkout in plugin mode, a build that points at the "
    "checkout's source, so each new process runs the code the checkout holds, with no version "
    "bump; uv builds again only when `pyproject.toml` changes. A process already running (a "
    "board, its planning sync, the forge reader, a watcher) keeps the modules it has loaded "
    "until it is "
    "replaced (for the board, `board --restart` on the user's yes), and anything it loads or "
    "serves later (a module, a card, a web client file) comes from the checkout as it then "
    "stands, with no notice at equal versions. While a chantier dev session holds its seat (its "
    "`seat.json` names a `build`, its watcher's lock is held), watchers of another build (a "
    "plugin copy, another checkout) start no board, and a board of another build is replaced by "
    "`board --restart` on the user's yes; a plugin-mode session of the same checkout is the same "
    "build. The dev session is still told, on `status`, the watcher's start line and `board`, "
    "when the board runs another build than its checkout's (`board.json` records each entry's "
    "`source`)."
)


def test_the_shipped_docs_state_the_dev_mode_rule_and_the_checkout_build() -> None:
    """The dev mode only for chantier itself, in the same words, and the build a checkout's
    plugin mode runs."""
    refs = SKILL / "references"
    for path in (
        PLUGIN_ROOT / "CONSTITUTION.md",
        PLUGIN_ROOT / "CONTRIBUTING.md",
        refs / "hosts" / "claude-code.md",
    ):
        assert "when the session's project is chantier" in _flat(path), path.name
    for name in ("CONSTITUTION.md", "CONTRIBUTING.md"):
        assert _flat(PLUGIN_ROOT / name).count(CHECKOUT_BUILD) == 1, name
    assert (
        "A board started from another project's session runs that session's build for every "
        "project, chantier too, with no notice at equal versions. A plugin copy's build stays as "
        "built; a checkout's build keeps the modules already loaded until restarted, and what it "
        "loads or serves later comes from the checkout as it then stands."
    ) in _flat(refs / "topics" / "board-restart.md")


def _flat(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


SYNC_SECTION_PHRASES = (
    f"`{launcher_line(Path('<plugin root>'))} --sync`",
    f"`{IN_SYNC}` or `{SYNCED}` (exit 0): done",
    f"`{PENDING}<holders>` (exit 0)",
    "names the holders of `<plugin root>/.venv` and syncs only with none; it stops no process",
    "never stop or kill",
    "but a reload",
    "a reload runs no `--sync`",
    "any other exit code",
    "never `sync pending`",
    "3 minutes",
    "An ordinary sync failure is, at the session's start, a stop (floor 4)",
)

SYNC_OFFER_PHRASES = (
    "stop them on the user's yes",
    "own board or watcher",
    "Anything else is not own.",
    "unless another session's watcher takes the Board",
    "no third line",
    "the yes covers the restart",
    "run the `--sync` call again",
)


def test_the_sync_page_holds_the_one_call_that_waits_and_never_kills() -> None:
    page = _flat(SKILL / "references" / "sync-checkout.md")
    for phrase in (*SYNC_SECTION_PHRASES, *SYNC_OFFER_PHRASES):
        assert phrase in page, f"sync-checkout.md lacks: {phrase}"
    reload = _flat(SKILL / "references" / "topics" / "reload.md")
    assert "message, `--sync` or `uv sync`" in reload


def test_the_cards_and_hosts_state_the_exception_the_row_and_the_for_you_item() -> None:
    refs = SKILL / "references"
    assert "4. A CLI that cannot run is a stop." in _flat(refs / "floor.md")
    held = _flat(refs / "sync-checkout.md")
    assert "go on unsynced, saying `sync pending: held by <holders>`" in held
    for host in ("claude", "copilot"):
        row = next(r for r in load_rows(host) if r.capability == "name-env-holders")
        means = " ".join(row.means)
        assert "Get-CimInstance Win32_Process" in means, host
        assert 'grep -F "<plugin root>/.venv/"' in means, host
        assert host != "copilot" or row.mark == "untested"
    assert "`--seat <this session's id>`" in held and "`board already running`" in held
    assert "stop none but your own board and watcher, on the user's yes" in held
    notes = _flat(refs / "topics" / "status-notes-more.md")
    for phrase in (
        "Not a **For you** item",
        "except a sync pending over 3 minutes",
        "until answered",
        '"a later yes still counts"',
    ):
        assert phrase in notes, phrase


def test_the_restart_topic_tells_the_chief_of_staff_to_pass_on_a_foreign_build() -> None:
    """The foreign-build lines bring one offer of the restart."""
    text = _flat(SKILL / "references" / "topics" / "board-restart.md")
    assert (
        "On `board runs another build`, `board runs a build of chantier <v> older than this notice`"
    ) in text
    assert "offer the restart once, in one line with its cost" in text
