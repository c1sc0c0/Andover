"""Tests for bin/andover. Run: python3 -m unittest discover -s tests -v"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent
CLI = SOURCE / "bin" / "andover"
ID_RE = re.compile(r"^\d{4}-\d{2}-\d{2}_[a-z0-9][a-z0-9-]*$")


class Repo:
    """A throwaway Andover repo with the CLI copied in."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "andover"
        for name in ("handovers", "claims", "archive", "templates", "bin"):
            (self.root / name).mkdir(parents=True, exist_ok=True)
        shutil.copy(CLI, self.root / "bin" / "andover")
        shutil.copy(SOURCE / "templates" / "HANDOVER.md", self.root / "templates" / "HANDOVER.md")
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "user.name", "test")
        self.git("add", "-A")
        self.git("commit", "-qm", "init")

    def git(self, *args, check=True):
        return subprocess.run(
            ["git", *args], cwd=self.root, capture_output=True, text=True, check=check
        )

    def add_remote(self):
        bare = Path(self.tmp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", "-q", str(bare)], check=True)
        self.git("remote", "add", "origin", str(bare))
        self.git("push", "-qu", "origin", "HEAD")
        return bare

    def run(self, *args, agent=None, offline=True):
        env = dict(os.environ)
        if offline:
            env["ANDOVER_OFFLINE"] = "1"
        else:
            env.pop("ANDOVER_OFFLINE", None)
        if agent:
            env["ANDOVER_AGENT"] = agent
        return subprocess.run(
            [sys.executable, str(self.root / "bin" / "andover"), *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            env=env,
        )

    def new(self, title="Fix the thing", **kwargs):
        kwargs.setdefault("repo", "Andover")
        args = ["new", "--title", title]
        for key, value in kwargs.items():
            args += [f"--{key}", str(value)]
        result = self.run(*args)
        assert result.returncode == 0, result.stderr
        return result.stdout.split()[1]

    def close(self):
        self.tmp.cleanup()


class AndoverTest(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()
        self.addCleanup(self.repo.close)

    def test_new_creates_valid_bag(self):
        rel = self.repo.new("Newsletter calendar fix")
        handover_id = rel.split("/")[-1][:-3]
        self.assertRegex(handover_id, ID_RE)
        self.assertTrue((self.repo.root / rel).exists())
        self.assertEqual(self.repo.run("doctor").returncode, 0)

    def test_new_appends_suffix_on_collision(self):
        first = self.repo.new("Same title")
        second = self.repo.new("Same title")
        self.assertNotEqual(first, second)
        self.assertTrue(second.endswith("-2.md"), second)

    def test_second_agent_cannot_claim(self):
        rel = self.repo.new("Newsletter calendar fix")
        handover_id = rel.split("/")[-1][:-3]
        first = self.repo.run("claim", handover_id, agent="cursor-mac")
        self.assertEqual(first.returncode, 0, first.stderr)
        second = self.repo.run("claim", handover_id, agent="claude-laptop")
        self.assertNotEqual(second.returncode, 0)
        self.assertIn("claimed by cursor-mac", second.stderr)

    def test_claim_refuses_expired_bag(self):
        rel = self.repo.new("Old context")
        path = self.repo.root / rel
        text = re.sub(
            r"^expires: .*$", "expires: 2020-01-01", path.read_text(), flags=re.M
        )
        path.write_text(text)
        handover_id = path.stem
        result = self.repo.run("claim", handover_id, agent="cursor-mac")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("expired", result.stderr)

    def test_done_archives_and_releases(self):
        rel = self.repo.new("Newsletter calendar fix")
        handover_id = rel.split("/")[-1][:-3]
        self.repo.run("claim", handover_id, agent="cursor-mac")
        result = self.repo.run(
            "done", handover_id, "--note", "fee booked once", agent="cursor-mac"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(list((self.repo.root / "handovers").glob("*.md")))
        archived = list((self.repo.root / "archive").rglob(f"{handover_id}.md"))
        self.assertEqual(len(archived), 1)
        text = archived[0].read_text()
        self.assertIn("status: done", text)
        self.assertIn("## Outcome", text)
        self.assertFalse(list((self.repo.root / "claims").glob("*.json")))

    def test_heartbeat_extends_the_claim(self):
        rel = self.repo.new("Newsletter calendar fix")
        handover_id = rel.split("/")[-1][:-3]
        self.repo.run("claim", handover_id, "--ttl", "5", agent="cursor-mac")
        path = self.repo.root / "claims" / f"{handover_id}__cursor-mac.json"
        before = json.loads(path.read_text())["expires_at"]
        result = self.repo.run("heartbeat", handover_id, "--ttl", "120", agent="cursor-mac")
        self.assertEqual(result.returncode, 0, result.stderr)
        after = json.loads(path.read_text())
        self.assertNotEqual(before, after["expires_at"])
        self.assertNotIn("_path", after)
        self.assertEqual(after["agent"], "cursor-mac")

    def test_note_requires_the_claim(self):
        rel = self.repo.new("Newsletter calendar fix")
        handover_id = rel.split("/")[-1][:-3]
        denied = self.repo.run("note", handover_id, "hello", agent="claude-laptop")
        self.assertNotEqual(denied.returncode, 0)
        self.repo.run("claim", handover_id, agent="cursor-mac")
        allowed = self.repo.run("note", handover_id, "made progress", agent="cursor-mac")
        self.assertEqual(allowed.returncode, 0, allowed.stderr)
        text = (self.repo.root / rel).read_text()
        self.assertIn("## Progress", text)
        self.assertIn("made progress", text)

    def test_prompt_contains_the_bag(self):
        rel = self.repo.new("Newsletter calendar fix")
        handover_id = rel.split("/")[-1][:-3]
        result = self.repo.run("prompt", handover_id)
        self.assertEqual(result.returncode, 0)
        self.assertIn("--- BEGIN HANDOVER ---", result.stdout)
        self.assertIn("## Ask", result.stdout)

    def test_prompt_tells_the_agent_to_restate(self):
        rel = self.repo.new("Newsletter calendar fix")
        handover_id = rel.split("/")[-1][:-3]
        result = self.repo.run("prompt", handover_id)
        self.assertEqual(result.returncode, 0)
        self.assertIn("own words", result.stdout)
        self.assertIn("unverified", result.stdout)

    def test_lint_passes_a_filled_handover(self):
        rel = self.repo.new("Newsletter calendar fix")
        path = self.repo.root / rel
        text = path.read_text()
        text = text.replace("`<path>`", "`src/main.py`")
        text = re.sub(r"## Open questions\n\n- <[^\n]*>\n?", "## Open questions\n\n", text)
        path.write_text(text)
        result = self.repo.run("lint", path.stem)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_lint_flags_an_empty_ask(self):
        rel = self.repo.new("Newsletter calendar fix")
        path = self.repo.root / rel
        text = re.sub(
            r"## Ask\n\n.*?\n\n## Context", "## Ask\n\n## Context",
            path.read_text(), flags=re.S,
        )
        path.write_text(text)
        result = self.repo.run("lint", path.stem)
        self.assertEqual(result.returncode, 1)
        self.assertIn("'## Ask' is empty", result.stdout)

    def test_lint_flags_a_missing_dont(self):
        rel = self.repo.new("Newsletter calendar fix")
        path = self.repo.root / rel
        text = re.sub(r"## Don't\n(.*?)(?=^## )", "", path.read_text(), flags=re.S | re.M)
        path.write_text(text)
        result = self.repo.run("lint", path.stem)
        self.assertEqual(result.returncode, 1)
        self.assertIn("no '## Don't' section", result.stdout)

    def test_lint_flags_pasted_code(self):
        rel = self.repo.new("Newsletter calendar fix")
        path = self.repo.root / rel
        block = "```python\n" + "\n".join(f"line {i}" for i in range(40)) + "\n```"
        text = path.read_text().replace("## State", block + "\n\n## State", 1)
        path.write_text(text)
        result = self.repo.run("lint", path.stem)
        self.assertEqual(result.returncode, 1)
        self.assertIn("lines of code in a fence", result.stdout)

    def test_next_skips_a_claimed_bag(self):
        first = self.repo.new("First thread", priority="P1")
        second = self.repo.new("Second thread", priority="P2")
        first_id = first.split("/")[-1][:-3]
        second_id = second.split("/")[-1][:-3]
        self.repo.run("claim", first_id, agent="cursor-mac")
        result = self.repo.run("next", agent="claude-laptop")
        self.assertEqual(result.returncode, 0)
        self.assertIn(second_id, result.stdout)
        self.assertNotIn(first_id, result.stdout)

    def test_doctor_flags_id_mismatch(self):
        rel = self.repo.new("Newsletter calendar fix")
        path = self.repo.root / rel
        path.write_text(
            re.sub(r"^id: .*$", "id: 2026-01-01_wrong", path.read_text(), flags=re.M)
        )
        result = self.repo.run("doctor")
        self.assertEqual(result.returncode, 1)
        self.assertIn("does not match filename", result.stdout)

    def test_doctor_flags_two_live_claims(self):
        rel = self.repo.new("Newsletter calendar fix")
        handover_id = rel.split("/")[-1][:-3]
        for agent in ("cursor-mac", "claude-laptop"):
            payload = {
                "id": handover_id,
                "agent": agent,
                "host": "test",
                "claimed_at": "2026-12-06T09:00:00+01:00",
                "expires_at": "2999-01-01T00:00:00+01:00",
                "intent": "",
            }
            (self.repo.root / "claims" / f"{handover_id}__{agent}.json").write_text(
                json.dumps(payload)
            )
        result = self.repo.run("doctor")
        self.assertEqual(result.returncode, 1)
        self.assertIn("live claims", result.stdout)

    def test_claim_survives_a_real_remote(self):
        self.repo.add_remote()
        rel = self.repo.new("Newsletter calendar fix")
        handover_id = rel.split("/")[-1][:-3]
        first = self.repo.run("claim", handover_id, agent="cursor-mac", offline=False)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertTrue(
            (self.repo.root / "claims" / f"{handover_id}__cursor-mac.json").exists()
        )
        second = self.repo.run("claim", handover_id, agent="claude-laptop", offline=False)
        self.assertNotEqual(second.returncode, 0)
        self.assertIn("claimed by cursor-mac", second.stderr)


if __name__ == "__main__":
    unittest.main()
