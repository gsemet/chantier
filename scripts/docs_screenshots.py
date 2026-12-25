# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright>=1.49"]
# ///
"""Take the screenshots of docs/chantier-web/ from the real Chantier Web, on the fictional demo.

It copies docs/demo/ to a temporary folder outside the repository, starts `chantier board` on the
copy (loopback, any free port, the clock fixed), opens the board's pages in Chromium at a laptop
and a phone size, and writes `docs/chantier-web/<view>-pc.png` and `<view>-phone.png`. The server is
stopped whatever happens. Nothing falls back: a step that fails stops the script.

With no argument it writes the whole set into `docs/chantier-web/` (not `inbox-all`, which is taken
only when `--views` names it). A PR's before and after use three options: `--out <folder>` (where
the pictures go), `--views a,b` (only those views, by file name without the size, for instance
`config,editor`) and `--checkout <folder>` (run the board, and its demo, of another checkout: the
detached base worktree for the before, the PR's worktree for the after). The same file names come
out of both runs.

The audit of a narrow window (CR-634) uses more options. `--widths 375,600,760,900,1100` takes every
view (the missing ones too: PRs, History, Dashboard, Configuration's Limits and Timing, a Costs
batch not finished, a closed batch) at each width as a desktop (mouse) window `--height` tall (800),
into `<view>-w<width>.png`; `--lang en|fr` sets the board's language; `--hide-sidebar` hides the
sidebar on a window wider than 1000px (at 1000px and below the menu is at the bottom, whatever this
option says), so a page shows the width it has with no sidebar beside it; `--collapse-sidebar`
presses the sidebar's control, so a window wider than 1000px shows the strip of icons. Without
`--widths` the run takes the same pictures as before. `scripts/web_narrow_audit.py` measures the
same pages.
"""

from __future__ import annotations

import argparse
import getpass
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
from typing import ClassVar

from playwright.sync_api import Page, Route, WebSocketRoute, sync_playwright

_HERE = Path(__file__).resolve().parent.parent


Step = Callable[[Page, str, str], None]


class Cfg:
    """Where to read and write; --checkout, --out and --views change it (one run, one setting)."""

    root: Path = _HERE
    demo: Path = _HERE / "docs" / "demo"
    out: Path = _HERE / "docs" / "chantier-web"
    only: set[str] | None = None  # the views to take (None: all)
    widths: list[int] | None = None  # the audit's widths (None: the laptop and the phone)
    height: int = 800  # the audit windows' height
    lang: str = "en"  # the board's language: en or fr
    hide_sidebar: bool = False  # a wide window with no sidebar beside the page
    collapse_sidebar: bool = False  # a wide window with the sidebar collapsed to its strip
    scrub: ClassVar[
        list[tuple[str, str]]
    ] = []  # real text of this machine, and the made-up text shown
    write: bool = True  # False: take no picture (the measuring script only reads the pages)
    hook: Callable[[Page, str, str], None] | None = None  # called once a view is ready


CLOCK = "2026-06-18T10:30:00Z"
SIZES = {"pc": {"width": 1400, "height": 860}, "phone": {"width": 375, "height": 812}}
SURFACE_SHOWN = "/home/demo/planning-surface"  # the surface's name and path in the pictures


NAMED_ONLY = {"inbox-all"}  # no page of the docs shows it: taken only when --views names it
# The views only the audit takes (with --widths, or when --views names them): no page of the docs
# shows them, so the default run does not.
AUDIT_ONLY = {
    "prs",
    "history",
    "history-all",
    "dashboard",
    "dashboard-spending",
    "dashboard-all",
    "dashboard-all-spending",
    "costs-open",
    "batch-closed",
}


def want(*names: str) -> bool:
    """True when one of these views is to be taken."""
    if Cfg.only is None:
        if Cfg.widths is not None:
            return True
        return not (NAMED_ONLY | AUDIT_ONLY).issuperset(names)
    return any(name in Cfg.only for name in names)


def sizes() -> dict[str, dict[str, int]]:
    """The windows to open: the laptop and the phone, or one desktop window per audit width."""
    if Cfg.widths is None:
        return SIZES
    return {f"w{w}": {"width": w, "height": Cfg.height} for w in Cfg.widths}


def run(*cmd: str, cwd: Path | None = None, env: dict[str, str] | None = None) -> None:
    subprocess.run(cmd, cwd=cwd, env=env, check=True)


