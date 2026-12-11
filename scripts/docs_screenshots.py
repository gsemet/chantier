# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright>=1.49"]
# ///
"""Take the screenshots of docs/web-board/ from the real web board, on the fictional demo.

It copies docs/demo/ to a temporary folder outside the repository, starts `chantier serve` on the
copy (loopback, any free port, the clock fixed), opens the board's pages in Chromium at a laptop
and a phone size, and writes `docs/web-board/<view>-pc.png` and `<view>-phone.png`. The server is
stopped whatever happens. Nothing falls back: a step that fails stops the script.

With no argument it writes the whole set into `docs/web-board/` (not `inbox-all`, which is taken
only when `--views` names it). A PR's before and after use three options: `--out <folder>` (where
the pictures go), `--views a,b` (only those views, by file name without the size, for instance
`config,editor`) and `--checkout <folder>` (run the board, and its demo, of another checkout: the
detached base worktree for the before, the PR's worktree for the after). The same file names come
out of both runs.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

from playwright.sync_api import Page, Route, WebSocketRoute, sync_playwright

_HERE = Path(__file__).resolve().parent.parent


Step = Callable[[Page, str, str], None]


class Cfg:
    """Where to read and write; --checkout, --out and --views change it (one run, one setting)."""

    root: Path = _HERE
    demo: Path = _HERE / "docs" / "demo"
    out: Path = _HERE / "docs" / "web-board"
    only: set[str] | None = None  # the views to take (None: all)


CLOCK = "2026-06-18T10:30:00Z"
SIZES = {"pc": {"width": 1400, "height": 860}, "phone": {"width": 375, "height": 812}}
SURFACE_SHOWN = "/home/demo/planning-surface"  # the surface's name and path in the pictures


NAMED_ONLY = {"inbox-all"}  # no page of the docs shows it: taken only when --views names it


def want(*names: str) -> bool:
    """True when one of these views is to be taken."""
    if Cfg.only is None:
        return not NAMED_ONLY.issuperset(names)
    return any(name in Cfg.only for name in names)


def run(*cmd: str, cwd: Path | None = None, env: dict[str, str] | None = None) -> None:
    subprocess.run(cmd, cwd=cwd, env=env, check=True)


def make_surface(parent: Path) -> Path:
    """A copy of the demo, a git repository, and a bare origin, so the writer shows `synced`."""
    surface = parent / "surface"
    shutil.copytree(Cfg.demo, surface)
    git = (
        "git",
        "-c",
        "core.autocrlf=false",
        "-c",
        "user.name=demo",
        "-c",
        "user.email=demo@example.com",
    )
    # The project's clone holds a chantier.yaml: the repository layer overrides one Copilot role.
    clone = surface / "projects" / "shop-api" / ".repo"
    clone.mkdir()
    (clone / "chantier.yaml").write_text(
        "hosts:\n  copilot:\n    roles:\n      debugger:\n        model: gpt-6.1-terra\n",
        encoding="utf-8",
    )
    run(*git, "init", "-q", "-b", "main", cwd=surface)
    run(*git, "add", "-A", cwd=surface)
    run(*git, "commit", "-q", "-m", "demo", cwd=surface)
    # The surface's origin: a bare repository beside it, so the surface's writer has an upstream
    # to push to and shows `synced` (the board starts it with the server).
    origin = parent / "origin.git"
    run(*git, "init", "-q", "--bare", "-b", "main", str(origin))
    run(*git, "remote", "add", "origin", str(origin), cwd=surface)
    run(*git, "push", "-q", "-u", "origin", "main", cwd=surface)
    run(*git, "remote", "set-head", "origin", "main", cwd=surface)
    return surface


def start_board(surface: Path, home: Path) -> tuple[subprocess.Popen[str], str]:
    env = {
        **{k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"},
        "HOME": str(home),
        "USERPROFILE": str(home),
        "CHANTIER_ROOT": str(surface),
        "CHANTIER_CLAUDE_PROJECTS": str(home / "no-transcripts"),
        "PYTHONUTF8": "1",
    }
    (home / "no-transcripts").mkdir(parents=True, exist_ok=True)
    cli = Cfg.root / "skills" / "chantier" / "scripts" / "cli"
    cmd = [
        "uv",
        "run",
        "--locked",
        "--project",
        str(Cfg.root),
        "chantier",
        "serve",
        "--host",
        "127.0.0.1",
        "--port",
        "0",
        "--clock",
        CLOCK,
    ]
    if not (Cfg.root / ".git").exists() or not cli.exists():
        raise SystemExit("run this from chantier's own checkout")
    proc = subprocess.Popen(
        cmd,
        cwd=surface,
        env=env,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        start_new_session=os.name != "nt",
    )
    assert proc.stdout is not None
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        line = proc.stdout.readline()
        if not line:
            break
        found = re.match(r"board on (\S+) over", line)
        if found:
            return proc, found[1]
    stop(proc)
    raise SystemExit("the board did not print its address")


def stop(proc: subprocess.Popen[str]) -> None:
    """Stop the server and the processes it started (the launcher is not the server)."""
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(proc.pid)], check=False, capture_output=True
        )
    else:
        os.killpg(proc.pid, signal.SIGTERM)
    proc.wait(timeout=30)


def settle(page: Page) -> None:
    page.wait_for_load_state("networkidle")
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(400)


def goto(page: Page, url: str, view: str, project: str) -> None:
    base = url.split("#", 1)[0]
    sep = "&" if "?" in base else "?"
    page.goto(f"{base}{sep}p={project}&v={view}&lang=en")
    page.wait_for_selector("[data-key]", state="attached")
    settle(page)


def shot(page: Page, name: str, size: str) -> None:
    if not want(name):
        return
    Cfg.out.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(Cfg.out / f"{name}-{size}.png"), animations="disabled", caret="hide")
    print(f"wrote {name}-{size}.png")


def fix_board(board: dict) -> None:
    """The board shows the surface's path, a temporary folder of this machine: the pictures show
    this made-up path instead, the same on every run and revealing nothing of the machine. In the
    board's data, `served`, `served_origin` and each project's `repo_path`, `plan_path` and
    `origin` are replaced; the projects' `folder` and `repo` are the demo's own, relative."""
    board["served"] = SURFACE_SHOWN
    board["served_origin"] = "https://github.com/demo/planning-surface"
    for project in board.get("projects", []):
        project["repo_path"] = f"/home/demo/{project['id']}"
        project["origin"] = f"https://github.com/demo/{project['id']}"
        if project.get("plan_path"):
            project["plan_path"] = f"{SURFACE_SHOWN}/{project['folder']}"


def fix_board_call(route: Route) -> None:
    """`board.get` over HTTP: the result's `data` is the board."""
    response = route.fetch()
    body = response.json()
    if isinstance(body.get("data"), dict):
        fix_board(body["data"])
    route.fulfill(response=response, json=body)


