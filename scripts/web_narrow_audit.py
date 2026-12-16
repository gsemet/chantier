# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright>=1.49"]
# ///
"""Measure the Chantier Web's pages in a narrow window, on the fictional demo (CR-634).

It runs the same pages as `docs_screenshots.py` (same demo copy, same server, same clock, same
steps), at the audit widths as desktop windows, and for each page and width reports:

- every element whose right edge is past the main area's right edge, unless a box between the
  element and the main area scrolls sideways (`overflow-x: auto` or `scroll`: a table, a tab bar,
  a chart, Triage's columns), or cuts its text with an ellipsis (a rule of DESIGN.md), or the
  element lies in an SVG (the SVG is the element measured); one a box clips (`overflow-x: hidden`)
  is reported with "(clipped)";
- every CR id (`CR-144`) and figure (`$63.18`, `#14`, `06-18`, `10:15`) broken over two lines
  ("CR-" above "144"), in the text shown;
- any sideways scroll of the page: `document`, `.app` or `.main` wider than they show.

A `fixed` element (a dialog, the selection bar, a toast) is measured against the window.
`--hide-sidebar` hides the sidebar of a window wider than 1000px (the menu is at the bottom at
1000px or less), `--collapse-sidebar` collapses it to its strip of icons. Run it on
the base and on a branch (`--checkout <worktree>`) to compare. Exit code 1 when a page has a
defect, 0 when none; `--report <file>` also writes the table as Markdown (a made-up path only: the
pictures and the table show nothing of the machine).

    uv run --script scripts/web_narrow_audit.py --widths 375,600,760,900,1100 --lang en
"""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import docs_screenshots as ds
from playwright.sync_api import Page

# The browser's side of the measure. Returns {'over': [..], 'scroll': [..], 'main': right edge}.
PROBE = """
() => {
  const main = document.querySelector('.main');
  const app = document.querySelector('.app');
  const mr = main.getBoundingClientRect().right;
  const vw = document.documentElement.clientWidth;
  const out = { over: [], scroll: [], split: [], main: Math.round(mr), window: vw };
  const sideways = (el) => {
    const o = getComputedStyle(el).overflowX;
    return o === 'auto' || o === 'scroll';
  };
  const label = (el) => {
    const cls = typeof el.className === 'string' ? el.className.trim().split(/\\s+/).join('.') : '';
    const key = el.getAttribute('data-key');
    return el.tagName.toLowerCase() + (cls ? '.' + cls : '') + (key ? `[data-key=${key}]` : '');
  };
  const flagged = new Set();
  // `scope` is the element whose descendants are measured, `limit(el)` the right edge they may
  // reach, `left` whether the left edge is measured too (an overlay is placed against the window).
  const scan = (scope, limit, left) => {
    const stop = scope === main ? main : scope.parentElement;
    for (const el of [scope, ...scope.querySelectorAll('*')]) {
      if (el.closest('svg') && el.tagName.toLowerCase() !== 'svg') continue;
      const cs = getComputedStyle(el);
      if (cs.display === 'none' || cs.visibility === 'hidden') continue;
      const r = el.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) continue;
      // visually hidden for a screen reader only (a 1px clipped box): nothing to see or cut
      let sr = false;
      for (let a = el.parentElement; a && a !== stop; a = a.parentElement) {
        const ar = a.getBoundingClientRect();
        const hid = getComputedStyle(a).overflowX !== 'visible';
        if (ar.width <= 1 && ar.height <= 1 && hid) { sr = true; break; }
      }
      if (sr) continue;
      const edge = limit(cs);
      let past = r.right - edge;
      const before = left ? -r.left : -Infinity;
      let boxed = false;
      let clipped = false;
      for (let a = el.parentElement; a && a !== stop; a = a.parentElement) {
        const ac = getComputedStyle(a);
        const hides = ac.overflowX === 'hidden' || ac.overflowX === 'clip';
        const edgeOf = a.getBoundingClientRect().right;
        // a box that scrolls sideways, is panned (`data-pan-box`) or cuts a title with an
        // ellipsis (whole in its `title`, a rule of DESIGN.md) owns what goes past its edge
        const cut = a.hasAttribute('data-pan-box') || ac.textOverflow === 'ellipsis';
        const owns = sideways(a) || (hides && cut);
        if (owns) {
          if (r.right > edgeOf + 1) { boxed = true; break; }
        } else if (hides && r.right - edgeOf > 1) {
          // a box that clips (`overflow: hidden`) cuts off what goes past its own edge
          clipped = true;
          past = Math.max(past, r.right - edgeOf);
        }
      }
      if (boxed) continue;
      if (past <= 1 && before <= 1) continue;
      if (el.parentElement && flagged.has(el.parentElement)) { flagged.add(el); continue; }
      flagged.add(el);
      out.over.push({
        el: label(el) + (clipped ? ' (clipped)' : ''),
        right: Math.round(r.right),
        past: Math.round(Math.max(past, before)),
      });
    }
  };
  scan(main, (cs) => (cs.position === 'fixed' ? vw : mr), false);
  // what floats over the page (a dialog, the picker's menu, the planning sync's panel, the CR
  // panel) is
  // measured against the window: whole on both sides, nothing of it scrolling the page
  const overlays = 'dialog[open], .menu[role="menu"], .apop, .panel.open';
  for (const over of document.querySelectorAll(overlays)) {
    const cs = getComputedStyle(over);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    const r = over.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    scan(over, () => vw, true);
    if (over.scrollWidth > over.clientWidth + 1) {
      const { scrollWidth, clientWidth } = over;
      out.scroll.push({ el: label(over), scrollWidth, clientWidth });
    }
  }
  // a CR id or a figure that a line break cuts in two: its range has boxes on two lines
  const token = /CR-\\d+|[#$]\\d[\\d.,]*|\\b\\d{1,4}[-:/.]\\d{1,4}(?:[-:/.]\\d{1,4})*\\b/g;
  const roots = [main, ...document.querySelectorAll(overlays)];
  const walked = new Set();
  for (const root of roots) {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      if (walked.has(n)) continue;
      walked.add(n);
      const host = n.parentElement;
      if (!host || host.closest('svg, script, style')) continue;
      const hs = getComputedStyle(host);
      if (hs.display === 'none' || hs.visibility === 'hidden') continue;
      if (host.getBoundingClientRect().width === 0) continue;
      for (const m of n.textContent.matchAll(token)) {
        const range = document.createRange();
        range.setStart(n, m.index);
        range.setEnd(n, m.index + m[0].length);
        const rects = [...range.getClientRects()].filter((q) => q.width > 0 && q.height > 0);
        if (rects.length < 2) continue;
        const top = Math.min(...rects.map((q) => q.top));
        const low = Math.max(...rects.map((q) => q.top));
        if (low - top > rects[0].height / 2) {
          out.split.push({ el: label(host), text: m[0] });
        }
      }
    }
  }
  const boxes = [['document', document.documentElement], ['.app', app], ['.main', main]];
  for (const [name, el] of boxes) {
    if (el.scrollWidth > el.clientWidth + 1) {
      out.scroll.push({ el: name, scrollWidth: el.scrollWidth, clientWidth: el.clientWidth });
    }
  }
  return out;
}
"""

