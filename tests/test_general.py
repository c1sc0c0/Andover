"""Tests for the general-purpose additions: schema version, fleet registry,
lint, verify, and ask/answer.

Run with the rest: python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import re
import unittest
from datetime import datetime
from pathlib import Path

from test_andover import Repo

HANDOVER = """---
id: {handover_id}
schema: 1
priority: P2
created: 2026-12-06T09:40:00+01:00
expires: 2026-12-20
status: open
pickup: any
where: any
repo: example-project
tags: []
superseded_by:
---

# Test handover

## Ask

Do the test thing.

## Context

Nothing yet.

## Do

1. Do it.

## Done when

- [ ] The output says `{marker}` (`echo {marker}`)
- [ ] The failure sentinel fails (`exit 3`)
- [ ] A human reviewed the output

## Don't

- Do not re-derive `{path}` from scratch.

## Files

- `{path}` the thing to read
"""


class GeneralTest(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()
        self.addCleanup(self.repo.close)

    def write_bag(self, **fields):
        defaults = {"marker": "hello", "path": "README.md"}
        defaults.update(fields)
        rel = self.repo.new("Scratch handover")
        handover_id = Path(rel).stem
        text = HANDOVER.format(handover_id=handover_id, **defaults)
        (self.repo.root / rel).write_text(text)
        return handover_id

    # ------------------------------------------------------------ schema

    def test_template_has_schema_version(self):
        rel = self.repo.new("Versioned handover")
        text = (self.repo.root / rel).read_text()
        self.assertIn("schema: 1", text)

    def test_doctor_rejects_bad_schema(self):
        handover_id = self.write_bag()
        path = self.repo.root / "handovers" / f"{handover_id}.md"
        path.write_text(re.sub(r"^schema: .*$", "schema: x", path.read_text(), flags=re.M))
        result = self.repo.run("doctor")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not a version number", result.stdout)

    # -------------------------------------------------------------- claim ttl

    def test_claim_ttl_flag(self):
        handover_id = self.write_bag()
        self.repo.run("claim", handover_id, "--ttl", "240", agent="cursor-mac")
        claim = json.loads(
            (self.repo.root / "claims" / f"{handover_id}__cursor-mac.json").read_text()
        )
        claimed = datetime.fromisoformat(claim["claimed_at"])
        expires = datetime.fromisoformat(claim["expires_at"])
        self.assertEqual((expires - claimed).total_seconds() / 60, 240)

    # -------------------------------------------------------------- fleet

    def add_fleet(self):
        (self.repo.root / "fleet.yaml").write_text(
            "environments:\n"
            "  laptop-alice:\n"
            "    means: [keychain]\n"
            "  build-server:\n"
            "    means: []\n"
            "agents:\n"
            "  cursor-laptop-alice: laptop-alice\n"
            "repos:\n"
            "  example-project: {0}\n".format(self.repo.root / "checkout")
        )

    def test_doctor_rejects_where_slug_missing_from_fleet(self):
        self.add_fleet()
        handover_id = self.write_bag()
        path = self.repo.root / "handovers" / f"{handover_id}.md"
        path.write_text(re.sub(r"^where: .*$", "where: bearmaq", path.read_text(), flags=re.M))
        result = self.repo.run("doctor")
        self.assertEqual(result.returncode, 0)
        self.assertIn("not defined in fleet.yaml", result.stdout)

    def test_doctor_warns_on_newer_schema(self):
        handover_id = self.write_bag()
        path = self.repo.root / "handovers" / f"{handover_id}.md"
        path.write_text(re.sub(r"^schema: .*$", "schema: 2", path.read_text(), flags=re.M))
        result = self.repo.run("doctor")
        self.assertEqual(result.returncode, 0)
        self.assertIn("newer than this tool knows", result.stdout)

    def test_doctor_tolerates_unknown_fields_and_headings(self):
        # a future tool version may add fields and headings; this tool must
        # read the file anyway (tolerant reader, compatibility rule 1)
        handover_id = self.write_bag()
        path = self.repo.root / "handovers" / f"{handover_id}.md"
        text = path.read_text()
        text = text.replace("superseded_by:\n", "superseded_by:\nfleet_tags: [new]\n")
        text = text.replace("## Files", "## Assignments\n\n something newer tools know.\n\n## Files")
        path.write_text(text)
        result = self.repo.run("doctor")
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_doctor_accepts_where_slug_in_fleet(self):
        self.add_fleet()
        handover_id = self.write_bag()
        path = self.repo.root / "handovers" / f"{handover_id}.md"
        path.write_text(re.sub(r"^where: .*$", "where: laptop-alice", path.read_text(), flags=re.M))
        self.assertEqual(self.repo.run("doctor").returncode, 0)


    def test_no_fleet_yaml_still_validates(self):
        handover_id = self.write_bag()
        self.assertEqual(self.repo.run("doctor").returncode, 0)

    # --------------------------------------------------------------- lint

    def test_lint_passes_on_existing_paths(self):
        self.add_fleet()
        checkout = self.repo.root / "checkout"
        (checkout / "sub").mkdir(parents=True)
        (checkout / "sub" / "README.md").write_text("real file\n")
        handover_id = self.write_bag(path="sub/README.md")
        self.assertEqual(self.repo.run("lint", handover_id).returncode, 0)

    def test_lint_flags_missing_paths(self):
        self.add_fleet()
        handover_id = self.write_bag(est="2x", path="nope/missing.md")
        result = self.repo.run("lint", handover_id)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("nope/missing.md", result.stdout)

    # ------------------------------------------------------------- verify

    def test_verify_shows_then_runs_commands(self):
        handover_id = self.write_bag(marker="hello")
        shown = self.repo.run("verify", handover_id)
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn("would run: echo hello", shown.stdout)
        self.assertIn("manual:", shown.stdout)
        run = self.repo.run("verify", handover_id, "--run")
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("-> ok", run.stdout)
        self.assertIn("1 failed commands", run.stdout)
        self.assertIn("manual: A human reviewed the output", run.stdout)

    # -------------------------------------------------------- ask / answer

    def test_ask_requires_the_claim_and_answer_does_not(self):
        handover_id = self.write_bag()
        held = self.repo.run("claim", handover_id, agent="cursor-mac")
        self.assertEqual(held.returncode, 0, held.stderr)

        asked = self.repo.run("ask", handover_id, "Is 3 to 4 weeks confirmed?", agent="cursor-mac")
        self.assertEqual(asked.returncode, 0, asked.stderr)
        self.assertIn("Q1", asked.stdout)

        text = (self.repo.root / "handovers" / f"{handover_id}.md").read_text()
        self.assertIn("## Questions", text)
        self.assertIn("- [ ] Q1 (cursor-mac", text)

        answered = self.repo.run(
            "answer", handover_id, "1", "Not confirmed, keep the range", agent="human-alice"
        )
        self.assertEqual(answered.returncode, 0, answered.stderr)
        text = (self.repo.root / "handovers" / f"{handover_id}.md").read_text()
        self.assertIn("- [x] Q1", text)
        self.assertIn("A (human-alice", text)

        again = self.repo.run("answer", handover_id, "1", "again", agent="human-alice")
        self.assertNotEqual(again.returncode, 0)

    def test_ask_without_claim_fails(self):
        handover_id = self.write_bag()
        result = self.repo.run("ask", handover_id, "a question", agent="drifter")
        self.assertNotEqual(result.returncode, 0)

    def test_doctor_surfaces_unanswered_questions(self):
        handover_id = self.write_bag()
        self.repo.run("claim", handover_id, agent="cursor-mac")
        self.repo.run("ask", handover_id, "a question", agent="cursor-mac")
        result = self.repo.run("doctor")
        self.assertEqual(result.returncode, 0)
        self.assertIn("1 unanswered question", result.stdout)

    # ----------------------------------------------------------------- log


    def test_init_scaffolds_a_wiped_copy(self):
        import shutil

        shutil.rmtree(self.repo.root / "handovers", ignore_errors=True)
        result = self.repo.run("init")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("created: handovers/.gitkeep", result.stdout)
        self.assertFalse(list((self.repo.root / "handovers").glob("*.md")))
        again = self.repo.run("init")
        self.assertIn("nothing to do", again.stdout)

    def test_install_writes_the_finish_handover(self):
        import os

        old = os.environ.get("ANDOVER_HOME")
        os.environ["ANDOVER_HOME"] = str(self.repo.root)
        try:
            result = self.repo.run("install")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("use this for handovers", result.stdout)
            self.assertIn("Step 2 of 2", result.stdout)
            written = list((self.repo.root / "handovers").glob("*_finish-installing.md"))
            self.assertEqual(len(written), 1)
            text = written[0].read_text()
            self.assertIn("Finish installing Andover", text)
            self.assertIn("There is no step 3", text)
            self.assertIn("Summarize this thread with Andover", text)
            again = self.repo.run("install")
            self.assertEqual(len(list((self.repo.root / "handovers").glob("*_finish-installing.md"))), 1)
        finally:
            if old is None:
                os.environ.pop("ANDOVER_HOME", None)
            else:
                os.environ["ANDOVER_HOME"] = old


if __name__ == "__main__":
    unittest.main()