def fix_board_socket(ws: WebSocketRoute) -> None:
    """The page's WebSocket, passed through to the real server with the board's data fixed: the
    `result` of each `board.get` call (matched by the call's `id`) and each `board` topic event."""
    server = ws.connect_to_server()
    board_calls: set[str] = set()

    def from_page(message: str | bytes) -> None:
        if isinstance(message, str):
            frame = json.loads(message)
            if frame.get("t") == "call" and frame.get("op") == "board.get":
                board_calls.add(frame["id"])
        server.send(message)

    def from_server(message: str | bytes) -> None:
        if isinstance(message, str):
            frame = json.loads(message)
            board = (frame.get("t") == "result" and frame.get("id") in board_calls) or (
                frame.get("t") == "event" and frame.get("topic") == "board"
            )
            if board and isinstance(frame.get("data"), dict):
                fix_board(frame["data"])
                message = json.dumps(frame)
        ws.send(message)

    ws.on_message(from_page)
    server.on_message(from_server)


def capture(url: str) -> None:
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            for size, viewport in SIZES.items():
                ctx = browser.new_context(
                    viewport=viewport,
                    locale="en-US",
                    timezone_id="UTC",
                    color_scheme="light",
                    reduced_motion="reduce",
                    device_scale_factor=1,
                    is_mobile=size == "phone",
                    has_touch=size == "phone",
                )
                ctx.clock.set_fixed_time("2026-06-18T10:30:00Z")
                ctx.route_web_socket("**/api/v1/ws", fix_board_socket)
                ctx.route("**/api/v1/call/board.get", fix_board_call)
                page = ctx.new_page()
                views(page, url, size)
                ctx.close()
        finally:
            browser.close()


