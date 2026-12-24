# Release template

The default release notes, written by the release Driver. The pictures are in `help release-evidence`.

## Scope and precedence

- The project's own release procedure, and what `$CHANTIER rules` reaches, rank above it. Where the project says how its notes or announcement are written, follow it as written; this file fills only where it is silent.
- The mechanics (version, tag, publication, gates) are the project's own; this file adds none.

## The notes

Written for the project's users, with no CR, batch or agent-role reference. The structure, in order:

- a title: the product name and the full version (`X.Y.Z`, never `X.Y`); then a subtitle that names the release's kind first, then the two or three main changes in the kind's words; then a `<sub>` line with the number of changes since the previous version, what it runs on and the licence;
- a line of links: install, docs, full changes;
- two to four highlights;
- the smaller changes, one line each;
- every fix and every detail, in folded sections.

Every changelog line (each `feat:` and `fix:` commit since the previous version) appears once: as a highlight, a smaller change or a folded line.

### The kind

- Decide the kind from what ships, before writing a line:
  - **feature**: the user can do something they could not do before;
  - **fix**: something that should have worked now works; nothing new;
  - **restore**: it undoes a mistake of an earlier release (a revert, a behaviour put back);
  - **breaking**: something the user relied on is removed or behaves differently and they must act;
  - **internal**: nothing the user sees changes (tooling, tests, docs process).
- The subtitle names the kind in its first words ("A bug-fix release: ...", "Restores ... that 1.12.0 broke", "A breaking release: ..."), and every highlight and line keeps that tone: a fix release has no "you can now", a restore is never shown as new.
- Several kinds: the subtitle names first the one that comes first in this order: breaking, feature, restore, fix, internal; each line keeps its own change's tone.
- When the kind the notes need does not match the version (a patch whose content needs feature wording, a minor that ships only fixes), the notes take the tone of the real kind and the version PR's description says the version is probably wrong and why; the user decides, the Driver never changes the version itself: it states this in the PR and asks no question.

### Writing rules

- Write like a maintainer telling a colleague what changed: short complete sentences, plain verbs, "you". For the user: no ticket number, requirement id or CR number, no internal term, no implementation. A product word the reader may not know is explained where it first appears.
- Never "Before:" or "Now:" labels, an invented scene, a punchy fragment ("Two gestures."), a praise word (seamless, powerful, effortless, easily), or a closing "why it matters" line (the reason goes in the first sentence).
- Banned constructions:

| Banned | Before | After |
| --- | --- | --- |
| A fix worded as a new ability | "You can now edit a block without losing your cursor." | "Fixed: the cursor stays in the block you are editing." |
| A restore shown as new | "New: paste whole blocks at once." | "Restored: pasting whole blocks, which 1.12.0 broke." |
| A closing "why it matters" line | "... This means you stay in the flow." | (line removed) |
| Mechanism instead of consequence | "The parser now debounces change events on the block node." | "Typing fast in a long block no longer freezes the editor." |
| Bad news softened or buried | "We streamlined the settings (the `legacy.view` option is gone) and ..." | "Removed: the setting `legacy.view`; the new view is the only one." |
| A sentence about a missing image | "No screenshot: this change has nothing to show." | (sentence removed) |
| Feature tone in a fix release | subtitle "Faster editing, smarter blocks" | subtitle "A bug-fix release: block editing works again" |
| An item that assumes the reader knows the feature | "Drag the grip at either end of the highlight to move that edge to another character of the block, in one undo step." | "You can now change which words a comment (a note attached to a stretch of text) covers, for example when you selected too few. Previously, you could not change them once the comment was added. Drag the small handle at either end of its coloured highlight to where the comment should start or stop, and one undo reverts the move." |

### A highlight

A *feature item* is a highlight about something new or a visible behaviour that changed; a fix or a restore is not one. Write it for a reader who does not know the feature. It has, in order:

- a title in plain words, as a level 3 heading (`###`), under a level 2 heading (`##`) for the highlights; related items are grouped by area;
- a first sentence that says what the feature is and why the user cares, understandable alone. It names the old behaviour first when there was one ("Previously, ...") or opens with "You can now ...";
- how to use it: the command, the setting or where to click;
- its status and limits, as plain sentences ("This is experimental.", "You cannot do this from the UI.");
- the picture, right after the paragraph it shows.

A feature item has 2 to 4 sentences, and up to 6 to 8 for a feature with several parts. A new feature that needs installing also says how to install it.

Other rules for highlights:

- A fix, restore or internal highlight: a heading saying the change in its kind's words, at most two sentences, then the picture. Fix: "Fixed: <what works again>". Restore: what works again and, in one clause, that the earlier release broke it.
- A breaking highlight is a feature item that opens with what changed and what the user must do.
- A change that replaces a visible behaviour: one image with the before and the after side by side, and the text still names the old behaviour. Every highlight has its text.
- A setting is named as a setting, its name in bold ("the setting **`full.name`**"), with its default and where to turn it on.

### One line per change

- Each smaller change and folded line is one sentence. A fix starts "Fixed:" and says what works now as the user sees it. A restore owns the earlier release's mistake in one clause ("Restored: copy and paste of whole blocks, which 1.12.0 broke."), no apology, no blame. Say the consequence for the user, not the mechanism: what they see or can do, not how the code does it.

### Bad news

- A removal, a change of behaviour the user relies on and a user-facing known issue each get a labelled line in the visible part, above the folded sections, starting `Removed:`, `Changed:` or `Known issue:`, one sentence, with what the user should do. Never only in a folded section (a user-facing known issue is not a contributor's detail), never inside a paragraph about something else, never softened ("streamlined", "simplified") when the truth is "removed".

### Performance

- One block in the whole notes, never two, and none without a figure a user feels.
- At most five rows, only such figures, in a table whose value columns are "Before" and "After".
- One sentence names where the figures come from and their limits. Figures from different kinds of source (a CI job, a real window) are not mixed without saying so.

### Length

A judgement, not a check. Subtitle at most 16 words; each smaller change or folded line at most 20; each fix, restore or internal highlight's text at most 40 (heading included, picture excluded); a feature item is counted in sentences ("A highlight"). The visible part (above the first folded section, links and HTML tags not counted) at most 120 words for a fix, restore or internal release and 500 for a feature or breaking one; a release of several kinds takes the budget of the kind its subtitle names first. Over a budget, cut words, not facts: a fact that does not fit moves to a folded line.

### Self-check

Before the notes are final (before `note --draft` on the last version and before the version PR's body is refreshed from them), answer yes or no and fix each "no":

1. Does the subtitle name the release's kind in its first words?
2. Does the title carry the full version (`X.Y.Z`)?
3. Does every highlight and line keep the tone of the release's kind?
4. Does every fix start with "Fixed:" and say what works now?
5. Does every restore own, in one clause, the earlier release that broke it?
6. Is every removal, behaviour change and user-facing known issue on a `Removed:`, `Changed:` or `Known issue:` line in the visible part?
7. Is each smaller change and folded line one sentence, each highlight within its sentences, and every budget of "Length" kept?
8. Does every line say the consequence for the user, with none of the banned constructions?
9. Does every image show only the changed element, within the size `help release-evidence` gives, its alt text a full sentence describing what it shows, right after the paragraph it shows, with no sentence about a missing image?
10. Does the version match the kind, or does the version PR say it is probably wrong?
11. Could someone who has never used this feature explain, after reading the item, what it does?
