"""Tests for machine scoping (the where: field). Run with the rest:

python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import os
import re
import unittest
from contextlib import contextmanager
from pathlib import Path

from test_andover import ID_RE, Repo


@contextmanager
def machine(name):
    """Pin ANDOVER_MACHINE for the duration of the block."""
    old = os.environ.pop("ANDOVER_MACHINE", None)
    if name is not None:
        os.environ["ANDOVER_MACHINE"] = name
    try:
        yield
    finally:
        os.environ.pop("ANDOVER_MACHINE", None)
        if old is not None:
            os.environ["ANDOVER_MACHINE"] = old


class WhereTest(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()
        self.addCleanup(self.repo.close)

    def test_new_sets_where(self):
        rel = self.repo.new("LaptopAlice only work", where="laptop-alice")
        self.assertRegex(rel.split("/")[-1][:-3], ID_RE)
        text = (self.repo.root / rel).read_text()
        self.assertIn("where: laptop-alice", text)
        self.assertEqual(self.repo.run("doctor").returncode, 0)

    def test_next_hides_bags_for_other_machines(self):
        rel = self.repo.new("LaptopAlice only work", where="laptop-alice")
        handover_id = Path(rel).stem
        with machine("build-server"):
            result = self.repo.run("next", agent="opencode-build-server")
        self.assertIn("nothing open", result.stdout)
        with machine("laptop-alice"):
            result = self.repo.run("next", agent="cursor-laptop-alice")
        self.assertIn(handover_id, result.stdout)
        self.assertIn("[where: laptop-alice]", result.stdout)

    def test_claim_refuses_wrong_machine(self):
        rel = self.repo.new("LaptopAlice only work", where="laptop-alice")
        handover_id = Path(rel).stem
        with machine("build-server"):
            result = self.repo.run("claim", handover_id, agent="opencode-build-server")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("laptop-alice", result.stderr)
        self.assertIn("build-server", result.stderr)
        self.assertEqual(list((self.repo.root / "claims").glob("*.json")), [])

    def test_claim_from_the_named_machine(self):
        rel = self.repo.new("LaptopAlice only work", where="laptop-alice")
        handover_id = Path(rel).stem
        with machine("laptop-alice"):
            result = self.repo.run("claim", handover_id, agent="cursor-laptop-alice")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_where_any_is_everywhere(self):
        rel = self.repo.new("Portable work")
        handover_id = Path(rel).stem
        for host in ("build-server", "laptop-alice"):
            with machine(host):
                result = self.repo.run("next", agent=f"agent-{host}")
            self.assertIn(handover_id, result.stdout, host)

    def test_where_list_matches_any_listed_machine(self):
        rel = self.repo.new("Two machine work", where="laptop-alice,build-server")
        self.assertIn("where: [laptop-alice, build-server]", (self.repo.root / rel).read_text())
        handover_id = Path(rel).stem
        for host in ("build-server", "laptop-alice", "shared-server"):
            with machine(host):
                result = self.repo.run("next", agent=f"agent-{host}")
            self.assertEqual(handover_id in result.stdout, host in ("build-server", "laptop-alice"), host)
        self.assertEqual(self.repo.run("doctor").returncode, 0)

    def test_list_shows_where_column(self):
        self.repo.new("LaptopAlice only work", where="laptop-alice")
        result = self.repo.run("list")
        self.assertIn("WHERE", result.stdout)
        self.assertIn("laptop-alice", result.stdout)

    def test_doctor_rejects_malformed_where(self):
        rel = self.repo.new("Broken where", where="laptop-alice")
        path = self.repo.root / rel
        path.write_text(
            re.sub(r"^where: .*$", "where: Bear Mac!", path.read_text(), flags=re.M)
        )
        result = self.repo.run("doctor")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not 'any' or a machine slug", result.stdout)

    def test_doctor_rejects_any_mixed_with_slugs(self):
        rel = self.repo.new("Broken where", where="laptop-alice")
        path = self.repo.root / rel
        path.write_text(
            re.sub(r"^where: .*$", "where: [any, laptop-alice]", path.read_text(), flags=re.M)
        )
        result = self.repo.run("doctor")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("mixes 'any'", result.stdout)

    def test_doctor_warns_on_claim_from_wrong_machine(self):
        rel = self.repo.new("LaptopAlice only work", where="laptop-alice")
        handover_id = Path(rel).stem
        claims = self.repo.root / "claims"
        claims.mkdir(exist_ok=True)
        (claims / f"{handover_id}__cursor-laptop-alice.json").write_text(
            "{\n"
            f'  "id": "{handover_id}",\n'
            '  "agent": "cursor-laptop-alice",\n'
            '  "host": "build-server.local",\n'
            '  "claimed_at": "2026-12-06T09:52:11+01:00",\n'
            '  "expires_at": "2099-12-06T11:22:11+01:00",\n'
            '  "intent": "",\n'
            '  "stolen_from": null\n'
            "}\n"
        )
        result = self.repo.run("doctor")
        self.assertEqual(result.returncode, 0)
        self.assertIn("claimed from build-server", result.stdout)
        self.assertIn("runs on laptop-alice", result.stdout)


if __name__ == "__main__":
    unittest.main()