def simple(view: str, project: str, name: str, ready: str | None = None) -> Step:
    """A page opened as is, waiting for `ready` when given, and taken as `name`."""

    def step(page: Page, url: str, size: str) -> None:
        goto(page, url, view, project)
        if ready:
            page.wait_for_selector(ready)
            settle(page)
        shot(page, name, size)

    return step


def inbox(project: str, name: str) -> Step:
    """The Notifications page in a taller view, so what follows the list (the Recent activity
    card) is in the picture. It waits for nothing of the card: a base checkout may have none."""

    def step(page: Page, url: str, size: str) -> None:
        goto(page, url, "inbox", project)
        page.wait_for_selector(".inbox")
        page.set_viewport_size({"width": SIZES[size]["width"], "height": 1700})
        settle(page)
        shot(page, name, size)
        page.set_viewport_size(SIZES[size])

    return step


WIDE = ("timeline", "gantt", "kanban")  # the tabs that take the whole screen on a phone


def tab(name: str) -> Step:
    """A tab of the Batch page: at pc size every tab; on a phone only the Timeline, the Gantt and
    the Kanban (a phone opens on the Graph tab), the page scrolled so that the view takes the whole
    screen, its thin bar at the top."""

    def step(page: Page, url: str, size: str) -> None:
        if size != "pc" and name not in WIDE:
            return
        goto(page, url, "batch&t=" + name, "shop-api")
        page.wait_for_selector(
            ".tl .blk, .gt-svg *, .tcards .card, .graph svg.edges path.head, .bkanban .board",
            state="attached",
        )
        settle(page)
        if size != "pc":
            page.locator(".vframe").evaluate("el => el.scrollIntoView({block: 'start'})")
            page.wait_for_timeout(300)
        shot(page, "batch-" + name, size)

    return step


def views(page: Page, url: str, size: str) -> None:
    for name, step in STEPS.items():
        if want(name):
            step(page, url, size)


def config(page: Page, url: str, size: str) -> None:
    goto(page, url, "config", "shop-api")
    page.wait_for_selector('.config[data-key="config"]')
    settle(page)
    if size == "pc":
        # The page scrolls inside its pane: show the Copilot section (its table, with the rows a
        # repository file overrides, and its open list of models with their plans), in a taller
        # view.
        page.set_viewport_size({"width": SIZES["pc"]["width"], "height": 1500})
        page.locator("details.catalog").evaluate("el => { el.open = true; }")
        page.locator("section.host").nth(1).evaluate("el => el.scrollIntoView({block: 'start'})")
        page.wait_for_timeout(300)
    shot(page, "config", size)
    if size == "pc":
        page.set_viewport_size(SIZES["pc"])


def panel(page: Page, url: str, size: str) -> None:
    goto(page, url, "batch&t=kanban", "shop-api")  # the page keeps the last tab it showed
    page.locator('[data-key="node-open-c:CR-145"], [data-key^="open-c:CR-145"]').first.click()
    page.wait_for_selector('[data-key^="file-"]')
    settle(page)
    shot(page, "panel", size)


