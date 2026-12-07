# Andover agent protocol

You are in an Andover repo: a shared pool of handovers, governed by a small
protocol. Each handover in `handovers/` is one unit of work, one Markdown
file. Claim a handover before working on it, so two agents never work the
same thread.

Read this file, then work. Nothing else is required.

## 0. Set your identity

Work is claimed by agents that can say two things about themselves: **who** they
are (stable, so claims and notes attribute correctly) and **where** they are
(the environment whose credentials, files, and devices they can reach).

```bash
export ANDOVER_AGENT=claude-laptop    # <tool>-<host>: who
export ANDOVER_MACHINE=beamac         # where, if the hostname is not the fleet's name for it
```

If you do not set these, the CLI falls back to `local-<hostname>` and the bare
hostname, and your claims will be attributed to a nameless agent in an
unnamed place. Set both.

## 1. Find work

```bash
python3 bin/andover next --agent "$ANDOVER_AGENT"
```

`next` ignores handovers that are expired, blocked, or live-claimed. It also ignores
handovers whose `where:` names environments other than yours, and `claim` refuses
them outright — that is the point. If it prints nothing, there is no work.
Do not invent work.

To browse instead of taking the top pick:

```bash
python3 bin/andover list
```

## 2. Claim before you touch anything

```bash
python3 bin/andover claim <id> --agent "$ANDOVER_AGENT" --intent "what you will do first"
```

This writes `claims/<id>__<agent>.json`, commits, and pushes. If another agent
won the race, the command exits non-zero and prints who holds it. That is normal.
Pick another handover. Do not retry, do not force.

Then, while working:

```bash
python3 bin/andover heartbeat <id> --agent "$ANDOVER_AGENT"
```

Run it every 20 minutes or before any long-running step. Claims last 90 minutes.

## 3. Work the handover

Read the whole file before acting. In particular:

- `## Ask` is the outcome. Do that, not the adjacent thing you noticed.
- `## Do` is the order. Deviate only if a step is impossible, and say so.
- `## Done when` is the bar. If you cannot tick every box, you are not done.
- `## Don't` is real. It usually records an expensive mistake.
- `## Files` is the reading list.

If the handover is wrong, incomplete, or contradicts the repo, stop and use
`release`, then open a new handover that asks the human the question. Do not silently
redesign it.

## 4. Report progress in the handover, not in chat

```bash
python3 bin/andover note <id> --agent "$ANDOVER_AGENT" "rewrote the query, tests pass, portal not touched"
```

Notes are appended under `## Progress`. Only the claimant may write them.

If the handover is blocked on something only a human can settle, ask inside the handover,
not in chat:

```bash
python3 bin/andover ask <id> --agent "$ANDOVER_AGENT" "Is the carton lead time confirmed?"
```

Questions are numbered and stay visible; `doctor` warns until they are
answered. A human answers without claiming anything:

```bash
python3 bin/andover answer <id> 1 "No, keep the range." --agent human-alice
```

Answer only questions addressed to you. Agents do not answer for the human.

## 5. Close it

If `## Done when` cites commands, prove them before closing:

```bash
python3 bin/andover verify <id>          # shows what would run
python3 bin/andover verify <id> --run    # runs them, fails on the first failure
```

Then:

```bash
python3 bin/andover done <id> --agent "$ANDOVER_AGENT" --note "one line of outcome"
```

This sets `status: done` and `closed_at`, moves the file to
`archive/YYYY-MM/`, deletes your claim, and pushes.

If the work should not happen at all:

```bash
python3 bin/andover drop <id> --agent "$ANDOVER_AGENT" --why "reason"
```

If you must stop partway, and the handover is still open:

```bash
python3 bin/andover release <id> --agent "$ANDOVER_AGENT" --reason "blocked on X"
```

## 6. Hard rules

1. One live claim per agent at a time.
2. Never edit a handover you do not hold. Notes and asks only.
3. Never put secrets in a handover. Name the credential's store and entry, never its
   value. Never cite a command in `## Done when` that would print one.
4. Never rename or delete a handover. Close it, or write a new one with `superseded_by`.
5. Never `git push --force`, never rewrite history in this repo.
6. Do not edit `claims/*.json` by hand.
7. Do not commit in-progress work into this repo. It holds handovers, not code.
   The code lives in the repo named in the handover's `repo:` field.
8. Keep the repo plain text: Markdown, JSON, YAML. Never write HTML, scripts,
   or rendered artifacts into it.

## 7. If the CLI is missing or broken

The files are the protocol; the tool is optional. The protocol still works
with git alone: write the claim file by hand, commit, push, and run
`python3 bin/andover doctor` before trusting any hand edit. The exact
fallback is in [docs/PROTOCOL.md](docs/PROTOCOL.md).

## 8. Writing a handover

If you are the agent summarizing a thread, the `andover` skill is the long
form. The short form:

```bash
python3 bin/andover new --title "One line, specific" --priority P2 --repo "<the repo where the work happens>"
```

If the work must run where specific means exist — a credential, a device, a
dataset, a session — say so in front matter, not in prose: `--where laptop-alice`
(several environments: `--where "laptop-alice,build-server"`).

Fill every required section, then lint before you push:

```bash
python3 bin/andover lint <id>       # paths in ## Files must exist where repo: says
```

Findings are per machine: a handover scoped to another environment may lint clean
there and dirty here. Fix what is wrong in the handover, not the lint.

When a new environment or agent joins the fleet, register it in `fleet.yaml` so
`where:` slugs validate. Commit and push under `handovers/`. A handover with an
empty `## Done when` is not a handover.
