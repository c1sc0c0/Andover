# Protocol

Why Andover is shaped this way, and what happens at the edges. The short version
is [AGENTS.md](../AGENTS.md). Field-level reference is [SCHEMA.md](SCHEMA.md).

## Protocol versus binding

The protocol below is defined in capacities — identity, role, place, means —
so it holds for any fleet of agents: laptops, containers, browser sessions,
shared servers. What is written in `bin/andover`, the environment variables, and
the default name resolution is one **binding** of the protocol: the reference
CLI that ships with this repo. An environment names its machines and credential
stores however it likes; only the shapes in [SCHEMA.md](SCHEMA.md) are fixed.
Concrete names (`laptop-alice`, `example-project`, a keychain service) are instance data and
belong in handover files and config, never in the protocol text.

## Stays plain text

Every byte in this repo is Markdown, JSON, or YAML. No HTML, no dashboards, no
app surface, now or later; the CLI's stdout is the human interface. If
something seems to need a web page, the handover text is wrong: fix the text,
not the medium.

## The two invariants

1. **A handover is a document, not a record.** Its bytes change only when the thread
   closes. That makes it safe to read at any time and cheap to cache.
2. **A claim is a new file, never an edit.** Unique paths are the only lock that
   git gives you for free.

Everything else follows from those two.

## Why claims are separate files

The obvious design is a `claimed_by:` field in the handover's front matter. It fails:

- Editing front matter rewrites the whole file. Two agents editing at once means
  one silently wins, because a full-file replace has no merge conflicts.
- The handover becomes mutable, so a reader can never be sure the `## Do` list it just
  read is the one it is about to execute.
- Releasing requires a second rewrite, so the failure has the same shape.

A claim in `claims/` is a file that did not exist before. Two agents writing
`claims/<id>__cursor-mac.json` and `claims/<id>__claude-laptop.json` do not
conflict; the second push is simply rejected by the remote. The loser deletes its
file, and the winner's claim is untouched. The repository is the lock.

## The claim race, step by step

```text
A: pull -> sees no claim -> writes claimA -> push  OK
B: pull -> sees no claim -> writes claimB -> push  REJECTED (non fast forward)
B: pull --rebase -> now sees claimA (unexpired) -> deletes claimB -> stops
```

If both pushes land in a different order, the same rule applies with the roles
swapped: whoever pushes second is rejected, pulls, and sees the first. If both
somehow land (different environments, clock skew, a push to a mirror), the tie is
resolved by `claimed_at`, and `doctor` reports the duplicate so a human can drop
one. Duplicates are self-healing, not fatal.

The loser is told three things: who has it, until when, and which handover to try
next. Losing is a normal outcome, not an error to retry.

## Claims expire: heartbeats and stealing

A claim carries `expires_at`, 90 minutes after it was made. The claimant
rewrites the file every 20 minutes, which pushes the expiry out and proves
it is alive.

Why expiry instead of a permanent lock: agents crash, laptops close, sessions
get killed. A permanent lock turns one crash into a dead handover that nobody
can take. An expiry turns it into a delay.

Taking a stale claim: `claim` sees the existing claim has `expires_at` in
the past, writes its own claim, deletes the stale file, and posts a note on
the handover recording the takeover.

The old agent may still be alive and not know it lost. That is why the first
thing a claimant does after a long step is `heartbeat`, and why a rejected
heartbeat means stop. If your heartbeat fails because the claim is gone, you lost
your claim: finish nothing, commit nothing, and say why in a note if the
handover is still open.

## Priority and expiry

| priority | meaning | guidance |
|---|---|---|
| `P0` | drop everything | the human is blocked, or money is leaking |
| `P1` | today | a customer or a deadline is waiting |
| `P2` | this week | normal work |
| `P3` | whenever | cleanup, nice to have |

`expires` is not a deadline for the work. It is the date the *context* goes
stale. A handover about a live Stripe dispute is good for days; a handover about
a file layout may be good for a month. After expiry, an agent must rewrite the
context or drop the handover, never act on it blindly.

`doctor` lists expired handovers. Nothing expires automatically, because a human
should see what got abandoned.


## Closing

`done` performs five writes in one commit:

1. `status: done` and `closed_at:` in front matter.
2. a `## Outcome` section with the closing note and the agent
3. move to `archive/YYYY-MM/`, month taken from `closed_at`
4. delete the claim file

Archiving by close month, not creation month, keeps the archive readable as a
history of when work finished.

`drop` is the same but with `status: dropped` and a required `--why`. A dropped
handover is kept. The reasons are the most valuable thing in the repo after a year.

## What counts as a good handover

A handover is good when the next agent can act without asking anything. Test it
by deleting the conversation that produced it and reading only the file.

