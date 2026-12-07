# Schema

Everything `bin/andover doctor` enforces, in one page.

## Handover path and ID

```text
handovers/YYYY-MM-DD_<slug>.md
```

- `YYYY-MM-DD`: the day the handover was written
- `<slug>`: `[a-z0-9][a-z0-9-]*`, a few kebab words, unique, no trailing hyphen
- the ID is the filename without `.md`, and must equal the `id:` field

Example: `2026-12-07_finish-installing` (ships in this repo).

## Front matter

```yaml
---
id: 2026-12-07_finish-installing
priority: P1
created: 2026-12-06T09:40:00+01:00
expires: 2026-12-20
status: open
pickup: any
repo: example-project
superseded_by:
---
```

| field | required | allowed | notes |
|---|---|---|---|
| `id` | yes | matches filename | the handle used everywhere |
| `priority` | yes | `P0` `P1` `P2` `P3` | sort order |
| `created` | yes | ISO 8601 with time | when the handover was written |
| `expires` | yes | `YYYY-MM-DD` | context staleness, not a deadline |
| `status` | yes | `open` `blocked` `done` `dropped` | never `claimed` |
| `pickup` | yes | `any` `agent` `human` or an agent slug | who may claim |
| `where` | no | `any` or environment slug(s) | environments that can execute the work; enforced by `next` and `claim` |
| `schema` | no | version number | handover format version; `1` today |
| `repo` | yes | repo name or URL | where the code work happens |
| `superseded_by` | no | handover ID | set when replaced |
| `imported` | no | ISO 8601 | written by `import`; marks a draft made from another document |
| `closed_at` | on close | ISO 8601 | written by `done` / `drop` |
| `closed_by` | on close | agent slug, or `human-<name>` | written by `done` / `drop` |

Values are plain scalars, inline lists, or ISO timestamps. Quoted strings are
fine. Do not use nested maps or multi-line YAML blocks; the parser is deliberately
small so that any agent can read the format.

## Place (`where:`)

`pickup:` says who may claim; `where:` says from which environments the work can
be executed. Defaults to `any`.

- an environment is whatever the fleet needs it to be: a machine, a container,
  a browser profile, a shared server, a desk. The protocol does not enumerate
- names are lowercase slugs (same shape as agent slugs), one per handover or an
  inline list for several: `where: laptop-alice`, `where: [beamac, build-server]`
- before claiming, an agent must be able to state which environment it occupies,
  using the same vocabulary the handovers use; `next` hides handovers whose `where:`
  excludes it, and `claim` refuses with a message naming both environments
- claim files record the claimant's environment as `host`; `doctor` warns when a
  live claim was made from an environment the handover does not allow
- the rule of thumb: when the work needs a means (credential, device, dataset,
  session, human) that exists in one environment only, set `where:` to that
  environment. Do not write it only in prose
- the reference binding resolves the agent's own environment from
  `ANDOVER_MACHINE`, falling back to the hostname's first label. Any harness may
  resolve it differently; the vocabulary in the handovers is what it must match

## Compatibility

The files are the protocol; the tool is optional. A handover written by hand
is as valid as one the CLI wrote. Four rules keep mixed tool versions safe:

1. **Readers forgive.** Unknown front-matter fields, unknown headings, and
   unknown claim keys are ignored, never rejected. This is a tolerant reader,
   in the Postel sense: strict about what matters for coordination, loose
   about everything else.
2. **Writers stay old-compatible.** Field names are never renamed or removed.
   Format changes are additive only, and gated by `schema:`. A tool that knows
   `schema: 1` reads a future file with a warning, not an error.
3. **No lazy migrations.** The tool never rewrites existing files into a newer
   shape. `new` writes the current shape; old files stay as written.
4. **Coordination is file exchange.** Machines never talk to each other's
   tools, only through git. Different machines may run different tool
   versions forever, as long as the file shapes stay compatible.

`doctor` enforces the coordination-critical shape (ids, references, claim
coherence) and only warns about version skew: an unknown-but-well-formed
`where:` slug, a `schema:` newer than the tool knows.

The tool itself travels inside the repo (`bin/andover`), so "upgrading" is
`git pull`, and the version you run is the version committed where you stand.