SHOWN = 4  # the elements named per row of the table
ROWS: list[tuple[str, int, dict]] = []


def probe(page: Page, name: str, size: str) -> None:
    ROWS.append((name, int(size[1:]), page.evaluate(PROBE)))


def table() -> str:
    lines = [
        "| page | width | past the edge | sideways scroll | broken id or figure |",
        "| --- | --- | --- | --- | --- |",
    ]
    for name, width, found in ROWS:
        over = "; ".join(f"{o['el']} +{o['past']}px" for o in found["over"][:SHOWN])
        if len(found["over"]) > SHOWN:
            over += f"; (+{len(found['over']) - SHOWN} more)"
        scroll = "; ".join(
            f"{s['el']} {s['scrollWidth']}>{s['clientWidth']}" for s in found["scroll"]
        )
        split = "; ".join(f"{x['text']} in {x['el']}" for x in found["split"][:SHOWN])
        if len(found["split"]) > SHOWN:
            split += f"; (+{len(found['split']) - SHOWN} more)"
        lines.append(
            f"| {name} | {width} | {over or 'none'} | {scroll or 'none'} | {split or 'none'} |"
        )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Measure the board's pages in a narrow window.")
    parser.add_argument("--checkout", type=Path, help="run the board and the demo of this checkout")
    parser.add_argument("--views", help="only these views (the names of docs_screenshots.py)")
    parser.add_argument("--report", type=Path, help="also write the table to this Markdown file")
    ds.add_audit_options(parser)
    args = parser.parse_args()
    if args.checkout:
        ds.Cfg.root = args.checkout.resolve()
        ds.Cfg.demo = ds.Cfg.root / "docs" / "demo"
    ds.apply_audit_options(args)
    if ds.Cfg.widths is None:
        ds.Cfg.widths = [375, 600, 760, 900, 1100]
    if args.views:
        ds.Cfg.only = {v.strip() for v in args.views.split(",") if v.strip()}
    ds.Cfg.write = False
    ds.Cfg.hook = probe
    ds.run(sys.executable, "-m", "playwright", "install", "chromium")
    work = Path(tempfile.mkdtemp(prefix="chantier-audit-"))
    proc = None
    try:
        ds.set_scrub(work)
        surface = ds.make_surface(work)
        home = work / "home"
        home.mkdir()
        proc, url = ds.start_board(surface, home)
        ds.capture(url)
    finally:
        if proc is not None:
            ds.stop(proc)
        shutil.rmtree(work, ignore_errors=True)
    out = table()
    print(out)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(out + "\n", encoding="utf-8")
    bad = [row for row in ROWS if row[2]["over"] or row[2]["scroll"] or row[2]["split"]]
    print(f"\n{len(ROWS)} page and width pairs measured, {len(bad)} with a defect")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