- The `## Ask` names one outcome. Not a theme, not an area.
- `## Context` records decisions and dead ends, not the whole story.
- Facts the thread asserted but never verified are marked "unverified". A
  confident guess read as truth becomes a false premise for everything the
  next agent does.
- `## Done when` is testable by someone who was not there.
- `## State` pins the facts that are expensive to rediscover: branch, file paths,
  IDs, totals, the value that must not be re-derived.
- `## Don't` exists whenever a previous attempt failed. It is the cheapest part
  to write and the most expensive to omit.
- The file points at artifacts by path or URL and never pastes them. A handover
  much longer than the work needs recreates the noise it was written to escape.

Anti-patterns: a link dump with no `## Ask`; a summary of the conversation rather
than a brief for the work; "fix the bug" with no reproduction; acceptance
criteria that are opinions; pasted code or transcript where a path would do.

The pickup test closes the loop: a fresh agent reads the file, says the goal,
the settled decisions and the next step back in its own words, and is already
right. `andover prompt` prints that restatement as part of the paste-ready
text.

## Secrets

Handovers are read by every agent, and possibly by a model with browsing. So:

- no API keys, passwords, tokens, or customer personal data beyond what the thread
  needs
- reference a credential by its store and entry name (whatever the environment
  calls its credential store), and let the agent fetch
- if a handover truly needs a value, put it in the environment and say which variable

## Environments

The repo is the synchronization point. `pull --rebase` before claiming, and never
work offline for long: a claim pushed from one environment is what stops the
others. `ANDOVER_OFFLINE=1` exists for tests, not for real work.

A handover may require two capacities before it can be claimed: **role**
(`pickup:` — may an agent do this at all, or does it need a human?) and
**place** (`where:` — can this environment execute the work?). Place exists
because work often needs a **means** (a credential, a device, a dataset, a
session, a human) that lives in one environment and cannot be replicated from
another. Prose explains; front matter enforces.

The mechanics — slug shapes, resolution, the fleet registry — are in
[SCHEMA.md](SCHEMA.md). The protocol part is the rule: an agent must state
which environment it occupies, in the same vocabulary the handovers use, and
the two answers must match for a claim to succeed.

## Questions for humans

`## Open questions` in prose is where questions used to die. A handover that needs a
human decision carries a numbered `## Questions` section instead: the claimant
asks with `andover ask`, and the human (or an agent answering for them) answers
with `andover answer`, without holding the handover. The answer lands in the file the
next agent reads, not in a chat that died with the session.

`doctor` warns about unanswered questions. That warning is the routing: the
next agent sees the question before claiming, and either waits, works around
it, or answers it. Nobody has to remember to check a chat.

## Verification

A handover is closed on the claimant's word, which is why `## Done when` should
cite commands where it can. `andover verify <id>` shows the cited commands;
`--run` executes them and fails on the first failing exit code. Manual items
(judgement calls, physical actions) stay manual; verify lists them as such.
Running commands from a handover file is opt-in by design: the claimant was
going to run those steps anyway; verify only makes the evidence reproducible
instead of narrated.

`andover lint` checks open handovers against reality on this machine:
whether `## Files` names any paths, and whether those paths exist in the repo
named by `repo:`. It also checks the prose shape the protocol asks for: an
empty or link-only `## Ask`, a missing `## Don't`, pasted code where a path
would do, an oversized body, and prose items in `## Open questions` that belong
in `## Questions` where answers can land. Findings are per machine by nature; a
handover scoped to one environment may lint clean there and dirty elsewhere.

Nothing runs automatically; there is no CI. The discipline is the protocol:
`doctor` and `lint` before every push. An environment that wants mechanical
enforcement can wire its own CI around those two commands, which is a binding
choice, not part of the protocol.

## Recovery

| situation | do |
|---|---|
| your claim was rejected | another agent has it; pick another handover |
| your heartbeat is rejected | your claim expired or was taken; stop |
| a handover contradicts the repo | release it and open a question handover |
| two claims exist for one id | `doctor` names both; the older `claimed_at` holds, drop the other |
| a handover is expired but still relevant | rewrite the context and bump `expires` |
| the repo is dirty from a half-finished edit | `git status`, discard only your own paths, then `doctor` |

## Without the CLI

The protocol still works with git alone. Write the claim file, commit, push:

```bash
git pull --rebase
cat > "claims/<id>__<agent>.json" <<'JSON'
{"id":"<id>","agent":"<agent>","host":"<host>","claimed_at":"<iso8601>","expires_at":"<iso8601>","intent":"..."}
JSON
git add claims && git commit -m "claim: <id> by <agent>" && git push
```

If the push is rejected, pull and look for another claim on the same id. If one
exists and has not expired, delete yours and stop. Then
`python3 bin/andover doctor` before you trust any hand edit.