## The registry (`fleet.yaml`)

Environment and agent names are instance data, so they live in one instance
file at the repo root, not in the protocol. `doctor` warns when a handover's
`where:` names an environment the registry does not define, so a typo stays
visible instead of becoming a permanently invisible handover:

```yaml
environments:
  laptop-alice:
    means: [dev-keys]
  build-server:
    means: [deploy-token, dataset]
    note: example environment with shared means
agents:
  cursor-laptop-alice: laptop-alice
  human-alice: laptop-alice
repos:
  example-project: ~/src/example-project
```

- `means` lists what lives in an environment that others cannot reach
  (credentials, datasets, devices); free-form, for writers and humans
- `agents` maps an agent slug to its home environment; informational
- `repos` maps a repo name to a local checkout path, with `~` allowed; this is
  what `andover lint` uses to test that a handover's named files exist
- no `fleet.yaml` is valid: a fleet can adopt the protocol without a registry,
  and `where:` is then only shape-checked

## Body

Required headings, in any order, exactly once:

```markdown
# <title, one line>

## Ask
## Context
## Do
## Done when
```

Recommended headings: `## State`, `## Don't`, `## Files`, `## Open questions`.

Written by the CLI: `## Progress` (one bullet per `note`) and `## Outcome`
(on close). `## Questions` has its own section below.

`## Done when` must contain at least one `- [ ]` checkbox, or `- [x]` once the
work is closed. `doctor` does not enforce prose quality, only the shape;
`andover lint` adds advisory content checks (an empty `## Ask`, a missing
`## Don't`, pasted code where a path would do, an oversized body, prose items
in `## Open questions`); see [PROTOCOL.md](PROTOCOL.md).

## Questions

`## Questions` holds what only a human (or another agent) can settle. The
claimant asks, the CLI numbers, anyone may answer — no claim needed:

```markdown
## Questions

- [ ] Q1 (cursor-mac 2026-12-06T15:00:00+01:00): Is the carton lead time confirmed?
  - A (human-alice 2026-12-06T16:00:00+01:00): No, keep the range.
```

- one `- [ ] Q<n>` line per question; an answer flips it to `- [x]` and adds
  an indented `A` line under it
- `doctor` warns about open handovers with unanswered questions, so the next agent
  sees them before claiming
- answer for the human with a `human-<name>` slug; agents should not answer
  questions addressed to someone else


## Claim file

```text
claims/<id>__<agent>.json
```

```json
{
  "id": "2026-12-07_finish-installing",
  "agent": "claude-laptop",
  "host": "alice-mbp",
  "claimed_at": "2026-12-06T09:52:11+01:00",
  "expires_at": "2026-12-06T11:22:11+01:00",
  "intent": "finish the install",
  }
```

- `agent` matches `[a-z0-9][a-z0-9-]*`, stable per environment and tool
- `host` is the claimant's environment, matched against the handover's `where:`
- `expires_at` is `claimed_at` plus 90 minutes (or the `--ttl` you passed)
- a live claim is one whose `expires_at` is in the future

Claims are disposable. Deleting one is how you release, and a crashed agent's
claim is cleaned up by expiry.

## Validation

```bash
python3 bin/andover doctor
```

Errors make `doctor` exit non-zero. Run it before every push; there is no CI
to catch you. Unknown front-matter fields, headings, and claim keys are
ignored, and version skew is a warning, never an error (see Compatibility):

- filename and `id` disagree, or the slug is malformed
- a required field is missing, or a value is outside its allowed set
- a required heading is missing
- a claim names a nonexistent handover, or a malformed agent slug
- an archived handover is not `done` or `dropped`
- two live claims on one handover
- a `schema` value that is not a version number

Warnings do not stop a push:

- an open handover past `expires`
- a claim past `expires_at`
- an agent holding more than one live claim
- a handover older than 30 days that is still open
- an open handover without a `schema:` field
- an open handover with unanswered questions
- a live claim made from an environment the handover's `where:` does not allow
- a `where` slug not defined in `fleet.yaml` (add it if it is a real environment)
- a `schema:` newer than this tool knows
