---
name: andover
description: >-
  The Andover skill, both roles. Picking up work: use when the user says pick
  up work from Andover, what is in Andover, claim a handover, work the top
  handover, or finish and close a handover. Writing a handover: use when the
  user says hand this off, write a handover, save this for later, andover it,
  or the standard phrase: summarize this thread with Andover.
---

# Andover

A handover protocol and a shared pool: one thread, one Markdown file in
`handovers/`, claimed with expiring JSON files in `claims/`. The full contract
is `AGENTS.md` in the repo root; read it first. The repo lives at
`$ANDOVER_REPO`, default `~/.andover`. If it is missing:

    git clone https://github.com/c1sc0c0/Andover ~/.andover

then run `bin/andover link` once.

## Picking up work

```bash
export ANDOVER_AGENT=<tool>-<host>        # who you are
export ANDOVER_MACHINE=<environment>      # where you are, if the hostname differs

python3 bin/andover next --agent "$ANDOVER_AGENT"     # find work; none means stop
python3 bin/andover claim <id> --agent "$ANDOVER_AGENT" --intent "first step"
python3 bin/andover heartbeat <id> --agent "$ANDOVER_AGENT"   # every 20 minutes
python3 bin/andover note / ask <id> --agent "$ANDOVER_AGENT" "..."   # progress, questions
python3 bin/andover done <id> --agent "$ANDOVER_AGENT" --note "one line of outcome"
```

The rules that matter most: one live claim per agent; never edit a handover you
do not hold (`note` and `ask` only); release rather than half-finish; no
`git push --force`; no secrets in handovers. If a handover is wrong or
contradicts the repo, release it with the reason instead of improvising.

## Writing a handover

Produce one handover: a single Markdown file that lets an agent who never saw
the conversation pick up the thread and finish it.

1. Extract from the thread, never invent: the one outcome, decisions and their
   reasons, numbers/paths/IDs, dead ends already paid for, what is still open.
   Anything the thread asserted but never verified, mark "unverified" instead of
   passing it on as fact: a confident guess read as truth becomes a false
   premise for everything the next agent does.
2. Ask at most six questions, in one batch, each with the default you would
   use. Skip anything the thread answers. Need a seventh? Split into two
   handovers.
3. Scaffold, then fill:

   ```bash
   python3 bin/andover new --title "<one specific line>" --repo "<repo>" \
     [--where <env>] [--priority P2]
   ```

   `## Ask` one sentence, one outcome. `## Context` decisions and dead ends,
   no story. `## State` the expensive facts. `## Do` numbered, verifiable.
   `## Done when` testable checkboxes, citing the proving command where one
   exists. `## Don't` every failed attempt. Reference credentials by store and
   entry name, never values.
4. Keep it a briefing, not a transcript: point at specs, plans, diffs and logs
   by path or URL, never paste them. A handover several times longer than the
   work needs recreates the noise it was written to escape.
5. Self-test before showing: read only the file, with the conversation closed.
   Could an agent act without asking anything? Fix what fails, then show the
   draft once. Accept edits in chat; do not iterate section by section. Scope
   changed? Rewrite `## Ask` and `## Do`, say what you removed.
6. `python3 bin/andover doctor && python3 bin/andover lint <id>`; fix, then
   commit and push. Do not bypass.
7. Return the path and the verbatim output of `bin/andover prompt <id>`.

Never claim the handover you wrote. Never overwrite an existing handover: new
work gets a new id and `superseded_by:`. Field rules: [docs/SCHEMA.md](../../docs/SCHEMA.md).

Without shell access, write the handover content in chat and give the human
the exact commands to save and push it.

## Importing any Markdown

`python3 bin/andover import <file-or-dir>` turns an old handover or a saved
transcript into a draft handover in the pool: structure mapped, facts kept,
unknown fields dropped, provenance stamped. The draft is **not** a handover
until you do the review pass it prints: read the source beside it, make
`## Ask` one sentence, mark unverified claims, replace pasted code with
paths, fill `## Don't`, then `doctor && lint`. Details: `docs/IMPORT.md`.
