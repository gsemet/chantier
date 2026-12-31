# Chantier Web's design rules

The rules every page of Chantier Web (the page of the Chantier Board in the browser, header and tab "Chantier Web") follows, and the features no design pass may lose. Any change
under `skills/chantier/scripts/cli/src/chantier/clients/web/` reads this file first and keeps it true
(`AGENTS.md` says the same). `css/tokens.css` is the single source of every value; this file holds
the rules and a table of the tokens, and a test (`tests/test_board_design.py`, in `just check`)
fails when the table and `tokens.css` disagree.

## Rules

- **Tokens.** Every colour, radius, spacing and type size is a token of `css/tokens.css`; a sheet
  names it through `var()` and writes no literal. A margin, a padding or a gap takes a `space`
  token, or a `size` token for a frame's offset (`--bar-height`); a radius takes a `radius` token;
  a font size a `type` token. Allowed as they are: `0`, `auto`, `inherit`, `initial`, `unset`, and
  `calc()` of tokens with unitless numbers (a negative margin is `calc(-1 * var(--space-2))`). A
  custom property declared in a view sheet holds an angle, an opacity or a width, never a value of
  those kinds (test).
- **No side accent border.** No element has a border on its left or right side only, by any means
  (a `border-left`, `border-right` or `border-inline*` declaration, a one-side inset shadow, a
  pseudo-element bar), above all one that follows a rounded corner. One exception: a plain
  straight separator between two regions of a page (the sidebar's edge, the drawer tree's edge,
  the Batch stack rail): `1px solid` in a separator colour (`--line`, `--side-line`), on an element
  with no radius, never on a component. A card shows its priority with the priority chip (test).
- **Components.** A component (card, column, chip) is styled in its own sheet only, with its
  variants. A page's sheet only lays components out (its grid or flex container, gaps, and on a
  component only placement and size: `grid-*`, `flex*`, `order`, `*-self`, `width`, `min-width`,
  `max-width`, `height`, `min-height`, `max-height`, `overflow*`, `scroll-snap-*`, `margin*`), and
  never restyles one (test).
- **One card, one column, one chip.** Every card is built by `js/ui/card.js` (test): a hairline all
  around, no side accent, the priority chip, when the item has a priority, first in its top row at
  the top left, then, on a Triage card, a plain round grill dot (about 9px: grey raw, amber in grill,
  green specified, violet automatable; its stage word stays in the card's grey text, and the legend
  and the column counts use the same dot), then the CR's destination chip "→ batch-N" when the CR is
  marked for the open batch (`.tag.dest`, the look of the `3-ready` chip: `--accent-tint` fill,
  `--accent` text; a variant of the chip). Every board column (Triage, the Batch page's Kanban) is built by `js/ui/column.js`: a light area, a
  hairline, a plain head (dot, name, count) and a one-line grey sub-line saying what it holds; a
  column that appears on both pages has the same dot colour on both. The chip lives in
  `css/components/chip.css`; the priority chip is Triage's, filled with the priority colour, on
  every card that has a priority (inbox, P1 to P4, 3-ready); a card of a CR in the batch shows in
  that place its batch folder (1-pending, 2-actives, 3-done) in a neutral grey chip, never a
  priority (the Batch graph's card hides it on a phone, where its band says it); a chip used as a filter toggle (Triage's priorities, the Inbox's kinds) is the
  same chip, filled when on, outlined grey when off (`.tag.st.off`), the same size in both states. A lane, built by
  the same module (`lane(parts)`), sits in a column's body and has no dot: a Backlog lane's head is
  its priority chip, its count, its grill counts and its fold chevron; Triage's last column holds two named lanes,
  "Current batch" over "Next batch", each with its name, count, grill counts (Next batch only) and own grey sub-line.
- **One-line titles.** A CR's title in a card, a row or a table cell is drawn on one line, cut with
  an ellipsis, its full text in the element's `title` attribute; the side panel shows it whole
  (test).
- **Words.** Every string the board shows goes through the i18n keys (`t()`, `tn()`), in every
  language file; data (titles, slugs, file contents) is shown as it is.
- **One transport.** The page talks to the server through `js/core/transport.js` only (`call`,
  `subscribe`, `fileUrl`), over the WebSocket of protocol 1, or over HTTP (`POST api/v1/call/<op>`
  and the long-poll) when the socket never opens or the address says `?transport=http`, which the
  sidebar footer shows as " (HTTP)". A view names a published op or topic and no address; no file
  but the transport's three opens a socket (test).
- **A redraw keeps the place.** `js/core/paint.js` is the one place that keeps the viewport across a
  redraw: it keeps the scroll of the painted element, of every scroller that holds it (`.main`) and
  of every element of the markup scrolled above 0, and puts each back where it was. An element is
  found again by its `data-scroll` (a name that wins, kept where it is written), else its
  `data-key`, else its place (its tag and classes, and its rank under its nearest `data-key`
  ancestor), as focus is; a focused text field also keeps its caret and selection. A view needs no
  `data-scroll` and adds no scroll rule of its own for it;
  only a move to another view or project goes to the top (`js/main.js`).
- **The shell's height.** The shell (`.app`, `css/shell.css`) is as tall as the visible viewport
  (`100dvh`, a phone's browser toolbar shown or hidden), never `100vh`; `html` and `body` do not
  scroll, `.main` does. The main area is as tall as the shell, never as the sidebar: where the
  sidebar is taller than the window, the shell scrolls to its end while the main area stays at the
  window's top (a scroll over the main area moves the shell once the main area is at its end). Where
  the menu is at the bottom (1000px of window or less, "The menu") the page is a column: the shell takes what the bottom bar (`.bnav`) leaves and the bar takes
  its own room in the flow, so the main area, and its last item, end at the bar's top. The bar is as
  tall as `--bar-height`, its one source, and every layer that floats above it (the toast,
  `css/dialog.css`; the selection bar, `css/views/postit.css`) is offset by that token, so it clears
  the bar. A view whose columns scroll in themselves (Triage, `.view:has(> .triage)`) is as tall as
  the main area leaves it, at every width (its columns no lower than 200px: `.main` then scrolls to
  them), and so is a live batch's Timeline, Gantt and Kanban (`.view:has(> .batch.fill)`,
  "The Batch views").
- **The reference look.** This file describes the column, the card and the chip in words only; no
  picture ships in the package, and a pull request's screenshots are the visual record.

- **The language button.** The sidebar's foot holds it on a desktop (an icon only in the collapsed
  strip, "The collapsed sidebar"); where the sidebar is hidden
  (1000px or less of window) the phone's top bar (`.phonebar`) holds the same button at its end (`#lang-phone`,
  `.langph`), taking no slot of the bottom bar. Both carry `data-lang` and the same words
  (`lang.switch`), and only one is visible at any width.

- **Links.** Every `a` takes `--link` (`css/base.css`), visited or not, and so does a button or a
  label that is a link (`a.btn`, but not a primary `a.btn.pri`, which keeps white on its ground;
  `a.lbl`): `css/base.css` sets `--lbl-ink` and `--btn-ink`, which `.lbl` and `.btn` read, and a
  `button` or `span` of the same class keeps its colour. A whole row or card that is one link
  (`a.x`, `a.pvrow`, `a.card`) and the gate link inside a PR card (`.gl`) keep the text's colour. A
  CR number (`CR-507`) or a PR or MR number (`#566`, `!12`) the board writes is never cut in two: a
  view passes it through `whole()` (`js/core/dom.js`), which escapes the text and puts each number
  in a `.nw` span (`white-space: nowrap`), so a copied number stays the plain text and a search
  still finds it. Text the board only repeats (titles, reasons, notes, files) is not covered.

## Layout organisation

A page is laid out by the room it has, not by the window, because the sidebar takes 248px of the
window beside it (60px collapsed, "The collapsed sidebar"). `#view` (`.view`) is a size container named `page` (`container: page /
inline-size`, `css/shell.css`) and a page's sheet asks the container: `@container page (max-width:
760px)`. "Page width" below is `.view`'s content box (the window less the sidebar and the paddings).
`css/` holds two page steps, the same in every sheet and in the scripts (`js/core/page-width.js`:
`STACK = 760`, `WIDE = 960`), held equal by a test:

- **760px of page, stacked.** Columns stack, a row of tiles keeps what it can, secondary detail goes
  (a sub-line, a note), the Triage columns swipe, a table that does not fit becomes blocks (each row a
  block, a cell's name above its value, via `data-th`). The Configuration page has no table: its role
  cards go two by two with no arrow.
- **960px of page, the side column goes above or below.** The Costs receipt goes above the data
  (`.cwrap` in a column, the receipt centred, no longer sticky; the figures wrap with
  `repeat(auto-fit, minmax(var(--kpi-min), 1fr))`), and the Batch PR column goes above the view.

What a step may do, in order: wrap, stack, scroll in its own box (a table, a Timeline, a Kanban
board: `overflow-x: auto`), hide secondary detail, and nothing else. A page never cuts what it
shows: `.main` scrolls sideways (`overflow-x: auto`) if one box goes past, so a defect is seen at
once, and `scripts/web_narrow_audit.py` fails on it. A title shortened with an ellipsis keeps its
whole text in `title`.

**The menu.** The menu (the sidebar, the phone's top bar and bottom bar) is a function of the
window, not of a page's room: it moves at **1000px of window** (`@media (max-width: 1000px)`), and at
any width exactly one of the sidebar and the bottom bar is visible: from 1001px the sidebar, at
1000px and below the phone's top bar and the bottom bar. Nothing collapses by itself. A custom
property cannot serve in a media query, so the number is written in each rule and a test keeps them
equal. The sheets whose rule follows it: `shell.css` (the grid in one column, the sidebar hidden, the
phone's top bar and the bottom bar shown, the breadcrumbs hidden, the page's scroller, the header's
place), `sidebar.css`, `crumbs.css`, `plansync.css` (the phone's dot and its panel), `dialog.css`
(the toast above the bar) and `views/batch-views.css` (the view frame's height, "The Batch views").
The menu only moves: the pages keep their wide layout and their container steps. Page content stays
at **760px of window**: `shell.css`'s title row, notice and view padding, `components/card.css`,
`components/column.css`, `batch-nav.css`, `editor.css`, `views/costs-receipt.css` and
`views/costs-stamp.css` (below), the title row's mode switch (`views/batch.css`), the file panel and
its dimmed layer (`components.css`, `panel.css`), `defaultTab` in `js/core/store.js` and `PHONE` in
`js/ui/cr-column.js`.

**The collapsed sidebar.** From 1001px of window the sidebar is open (248px, `--side-width`) or
collapsed to a strip of icons (`--side-strip`, 60px); the shell takes the class `folded` for it
(`js/ui/sidebar-fold.js`) and the main area takes the freed width, the pages laying themselves out
by it through their container steps. One real `<button>` at the sidebar's top, by the project
switcher (`#side-fold`, `data-fold`), present in both states, collapses and expands it; its tooltip
and accessible name say what a press does ("Collapse the sidebar" / "Expand the sidebar"), it has
no `aria-pressed` (its label, which names the action, carries the state), keeps the focus after a
press, and there is no shortcut. It
exists where the sidebar does, so not at 1000px of window or less. The choice is kept in the browser
through the store's `pref` / `setPref` (key `sidebar`, one for every project, "All projects"
included; a storage that throws leaves it to the page's life); with none kept the sidebar is open;
`js/fold-early.js` gives the page its kept state before its first paint. No window width changes the
kept choice: at 1000px or less it has no effect, and a wider window brings the sidebar back as the
user left it. Collapsed:

- each view is its icon alone, in the same order, with the same click and `aria-current`; its tooltip
  and accessible name are the view's name, with its count when it has one; Notifications also
  carries a small mark on its icon while its count is not zero (no other view has a mark);
- the project switcher is the project's mark (on "All projects", its overview mark), with the name
  as tooltip and accessible name; with several projects a click opens the whole menu, 260px wide or
  more, over the main area (never clipped by the strip); with one project it is not a button;
- the planning sync's pill is a dot in the state's colour, titled with the state, as the phone's;
  a click opens the panel, 300px wide, over the main area; a project with no planning surface has
  none;
- the data line is hidden, "No data yet" included, but for two states, where an icon stands in its
  place with the whole line as tooltip and accessible name: the Chantier Board is unreachable (the
  icon goes when it answers again) and the Chantier Board was upgraded (it stays as long as the line
  does); one icon at a time, the upgraded one when both are true;
- the language button is its icon, the word it shows when expanded being its tooltip and accessible
  name; the section words ("Views", "Sync") are not shown, and the `nav` keeps its accessible name.

**The touch screen** keeps its own window step, `(max-width: 1100px) and (pointer: coarse)`
("The Batch views"), and `css/views/costs-receipt.css` and `costs-stamp.css` keep their
`@media (max-width: 760px)` rules: "Copy as image" inlines them into an image that has no page
container, and the long image's output does not change.

**The Costs receipt.** The stamp ("NOT FINISHED") follows the receipt's head in the page and sits
below it (`margin-top`, not a place of its own), so a head that wraps pushes the stamp down and never
meets it. A receipt is at most `--ticket-width` wide and as wide as the page when that is less.
"Copy as image" asks on every click, by a small menu under its button, for the short or the long
version, and nothing is remembered. The long one is the whole receipt; the short one leaves out the
detail (the dashed rule, "Detail · per Change Request", the CRs, their sum and the rest) and ends, as
the long one, with the barcode and the thanks. The menu stays open through a redraw, stays in the
page at every width, and closes with no copy on Escape (that menu only), a click outside it, a second
click on the button or leaving the page.

## The last column of Triage

