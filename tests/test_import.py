"""Tests for `andover import`: any Markdown in, a draft handover out.

The fixtures here are synthetic. Import is meant for real old handovers and
chat transcripts; those live outside this repo and must never be committed
into it (import stamps provenance with an `imported:` field instead).

Run with the rest: python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import unittest
from pathlib import Path

from test_andover import Repo

SHAPED_SOURCE = """---
id: 2026-11-01_alpha-widget
schema: 1
priority: P1
created: 2026-11-01T09:00:00+01:00
expires: 2026-11-20
status: open
pickup: any
where: [rack-a, rack-b]
repo: demo-project
tags: [one, two]
est: 30m
blocked_by: []
superseded_by:
---

# The alpha widget parses dates twice

## Ask

Make the alpha widget parse dates exactly once per run.

## Context

The widget grew a second parse pass in October. Decided: keep the fast path,
drop the second pass, never cache parsed values.

## State

- Checkout: `~/Development/demo-project`, branch `main`
- Parser: `src/widget/dates.py`

## Do

1. Delete the second parse pass in `src/widget/dates.py`.
2. Run the parser tests.

## Done when

- [ ] Each date is parsed once per run.
- [ ] The parser tests pass.

## Don't

- Do not touch the fast path.

## Files

- `src/widget/dates.py` the parser

## Open questions

- None. Remove this section if it stays empty.

## Progress

- 2026-11-01T10:00:00+01:00 `cursor-demo`: located the second pass.
"""

RAW_SOURCE = """# Fix the flaky importer test

The importer test fails once in ten runs. The outcome wanted: the test
passes ten times in a row, locally and elsewhere.

## Background

The test writes a scratch file under the repo and asserts on a glob, so a
leftover file from the previous run makes it flaky. Cleaning the scratch
directory in setUp did not help; the failure is a race with a cleanup hook.

## Plan

1. Point the test at its own temporary directory.
2. Assert on the returned path, not on a glob.
3. Run it ten times.

## Gotchas

- Never assert on directory ordering.
- Avoid reusing the shared scratch directory.

## Checks

- [ ] Ten consecutive runs pass.
- [ ] No other test reads that directory.

## Unknowns

- Why the cleanup hook runs before teardown is unclear (unverified).

Related files: `tests/test_flaky.py`, `tests/conftest.py`.
"""


class TestImport(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()
        self.sources = Path(self.repo.tmp.name) / "sources"
        self.sources.mkdir(exist_ok=True)

    def tearDown(self):
        self.repo.tmp.cleanup()

    def run_import(self, *args):
        return self.repo.run("import", *args)

    def test_handover_shaped_source_keeps_fields_drops_the_rest(self):
        source = self.sources / "old.md"
        source.write_text(SHAPED_SOURCE, encoding="utf-8")
        result = self.run_import(str(source))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        path = self.repo.root / "handovers" / "2026-11-01_alpha-widget.md"
        self.assertTrue(path.exists())
        text = path.read_text(encoding="utf-8")
        self.assertIn("priority: P1", text)
        self.assertIn("where: [rack-a, rack-b]", text)
        self.assertIn("repo: demo-project", text)
        self.assertIn("status: open", text)
        self.assertIn("## Progress", text)
        self.assertIn("- 2026-11-01T10:00:00+01:00 `cursor-demo`", text)
        self.assertNotIn("tags:", text)
        self.assertNotIn("est:", text)
        self.assertNotIn("blocked_by:", text)
        self.assertIn("imported:", text)
        doctor = self.repo.run("doctor")
        self.assertEqual(doctor.returncode, 0, doctor.stdout + doctor.stderr)

    def test_arbitrary_markdown_becomes_a_valid_draft(self):
        source = self.sources / "notes.md"
        source.write_text(RAW_SOURCE, encoding="utf-8")
        result = self.run_import(str(source), "--repo", "demo-project")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        files = list((self.repo.root / "handovers").glob("*.md"))
        self.assertEqual(len(files), 1)
        text = files[0].read_text(encoding="utf-8")
        for heading in ("## Ask", "## Context", "## Do", "## Done when"):
            self.assertIn(heading, text)
        self.assertIn("# Fix the flaky importer test", text)
        self.assertIn("1. Point the test at its own temporary directory.", text)
        self.assertIn("- [ ] Ten consecutive runs pass.", text)
        self.assertIn("- Never assert on directory ordering.", text)
        self.assertIn("- `tests/test_flaky.py`", text)
        doctor = self.repo.run("doctor")
        self.assertEqual(doctor.returncode, 0, doctor.stdout + doctor.stderr)

    def test_dry_run_writes_nothing(self):
        source = self.sources / "notes.md"
        source.write_text(RAW_SOURCE, encoding="utf-8")
        result = self.run_import(str(source), "--repo", "demo-project", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("draft (dry run, not written)", result.stdout)
        self.assertIn("# Fix the flaky importer test", result.stdout)
        handovers = list((self.repo.root / "handovers").glob("*.md"))
        self.assertEqual(handovers, [])

    def test_import_needs_a_repo(self):
        source = self.sources / "notes.md"
        source.write_text(RAW_SOURCE, encoding="utf-8")
        result = self.run_import(str(source))
        self.assertEqual(result.returncode, 1)
        self.assertIn("--repo", result.stderr)
        self.assertFalse((self.repo.root / "handovers" / "notes.md").exists())

    def test_directory_import_skips_readme_and_resolves_collisions(self):
        first = self.sources / "alpha.md"
        second = self.sources / "beta.md"
        first.write_text(SHAPED_SOURCE, encoding="utf-8")
        second.write_text(SHAPED_SOURCE, encoding="utf-8")
        (self.sources / "README.md").write_text("# skip me", encoding="utf-8")
        result = self.run_import(str(self.sources))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        names = sorted(path.name for path in (self.repo.root / "handovers").glob("*.md"))
        self.assertEqual(
            names,
            ["2026-11-01_alpha-widget-2.md", "2026-11-01_alpha-widget.md"],
        )

    def test_closed_source_keeps_its_status(self):
        closed = SHAPED_SOURCE.replace("status: open", "status: done")
        closed = closed.replace(
            "- [ ] Each date is parsed once per run.",
            "- [x] Each date is parsed once per run.",
        )
        closed = closed.replace("## Progress", "## Outcome\n\nDone, the parser tests pass.\n\n## Progress")
        source = self.sources / "closed.md"
        source.write_text(closed, encoding="utf-8")
        result = self.run_import(str(source))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        text = (self.repo.root / "handovers" / "2026-11-01_alpha-widget.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("status: done", text)
        self.assertIn("## Outcome", text)
        self.assertIn("- [x] Each date is parsed once per run.", text)


if __name__ == "__main__":
    unittest.main()