def second_batch(surface: Path) -> None:
    """The Batches page shows one column per open batch, and the demo has one. This copy of the demo
    (never `docs/demo/` itself) gets a second, docs-portal's: shop-api's batch with fewer CRs,
    another id and another spend."""
    source = surface / "projects" / "shop-api" / "changes" / "4-batch"
    target = surface / "projects" / "docs-portal" / "changes" / "4-batch"
    shutil.copytree(source, target)
    shutil.rmtree(target / "1-pending")
    (target / "1-pending").mkdir()
    for number in ("143", "145", "149"):
        for gone in (target / "2-actives").glob(f"{number}-*"):
            shutil.rmtree(gone)
    kept = {
        path.name.split("-", 1)[0]
        for folder in ("2-actives", "3-done")
        for path in (target / folder).iterdir()
    }
    record = json.loads((target / "batch.json").read_text(encoding="utf-8"))
    record.update({"id": "batch-02", "spent_usd": 18.4, "budget_usd": 60.0, "slots": 2})
    record["orders"] = []
    record["crs"] = [c for c in record["crs"] if c["id"].removeprefix("CR-") in kept]
    (target / "batch.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    lines = []
    for line in (target / "events.jsonl").read_text(encoding="utf-8").splitlines():
        event = json.loads(line)
        if event.get("cr") is None or str(event["cr"]).removeprefix("CR-") in kept:
            if "crs" in event:
                event["crs"] = [c for c in event["crs"] if c.removeprefix("CR-") in kept]
            lines.append(json.dumps(event))
    (target / "events.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def make_surface(parent: Path) -> Path:
    """A copy of the demo, a git repository, and a bare origin, so the planning sync shows
    `synced`."""
    surface = parent / "surface"
    shutil.copytree(Cfg.demo, surface)
    second_batch(surface)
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
    # The surface's own file describes made-up machines: the Configuration page lists them.
    (surface / "chantier.yaml").write_text(
        "environments:\n"
        "  - name: Workstation\n    main: yes\n    tags: [linux, fast]\n    slots: 3\n"
        "  - name: Laptop\n    tags: [mac]\n    slots: 1\n    about: often closed in the evening\n",
        encoding="utf-8",
    )
    run(*git, "init", "-q", "-b", "main", cwd=surface)
    run(*git, "add", "-A", cwd=surface)
    run(*git, "commit", "-q", "-m", "demo", cwd=surface)
    # The surface's origin: a bare repository beside it, so the planning sync has an upstream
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
        "board",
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
    # a page still drawing its "Loading..." line is not ready (it is not taken for a page)
    page.wait_for_function(
        "() => !/^(Loading|Chargement)/m.test(document.querySelector('.main')?.innerText ?? '')",
        timeout=20000,
    )
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(400)


def goto(page: Page, url: str, view: str, project: str) -> None:
    base = url.split("#", 1)[0]
    sep = "&" if "?" in base else "?"
    page.goto(f"{base}{sep}p={project}&v={view}&lang={Cfg.lang}")
    page.wait_for_selector("[data-key]", state="attached")
    if Cfg.hide_sidebar:
        page.evaluate(
            "() => { const s = new CSSStyleSheet(); s.replaceSync("
            "'aside.side{display:none!important}.app{grid-template-columns:1fr!important}');"
            " document.adoptedStyleSheets = [...document.adoptedStyleSheets, s]; }"
        )
    if Cfg.collapse_sidebar:
        fold = page.locator("#side-fold")
        # the control exists where the sidebar does (not at 1000px of window or less); the choice is
        # kept in the page's storage, so a later page of the run is already collapsed
        if fold.is_visible() and page.locator(".app.folded").count() == 0:
            fold.click()
            page.wait_for_selector(".app.folded")
    settle(page)


def shot(page: Page, name: str, size: str) -> None:
    if not want(name):
        return
    if Cfg.hook is not None:
        Cfg.hook(page, name, size)
    if not Cfg.write:
        return
    Cfg.out.mkdir(parents=True, exist_ok=True)
    text = page.inner_text("body")
    for private in (getpass.getuser(), str(Path.home())):
        if private and private.lower() in text.lower():
            raise SystemExit(f"{name}-{size}: the page shows {private!r}: add it to the scrub")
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


def set_scrub(work: Path) -> None:
    """What the server may print of this machine (the temporary folder, which holds the user's
    name, as a path, as JSON, and as the transcripts folder's dashed name) becomes made-up text."""
    shown = "/home/demo/tmp"
    dashed = re.sub(r"[^A-Za-z0-9]", "-", str(work))
    raw = str(work)
    Cfg.scrub = [
        (json.dumps(raw)[1:-1], shown),
        (raw, shown),
        (raw.replace("\\", "/"), shown),
        (dashed, "-home-demo-tmp"),
    ]


def scrubbed(text: str) -> str:
    for real, shown in Cfg.scrub:
        text = text.replace(real, shown)
    return text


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
            message = scrubbed(message)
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
            for size, viewport in sizes().items():
                ctx = browser.new_context(
                    viewport=viewport,
                    locale="fr-FR" if Cfg.lang == "fr" else "en-US",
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
        tall = Cfg.widths is None  # the audit keeps its window's height
        if tall:
            page.set_viewport_size({"width": SIZES[size]["width"], "height": 1700})
        settle(page)
        shot(page, name, size)
        if tall:
            page.set_viewport_size(SIZES[size])

    return step


def batches(page: Page, url: str, size: str) -> None:
    """The Batches page of All projects: one column per open batch, each with its graph."""
    goto(page, url, "batches", "*")
    page.wait_for_selector(".batches .bcol .graph")
    settle(page)
    shot(page, "batches", size)


WIDE = ("timeline", "gantt", "kanban")  # the tabs that take the whole screen on a phone


def tab(name: str) -> Step:
    """A tab of the Batch page: at pc size every tab; on a phone only the Timeline, the Gantt and
    the Kanban (a phone opens on the Graph tab), the page scrolled so that the view takes the whole
    screen, its thin bar at the top."""

    def step(page: Page, url: str, size: str) -> None:
        if size == "phone" and name not in WIDE:
            return
        goto(page, url, "batch&t=" + name, "shop-api")
        page.wait_for_selector(
            ".tl .blk, .gt-svg *, .tcards .card, .graph svg.edges path.head, "
            ".dagnode, .bkanban .board",
            state="attached",
        )
        settle(page)
        if size == "phone":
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
        # The page scrolls inside its pane: a taller view holds the flows of the team down to the
        # editor of the focused role and the flows after it.
        page.set_viewport_size({"width": SIZES["pc"]["width"], "height": 1500})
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


def plansync(page: Page, url: str, size: str) -> None:
    goto(page, url, "home", "*")
    pill = page.locator(
        '[data-key="plansync-pill"], [data-key="plansync-dot"], [data-key="plansync-side-dot"]'
    )
    # the planning sync's first cycle sets `synced`; the page shows it at its next refresh
    page.wait_for_selector(".adot.synced", state="attached")
    if pill.locator("visible=true").count() == 0:
        return  # a sidebar hidden on a wide window leaves no button for the planning sync's panel
    pill.locator("visible=true").first.click()
    page.locator(".apop").locator("visible=true").first.wait_for()
    settle(page)
    shot(page, "plansync", size)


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


NEW_LABEL = {"en": "+ New", "fr": "+ Nouveau"}


def new_dialog(page: Page, url: str, size: str) -> None:
    goto(page, url, "triage", "shop-api")
    button = page.get_by_role("button", name=NEW_LABEL[Cfg.lang]).locator("visible=true")
    if button.count() == 0:
        return  # a sidebar hidden on a wide window leaves no button
    button.first.click()
    page.wait_for_selector("dialog[open]")
    settle(page)
    shot(page, "new", size)


def picker(page: Page, url: str, size: str) -> None:
    goto(page, url, "home", "shop-api")
    toggle = page.locator('[data-menu="toggle"]').locator("visible=true")
    if toggle.count() == 0:
        return  # a sidebar hidden on a wide window leaves no project button
    toggle.first.click()
    page.locator('.menu[role="menu"]').locator("visible=true").first.wait_for()
    settle(page)
    shot(page, "picker", size)


def selection(page: Page, url: str, size: str) -> None:
    if size == "pc":
        return
    goto(page, url, "triage", "shop-api")
    for index in range(2):
        page.locator(".pi").locator("visible=true").nth(index).click(position={"x": 6, "y": 6})
    page.wait_for_selector(".selbar")
    settle(page)
    shot(page, "triage-selection", size)


def dashboard(project: str, name: str, spending: bool = False) -> Step:
    """The Dashboard (a project, or All projects), on Productivity or on Spending."""

    def step(page: Page, url: str, size: str) -> None:
        goto(page, url, "dashboard" + ("&dt=spending" if spending else ""), project)
        page.wait_for_selector('[data-key^="dash-tab-"]')
        settle(page)
        shot(page, name, size)

    return step


def config_settings(page: Page, url: str, size: str) -> None:
    """Configuration opened on its Settings (the page from its top is `config`), in a taller view
    so that all of it is in the picture."""
    goto(page, url, "config", "shop-api")
    page.wait_for_selector('.config[data-key="config"]')
    tall = Cfg.widths is None  # the audit keeps its window's height
    if tall:
        height = {"pc": 1250, "phone": 1900}[size]
        page.set_viewport_size({"width": SIZES[size]["width"], "height": height})
    page.locator('[data-jump="settings"]').click()
    settle(page)
    shot(page, "config-settings", size)
    if tall:
        page.set_viewport_size(SIZES[size])


STEPS = {
    "home": simple("home", "*", "home"),
    "project": simple("home", "shop-api", "project"),
    "inbox": inbox("shop-api", "inbox"),
    "inbox-all": inbox("*", "inbox-all"),
    "batches": batches,
    "help": simple("help", "shop-api", "help", ".help"),
    "batch": simple("batch", "shop-api", "batch"),
    "batch-graph": tab("graph"),
    "batch-dag": tab("dag"),
    "batch-timeline": tab("timeline"),
    "batch-gantt": tab("gantt"),
    "batch-kanban": tab("kanban"),
    "batch-cards": tab("cards"),
    "triage": simple("triage", "shop-api", "triage"),
    "costs": simple("costs", "mobile-app", "costs"),
    "config": config,
    "config-settings": config_settings,
    "panel": panel,
    "editor": editor,
    "new": new_dialog,
    "plansync": plansync,
    "picker": picker,
    "triage-selection": selection,
    # the audit's views (AUDIT_ONLY)
    "prs": simple("prs", "shop-api", "prs"),
    "history": simple("history", "shop-api", "history"),
    "history-all": simple("history", "*", "history-all"),
    "dashboard": dashboard("shop-api", "dashboard"),
    "dashboard-spending": dashboard("shop-api", "dashboard-spending", True),
    "dashboard-all": dashboard("*", "dashboard-all"),
    "dashboard-all-spending": dashboard("*", "dashboard-all-spending", True),
    "costs-open": simple("costs", "shop-api", "costs-open", "[data-recompute]:not([disabled])"),
    "batch-closed": simple("batch&b=batch-01", "mobile-app", "batch-closed"),
}


def add_audit_options(parser: argparse.ArgumentParser) -> None:
    """The options of the audit of a narrow window; the measuring script takes the same."""
    parser.add_argument("--widths", help="audit windows, desktop, e.g. 375,600,760,900,1100")
    parser.add_argument("--height", type=int, default=800, help="the audit windows' height")
    parser.add_argument("--lang", choices=("en", "fr"), default="en", help="the board's language")
    parser.add_argument(
        "--hide-sidebar",
        action="store_true",
        help="hide the sidebar of a window wider than 1000px (at 1000px or less the menu is below)",
    )
    parser.add_argument(
        "--collapse-sidebar",
        action="store_true",
        help="collapse the sidebar to its strip of icons (a window wider than 1000px)",
    )


def apply_audit_options(args: argparse.Namespace) -> None:
    if args.widths:
        Cfg.widths = [int(w) for w in args.widths.split(",") if w.strip()]
    Cfg.height = args.height
    Cfg.lang = args.lang
    Cfg.hide_sidebar = args.hide_sidebar
    Cfg.collapse_sidebar = args.collapse_sidebar


def main() -> None:
    parser = argparse.ArgumentParser(description="Take the Chantier Web's screenshots on the demo.")
    parser.add_argument(
        "--out", type=Path, help="the folder for the pictures (default: docs/chantier-web/)"
    )
    parser.add_argument(
        "--views", help="only these views, by file name without the size, e.g. config,editor"
    )
    parser.add_argument("--checkout", type=Path, help="run the board and the demo of this checkout")
    add_audit_options(parser)
    args = parser.parse_args()
    if args.checkout:
        Cfg.root = args.checkout.resolve()
        Cfg.demo = Cfg.root / "docs" / "demo"
    if args.out:
        Cfg.out = args.out.resolve()
    apply_audit_options(args)
    if args.views:
        Cfg.only = {v.strip() for v in args.views.split(",") if v.strip()}
    run(sys.executable, "-m", "playwright", "install", "chromium")
    work = Path(tempfile.mkdtemp(prefix="chantier-docs-"))
    proc: subprocess.Popen[str] | None = None
    try:
        set_scrub(work)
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