- The last column holds two halves, "current batch" over "next batch" (`3-ready`), always drawn: in
  every mode, with or without a batch.
- Each half is a named lane of `js/ui/column.js`, with its head (name, count; the grill counts on
  "next batch" only) and its own one-line sub-line; `css/views/triage.css` only places the two halves.
- Triage is as tall as the main area leaves it (the shell's rule), so its columns scroll in
  themselves and the page does not grow with them, at every width. The two halves take half of
  the column each and each scrolls in itself, on a phone too, so "next batch" is in view as soon as
  the last column is.
- A head stays in view while the cards under it scroll: a lane's head (a Backlog row, a half of
  the last column) is sticky at the top of the column's scrolling body, on the lane's fill
  (`css/components/column.css`, the column's own sheet; no page rule).
- The top half is greyed (`column-idle`, existing tokens only) with "no running batch" when no
  batch is open, with no card and no statistics; it stays a drop target, and a drop on it goes to
  `3-ready`.
- A card shows where its folder is, and nowhere else. "Current batch" draws the open batch's `1-pending`
  CRs only, as plain cards, neither draggable nor selectable ("waiting for a slot"). A CR marked for
  the open batch (`running_batch` on its item) stays in its Inbox or priority row, with its
  destination chip; the lane only counts it in its sub-line ("batch-36 · running · 2 marked,
  waiting for order"; "batch-15 · paused · no CR in it" with none at all). A drop on the lane
  only marks the CR.
- Below its cards the lane has one line of statistics in `--text-badge`, grey, wrapping: in
  development (`2-actives`), finished (`3-done`), blocked, waiting for you. The four are always
  shown and overlap; "waiting for you" is `crsAwaitingUser` of `js/model/semantics.js`, the rule the
  paused banner uses too.
- "waiting for a slot" is a word in the card's meta line: no new colour, size or icon.

## Tokens

One row per custom property of `css/tokens.css`, in its order. Kind: `colour`, `space`, `radius`,
`type`, `shadow`, `font`, `size` or `other`.

| Token                  | Value                                                                                                                                                                   | Kind   | Use                                                             |
| ---------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------ | --------------------------------------------------------------- |
| `--bg`                 | `#fff`                                                                                                                                                                  | colour | page and panel surface                                          |
| `--panel`              | `#fff`                                                                                                                                                                  | colour | page and panel surface                                          |
| `--side`               | `#f6f9f9`                                                                                                                                                               | colour | sidebar fill, its edge, its hover                               |
| `--side-line`          | `#e3eced`                                                                                                                                                               | colour | sidebar fill, its edge, its hover                               |
| `--side-hover`         | `#edf3f3`                                                                                                                                                               | colour | sidebar fill, its edge, its hover                               |
| `--line`               | `#ececef`                                                                                                                                                               | colour | hairlines (--line, --side-line are the separator colours)       |
| `--line2`              | `#eff0f2`                                                                                                                                                               | colour | hairlines (--line, --side-line are the separator colours)       |
| `--card-line`          | `#ebecef`                                                                                                                                                               | colour | hairlines (--line, --side-line are the separator colours)       |
| `--card-hover`         | `#d6d9de`                                                                                                                                                               | colour | hairlines (--line, --side-line are the separator colours)       |
| `--ink`                | `#1a1c21`                                                                                                                                                               | colour | text ink, three greys                                           |
| `--ink2`               | `#545862`                                                                                                                                                               | colour | text ink, three greys                                           |
| `--ink3`               | `#868a94`                                                                                                                                                               | colour | text ink, three greys                                           |
| `--white`              | `#fff`                                                                                                                                                                  | colour | white                                                           |
| `--chip`               | `#f2f3f5`                                                                                                                                                               | colour | chip and pill fills                                             |
| `--chip-2`             | `#eceef1`                                                                                                                                                               | colour | chip and pill fills                                             |
| `--pill`               | `#f1f2f4`                                                                                                                                                               | colour | chip and pill fills                                             |
| `--hover`              | `#f6f7f8`                                                                                                                                                               | colour | hover and band fills                                            |
| `--hover-soft`         | `#f6f7f8`                                                                                                                                                               | colour | hover and band fills                                            |
| `--band`               | `#f6f7f8`                                                                                                                                                               | colour | hover and band fills                                            |
| `--band-line`          | `#eff0f2`                                                                                                                                                               | colour | hover and band fills                                            |
| `--caption`            | `#8d919a`                                                                                                                                                               | colour | caption, count and separator greys                              |
| `--count`              | `#a3a7af`                                                                                                                                                               | colour | caption, count and separator greys                              |
| `--sep`                | `#c4c7cd`                                                                                                                                                               | colour | caption, count and separator greys                              |
| `--selection`          | `#d6e2fa`                                                                                                                                                               | colour | text selection, scrollbar                                       |
| `--scroll`             | `#cdd1d8`                                                                                                                                                               | colour | text selection, scrollbar                                       |
| `--backdrop`           | `rgb(15 18 28 / 32%)`                                                                                                                                                   | colour | the dimmed layer under the open file panel                      |
| `--warn-ink`           | `#8a5208`                                                                                                                                                               | colour | warning, error and ok ink                                       |
| `--bad-ink`            | `#c03552`                                                                                                                                                               | colour | warning, error and ok ink                                       |
| `--accent`             | `#1d5c63`                                                                                                                                                               | colour | the accent, deep teal, and its shades                           |
| `--accent-dark`        | `#123d42`                                                                                                                                                               | colour | the accent, deep teal, and its shades                           |
| `--accent-mid`         | `#5f8d93`                                                                                                                                                               | colour | the accent, deep teal, and its shades                           |
| `--accent-light`       | `#8fb6ba`                                                                                                                                                               | colour | the accent, deep teal, and its shades                           |
| `--accent-tint`        | `#e9f1f1`                                                                                                                                                               | colour | the accent, deep teal, and its shades                           |
| `--accent-tint-2`      | `#e7f0f0`                                                                                                                                                               | colour | the accent, deep teal, and its shades                           |
| `--accent-line`        | `#d2e3e4`                                                                                                                                                               | colour | the accent, deep teal, and its shades                           |
| `--link`               | `var(--accent)`                                                                                                                                                         | colour | the accent, deep teal, and its shades                           |
| `--pri-1`              | `#1d5c63`                                                                                                                                                               | colour | priority ramp, P1 dark to P4 pale                               |
| `--pri-2`              | `#4a7e83`                                                                                                                                                               | colour | priority ramp, P1 dark to P4 pale                               |
| `--pri-3`              | `#88acb0`                                                                                                                                                               | colour | priority ramp, P1 dark to P4 pale                               |
| `--pri-4`              | `#cfe2e3`                                                                                                                                                               | colour | priority ramp, P1 dark to P4 pale                               |
| `--state-blocked`      | `#d14b5e`                                                                                                                                                               | colour | a state's colour, for its icon, dot or badge                    |
| `--state-working`      | `#4a76d9`                                                                                                                                                               | colour | a state's colour, for its icon, dot or badge                    |
| `--state-ready`        | `#2f9e6b`                                                                                                                                                               | colour | a state's colour, for its icon, dot or badge                    |
| `--state-draft`        | `#a77b4f`                                                                                                                                                               | colour | a state's colour, for its icon, dot or badge                    |
| `--state-local`        | `#8b6bd8`                                                                                                                                                               | colour | a state's colour, for its icon, dot or badge                    |
| `--state-waits`        | `#d08a1f`                                                                                                                                                               | colour | a state's colour, for its icon, dot or badge                    |
| `--state-queued`       | `#a3a7af`                                                                                                                                                               | colour | a state's colour, for its icon, dot or badge                    |
| `--state-merged`       | `#2a7a55`                                                                                                                                                               | colour | a state's colour, for its icon, dot or badge                    |
| `--red`                | `var(--state-blocked)`                                                                                                                                                  | colour | a state's colour by its hue name                                |
| `--blue`               | `var(--state-working)`                                                                                                                                                  | colour | a state's colour by its hue name                                |
| `--green`              | `var(--state-ready)`                                                                                                                                                    | colour | a state's colour by its hue name                                |
| `--brown`              | `var(--state-draft)`                                                                                                                                                    | colour | a state's colour by its hue name                                |
| `--violet`             | `var(--state-local)`                                                                                                                                                    | colour | a state's colour by its hue name                                |
| `--amber`              | `var(--state-waits)`                                                                                                                                                    | colour | a state's colour by its hue name                                |
| `--grey`               | `var(--state-queued)`                                                                                                                                                   | colour | a state's colour by its hue name                                |
| `--ok-ink`             | `var(--state-merged)`                                                                                                                                                   | colour | warning, error and ok ink                                       |
| `--state-working-tint` | `#e7eefb`                                                                                                                                                               | colour | tint of a state, for its chip or badge only                     |
| `--state-ready-tint`   | `#e4f4ec`                                                                                                                                                               | colour | tint of a state, for its chip or badge only                     |
| `--state-blocked-tint` | `#fbe7ea`                                                                                                                                                               | colour | tint of a state, for its chip or badge only                     |
| `--state-waits-tint`   | `#fbf0de`                                                                                                                                                               | colour | tint of a state, for its chip or badge only                     |
| `--state-merged-tint`  | `#e3f1ea`                                                                                                                                                               | colour | tint of a state, for its chip or badge only                     |
| `--state-draft-tint`   | `#f4eee8`                                                                                                                                                               | colour | tint of a state, for its chip or badge only                     |
| `--state-local-tint`   | `#f0ecfa`                                                                                                                                                               | colour | tint of a state, for its chip or badge only                     |
| `--state-queued-tint`  | `var(--chip)`                                                                                                                                                           | colour | tint of a state, for its chip or badge only                     |
| `--queued-bar`         | `#c9cdd6`                                                                                                                                                               | colour | bars, arrows, halos and the Batch graph's grid; the column fill |
| `--edge-line`          | `#c7ccd6`                                                                                                                                                               | colour | bars, arrows, halos and the Batch graph's grid; the column fill |
| `--edge-arrow`         | `#aab1bf`                                                                                                                                                               | colour | bars, arrows, halos and the Batch graph's grid; the column fill |
| `--halo`               | `#dbe5fb`                                                                                                                                                               | colour | bars, arrows, halos and the Batch graph's grid; the column fill |
| `--grid-bg`            | `#fcfcfd`                                                                                                                                                               | colour | bars, arrows, halos and the Batch graph's grid; the column fill |
| `--grid-dot`           | `#dfe2e7`                                                                                                                                                               | colour | bars, arrows, halos and the Batch graph's grid; the column fill |
| `--col-fill`           | `#fbfbfc`                                                                                                                                                               | colour | bars, arrows, halos and the Batch graph's grid; the column fill |
| `--row-hover`          | `#f6f7f8`                                                                                                                                                               | colour | hover and band fills                                            |
| `--drop-fill`          | `var(--accent-tint)`                                                                                                                                                    | colour | Triage: grill-state post-its, the column over a drag            |
| `--drop-edge`          | `var(--accent-light)`                                                                                                                                                   | colour | Triage: grill-state post-its, the column over a drag            |
| `--label-0`            | `#2a56b8`                                                                                                                                                               | colour | a project label's colour, by its place                          |
| `--label-1`            | `#8f5400`                                                                                                                                                               | colour | a project label's colour, by its place                          |
| `--label-2`            | `#1c6e44`                                                                                                                                                               | colour | a project label's colour, by its place                          |
| `--label-3`            | `#7440c0`                                                                                                                                                               | colour | a project label's colour, by its place                          |
| `--label-4`            | `#b02f4b`                                                                                                                                                               | colour | a project label's colour, by its place                          |
| `--label-5`            | `#515867`                                                                                                                                                               | colour | a project label's colour, by its place                          |
| `--dark`               | `#16181d`                                                                                                                                                               | colour | dark surfaces: the selection bar, the toast                     |
| `--dark-button`        | `#2c2f37`                                                                                                                                                               | colour | dark surfaces: the selection bar, the toast                     |
| `--dark-button-hover`  | `#3a3e48`                                                                                                                                                               | colour | dark surfaces: the selection bar, the toast                     |
| `--dark-ink`           | `#fff`                                                                                                                                                                  | colour | dark surfaces: the selection bar, the toast                     |
| `--dark-ink-soft`      | `#c9ccd4`                                                                                                                                                               | colour | dark surfaces: the selection bar, the toast                     |
| `--mark-0`             | `#a02e78`                                                                                                                                                               | colour | a project's mark colour                                         |
| `--mark-1`             | `#1a6c88`                                                                                                                                                               | colour | a project's mark colour                                         |
| `--mark-2`             | `#3a7222`                                                                                                                                                               | colour | a project's mark colour                                         |
| `--mark-3`             | `#8a3aa8`                                                                                                                                                               | colour | a project's mark colour                                         |
| `--mark-4`             | `#666c12`                                                                                                                                                               | colour | a project's mark colour                                         |
| `--mark-5`             | `#1a736d`                                                                                                                                                               | colour | a project's mark colour                                         |
| `--mark-0-tint`        | `#f2e2ec`                                                                                                                                                               | colour | pale tint of a project mark                                     |
| `--mark-1-tint`        | `#dfeaee`                                                                                                                                                               | colour | pale tint of a project mark                                     |
| `--mark-2-tint`        | `#e3ebe0`                                                                                                                                                               | colour | pale tint of a project mark                                     |
| `--mark-3-tint`        | `#efe3f3`                                                                                                                                                               | colour | pale tint of a project mark                                     |
| `--mark-4-tint`        | `#eaeade`                                                                                                                                                               | colour | pale tint of a project mark                                     |
| `--mark-5-tint`        | `#dfebeb`                                                                                                                                                               | colour | pale tint of a project mark                                     |
| `--plansync-synced`    | `#23805a`                                                                                                                                                               | colour | the planning sync's pill and box                                |
| `--plansync-pending`   | `#2f6fb5`                                                                                                                                                               | colour | the planning sync's pill and box                                |
| `--plansync-offline`   | `#8b909c`                                                                                                                                                               | colour | the planning sync's pill and box                                |
| `--plansync-blocked`   | `#c03552`                                                                                                                                                               | colour | the planning sync's pill and box                                |
| `--plansync-ko-fill`   | `#fff4f5`                                                                                                                                                               | colour | the planning sync's pill and box                                |
| `--plansync-ko-ink`    | `#9c2a41`                                                                                                                                                               | colour | the planning sync's pill and box                                |
| `--paper`              | `#fffefb`                                                                                                                                                               | colour | the Costs receipt's paper, lines and ink                        |
| `--paper-line`         | `#efefe9`                                                                                                                                                               | colour | the Costs receipt's paper, lines and ink                        |
| `--paper-rule`         | `#d9dbe0`                                                                                                                                                               | colour | the Costs receipt's paper, lines and ink                        |
| `--paper-sum`          | `#e6e7ea`                                                                                                                                                               | colour | the Costs receipt's paper, lines and ink                        |
| `--paper-cut`          | `#dfe2e7`                                                                                                                                                               | colour | the Costs receipt's paper, lines and ink                        |
| `--paper-scissors`     | `#b0b3ba`                                                                                                                                                               | colour | the Costs receipt's paper, lines and ink                        |
| `--paper-ink`          | `#2a2c31`                                                                                                                                                               | colour | the Costs receipt's paper, lines and ink                        |
| `--paper-grain`        | `repeating-linear-gradient(0deg, rgb(120 110 90 / 2.5%) 0 1px, transparent 1px 3px), repeating-linear-gradient(90deg, rgb(120 110 90 / 2%) 0 1px, transparent 1px 4px)` | other  | the receipt's faint grain                                       |
| `--shadow-ticket`      | `0 1px 2px rgb(22 24 29 / 6%), 0 12px 28px rgb(22 24 29 / 10%)`                                                                                                         | shadow | a shadow of a surface                                           |
| `--shadow-ticket-edge` | `drop-shadow(0 3px 2px rgb(22 24 29 / 6%))`                                                                                                                             | shadow | a shadow of a surface                                           |
| `--ticket-width`       | `420px`                                                                                                                                                                 | size   | the receipt's width                                             |
| `--stamp-hand`         | `#4b3f9e`                                                                                                                                                               | colour | a time card's hand stamp ink                                    |
| `--stamp-rework`       | `var(--state-waits)`                                                                                                                                                    | colour | a time card's rework stamp                                      |
| `--m1`                 | `#d96c4a`                                                                                                                                                               | colour | the Costs card's model colours, in cost order                   |
| `--m2`                 | `#3a7bd5`                                                                                                                                                               | colour | the Costs card's model colours, in cost order                   |
| `--m3`                 | `#1f9d8b`                                                                                                                                                               | colour | the Costs card's model colours, in cost order                   |
| `--m4`                 | `#8b6bd8`                                                                                                                                                               | colour | the Costs card's model colours, in cost order                   |
| `--m5`                 | `#d9a32e`                                                                                                                                                               | colour | the Costs card's model colours, in cost order                   |
| `--m6`                 | `#c4488a`                                                                                                                                                               | colour | the Costs card's model colours, in cost order                   |
| `--m7`                 | `#5b8c3a`                                                                                                                                                               | colour | the Costs card's model colours, in cost order                   |
| `--m8`                 | `#6b7a90`                                                                                                                                                               | colour | the Costs card's model colours, in cost order                   |
| `--spend-chief`        | `#a3a7af`                                                                                                                                                               | colour | the Costs card's chief grey, hatch and over-budget mark         |
| `--spend-hatch`        | `#d6d9de`                                                                                                                                                               | colour | the Costs card's chief grey, hatch and over-budget mark         |
| `--spend-hatch-bg`     | `#f6f7f8`                                                                                                                                                               | colour | the Costs card's chief grey, hatch and over-budget mark         |
| `--spend-over`         | `var(--bad-ink)`                                                                                                                                                        | colour | the Costs card's chief grey, hatch and over-budget mark         |
| `--lane-1`             | `#2f5bb5`                                                                                                                                                               | colour | a Timeline lane's ink: block text, curve, dashed line           |
| `--lane-1-tint`        | `#e6ecf9`                                                                                                                                                               | colour | a Timeline lane's block fill                                    |
| `--lane-2`             | `#8a3aa8`                                                                                                                                                               | colour | a Timeline lane's ink: block text, curve, dashed line           |
| `--lane-2-tint`        | `#f1e5f5`                                                                                                                                                               | colour | a Timeline lane's block fill                                    |
| `--lane-3`             | `#9a4a1c`                                                                                                                                                               | colour | a Timeline lane's ink: block text, curve, dashed line           |
| `--lane-3-tint`        | `#f7e9df`                                                                                                                                                               | colour | a Timeline lane's block fill                                    |
| `--lane-4`             | `#56680f`                                                                                                                                                               | colour | a Timeline lane's ink: block text, curve, dashed line           |
| `--lane-4-tint`        | `#ebefd8`                                                                                                                                                               | colour | a Timeline lane's block fill                                    |
| `--lane-5`             | `#a02e78`                                                                                                                                                               | colour | a Timeline lane's ink: block text, curve, dashed line           |
| `--lane-5-tint`        | `#f5e3ee`                                                                                                                                                               | colour | a Timeline lane's block fill                                    |
| `--lane-6`             | `#17677f`                                                                                                                                                               | colour | a Timeline lane's ink: block text, curve, dashed line           |
| `--lane-6-tint`        | `#deecf1`                                                                                                                                                               | colour | a Timeline lane's block fill                                    |
| `--logo-anthropic`     | `#d97757`                                                                                                                                                               | colour | a provider's mark                                               |
| `--logo-google-blue`   | `#3186ff`                                                                                                                                                               | colour | a provider's mark                                               |
| `--logo-google-green`  | `#08b962`                                                                                                                                                               | colour | a provider's mark                                               |
| `--logo-google-red`    | `#f94543`                                                                                                                                                               | colour | a provider's mark                                               |
| `--logo-google-yellow` | `#fabc12`                                                                                                                                                               | colour | a provider's mark                                               |
| `--shadow-card`        | `0 1px 2px rgb(16 24 40 / 4%), 0 8px 24px -10px rgb(16 24 40 / 14%)`                                                                                                    | shadow | a shadow of a surface                                           |
| `--shadow-card-soft`   | `0 1px 2px rgb(16 24 40 / 3%), 0 6px 18px -10px rgb(16 24 40 / 10%)`                                                                                                    | shadow | a shadow of a surface                                           |
| `--shadow-menu`        | `0 10px 30px rgb(16 24 40 / 12%)`                                                                                                                                       | shadow | a shadow of a surface                                           |
| `--shadow-head`        | `0 1px 8px rgb(16 24 40 / 6%)`                                                                                                                                          | shadow | a shadow of a surface                                           |
| `--shadow-panel`       | `-14px 0 40px rgb(15 18 28 / 14%)`                                                                                                                                      | shadow | a shadow of a surface                                           |
| `--shadow-note`        | `0 1px 1px rgb(0 0 0 / 6%), 0 3px 8px rgb(30 30 50 / 7%)`                                                                                                               | shadow | a shadow of a surface                                           |
| `--shadow-note-hover`  | `0 6px 16px rgb(30 30 50 / 12%)`                                                                                                                                        | shadow | a shadow of a surface                                           |
| `--shadow-float`       | `0 10px 30px rgb(0 0 0 / 25%)`                                                                                                                                          | shadow | a shadow of a surface                                           |
| `--shadow-dialog`      | `0 0 0 1px rgb(20 24 31 / 6%), 0 10px 30px rgb(0 0 0 / 12%)`                                                                                                            | shadow | a shadow of a surface                                           |
| `--shadow-scroll`      | `rgb(16 24 40 / 14%)`                                                                                                                                                   | shadow | the colour of a column's scroll shadow                          |
| `--shade-size`         | `16px`                                                                                                                                                                  | size   | the height of a column's scroll shadow                          |
| `--shade-graph`        | `34px`                                                                                                                                                                  | size   | the height of the Batch graph's scroll shadow                   |
| `--font`               | `"Inter", "Segoe UI Variable Text", "Segoe UI", system-ui, -apple-system, "Helvetica Neue", sans-serif`                                                                 | font   | the board's faces                                               |
| `--mono`               | `ui-monospace, consolas, monospace`                                                                                                                                     | font   | the board's faces                                               |
| `--text`               | `14px`                                                                                                                                                                  | type   | a type size                                                     |
| `--text-small`         | `12px`                                                                                                                                                                  | type   | a type size                                                     |
| `--text-badge`         | `11px`                                                                                                                                                                  | type   | a type size                                                     |
| `--title`              | `24px`                                                                                                                                                                  | type   | a type size                                                     |
| `--title-spacing`      | `-0.02em`                                                                                                                                                               | type   | letter spacing                                                  |
| `--caption-spacing`    | `0.08em`                                                                                                                                                                | type   | letter spacing                                                  |
| `--text-stat`          | `13px`                                                                                                                                                                  | type   | a type size                                                     |
| `--title-phone`        | `24px`                                                                                                                                                                  | type   | a type size                                                     |
| `--space-1`            | `4px`                                                                                                                                                                   | space  | margin, padding and gap                                         |
| `--space-2`            | `8px`                                                                                                                                                                   | space  | margin, padding and gap                                         |
| `--space-3`            | `12px`                                                                                                                                                                  | space  | margin, padding and gap                                         |
| `--space-4`            | `16px`                                                                                                                                                                  | space  | margin, padding and gap                                         |
| `--space-5`            | `24px`                                                                                                                                                                  | space  | margin, padding and gap                                         |
| `--radius-s`           | `6px`                                                                                                                                                                   | radius | a corner radius                                                 |
| `--radius-m`           | `9px`                                                                                                                                                                   | radius | a corner radius                                                 |
| `--radius`             | `16px`                                                                                                                                                                  | radius | a corner radius                                                 |
| `--radius-card`        | `14px`                                                                                                                                                                  | radius | a corner radius                                                 |
| `--radius-nav`         | `8px`                                                                                                                                                                   | radius | a corner radius                                                 |
| `--side-width`         | `248px`                                                                                                                                                                 | size   | a frame's size                                                  |
| `--side-strip`         | `60px`                                                                                                                                                                  | size   | a frame's size                                                  |
| `--panel-width`        | `680px`                                                                                                                                                                 | size   | a frame's size                                                  |
| `--panel-share`        | `45vw`                                                                                                                                                                  | size   | a frame's size                                                  |
| `--pi-w`               | `320px`                                                                                                                                                                 | size   | a frame's size                                                  |
| `--bar-height`         | `73px`                                                                                                                                                                  | size   | a frame's size                                                  |
| `--crumb-height`       | `58px`                                                                                                                                                                  | size   | a frame's size                                                  |
| `--nav-height`         | `36px`                                                                                                                                                                  | size   | a frame's size                                                  |
| `--gap-main`           | `32px`                                                                                                                                                                  | space  | the gap between a page's main regions                           |
| `--kpi-min`            | `150px`                                                                                                                                                                 | size   | a figure card's least width where the figures wrap              |
| `--chart-height`       | `160px`                                                                                                                                                                 | size   | a chart's plot height                                           |

### Off-scale values, kept as they were

Each is the exact value a sheet used before every length was a token, named for it. Folding them
into the scale is a design change of its own.

| Token             | Value    | Kind   | Use                     |
| ----------------- | -------- | ------ | ----------------------- |
| `--space-off-1`   | `1px`    | space  | margin, padding and gap |
| `--space-off-2`   | `2px`    | space  | margin, padding and gap |
| `--space-off-3`   | `3px`    | space  | margin, padding and gap |
| `--space-off-5`   | `5px`    | space  | margin, padding and gap |
| `--space-off-6`   | `6px`    | space  | margin, padding and gap |
| `--space-off-7`   | `7px`    | space  | margin, padding and gap |
| `--space-off-9`   | `9px`    | space  | margin, padding and gap |
| `--space-off-10`  | `10px`   | space  | margin, padding and gap |
| `--space-off-14`  | `14px`   | space  | margin, padding and gap |
| `--space-off-18`  | `18px`   | space  | margin, padding and gap |
| `--space-off-20`  | `20px`   | space  | margin, padding and gap |
| `--space-off-22`  | `22px`   | space  | margin, padding and gap |
| `--space-off-23`  | `23px`   | space  | margin, padding and gap |
| `--space-off-28`  | `28px`   | space  | margin, padding and gap |
| `--space-off-30`  | `30px`   | space  | margin, padding and gap |
| `--space-off-40`  | `40px`   | space  | margin, padding and gap |
| `--space-off-50`  | `50px`   | space  | margin, padding and gap |
| `--space-off-90`  | `90px`   | space  | margin, padding and gap |
| `--radius-off-2`  | `2px`    | radius | a corner radius         |
| `--radius-off-3`  | `3px`    | radius | a corner radius         |
| `--radius-off-4`  | `4px`    | radius | a corner radius         |
| `--radius-off-7`  | `7px`    | radius | a corner radius         |
| `--radius-off-10` | `10px`   | radius | a corner radius         |
| `--radius-pill`   | `999px`  | radius | a corner radius         |
| `--radius-round`  | `50%`    | radius | a corner radius         |
| `--text-off-12-5` | `12.5px` | type   | a type size             |
| `--text-off-13-5` | `13.5px` | type   | a type size             |
| `--text-off-15`   | `15px`   | type   | a type size             |
| `--text-off-15-5` | `15.5px` | type   | a type size             |
| `--text-off-16`   | `16px`   | type   | a type size             |
| `--text-off-17`   | `17px`   | type   | a type size             |
| `--text-off-18`   | `18px`   | type   | a type size             |
| `--text-off-22`   | `22px`   | type   | a type size             |
| `--text-off-34`   | `34px`   | type   | a type size             |
| `--text-off-40`   | `40px`   | type   | a type size             |

## Components

The classes in backticks; a trailing `-*` is a prefix.

| Component | Sheet                             | Builder                    | Classes                                |
| --------- | --------------------------------- | -------------------------- | -------------------------------------- |
| tinycard  | `css/components/card-tiny.css`    | `js/ui/card.js`            | `card-tiny`                            |
| machine   | `css/components/card-machine.css` | `js/views/kanban-cards.js` | `machine`                              |
| dagcard   | `css/components/card-dag.css`     | `js/ui/card.js`            | `card-dag`                             |
| stampcard | `css/components/card-stamp.css`   | `js/ui/card.js`            | `card-stamp`, `card-stamp-*`           |
| rolecard  | `css/components/card-role.css`    | `js/ui/card.js`            | `card-role`, `card-lead`, `card-focus` |
| papercard | `css/components/card-paper.css`   | `js/ui/card.js`            | `card-paper`                           |
| card      | `css/components/card.css`         | `js/ui/card.js`            | `card`, `card-*`                       |
| column    | `css/components/column.css`       | `js/ui/column.js`          | `column`, `column-*`                   |
| chip      | `css/components/chip.css`         | `js/ui/parts.js`           | `tag`, `lbl`, `lab`, `si`, `sb`        |
| chart     | `css/components/chart.css`        | `js/ui/chart.js`           | `chart`, `chart-*`                     |

## Protected features

No design pass removes, flattens or restyles these; a change to one is a change request of its own,
on the user's word.

- The Costs page's paper receipt: warm paper, grain, perforation, scissors
  (`css/views/costs-receipt.css`, the `--paper-*` tokens).
- Its two stamps on a batch that is not closed (`css/views/costs-stamp.css`): the green
  "READY TO CLOSE" / "PRÊT À CLORE" on a paused batch with at least one CR and none open, the red
  "NOT FINISHED" / "PAS FINI" on every other batch not closed.
- The receipt's "Copy as image", whose two versions, short and long, both carry the stamps
  (`js/views/costs-image.js`).
- The Batch page's time card: a paper card, the receipt's paper, ink and shadow, one ruled line per
  round and its rubber stamps tilted (the `paper` variant and the `card-stamp-*` classes of
  `css/components/card-paper.css` and `css/components/card-stamp.css`, built by `js/ui/card.js`;
  `js/views/batch-timecards.js`).

## A batch with no CR yet

A batch opened with no CR (paused, `crs_total` 0, `model/semantics.js`'s `noCrYet`) is drawn with
what exists and no more. The Batch page shows its four figures, the mode in the title row and the page's empty
state (`batch.no_cr_yet`), with no graph, Gantt or time cards. The Home batch card keeps its head,
replaces the bar and its legend by the same line, shows `none yet` under Spent with no meter,
`0/<total>` slots and `—` for the steering sign, never marked late. The Batch page shows the paused banner
(below) above its line. No new colour, size or class.

## The paused banner

A paused batch says so at the top of the Batch page: a banner under the four figures and above the
tabs, on every tab (`js/views/batch.js`). Bold "batch-N is paused", then "No CR is ready for now."
and the CRs that wait for the user with their reasons ("2 CRs wait for you: CR-702 (approval),
CR-703 (answer)."); "No CR is ready" is dropped when a CR is ready to merge or pending, or when every
CR has ended. `--state-waits-tint` fill, `--warn-ink` text, a hairline border and a 10px radius
(`.pbanner`); markup with `role="status"`, no button, not dismissible, its text wraps. On the fill
tabs it takes its own height and the view keeps the rest. A running batch, a closed record and a
project with no batch have none.

## The Batch page's title row

The mode (`<mode> · <steering>`, its sentence in a tooltip at every width), the "States and arrows"
legend and the Stack / Series / Parallel switch sit in the title row, built by
`js/views/batch-head.js` and styled under `.bmode` (the title row is outside `.batch`).

- The mode pill of a stack that records a delivery names it ("Continuous stack", "Final stack"),
  its sentence followed by the delivery's; a stack that records none, a closed record included,
  reads "Stack", as the switch always does.
- No full-width band or legend line sits between the figures and the view switch.
- On a phone the switch and the legend's hint are hidden; the two pills stay.
- On a phone a tip anchors at the slot's left edge, no wider than the slot, so it stays within the
  screen.
- Both pills show `cursor: help`.
- On a live batch, each word of the Stack / Series / Parallel switch carries a tooltip on the legend
  pill's pattern (hover, focus, focus-within; `cursor: help`). The tooltip is anchored at the
  word's right edge, so it stays within the screen. It says how to ask the Site Manager to switch
  (`mode.switch_to`), or "This batch's mode." (`mode.current`). There is none on a closed batch. A
  click does nothing.
- No new colour, size or token.

## The surface's slots

A planning surface can cap the Drivers running at once across all its projects (`surface.slots`). The
server words every reason; the page shows the sentence as it comes, with no words of its own and no
translation. Only the labels ("Surface", "running", "limit") are in `js/i18n`.

- The figure (`js/model/surface-slots.js`): "Surface 5 of 6", or "5 running, limit 3" above the
  limit (`slots.surface.above`), nothing with no limit.
- The Batch page's title row (`batch-head.js`) shows it as a pill beside the mode's, the sentence
  (`slots.reason`) in its tooltip; the slots figure (`batch.js`) and the Home batch card
  (`home-batch.js`) show the figure and the sentence in plain text under the slots.
- The CR the surface holds back (`held_back`) shows its sentence under its title, on its Kanban card
  and graph node (`heldBack` in `ui/parts.js`).
- No new colour, size, token or class: the existing `.mpill`, `.tip`, `small.mut` and `.np`.

## The Batch graph's arrows

- An arrow goes from a CR to the CR that waits for it: it leaves the right edge of the CR, runs in a
  lane beside the column (at its right) and enters the middle of the right edge of the CR that
  waits for it, so it crosses no card, whether the two are neighbours in the column or not; a wait
  that points upward is drawn upward as it is.
- Two arrows whose spans overlap run in two lanes, the shortest nearest the column.
- No lane leaves its column: on the narrow columns of a narrow page the arrowheads are shorter and
  the lanes share the room between them and the column's edge, however close, so no lane runs through
  another CR's head.
- All of a CR's arrows share that point, under one arrowhead drawn once per CR
  (`path.head[data-to]`), never one per arrow.
- Unlit arrows are drawn behind the cards.
- On hover or focus, the lit arrows and their heads are drawn again in `--accent` in a layer above
  the cards (`svg.edges.top`, `z-index` 2, no pointer events), so an arrow can be followed end to
  end.
- Every declared wait is drawn (`edges` of `js/model/semantics.js`, the implied ones included), in
  the one view of the Batch and Batches pages. An arrow whose origin is merged or done is **met**: it
  is dashed and at half opacity (`path.met`), and its end at the origin carries a small ring
  (`circle.ring`, radius 3.5) instead of a plain start; an arrow whose origin is cancelled or
  abandoned stays solid. A closed batch's record draws its recorded dependencies by the same rule, so
  dashed but from a cancelled or abandoned CR, in its Finished band only.
- Hover or focus on a card lights its arrows, their heads and rings (drawn again in the top layer),
  and the cards at their other ends; every other arrow dims. The Gantt keeps its own markers.
- A node's wait count holds every declared wait, and names them in its `title`.
- No new colour.

## The Batch graph's layout

One view draws the Graph for the Batch page's Graph tab (one column) and for the Batches page (one
column per project): `js/views/batch-graph-view.js`, with the drawing of `js/views/batch-graph.js`.

- Each column holds three bands by state, top to bottom, each under its heading with a count:
  Finished (merged, done, cancelled, abandoned), In progress (an open CR that is not queued) and
  Coming (a queued CR). All three are always drawn; a band with no CR says so in one word
  (`batch.none_finished`, `batch.none_progress`, `batch.none_coming`). A closed batch's record draws
  its Finished band only. The mode (stack, series, parallel) changes nothing in the bands.
- The bands are aligned: a band's height is the tallest of the same band over all the columns
  (`--bmin`, measured by the view), so the In progress bands line up across projects.
- Within a band a CR comes after the CRs it waits for (its dependency level over all the batch's
  CRs), ties in record order, never a time. The Finished band is always unfolded.
- One box scrolls (`.gbox`, `data-scroll="graph-box"`), both ways, with the columns' heads sticky at
  its top (`.bhd`); the columns have no scroll of their own. A column's head is the project's name
  and the batch, its state, the CRs merged of the total and the spend. The Batch page's tab has that
  head only where its view is paged ("Narrow: the top of the page stays", below): a wide one has none.
- **Widths.** A ladder of steps per view (many columns: 124, 180, 260, 400, 540; one column: 280,
  400, 540, 720, 960; a single column never above the box's width), set by the `‹ › − +` bar
  (`panControls`), Ctrl and the wheel, and, on several columns, **Narrow columns**; the choice is kept
  (`batchGraphWidthMany`, `batchGraphWidthOne`) and an unknown value gives 400 (many) or 720 (one).
  On several columns of a narrow page ("The Batches page", **Phone**) a step is not a width but a
  number of columns in view, and there an unknown value gives the narrowest step.
  The card changes its variant with its column's width (container query `gin`): below 300px the
  folder chip and the right end go, below 240px the meta line goes, the title takes two lines at
  most (an ellipsis, its whole text in `title`) and the top row wraps instead of pushing the number
  or the state's icon past the card's edge (the batch folder's chip cut with an ellipsis if it must),
  below 160px the card's sides narrow. No step cuts the number, the state's icon or the chip.
- **Centring.** One target: the middle of the In progress band of the page's columns together
  (the boundary of Finished and Coming with no band in progress; the bottom of Finished alone; the
  top of Coming alone), `js/model/centring.js` (`signature`, `scrollFor`, `centreFor`, pure). The
  view follows it after each paint while the states do not change and the box is not resized; the
  user's own vertical scroll stops following and shows **Recentre**, which follows again and centres
  at once. Resizes keep the anchor. On several columns of a narrow page it then moves to the nearest
  place where the heads cover no card in part (`clearScroll`), so the band's middle may be a little
  off the centre; the user's own scroll passes the cards under the heads.
- **Shadows.** A soft fade (`--shadow-scroll`, `--shade-graph`) at the box's top and end while content
  is hidden there (`data-shade` on `.gframe`, no pointer event).
- On a wide Batch page the Graph tab fills the window like the Kanban (`.batch.fill`); on a narrow
  window or a narrow touch screen the view is paged, with no box of its own.
- **Narrow: the top of the page stays** (the Batch page's Graph and DAG, `.batch.stay`,
  `js/views/batch-stay.js`). The page's bar, the title row, the notice, the figures, the paused
  banner, the closed note, the tabs, the line of buttons and the column head stay in sight, as the top
  of the Batches page does; only what is under the head scrolls (`.gunder`, `data-scroll="graph-under"`
  or `"dag-under"`): the drawing, its legend and, at 960px of page and less, the PR column. On a
  narrow touch screen wider than that the PR column stays beside, no taller than the view. No height
  is a number: each part takes what is above it (flex), `.main` keeping its scrollbar's room.
  - **The head** is the Batches page's (`columnHead`, one markup for both): the mark, the project and
    the batch, the state, the CRs merged of the total, the spend. Plain text, no link, the same words
    and colours; static, in a hairline frame of `--radius`, its mark 22px, on one line where the page
    has the room and two where it has not.
  - **A low window** (less than 200px left under the head; `data-low` on `.main`, which no redraw
    replaces): the page scrolls, the title and the figures leave with it, and the line of buttons and
    the head stick together (`.gstuck`) under the page's bar (`.head`, its real height as
    `--head-height` on `.main`, `bindHeight` of `js/ui/header.js`), on the view's opaque ground
    (`--panel`), above the cards and the arrows and below the page's bar, the menus, the tooltips and
    the file panel.
  - **Centring** runs in what is left: the scrolling region, down to the bottom bar where one is over
    it; in a low window, between the stuck head and the bottom bar.
  - In the full page the line of buttons and the head stay above the view's box, which scrolls, and
    the PR column is not shown.
- The state badge shows its word.
- No new colour.

## The Batch DAG

The Batch page's `dag` tab, after the Graph (`js/views/batch-dag.js`, `batch-dag-zoom.js`, the layout
in `js/model/dag-layout.js`, pure; sheets `css/views/batch-dag.css`, `css/components/card-dag.css`).
It draws every wait of the batch, one arrow each, over small cards, top to bottom. A closed batch
draws the same view from its record (`closed`), with no link to the CRs' folders.

- **The strip.** The CRs that wait for none and that none waits for sit on a free strip at the top,
  wrapped in rows, ordered finished, then in progress, then coming (record order inside each group,
  never a time), a dashed line under it. With no wait in the batch the strip is all there is.
- **The layers.** The other CRs are in layers by their dependency level over the whole batch
  (`levels`), an empty level closed up, one layer a row. A wait that spans layers runs through a
  slot in each layer it crosses, so no route crosses a card. A cycle or a wait for a CR outside the
  batch gives no error and no edge to the missing row.
- **Order and placement.** Barycentre sweeps keep the order with the fewest crossings; the cards
  are then packed with at least 20px between two (a slot is 14px wide). The ports of a card's side
  are spread along it, ordered by the next stop of each route, so siblings do not cross.
- **The card** (`card-dag`, variants `dag` and `lines`, 144px by 78px at zoom 1): the number, the
  state's badge and the slug on the top line, the title on two lines at most. A live card opens its
  folder like the others; a closed one does not. No new colour.
- **The arrows** are the Graph's (`svg.edges`: a ring at the waited CR, a head on the waiting one,
  `met` for a wait that is over), one head per wait.
- **The light.** A hover or a focus on a card lights it, the CRs it waits for and those that wait
  for it, and the arrows between them (`light` of `batch-graph.js`); the others dim.
- **Zoom.** CSS `zoom` on the stage through `--dz`, from 0.5 to 1.5, the buttons, Ctrl and the wheel
  (`panControls` with `zoom`); kept as `dagZoom`; in the address `z=` is the percentage (50 to 150).
- **The full page** and the box: as the Graph. One box scrolls (`.dagbox`, `data-scroll="dag-box"`),
  both ways, with the shades at its top and end; on a narrow window or a narrow touch screen the
  view is paged: its column head is drawn and the top of the page stays as the Graph's ("The Batch
  graph's layout"), the stage scrolling under it, sideways too.

## The Batch Timeline

The Timeline is the Batch page's third tab, between the Graph and the Gantt (`js/views/batch-timeline.js`,
its geometry in `js/model/timeline.js`, its sheet `css/views/batch-timeline.css`). It draws the
agents the steering session started, from the batch's `timeline` (`board/times.py`).
A study with a PR has no Coder: its rounds read "Study" here and "study" on its time card.

- One canvas that scrolls sideways and up and down in its own box, 12px a minute at zoom 1 (from the
  scale at which the whole batch fits up to four times that, "The Batch views"), from the first start
  to the "now" line, with 44px of air after it. The view opens on "now" the first time it is drawn in
  a page load, and a live redraw keeps the place; a "now" chip shows while the line is out of view
  and brings it back.
- The lead (the Foreman, or the Site Manager in direct mode) is the first lane, in the accent: a solid
  line while a group of agents runs, dotted between two groups, with the `returned/started` count.
- One lane per CR taken, then the stack driver and the QA drivers. A lane's colour is one of six pairs
  (`--lane-N` ink, `--lane-N-tint` fill, cycling in lane order), read as `currentColor` through the
  lane's class. Never a state colour on a lane: the colour says whose lane it is, the state badge says how
  it went. The one orange on this canvas is the Surface slot box's (below).
- **The slot lines** (`js/views/batch-timeline-slots.js`, its sheet `css/views/batch-timeline-slots.css`):
  between the axis and the lead's lane, on the same scale, one line "Project slots" (`timeline.slots.project`)
  and, when the server gives one, "Surface slots" (`timeline.slots.surface`; null today, so the line is not
  drawn). A line is a label row, stuck to the left edge like the lane heads, over a row of boxes, one per
  stretch of time with the same figures, from its start to its end (the last one to "now"), `used/total`
  in its middle (`?` for an unknown total). The lead's line, the curves and their points, the lanes and
  the canvas height move down by the height of the lines really drawn (none, one or two: `LINE_H`, 42px
  each); the axis stays on top and the pause bands and the "now" line cross the lines. A line is drawn
  only when its list is there and not empty. A box is never wider than its stretch; its text is the longest
  of figures and words, figures, nothing that fits, and stays in view in a box wider than the window
  (`position: sticky` on its text, left and right, so the box clips with `overflow: clip`, never `hidden`, which would make it the scroll container; its outline is an inset shadow, not a border, so a stretch of under 2px is that wide and no wider). Four looks, from tokens only: idle (`0/4`: `--line2` fill, `--line`
  border, `--ink2` text), some free (`3/4`: `--accent-tint`, `--accent-line`, `--accent`), full (`4/4`,
  `3/2`: solid `--accent`, `--panel` text) and, on the Surface line only, surface limit reached (`--state-waits-tint`
  fill, `--state-waits` border, `--warn-ink` text, "full: n in other projects"). The server decides
  `capped` and `held_back`; the page only draws them ("held back" after the Project box's figures,
  which keeps its own colour). The boxes have a tooltip and, hovered or tapped, the read-out line; they
  are not in the arrow navigation. A legend under the view names the looks ("none running", "some free",
  "full", and "surface limit reached" only when the Surface line is drawn). Each look's text is checked at 4.5:1.
- A block is a step, as wide as it lasted. Its text is the longest of its full name or its short name
  that fits; a step under 14px is a pip (8px, or 16px with a count when several run in a row). The
  running step is hatched, has square right corners where it touches the "now" line and carries a point there that pulses slowly
  (no animation under `prefers-reduced-motion`).
- After a hand-back the lane shows a dashed wait up to the next start, the end of the CR or "now", with
  its result badge and how long it waited.
- A recorded pause is a hatched band across the lanes; one over 30 minutes is folded to 150px.
- A start and a return are curves between the lead's line and the lane. With no run selected, hovering
  or focusing a lane lights its curves and dims the others; with one selected, hovering and focusing
  light nothing more (the read-out still follows). At rest the curves are `opacity: 0.42`, dimmed
  0.18, lit 1.
- **The band.** The hours, the slot lines and the lead's lane are one `.tl-band`, `position: sticky;
  top: 0` in the canvas's flow, opaque (`--panel`) over the lanes that pass under it, with a hairline
  (`--line`) as a shadow at its bottom edge (so it adds no height). Its height is what is drawn,
  `AXIS + slot lines + LEAD_H` (82px with none, 124px and 166px with one and two; a closed batch has
  no lead: 30px and the slot lines), set through `data-vars` as `--h` on the box and the band; the box
  takes it as `scroll-padding-top`, so a block reached by the arrow keys is never left behind the
  band. The band repeats the top of the drawing (the second `.tl-svg`, as high as the band, and the pause
  bands) so the "now" line, the lead's line, the forks and the curves cross from the band to the lanes;
  no `data-key` is repeated. It scrolls sideways with the box and holds no `overflow: hidden` (the lead's
  head sticks to the left edge inside it).
- **Selecting runs** (`js/views/batch-timeline-pick.js`). The unit is a run, one passage of an agent
  on a lane, known by `batch|unit|start` (never by the lane's number). A click on a block selects its
  run and replaces the selection, Ctrl or Cmd + click adds or removes it, a click on the only selected
  run or on the background clears, Escape clears last (after the menu, the journal, the page's
  selection, the panel and a help topic), Enter and Ctrl or Cmd + Enter on a focused block are the same
  clicks. A lane head and a slot box leave the selection as it is. The list is held for the batch
  shown and the page load, and each render draws it again (`aria-pressed` on the run's blocks, `lit`
  on its curves in both drawings, a `.lighting` svg, the tints). A selected block has a 2px outline in
  its lane's colour (a pip set off by 1px); its start and end lines are lit; behind the hours a
  `.tl-hl` tint of the lane's colour (`opacity: 0.2`) runs from its start line to its end line, or to
  "now" for an open run; two overlapping runs both show. A closed batch's older one-bar CR selects its
  bar (the tint covers it); a click there opens nothing.
- A drag of the box may start on a block, a dot or a lane head (`bindPan(..., { grab: true })`): a hand
  on a block, the grab elsewhere, the grabbing hand while it moves. Under 5px it is a click as ever
  (focus and click untouched); beyond, it selects and opens nothing.
- The read-out says what the pointer or the focus is on, in the one line above the box where the hint
  is while it says nothing; a block's tooltip says the same.
- The keyboard: the arrows move between blocks and lane heads, which are one tab stop (left and right
  along the page, up and down to the nearest block of the next lane); Enter on a CR's head opens its
  folder. The box is a tab stop of its own, before them, where Left and Right scroll it.
- The colour pairs are checked at 4.5:1 (ink on tint) by the shipped-files test.
- A position and a width go through `data-vars` (`--x`, `--w`), never a `style` attribute (the CSP
  forbids it); a margin cannot take a custom property, so a gap is a spacer element.
- **The lane heads, collapsed.** The "CR column" button of the control bar ("The Batch views") collapses
  the heads: a CR's head keeps its colour square and the CR chip (no title, no state badge), the
  lead's, the stack driver's and the QA drivers' keep their colour square alone. A head's set-back
  near "now" and its `max-width` are those of the collapsed head (`HEAD_SLIM`, 100px), so a head
  still never ends past the canvas. The heads stay in the arrow navigation and Enter on a CR's head
  opens its folder. A collapsed head has the board's tooltip (`.gt-tip`, `role="tooltip"`, the
  Gantt's element and style) that names the task: the CR's title, or a lane's full name; a mouse's
  hover shows it, a touch follows the two-tap rule of "The Batch views".
- On a phone the tab bar scrolls sideways (six tabs) and the selected tab is brought into view; the
  Graph stays the default tab there.
- **A closed batch** (`model/batch-draw.js`, `views/batch-times.js`): the Timeline, the Gantt and the
  time cards read one description, built from the live batch (drawn as before) or from the record
  and `batch.times`. The scale ends on the record's `closed`, on a dashed line labelled "closed"
  with its time (`.now.closed`, `.tk.nowp.closed`, in `--ink3`): no "now" line or pill, no jump
  button, no hatching or pulse, no lead lane, count chip or curve, no slots line. The record's
  lanes keep the live drawing; an older CR is one dashed bar (`.blk.spn`) with a dot per dated
  step (`.mk`, a ring; solid for the end; a number when close dots are one, 12px apart), or the end
  dot alone; a CR with no time has its name and "No time in this batch's record" (`.tlnone`; its Time card adds nothing, as live); a CR
  that never started has no lane. A CR's head is not a link (no opening, no pointer cursor), a tab
  stop all the same. A paragraph above the view says where the times come from and what is missing
  (`.note`).

## The Batch Gantt

The Gantt is the Batch page's fourth tab (`js/views/batch-gantt.js`, its sheet
`css/views/batch-gantt.css`): one line per CR on a real time scale, from the batch's start to "now" (a closed batch's: to its
close).

- **Rows.** The left cell is a two-line row, not a card, rows separated by hairlines. Line 1: the CR
  chip, the state badge, and the PR number, a link to the PR (not linked when its address is not a
  web one; nothing with no PR). Line 2: the title on the row's full width, one line. These four, and
  no batch folder chip. A row opens the CR's folder and lights what it waits for; its PR link opens
  the PR only. Line 1 is one line: the CR's id and the PR number always show whole, and in a narrow
  row the state badge gives way, its word cut with an ellipsis, the full word in its `title`.
- **Bars.** A bar is in its CR's lane colour pair, by the same index as the Timeline's lanes
  (`laneClass`, `js/model/timeline.js`): tint fill, ink outline, one segment per period in a state, a
  gap between two. The open segment is hatched in the lane's ink and runs to the "now" line. A
  started CR with no lane is in the neutral ink (`--ink3`, tint `--line`). Never a state colour on a
  bar: the colour says whose bar it is, the badge says how it went.
- **Markers.** The end mark (merged or done green, cancelled or abandoned grey) and the "not started"
  cross keep their state colours.
- **Tooltip.** One `role="tooltip"` element of the board (`js/views/batch-gantt-tip.js`), styled as
  the title row's tips, over a segment, the end mark or the cross: on hover, and on a tap (a press elsewhere, or leaving the part,
  closes it). A segment says the CR, the state, the span and how long it lasted; the end mark the CR,
  the end state and its time; the cross the CR and "Not started". It stays inside the Gantt's box
  and the window, placed through custom properties (`--tip-x`, `--tip-y`). The parts take no keyboard
  focus: the SVG is hidden from assistive tools and the row is the keyboard's reading of a CR.
- **Arrow origins.** A dependency's arrow is vertical, at the waiting CR's start. It starts with a
  dot (`.ring`, the graph's arrow ring, in the arrow's ink, lit and dimmed with it) on the row of the
  CR it waits for, and a pill beside the dot (`.tag.cr.gt-pill`, `js/views/batch-gantt-pills.js`)
  holds that CR's number, its `title` saying "CR-519 waits for CR-512". When the origin row is out of the
  box's view while part of the arrow is in it, the pill moves along the arrow to the visible end on the
  origin's side, inside the box, and is placed again at each scroll, zoom and redraw through
  custom properties (`--pill-x`, `--pill-y`). When the arrow's x is off screen or under the CR column,
  neither is its pill. Pills that would meet (arrows that share an x, with their origins off screen)
  are stacked one below the other, or one above the other when that fits the box, in the order of
  their origin rows, with no overlap and inside the box, and a pill never lands on a bar's time label
  (`spread`, same file). A closed batch has no arrow, so no dot or pill.
- **A closed batch.** The same rows with no state badge on the batch's own bar, no link and no
  arrow. A CR of the record has its segments and the end mark; an older one a single bar (its
  tooltip says "First recorded step to end" or "PR opened to end") with a dot per dated step
  (`.gt-mk`, in the bar's colour, grouped when closer than 12px) or the end mark alone with "Start
  not recorded" in its tooltip, or the line "No time in this batch's record"; a CR that never started
  keeps the cross. A bar too short for two time labels (`LABELS`, 76px) keeps the end one. The hint is `batch.gantt_hint_closed` (no arrows, no folder). The "closed" line and label (`.gt-now.closed`) stand in for "now". The colour is
  the Timeline's, by the same place in `draw.lanes`.
- **Collapsed.** The "CR column" button ("The Batch views") narrows the left column to the chip's
  width (`--col`, 92px instead of 240px, 220px at 700px or less): a row is the CR chip alone, with no
  state badge, no PR number and no title line, and keeps its `data-id`, its opening and its light.
  Its title is in the same tooltip, placed right of the row (`ui/cr-column.js`); the bars are drawn
  again from the rows' new places.

## The Batch views: height, navigation and zoom

The Timeline, the Gantt and the Kanban tabs of a live batch (`.batch.fill`, `js/views/batch.js`;
sheet `css/views/batch-views.css`); a closed batch's Timeline and Gantt fill the height the same way,
its Kanban is a note. The Graph tab fills the same way when the window is wide and not a narrow
touch screen (its box is the one box, "The Batch graph's layout"), and so does the DAG tab ("The Batch DAG"); otherwise the Graph and the DAG
scroll under the top of the page, which stays ("The Batch graph's layout"), and the time cards and a
closed batch's Kanban note scroll with the page. A closed batch's Timeline, Gantt and time cards are
loaded with their `batch.times` answer; until it comes, or when it fails, the loading or failure
line stands in (the next opening asks again).

**Height.** Outside the narrow touch screen (below), the view takes what is left under the title, the
figures and the tabs, and the page does not scroll: the view ends at the window's end, or at the top of the bottom bar. The shell stays
`100dvh`, never `100vh`; the rest is flex. Each view has one box that scrolls in itself: the
Timeline's canvas and the Gantt both ways, the Kanban's board sideways while each column scrolls its
cards. On a very low window the view keeps 200px, and `.main` scrolls to the end of it; an open PR
panel shrinks to the list's own height or less, never above its cap (below).

**The Kanban column's scroll shadow.** Each Batch Kanban column (`1-pending`, `2-actives`, `3-done`)
that scrolls its cards shows a soft fade (`--shadow-scroll`, `--shade-size`) at the top of its
scrolling part while cards are hidden above, and at the bottom while cards are hidden below; one that
fits, or is empty, shows none, and an end counts as reached within 1px. `ui/shade.js` measures
(scroll in the capture phase, a `ResizeObserver` on the bodies and their cards, again in the tab's
`after`) and sets `data-shade` on `.column-body`; `css/components/column.css` draws it with two
sticky pseudo-elements that add nothing to the scroll length. It takes no pointer event and is no
element for a screen reader. Triage's columns, built by the same `column.js`, have no `data-shade`
and so no shadow.

**The narrow touch screen** (a phone or a touch tablet: `(max-width: 1100px) and (pointer: coarse)`,
one text in `js/views/batch-touch.js` as `NARROW_TOUCH` and in the `@media` rule of
`css/views/batch-views.css`, held equal by a test; a desktop window narrowed with a mouse is not in
it and keeps the rules above). The page scrolls again on these three tabs: the title, the figures,
the tabs and the PR panel stay above the view, and the view's frame is as tall as the scroller's
visible height, `100dvh` (the toolbar of the phone's browser shown or hidden), less `--bar-height`
at 1000px or less (the bottom bar; the scroller is `.app`), the main area's whole height on a
touch tablet beside the sidebar (the scroller is `.main`). Scrolled down to it, the view takes the
whole screen; the breadcrumb bar (`.head`) is static there and scrolls away with the page. The view
catches the top: a proximity scroll snap on the scroller, the frame and the page's top its points,
with no smooth scroll under reduced motion. A move to another view or project goes to the top of
`.main` and of `.app`. The thin bar is the frame's first line, a `button` (`aria-label` "Back to the
top of the page", `batch.view_leave`) at least **32px** tall and the whole width of the frame, with
an arrow up; drawn on this screen only, outside the box, so a drag from it scrolls the page, and a
tap returns the page to its top (smooth unless reduced motion). In the box, one finger pans both
ways (the browser's scroll, `touch-action: pan-x pan-y`) and does not go on to the page at its edge
(`overscroll-behavior: contain`); two fingers, a pinch, zoom the Timeline and the Gantt through their
zoom (`ui/pan-pinch.js`), the buttons staying; the Kanban's board takes the same one finger and the same
pinch, for its own zoom (below), so its box has `touch-action: pan-x pan-y` like the others'.

**The PR column.** One framed item (`.prcol`, `js/views/batch-prs.js`): its header, the PRs to review,
then the drafts under "PRs in draft, not to merge yet", all inside the one frame, the same beside a
view, below it and in the panel. With no PR to review the "nothing" line and the drafts stay inside
it. Above 960px of page it stands beside the view; at 960px of page and less it is a panel above the
view (`.prpanel`, closed by default), and only its header is a button, counting the PRs to review;
the panel is the frame itself, with no second box inside. The item is capped at **40dvh** at every
width, touch included, on every Batch tab that shows it, with one inner scroll (the header stays
visible, sticky) and no cap condition on the page's width; a short list takes its own height. Beside
a view above 960px the cap is the view's height on the Kanban, the Timeline and the Gantt, and the
window's height on the Graph and the time cards. A redraw keeps the list's scroll place (`data-key`,
`paint.js`); the open panel stays as left through redraws and tab changes.

**The line above the box.** The hint, or on the Timeline the read-out while it says something, is one
line with an ellipsis, so it never moves the box (`aria-live="polite"` on the read-out). The view's
buttons end it: left and right, and zoom out and in on the Timeline, the Gantt and the Kanban
(`ui/pan.js`).

**The Kanban's zoom and small cards** (`js/views/batch-kanban-zoom.js`, `batch-kanban-compact.js`).
The zoom scales the whole card, text included, from 50 % to 150 % (CSS `zoom` on `.column`, set by the
custom property `--kz` through `data-vars`), one level for the three columns, 100 % drawn as before;
the bar is always shown, and the buttons, Ctrl+wheel and the pinch change it. The toggle first in the
bar is a `button` with `aria-pressed` and a name and tooltip that say what a press does ("Draw the
cards very small" / "Draw the cards at their normal size"); on, each card is the `tiny` variant
(`css/components/card-tiny.css`): one line, the CR number, the title cut by the width (the full title
as tooltip) and the state icon; a click or Enter opens the folder and the open CR stays marked. Both
choices are kept in the browser through the store's `pref` / `setPref` (keys `kanbanZoom`,
`kanbanCompact`; a storage that throws leaves them to the page's life; an unknown or out-of-range
value gives 100 % and normal cards).

**The CR column** (Timeline, Gantt; the Kanban has none). A real `<button>` in the same `tag off`
style, first of the control group (`ui/cr-column.js`), at every width, with `aria-pressed` (true
when collapsed) and an `aria-label` and `title` that say what a press does ("Collapse the CR
column" / "Expand the CR column"). One choice, open or collapsed, is shared by the two views and
kept in the browser through the store's `pref` / `setPref` (key `crColumn`; a storage that throws
leaves it to the page's life). With no kept choice the width says, live: collapsed at 760px or less
(`defaultTab`'s breakpoint, whatever the pointer), open above; once the button is pressed, the kept
choice wins at every width. A press redraws the view and keeps the scroll place. Collapsed, a head
shows the CR chip alone and its tooltip names the task ("The Batch Timeline", "The Batch Gantt"). A
touch's first tap on a collapsed CR head shows the tooltip and opens nothing; a second tap on the
same CR opens its folder; a tap on another head moves the tooltip; a press elsewhere closes it; a
tap on a lane with no CR number shows its name and opens nothing. A click of a mouse, Enter, and
every tap on an open column open the folder at once; a mouse's hover shows the tooltip.

**Navigation.** Everything that scrolls a box:

- A drag of its background with a mouse or a pen (`grab`, then `grabbing`). A block, a card, a lane
  head, a link or a button is not background, and a drag that moved opens nothing; only the Timeline
  sets the `grab` option, which lets a drag start on a block, a dot or a lane head too (a press that
  moves under 5px is a click). A drag moves one box. A finger scrolls the box itself.
- The left and right buttons, by most of the box's visible width, smooth unless reduced motion is
  asked for. A button at its end is disabled; with nothing to scroll sideways the two are hidden.
- Left and Right while the box itself holds the focus (`tabindex="0"` and an `aria-label`), by the
  same step. Elsewhere the arrows keep their meaning (the Timeline's blocks, the tab bar).
- Shift and the wheel. A vertical wheel without Shift is never turned sideways.

**Zoom** (Timeline, Gantt). From the scale at which the whole batch fits the box up to four times
that of zoom 1, with the two buttons, Ctrl and the wheel (a trackpad's pinch) and, where there is no
touch screen, Safari's gestures; on a narrow touch screen, two fingers. The instant under the pointer stays in place; with the buttons, the
instant at the box's middle. The level is kept for the page load, and every view that zooms (the
Kanban, the Batch graph and the DAG too) writes it in the address, `z=` (below). The Timeline scales the time only:
folds, pips and lanes keep their size, and the ticks thin so their labels stay apart. The Gantt
widens its time area; its CR labels keep their width and stick to the left.

**The zoom in the address** (`js/core/router.js`, `js/model/zoom-address.js`). `z=` is the shown view's
zoom, written only when it is not the view's default, for the Batch page's Timeline, Gantt, Kanban,
Graph and DAG tabs and for the Batches page: the Timeline's and the Gantt's factor, the Kanban's and the DAG's percentage
(50 to 150), the Graph's column width in pixels, as short decimals. A zoom change (button, Ctrl and
wheel, pinch, gestures) replaces the address (`history.replaceState`), never adds an entry: Back does
not step through zoom levels, and a copied link carries the zoom. On load and on Back or Forward a
number sets the zoom of the view that draws first, brought inside its range (the Timeline's lowest zoom
once its box is drawn; the Graph's nearest step); a value that is not a number is ignored. The address
wins for that page load only: the Kanban's and the Graph's saved preference is left as it is until a
zoom by hand, which writes both. A change of tab, view, project or batch drops `z=`.

**The full page** (`js/ui/fullpage.js`, `css/views/batch-fullpage.css`). Every view that zooms has, last
in its control group, a `tag off` button with `aria-pressed` and a name and tooltip that say what a
press does ("Show the view on the whole page" / "Back to the page"), at every width. The frame (its
bar and its box: `.vframe`, and the Graph's `.gview`) then covers the window above the sidebar, the
head and the phone's bars (`position: fixed`, z-index 8, `100dvh`, ground `--panel`); the file panel and its dimmed page
stay above it. Because a sticky `.main` and the `page` container of `.view` would trap a fixed frame, the full page sets `.main` static and `.view` out of containment, and the frame is the `page` container itself. The state is the store's `fullPage`, set as `data-fullpage` on `.app`; it is never in the
address and resets on a reload and on any change of tab, view, project or batch. The view keeps its zoom
and its scroll place, and its box takes the new size as it takes a resize. Escape leaves it after
everything else it closes (the menu, the journal, the selection, the panel, the help topic, the
Timeline's picked runs). On a narrow touch screen the full page drops the thin "back to the top" bar. In the full page only, a second button
("Browser full screen" / "Leave browser full screen") asks the browser's full screen of the whole document, so the file panel and the
tooltips stay visible; it follows `fullscreenchange`, is absent where `document.fullscreenEnabled` is
false (an iPhone's Safari), a refused request leaves the page in the full page with no error, and leaving
the browser's full screen returns to the full page.

A redraw keeps the box's place (`data-scroll`).

## The Batch page on a phone

At 760px of page or less (`@container page (max-width: 760px)`, "Layout organisation"; the title row's
mode switch follows the window's 760px):

- The four figures sit in one row of four small tiles (`.batch .bhead`), each with its label and its
  figure only: the sub-line and the Spent meter are hidden. Home, Costs and History keep their
  tiles.
- The open tab comes right below the figures, and the PR column below the open tab (from 960px
  of page down already, where the graph's column would be too narrow beside it). On the Graph and DAG
  tabs the title, the figures, the tabs, the buttons and the column head stay, and the PR column
  scrolls with the drawing under them ("The Batch graph's layout"). On a live batch's
  Timeline, Gantt and Kanban the PR column is the panel above the view instead, and on a phone's
  touch screen the view takes the whole screen once the page is scrolled to it ("The Batch views");
  the item is capped at 40dvh with one inner scroll there too, and on the Graph and the time cards it
  stands below the tab with the same cap.
- The graph's card is lighter (the card's `lite` variant): its folder chip and its band go, but a
  merged CR's age and gate; it keeps its number, the "next" tag, its folder label, its burst, its
  state badge, its title and its step line, and a tap opens the CR as on desktop.
- The Graph is the tab the page opens on, with no `t=` in the address and no tab kept on the device
  (`defaultTab` in `js/core/store.js`); the Kanban stays first in the tab bar and is the default on
  desktop.

## Releases and their order

- A batch may hold several releases. The place a release has comes from the row's `rank` and
  `apart` (`board/crs.py`): in a stack or a series each release stands above the CRs it waits for
  and below the others; in a parallel batch it merges after the CRs it waits for.
- A fix of a release that stays in the batch, and a release whose release PR is merged, stand apart
  from that order.
- An abandoned release (the user's `order abandon`) is an ended state with its own word,
  `abandoned`, never merged or dropped; it has no colour of its own and takes the queued one, as a
  cancelled CR does.

## A CR that ends with no PR

- A CR whose work is its findings (its record's `no_pr`, the row's `no_pr` summary) is never a PR
  to wait for: its PR, when it has one, is not shown as open, in the PR column or in a chain.
- Handed back, it shows `findings ready` (`state.findings`), its own state with the ring-and-lines
  icon; it has no colour of its own and takes the working one (blue), as its STATUS dot does.
- Accepted (`order accept`), it ends `done` (`state.done`), never merged or dropped, with the
  square-and-check icon (Chantier Pane's ☑️); it takes the merged colour, and on Home's meter
  merged's shade, as findings ready takes ready's. The kanban's dropped fold counts it apart
  (`batch.fold_done`), and the event line says it was accepted with no PR (`ev.accepted`). It sits in
  the batch Kanban's `3-done` column with the merged CRs, after them (it has no `merged_at`), under
  the subtitle "merged or done, last merged first" (`batch.kanban_done_sub`).

## A handed-over CR

- A CR the user took over (`order handover`) shows the state `handover` (`state.handover`, the same
  word in French) on its card, its row and its graph node until `order return`, with a ring-and-person
  icon. It has no colour of its own and takes the waits one (amber), tint included, and on Home's
  meter the same, counted apart (`home.handover`).
- It is not a blocked CR: it is in no blocked count, in no "waiting for you" figure and has no
  Notifications entry. An `answer` or `approval` wait still open on it asks the user nothing: it
  counts in neither Triage's "waiting for you" nor the paused banner, and its card's `waits:` span
  leaves it out (`shownWaits` of `js/model/semantics.js`). Triage draws it among the batch's CRs in progress, and the graph in the In
  progress band.
- Once given back (`order return`, `returned: order O-n`) the CR shows `blocked`, but it is the
  steering session's to take: with no open wait it is not in Home's "waiting for you" figure and
  has no `blocked` Notifications entry.

## Waits on a card

A CR with an open wait (a row's or an item's `open_waits`: answer, approval, pipeline, merge) shows
one more words-only span in its card's meta line, `waits: <types>` (`card.waits`, `wait.<type>`),
built by `js/ui/item-card.js`'s `waitsMeta` for the batch Kanban's CR card and the shared item card
(Triage). It is plain text: no new colour, size, icon or class, and no span
with no open wait. A handed-over CR's card names only its `pipeline` and `merge` waits (`A
handed-over CR`). The board only shows a wait; the steering session clears it.

## A CR's machine on a card

A CR that runs, or ran, on another machine than the Board's (the row's `environment`) names it on
the batch Kanban's CR card, as the last item of the band's right-aligned end, after the state icon
and the cost, its tooltip saying what it is (`card.environment`). The name is the user's own, shown
as written; a long one is cut with an ellipsis, the icon and the cost never
(`css/components/card-machine.css`). No name means the
Board's machine: nothing is drawn, no word for it and no gap. A finished CR keeps the name. The very
small card does not show it. It is plain text in the band's ink: no new colour, size or icon.

## Dashboard

A read-only view whose figures come from the server's `dashboard.get` op (`board/dashboard_page.py`),
computed from the closed batch records and apart from the drawing: the views compute no figure.

- One point per closed batch, never per day. A figure a record lacks is no point (a cut line, an
  empty bar slot), never a zero, and each tile says how many batches it covers.
- Charts are drawn by the `chart` component as inline SVG (lines, and stacked bars for the stacked
  tiles), no chart library, no `style` attribute (colours reach the sheet as `data-vars`).
- Colours are existing tokens: the Costs card's part shades, `--m1` to `--m8` by the project's
  all-time model cost order (`--m8` is also "other models" when there are more than eight),
  `--queued-bar` for "not split", `--accent-light` dashed and `--state-merged` for held and merged.
- The Spending tab holds, between "Spend per batch" and the ranking, "Orchestration share of the
  spend": one `--accent` line, one point per batch, from the share each closed record holds (the
  Foreman plus the CR Drivers, never computed again from the split; the Site Manager's is not in
  it, but a direct batch has no Foreman and counts the steering done inside the batch instead). The headline is the share over the whole range and the sub-line "Foreman + CR Drivers" then
  the coverage. A figure over several records (the headline, a point of "All projects") is the mean
  of their percentages weighted by cost, to the whole percent, half up. A floor reads "at least
  N %", in the headline and in a point's reading (the chart's optional `floors`); the axis keeps
  plain percentages.
- Never a series by colour alone: its word in the legend, a dash for a line, the stack's order, and
  every value in the readout. A value is read on hover, on focus and on a tap; the read slot's band
  is drawn behind the series (the drawing is stacked above the columns), so it never hides a line,
  a mark or a bar.
- The page also shows on "All projects" (`dashboard.get` with the `*` address, as the History's):
  one curve (or stack) per graph, summed over the projects per batch number, counts and costs
  summed and ratios pooled (the duration is a mean per point and a median for the headline), the
  readout naming the batch's number and how many projects the point covers (and no day when the
  records closed on different days), a live line naming each project with a running or paused
  batch, one plain link per project under the head to that project's Dashboard (same tab and
  range), and the project's mark (`mark`) on the ranking's rows, each opening its project
  (`data-project`). No new token, component or colour.
- The tile is the figure card; the range selector reuses `.seg` of `css/views/costs-models.css`
  unchanged (not a component; moving it is a separate CR). Every word is an i18n key of
  `en-dashboard.js` and `fr-dashboard.js`.
- No protected feature is added; the Costs page and its protected features are untouched.

## Home's attention tiles

Four tiles (`js/views/home.js`'s `TILES`): to review, waiting for you, in grill, next batch. On a
phone they sit on one row (`css/views/home.css`), and there only, a scoped rule of that sheet
(`.home .tiles .kpi`) makes the figure card tight (smaller padding, its label and sub-line at the
badge size), so four fit at 375px; the figure cards of other pages keep their size. What
the board wrote since the last rescan is Triage's journal button and panel, not a tile.

## The Inbox page

Shown as "Notifications" (`nav.inbox`; the view's id, files and classes keep `inbox`). The second view, after Home: what waits for the user, in one list, newest first, and after it the Recent activity card (below). The list reads only the
project line's `needs_you` of the `board` topic (built by the server from the record and the
backlog's waits) and draws nothing of its own: each entry is one card built by `js/ui/card.js`
(through `js/inbox/entry.js`), with its kind as a chip, a one-line title, the CR, how long it has
waited, and its actions (Open, Snooze 1 h, Later, Discard). Four kinds: question, approval, merge,
blocked; kind chips filter the list, and the filter is a preference.

- **Hides stay in the browser.** Snooze (1 hour), Later (next 08:00) and Discard (while the fact
  lasts) are kept in `localStorage` through `core/store.js`'s `pref`/`setPref`, keyed by the entry's
  `key` (one occurrence of a fact: a new occurrence has a new key and shows again). Nothing is sent
  to the server; hidden entries sit in a closed `details` below the list, with Restore.
- **The count.** The bar's Notifications badge counts the entries not hidden, of the scope shown.
  `js/model/inbox.js` is pure (no storage, no transport); `js/inbox/marks.js` writes storage only
  and never calls `update()`, so drawing the page cannot redraw it.
- **Browser notifications.** Off until the user turns them on from the page; a new entry then raises one
  browser notification, once (`js/inbox/watch.js`), every call guarded: a browser with none shows
  nothing and breaks nothing.
- **Look.** Tokens, the shared card, chip and column components; `css/views/inbox.css` only lays
  out. No new colour, size or side border. Words in both languages (`en-inbox.js`, `fr-inbox.js`,
  with `mr.inbox.sub` for GitLab).

### Recent activity

After the list and its hidden entries, one `.block` as on Home (`js/views/activity.js`), headed
"Recent activity", on a project with the batch's id beside it: what happens in the current batch,
newest first, live, as `chantier live`'s Flow shows it. The kind chips do not filter it.

- **Lines.** Time (local, with the day when not today), Project (only on "All projects" with more
  than one project watched), Who (the record's `actor`, a journal line's `source`), Event: a record
  event as Home words it (`eventLine`) followed by its `result`, round, order kind, reason and note;
  a journal line's `text`, else its `type`, with its CR. Home's block is unchanged.
- **Feed.** `js/views/activity-feed.js`, subscribed only while the page is shown: the project's
  record events and `events` topic; on "All projects", both topics of 15 projects at most, in the
  board's order, with a line saying how many are left out. A journal subscription resumes after the
  last `seq` seen. At most 2000 lines by scope, in memory for the tab's life, never in
  `localStorage`; a project's record lines go when its batch changes. `js/model/activity.js` is
  pure.
- **Filter and scroll.** One text field filters on project, CR, who and event; it lasts the
  session. While the reader is scrolled down, new lines wait, counted in a button beside the field
  that shows them from the top; scrolling back up does the same.
- **Look.** The Home's block and feed; `css/views/inbox.css` only lays out. At 375px a line wraps
  to two (time, project and who, then the event), with no sideways scroll.

## The Batches page

The `batches` view is an entry of the menu on "All projects" only: the registry entry has an
`overview` and no `module`, so a project's sidebar and bottom bar do not list it, and the router
sends a project's address with `v=batches` to Home. It sits between Notifications and History.
Its words are "Batches" and, in French, "Batchs". It shows no count.

- **Columns.** One column per project with an open batch (running or paused), in the picker's
  order, side by side in the one Graph view of "The Batch graph's layout" (at most 20 columns; each
  column holds one `project` subscription, dropped with its batch and with the page). With no open
  batch the page says so in one line.
- **Head.** (`columnHead` of `js/views/batch-stay.js`, which the Batch page's narrow Graph and DAG
  draw too.) Sticky at the top of the box: the project's mark and name and the batch id, a link to
  that project's Batch page (a plain click goes there, through `confirmLeave`); the state with its
  glyph and word; the CRs merged of the total; the spend. **Recentre** is one button for the page,
  in the bar above the box. On a narrow page every head is three lines of the same height: the small
  mark and the name (an ellipsis, the link's `title` holding the whole name), the batch id, the
  state's glyph and the merged count, whose word goes before its figures (a screen reader still
  reads it); the state's word and the spend show from 240px a column.
- **Body.** The batch's graph, the Batch page's own, in the page's one box, with its arrows drawn
  per column. Its keys are scoped by the project, and its hover light is the column's own. A
  column with no record yet says why (loading, or the server's refusal).
- **Centring, suspension, drag, widths and shadows** are the view's ("The Batch graph's layout"):
  one target for all the columns, a drag moves the one box.
- **A CR** opens the file panel of its own column's project; on every other page "All projects"
  opens nothing in the panel. The panel's close and its leave check are the others'.
- **Phone.** At 760px of page width or less, with several projects, the box snaps from one column
  to the next and only whole columns are in view. A step gives their number: the box's width over
  the step, the nearest whole number, from 1 to the number of projects, and they share the box's
  width equally; two steps with the same number are one, so each press of `−` or `+` changes what is
  seen. With no choice the page opens at the narrowest step (`−` off), which `z=` leaves out; one
  column filling the box is a kept choice like any other. A card has the same room at its left and
  at its right; its number and its state's icon stay on one line, what else that row holds gives
  way, the folder's name (shown from 300px a column) is cut with an ellipsis to the room they leave,
  and its title takes three lines at most, no word hyphenated. Below the box, one dot per
  project (those in view filled) and "swipe for the other projects", both only when a project is out
  of view, then **Legend**, a button (`aria-expanded`) that unfolds the legend, folded when the page
  opens and left as it is by a live update. Only **Narrow columns** is hidden. A wider page and the
  Batch page's Graph tab have none of this (`css/views/batch-graph-narrow.css`,
  `css/components/card.css`).
- No new colour; the page fills the window like Triage (`.view:has(> .batches)`).

## History

A read-only view (`js/views/history.js`), fed by the `history` topic only (`js/views/history-feed.js`;
no field of the project state). It is also on "All projects" (the topic's `*` address): every project's events, each
row with the project's mark (`mark`), and two filters, the kinds and the projects, drawn as the filter-toggle chip
(`.tag.st`, `.off`), session-only (store keys `historyOffKinds`, `historyOffProjects`, never in the address),
which `js/views/history-filter.js` applies to the answer and whose figures it recounts; a click on a row of that
page opens nothing in the panel (the CR's folder is another project's), the batch button goes to the project's Batch. Its address keys are `hp` (day, week, month) and `hd` (a date), each
only when not the default. Its rows are words, the existing chip and one-line titles (the state
chip's variants only: merged, done, blocked, draft, ready), six plain figures, and a day head; a row opens
its CR in the side panel, its batch name goes to the Batch view and its PR number is a link. There
is no chart (charts are not this page's), and no new component or colour (the filters reuse the chip): `css/views/history.css`
only lays things out. Its every word is an i18n key of `js/i18n/en-history.js` and `fr-history.js`.

- **Chronological or by state.** A switch of two buttons in the head, "Chronological" and "By state"
  (`data-hv`, the period chips' shape: `.lab.lbtn`, `aria-pressed`). Chronological is one block per
  day. By state shows the same events, after the same filters, under five groups in this order:
  merged, done, PR opened, dropped (each headed by the state chip's word, `history.kind.*`) and Releases
  (`history.releases`), each with its count, its rows the same rows in the same order of time; a
  group with no event is not drawn. On "All projects" it acts on the whole answer, as the filters do.
- **The switch's memory** is the device's preference `historyView` (`core/store.js`'s `pref` and
  `setPref`, the store's `historyView` so the page redraws): `state`, any other value reads as
  chronological. It is not an address key (`hp`, `hd` stay what they are) nor a session filter.
- **On a phone** the page is tight: the head on two lines (the period's name, then the chips, the
  switch and the moves), each filter on one line that scrolls sideways, the five counts on one row
  over the cost, and a row on two lines (time, chip, CR and the one-line title, then its facts).

## Triage: folded rows and the writes count

Each Backlog row, P1 to P4, folds on a click on its head: `lane(parts)`'s `fold`, `folded` and
`foldLabel` parts, the `column-folded` variant and the `column-fold` chevron, a real button with
`aria-expanded` and a label in both languages. A folded row keeps its head (priority chip, count and
grill-state counts), hides its post-its, groups and empty-row text, stays a drop target and is open by
default. The choice is the device's preference `triageFolded`, the same for every project; a value
that cannot be read reads as open. No other column or lane folds, and nothing folds by itself. A fold
or an unfold keeps the place: the page's scroll, the swiped column (`.tri`'s sideways scroll) and the
column's own scroll come back where they were, through the redraw rule ("A redraw keeps the place");
Triage adds no rule of its own for it.

The journal panel opens on three lines (what the count is, why the Site Manager may not know of
those writes, what to type), then the list; the button carries a one-sentence tooltip. No new colour,
size or token.

## All projects' Home blocks

`js/views/overview.js` draws, right under the page's title and full width, the surface's Project card
(Path, Upstream), above the project table (a phone's cards). Under the table, the recent activity
(`activity` of the `board` topic, 20 events) sits on the left (7/12) and the open PRs of every project
(`open_prs` of each project line: ready, red CI, working) on the right (5/12), as `.block` panels in
the `.home` grid, with the existing state chip and tokens, no new colour or component. An open PR's
line with a web address is one link to the PR or MR (the project Home's line), with the project's
mark; a line with none opens the project. The list of PRs holds at most 40dvh at every width, with one
inner scroll (`.prlist`, `css/views/home.css`), rows unchanged.

## A project's Home blocks

Under the attention tiles, `js/views/home.js` draws three rows of the 12-column grid, in this reading
order, left to right then down. A phone has one column in the same order. The rows stay aligned: each
takes its taller block's height.

| Left, wide (7/12)                 | Right, narrow (5/12)                            |
| --------------------------------- | ----------------------------------------------- |
| Project card (`projectBlock`)     | Open PRs, its blocked CRs under it (`prsBlock`) |
| Current batch (`batchBlock`)      | Earlier batches (`historyBlock`)                |
| Recent activity (`activityBlock`) | Pipeline and Last merged (`backlogBlock`)       |

The open PRs' list holds at most 40dvh with one inner scroll (`.prlist`); the blocked CRs under it stay
visible.

## The file panel's backdrop

A dimmed layer (`#backdrop`, `.backdrop`, in `css/components.css`) sits under the open file panel (z-index 9, the
panel's 10) and over the page, painted with the `--backdrop` token. A click on it asks `confirmLeave()` and then
closes the panel, as the panel's own close does, so unsaved edits still ask first. It is hidden on a phone
(760px of window or less), where the panel already covers the page.

## The Help page

The `help` view is the last entry of the sidebar, after Configuration (and after History on "All projects"), the same on every project and on
"All projects", with no count. On the phone it is one more item of the bottom bar, which scrolls
sideways (`css/shell.css`'s `.bnav`, `overflow-x: auto`) when its items no longer fit a narrow
phone, so its last item stays reachable. It needs no project data (the registry's `offline`: `ui/host.js`
draws it before a record has arrived, and while the board is unreachable) and calls no op or topic.
Every word is an i18n key of `js/i18n/en-help.js` and `fr-help.js`; the topics' list (ids, group,
link to chantier's documentation) is in `js/views/help-topics.js`. A topic's card and its detail
are the one card (`help-card`, `help-detail`, the `sel` variant for the open one), laid out by
`css/views/help.css`'s grid, with no picture or diagram. The open topic is the address's `h=`:
Escape, its close button, a second click on its card or Back closes it. A close adds no history
entry (the router's `closeTopic()`), so Back never reopens a closed detail. The token table does
not change.

## The key notice

When the server refuses the page's key after the page loaded (`state.denied`: a WebSocket closed
4401, an HTTP 401, `--new-key` while the page is open, a cookie expired or cleared), the header's
notice (`ui/header.js`'s `notice`, drawn by `main.js`'s `drawNotice`) holds its line, a text field
and an "Open" button (`js/ui/key-notice.js`). "Open", or Enter in the field, navigates to the page's
own address with `k` set to the field's text; the server's exchange reads a key or a whole link,
sets its `HttpOnly` cookie and answers `303` to the same page with no `k`. The text is never kept:
no store field, no `localStorage`, no `sessionStorage`, no cookie written by script (a test reads
the scripts for it). The field and the button are the existing form controls' look (`css/shell.css`
beside `.notice`, tokens only; no new token). The server's own refusal page, shown before any page
loads (a link with no key, a browser with no cookie), belongs to the server (`board/key_page.py`),
not to this client, and shows with `--ui none` too. Another tab of the same board that is denied
too recovers at its next reload, the cookie being the browser's.

## The newer-data notice

When the board's data carries `newer` (`board.get` and the `board` topic: `{since, running, cause}`,
data written by a newer chantier than the one serving), the header's notice (`ui/header.js`'s
`notice`) holds the sentence naming the running version and the remedy (`notice.newer`), and under it
the cause on a smaller line of its own (the server's text, not translated). It stands until the board
is restarted (nothing dismisses it), beside the key's line when both apply, and shows with the public
key too. While it stands (`model/newer.js`'s `frozen`), the write controls are drawn disabled: the
"New" button, the selection bar's send, group and label (open and clear stay), card and group
dragging, ungroup, "Declare the batch", the journal's rescan, the file editor's "Edit" and "Save",
the Configuration page's fields and "Save", and the Griller's "Send" (Stop and End stay, as do the
the planning sync's button, the costs' recompute and the Inbox's own actions, which write nothing on the board).
A disabled button is faded with the default cursor. The server refuses those writes whatever the
page shows. Tokens only, no new one.

## The cost shares and their trend

The Orchestration and Site Manager shares of a batch's total show on the Costs receipt (a group
before Steering), at the top of the Costs page (two tiles in `.kpis.shares`) and on Home's batch
block (two cells after the four small figures). They do not show on the Batch page. The server
computes the figures and the trend (`cost_receipt.shares`, `cost_trend`); `model/shares.js` only
words them and `ui/shares.js` draws the trend line (`.trend` in `css/components.css`), so the client
computes nothing. A share not computed yet (a paused batch's receipt, `figures` `pending`) shows a
dash and "not computed yet"; an older closed record whose receipt has no `shares` shows nothing; one
not measured says "not measured"; a floor reads "at least N %". The cause of a floor or of a share
not measured, what the orchestration share counts ("Foreman + CR Drivers", or "steering + CR
Drivers" in a direct batch) and the mark of a trend that rests on a floor are in `title` tooltips. The trend is a small line under the figure, in
points since the previous closed batch: `.trend.up` (a rise) in `--bad-ink`, `.trend.down` (a fall)
in `--ok-ink`, no change in `--ink3`. With no previous batch, or a share not measured on either
side, there is no trend line. Tokens only, no new one.

The orchestration share also shows on the Dashboard, as a series over the closed batches
("Dashboard").

## The board's Griller

A discussion with a Griller, in the file panel, for an item of the inbox, the backlog (P1 to P4) or
`3-ready` only: never a CR of the batch or a merged one (`js/panel/griller.js`).

- **The button.** Hidden as shipped: `GRILL_BUTTON` of `js/panel/griller.js` is `false` and `grillAction` then draws nothing; set it
  to `true` to show it. "Grill" (`data-grill`) sits in the panel's actions place, built with the existing
  button classes, filled while the discussion is on. A host that is not proved or not told gets it
  disabled, the server's reason in its `title`.
- **The discussion** replaces the file view in the document region; the tree stays, so the files the
  Griller writes appear, and a click on a file, or a second click on Grill, goes back to the files.
  It follows the `griller` topic through `js/core/transport.js` (`js/api/griller.js`), and the box
  with the typed text is kept between redraws.
- **Before the first message:** the notice (the CLI, the machine and the model the server names, the
  first message is the yes), the sentence that the conversation is shared, and the plain-HTTP warning
  with the server's command (`BOARD_COMMAND` of `js/panel/griller-view.js`, the one place that names
  it). The last two stay under the conversation once it has started.
- **Turns.** One turn at a time: while one runs, a working mark in words, the text box and Send
  disabled, and Stop for every holder of the private key; End after one confirmation, with no turn running.
  No streaming: the answer shows at the turn's end. The typed text is plain text, the answer goes
  through the panel's Markdown renderer. A turn sent from another client says so in words (the page's
  client id lives in `sessionStorage`). A turn that stopped, timed out or failed shows its one line,
  and the files it wrote, saying the turn was cut when it was. Another item's turn running disables
  Send with its project and slug.
- **Look.** `css/griller.css` lays out only, with tokens: a turn is told apart by its fill (`--band`
  for the typed text, `--panel` for the answer) and the hairline all around; no side accent, no new
  component, token or colour; states are words only. Every word is an i18n key of `en-griller.js` and
  `fr-griller.js`.

## The Configuration page

One page, no tab (`js/views/config.js`), in this order: the jump links "Team" and "Settings"
(`.jumps`, plain buttons that scroll; `#limits` in the address opens at Settings, `#timing` at
Waiting), the banner, "Everywhere, replace", the flows of the team, the settings, and the Save bar.
The host selector (T3 Code, Claude Code, Copilot) is a `.seg` in the header's title row, at its
right (the registry's `titleSlot`); one host shows at a time, T3 Code first, and the choice is kept
in the browser. A new setting goes under Settings, a new role in the `FLOWS` constant of
`js/views/config-flows.js` (a role no flow names goes under "Outside the flows"). Every word is an
i18n key of `en-board.js` and `fr-board.js`. While `model/newer.js`'s `frozen` stands, or the view is
not writable, every control is disabled.

### The banner

`banner()` of `js/views/config-page.js` is a stack of `.note` lines: its `.note.bad` lines are the
view's `problems`; its plain lines say that the page is read-only, that a batch is open, the
`gone_warnings` (one per role a `chantier.yaml` still names that the plugin no longer has) and, one
per notification, that a newer model is in use. Server text goes through unchanged; no line has a
button.

### The role card

The card variant `role` (`js/ui/card.js`, `css/components/card-role.css`): the role's name, the
provider's mark and the first model, the effort when one is in effect, and "then <model>" for a
second choice. A role that starts as a generic agent says so (`.rnote`), a refused start too
(`.rnote.bad`); a role with a change not yet saved has a dot (`.rdot`) and the same in words for a
screen reader. A card is a button with `aria-expanded`; `focus` marks the one whose editor is open
(an accent border all around). A step that is not an agent (your own session, your yes) is the
`lead` variant: a dashed card, not a button. In a flow the cards sit in a row with an arrow between
them; on a phone they go two by two with no arrow. Each flow, and each group of the settings, has its
subtitle beside its title and is parted from the one before by a `--line` rule.

### The editor

`js/views/config-editor.js` (`css/views/config-editor.css`) draws under the flow of the focused card
(Coder when the page opens; a click on the focused card closes it): the role's name and one
sentence, a row per choice ("First choice", "If not available", "Then") with move up (not the first)
and remove (not the only one), "+ Add a choice", the same rows under "If the task is hard" where an
escalation is allowed, the effort as a `.seg` ("Default" removes the key), and a closed "Details"
(agent, how the role starts, each layer's value, "use the inherited value"). A choice opens a menu
(`.mdl-menu`, a listbox): the families grouped by provider ("Newest Opus", "now 5.6"), and on T3 Code
and Copilot "Pin an exact version…". Escape closes it and gives the focus back; the arrows move in
it. A value overridden by a stronger layer says so (`.over`).

### The settings

`js/views/config-settings.js` (`css/views/config-settings.css`): one row per setting, its words on
the left, its value and unit on the right, in the groups Batches, Driver context, All projects and
Environments (both only with a planning surface) and "Waiting, on <host>" (read-only). A field shows
the value in effect; an emptied field removes the key; a unit shown never changes the value written;
an untouched field is never written.

"Environments" (`js/views/config-environments.js`, rows in `js/model/environments.js`) is the one
group that is a list: one `.envrow` per machine, in the file's order, with Name, Tags (words with
commas), Slots, Note, the "Runs the Board" box and "Remove" (none on the marked row), then "+ Add an
environment" (`.addc`) and a line that says the file is published. The columns are named once above
the rows; on a phone each row stacks and each field has its name above it. A renamed row says that
its machine logs in again. With no machine, one sentence stands in place of the rows; a list that is
wrong in the file is not shown, only where to correct it. A wholly empty added row is not a machine
yet; a row of the file emptied is refused, since only "Remove" takes a machine away.

### The Save bar

`dock()` of `js/views/config-page.js`: with no change, one line naming the files a save writes; with
one, a sticky bar at the bottom (`.savebar`, `--shadow-float`) that counts and names the changes,
says when they apply, and holds "Cancel" and "Save". Every control is judged by a dry run before it
is held; after a refusal the bar shows the server's text and the control goes back to the value the
page holds. The environments are the exception: a refused list stays as typed, the server's words
stand under the row they are about, none of the list is held, and "Save" is disabled until it is
accepted or cancelled (a failure no row is about leaves "Save" to ask again). When a save of both
files finds that another writer changed the list, the rows show the new list with the user's changes
put on it, before anything is written over it. What is done to the rows while a save is under way
stays on screen, put on the list the file holds then, and is judged and named in the bar as a new
change. A save writes the project's file, then the surface's; if the second is refused, or its
file changed since the page read it, the bar says what was saved, shows the refusal and keeps the
rest pending. A project file that changed loses its pending changes, with the refusal; the surface's
stay pending, and the bar also shows the surface's refusal when its file changed too.