def writer(page: Page, url: str, size: str) -> None:
    goto(page, url, "home", "*")
    pill = page.locator('[data-key="writer-pill"], [data-key="writer-dot"]')
    # the writer's first cycle sets `synced`; the page shows it at its next refresh
    page.wait_for_selector(".adot.synced", state="attached")
    pill.locator("visible=true").first.click()
    page.locator(".apop").locator("visible=true").first.wait_for()
    settle(page)
    shot(page, "writer", size)


def editor(page: Page, url: str, size: str) -> None:
    goto(page, url, "triage", "shop-api")
    page.locator('[data-open^="i:"][data-open*="saved-addresses"]').locator(
        "visible=true"
    ).first.click()
    page.wait_for_selector('[data-key^="file-"]', state="attached")
    page.locator('[data-file$="03-change-spec.md"]').locator("visible=true").first.click()
    page.locator('[data-key="edit-start"]').locator("visible=true").first.click()
    page.wait_for_selector("textarea")
    settle(page)
    shot(page, "editor", size)


def new_dialog(page: Page, url: str, size: str) -> None:
    goto(page, url, "triage", "shop-api")
    page.get_by_role("button", name="+ New").locator("visible=true").first.click()
    page.wait_for_selector("dialog[open]")
    settle(page)
    shot(page, "new", size)


def picker(page: Page, url: str, size: str) -> None:
    goto(page, url, "home", "shop-api")
    page.locator('[data-menu="toggle"]').locator("visible=true").first.click()
    page.locator('.menu[role="menu"]').locator("visible=true").first.wait_for()
    settle(page)
    shot(page, "picker", size)


def selection(page: Page, url: str, size: str) -> None:
    if size != "phone":
        return
    goto(page, url, "triage", "shop-api")
    for index in range(2):
        page.locator(".pi").locator("visible=true").nth(index).click(position={"x": 6, "y": 6})
    page.wait_for_selector(".selbar")
    settle(page)
    shot(page, "triage-selection", size)


STEPS = {
    "home": simple("home", "*", "home"),
    "project": simple("home", "shop-api", "project"),
    "inbox": inbox("shop-api", "inbox"),
    "inbox-all": inbox("*", "inbox-all"),
    "help": simple("help", "shop-api", "help", ".help"),
    "batch": simple("batch", "shop-api", "batch"),
    "batch-graph": tab("graph"),
    "batch-timeline": tab("timeline"),
    "batch-gantt": tab("gantt"),
    "batch-kanban": tab("kanban"),
    "batch-cards": tab("cards"),
    "triage": simple("triage", "shop-api", "triage"),
    "costs": simple("costs", "mobile-app", "costs"),
    "config": config,
    "panel": panel,
    "editor": editor,
    "new": new_dialog,
    "writer": writer,
    "picker": picker,
    "triage-selection": selection,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Take the web board's screenshots on the demo.")
    parser.add_argument(
        "--out", type=Path, help="the folder for the pictures (default: docs/web-board/)"
    )
    parser.add_argument(
        "--views", help="only these views, by file name without the size, e.g. config,editor"
    )
    parser.add_argument("--checkout", type=Path, help="run the board and the demo of this checkout")
    args = parser.parse_args()
    if args.checkout:
        Cfg.root = args.checkout.resolve()
        Cfg.demo = Cfg.root / "docs" / "demo"
    if args.out:
        Cfg.out = args.out.resolve()
    if args.views:
        Cfg.only = {v.strip() for v in args.views.split(",") if v.strip()}
    run(sys.executable, "-m", "playwright", "install", "chromium")
    work = Path(tempfile.mkdtemp(prefix="chantier-docs-"))
    proc: subprocess.Popen[str] | None = None
    try:
        surface = make_surface(work)
        home = work / "home"
        home.mkdir()
        proc, url = start_board(surface, home)
        capture(url)
    finally:
        if proc is not None:
            stop(proc)
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
