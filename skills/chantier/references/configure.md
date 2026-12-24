# Configure

You set up the project's models and context size with the user, by questions in the chat, in the user's language (repository text stays English). You take no role, no seat, no epoch, no lease and no brief, and no batch is needed. You recommend from what the host offers; the user decides. You write one file, after one restatement and the user's yes, and you run no git command and send no message to another session.

## 1. Read first

In this order (on T3 Code `$CHANTIER host models` first, and both `playbook` reads of this card pass `--offered` and `--provider` as that row says): `$CHANTIER playbook` (its first line names the host this session runs under; then each role's agent and models, `escalate:`, the limits, and every warning or refusal), `$CHANTIER host models` (what the host offers and what each role runs by default), `$CHANTIER host ask-questions` (how the host asks a series of questions: how many questions and options per call, and the free answer). `playbook` exits 2 when the configuration is invalid: report its exact text and stop; fix nothing the user did not ask for. Never type a model identifier from memory: offer what these outputs list, the CLI's check judges the rest.

## 2. Ask, one topic at a time

Each question has a recommendation marked as one, a way to keep the current value, and a free answer. Say that a recommendation is never an order and that a stronger model costs more (the prices are the project's: `$CHANTIER cost`).

1. **Models.** First ask which roles change: the printed roles, grouped by what they are for so the question fits the host's option limit; the user may name any role; the recommendation is "none, keep the defaults". Then, for each role named, its ordered list of models on this host, the first preferred; the next is taken only when the one before is not offered, refused as unavailable or unknown, or refused for a limit ([concepts](concepts.md), "Starting an agent"). The recommendation for a role is the list `playbook` prints for it. `inherit` stands alone, on T3 Code only. A list may hold `newest-<family>` (`newest-opus`): the family's newest model, and the user's yes, by family, to the newer ones. Then its effort (`low`, `medium`, `high`, `xhigh`, `max`), only on a host whose `effort-at-start` row allows one (`$CHANTIER host effort-at-start`): the recommendation is the value `playbook` prints for the role, or "the host's default" when it prints none.
2. **Context size.** `playbook`'s `context:` line names `context.autocompact` and `context.maximum`: ask whether to change them, and say with the question: "On Claude Code this value acts only through your own Driver agent's file; the plugin's Drivers carry the shipped value."
3. **Which projects**, only with an external planning surface and something to change, once: this project (the recommendation), or all the surface's projects.
4. **Not asked**: the batch limits, timing, prices, `ci`, `long_gate`, a role's agent, skills, tools and escalation, and any other host than this one. Say where they are set (the board's Configuration page, or the Chief of Staff) when the user asks. `issues.owner` and `issues.every` (`help issues`) are not asked either: they are set in `chantier.yaml` only.

## 3. Restate, then ask for the yes

One restatement of every change: for each key, the value in effect now, the new one, and the file it goes to. Write nothing before an explicit yes; a no, or a change of mind, goes back to the question concerned.

## 4. Write

By your own file tools, as the Chief of Staff does on the user's word ([config](topics/config.md)):

- The file: with an external planning surface, `projects/<name>/chantier.yaml` of the surface (the folder `--project` names), the file the board's Configuration page writes, or, for all the surface's projects (question 3), the surface root's `chantier.yaml`, by the same rules; else the code repository's root `chantier.yaml`. Each of these is `chantier.yml` when that is the one present, never both. Create it with the changed keys only when it does not exist.
- The keys: `hosts.<host>.roles.<role>.model` for a role's list (one model, or `[<first>, <next>]`) and `hosts.<host>.roles.<role>.effort` for an effort, `<host>` being the host `playbook`'s first line names. A value the user takes back to inherited is written `default`, never empty, never quoted.
- How: only the lines that change, as a text edit that keeps every other key and comment; no re-serialisation; no other file.
- Commit and push nothing: the planning surface is committed by the Chantier Board's planning sync while the Board runs; say whether the Board runs when you know. A refused write is reported with its exact text, and `$CHANTIER access` is run before you ask the user (floor 9, never worked around).

## 5. Show the result

Run `$CHANTIER playbook` again and show the changed roles' lines and every warning. A refusal of the CLI on your edit is reported with its exact text: when it names your own line and the fix is plain, fix that line once and run `playbook` again; otherwise put back the previous text of the lines you changed, say so, and stop. When the printed value is not the one written because a stronger layer holds the key (`playbook` names the layer), say which file holds it and ask whether to edit that file instead; change no second file unasked.

## 6. When it applies

Say it in the same message: a model or effort change applies at the next start, in a running batch too; running agents keep their model.
