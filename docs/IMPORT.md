# Import

`import` takes any Markdown — an old handover from a previous pool, a chat
transcript saved as a file, project notes — and rewrites it into the handover
shape as a **draft**. It reads the source, keeps what is already structured,
derives what it must, and then tells an agent exactly what to fix before the
result may be claimed.

    python3 bin/andover import <file-or-directory>... [--repo R] [--priority P] [--where W] [--dry-run]

`import` writes drafts straight into `handovers/`. Use `--dry-run` to print
them and write nothing. Directories are imported recursively; `README.md`
files and anything inside a dotted directory are skipped.

## The division of labor

The CLI is deliberately dumb; the agent is the intelligence.

**The CLI does the mechanical part** — the part that must be reliable and
reproducible:

- Front matter: known fields are kept, unknown fields (`tags`, `est`,
  `blocked_by`, anything non-standard) are dropped and reported. `schema:` is
  written as `1`, and an `imported:` timestamp is added for provenance.
- Headings: `## Ask`, `## Context`, `## State`, `## Do`, `## Done when`,
  `## Don't`, `## Files`, `## Open questions`, `## Progress`, `## Questions`
  and their common synonyms (`Goal`, `Background`, `Plan`, `Acceptance
  criteria`, `Gotchas`, ...) are mapped to the canonical sections. Unknown
  headings survive as `###` blocks under `## Context`.
- Derivations, each reported as a flag: a missing `## Ask` from the opening
  text; missing steps from numbered lists; `## Done when` from checkboxes
  found anywhere (or one review criterion if the source has none); `## Don't`
  from negative bullets; `## Files` from backticked paths.
- Identity: a valid source `id:` is kept (collisions get a `-2` suffix);
  otherwise the id is derived from the title and the source's creation date —
  or the file name's `YYYY-MM-DD` prefix when the source has no front matter.
- Lint runs over every written draft and prints its findings.

**The agent does the understanding** — the part a script cannot do. Every
import ends with the same brief:

    these are drafts, not handovers. Before anyone claims one:
      1. Read the source beside the draft.
      2. Make ## Ask one sentence naming the outcome.
      3. Mark anything unverified as 'unverified'; replace pasted code with paths.
      4. Fill ## Don't with the dead ends the source already paid for.
      5. python3 bin/andover lint <id> && python3 bin/andover doctor

Until an agent has done that pass, the draft is a structure with the source's
facts in roughly the right places — not a briefing. A draft that is merely
lint-clean is not done.

## What import guarantees

- The draft passes `doctor` shape checks: valid id, required fields and
  headings, at least one checkbox in `## Done when`.
- Nothing is invented. Everything in the draft comes from the source; what
  could not be found is flagged, not fabricated.
- Provenance: every imported file carries `imported: <ISO 8601>` in its front
  matter. A pool audit can list imported drafts with
  `grep -l '^imported:' handovers/*.md`.

## What import cannot do

- It cannot judge truth. Facts it copies may be stale or wrong; the review
  pass catches that.
- It cannot shorten. A transcript becomes a draft of transcript length;
  turning it into a briefing is the agent's rewrite.
- It cannot choose a repo. If the source has no `repo:` field, pass `--repo`.

## Importing an old pool

The intended use is migrating handovers from an older pool (or anywhere else)
into a new one:

1. Clone or copy the old pool somewhere **outside** the new pool's repo.
2. Point `import` at its `handovers/` (and `archive/` if you want closed
   threads too; closed sources keep `status: done` / `dropped`).
3. Run the review brief over every draft, then `doctor` and `lint`.
4. Commit the drafts you accept.

If you are testing the import path itself, run it in a throwaway copy of the
pool, not in the real one. Imported sources are user content: never commit
them, or fixtures made from them, into the Andover repo itself. The feature
ships; the corpus stays home.
