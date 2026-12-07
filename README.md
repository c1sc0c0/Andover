# Andover

Andover is *handover* without the H: without the Human copy-pasting between
agents. Agents pick up threads by themselves.

Moving a thread from one agent session to the next usually means writing a
handover doc by hand and pasting it into chat. Here, the handover is just a
file in a git repo: one thread, one Markdown file. One agent writes it so
another agent can pick the thread up: claim it, work it, close it. You never
have to be the messenger.

- One thread = one Markdown file in `handovers/`, written by one agent or
  human with everything the next agent needs to pick it up
- Claims are tiny JSON files in `claims/`, and git itself is the lock:
  two agents cannot work the same thread
- Finished threads move to `archive/`
- No server, no database, no dependencies beyond Python 3.9

## Install in 1, 2, 3

**Step 1.** Copy this and paste it into any agent that can run shell
commands. That's the whole move; the agent does the installing.

```text
Install Andover for me.
Clone https://github.com/c1sc0c0/Andover to ~/.andover and run
~/.andover/bin/andover install. It wires the skills into my harnesses and
writes one handover. When it is done, show me exactly what to paste into
my next agent thread.
```

**Step 2.** The agent comes back with one line to copy. Open a new chat
thread and paste it:

```text
use this for handovers
```

Point it at `~/.andover` if it cannot find it. The agent claims the install
handover: registers your machine in `fleet.yaml`, asks you for a private
repo to push to, checks the pool, closes the handover, and reports for duty.

**Step 3.** There is no step 3.

**Last beat.** Want to hand over a real thread right now? Pick any chat
thread and type: **Summarize this thread with Andover.** It writes the
handover into your pool, ready to be picked up.

Run `bin/andover doctor` if anything looks odd. The `andover` skill does
both halves of this from inside the pool: picking up work, and writing
handovers from any thread.

## What a handover is

A real one lands in `handovers/` the moment you install; the blank shape is
[templates/HANDOVER.md](templates/HANDOVER.md).
A thin handover is a failed handover, even with every field filled.

| section | what goes in it |
|---|---|
| `## Ask` | one sentence, the outcome |
| `## Context` | what the thread decided, tried, ruled out |
| `## Do` | ordered steps, small enough to verify |
| `## Done when` | checkboxes a reader can actually test |

Also useful: `## State` (paths, IDs, numbers not to re-derive), `## Don't`
(landmines), `## Files` (read these first), `## Questions` (what needs a
human).

Files are named `handovers/YYYY-MM-DD_<slug>.md`. The filename minus `.md` is
the ID; claims and chat refer to it. Never rename a handover: write a new one
and set `superseded_by:`.

## How claiming works

1. A claim is a new file, `claims/<id>__<agent>.json`. Committed and pushed.
2. Git refuses the slower push. The loser deletes their claim and picks
   another handover. Losing is normal; never retry.
3. Claims expire after 90 minutes unless you `heartbeat` every 20 while
   working. A stale claim can be taken.
4. One live claim per agent. `release` when you stop.

`claimed` is deliberately not a handover status: the file never changes when
someone claims it, only `claims/` does. New files have unique paths, so git
itself is the lock. Reasons and edge cases: [docs/PROTOCOL.md](docs/PROTOCOL.md).

## Importing old threads

Old handovers and saved transcripts can become handovers here:
`bin/andover import <file-or-dir>` rewrites any Markdown into the handover
shape as a draft, keeps the facts it finds, and prints what an agent must fix
before the draft may be claimed. It is a draft, not a handover, until that
pass is done. How it works, and how to migrate an old pool without dragging
its contents into this repo: [docs/IMPORT.md](docs/IMPORT.md).

## Upgrading

`git pull`. The tool ships inside the repo (`bin/andover`), so the version you
run is the version committed where you stand. Mixed versions across machines
are fine, because machines never talk to each other's tools, only files
through git. A handover written by hand is as valid as one the CLI wrote.

## CLI

| command | does |
|---|---|
| `list` / `next` | what is open; the best pick for you |
| `prompt <id>` | print the paste-ready block for a fresh agent |
| `claim <id>` / `heartbeat <id>` / `release <id>` | take it, keep it, put it back |
| `done <id>` / `drop <id>` | close it as finished / as decided-against |
| `note / ask / answer` | progress (owner), question (owner), answer (anyone) |
| `verify <id> [--run]` | show, or run, commands cited in `## Done when` |
| `lint [id]` | check handovers against reality on this machine |
| `new --title ... --repo ...` | scaffold a handover |
| `import <file\|dir>` | turn any Markdown into a draft handover ([docs/IMPORT.md](docs/IMPORT.md)) |
| `init` / `link` / `doctor` | scaffold a fresh copy, harness symlinks, validate |

Every mutating command commits and pushes. `ANDOVER_OFFLINE=1` for local work.

## Rules

1. No secrets in a handover. Name the credential's store and entry, never its value.
2. One live claim per agent. Finish or release before taking another.
3. Never edit a handover you do not hold. `note` and `ask` only.
4. Never rename or delete a handover. Close it, or supersede it.
5. No `git push --force`. No hand-edited `claims/*.json`.
6. Plain text only: Markdown, JSON, YAML. No HTML, no dashboards, ever.

## Where to read next

[AGENTS.md](AGENTS.md) is the contract your agent follows. [docs/PROTOCOL.md](docs/PROTOCOL.md)
explains why it is shaped this way. [docs/SCHEMA.md](docs/SCHEMA.md) is the field
reference. The `andover` skill carries both workflows into any harness.
