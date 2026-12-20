import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "project_status.py"


class ProjectStatusCLITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "tools").mkdir()
        (self.root / "tools" / "project_status.py").write_bytes(SCRIPT.read_bytes())
        self.data = {
            "version": 1,
            "last_updated": "2026-01-01",
            "project_position": "Test project",
            "baseline": [],
            "decisions": [],
            "current_next_task": "T-1",
            "tasks": [
                {
                    "id": "T-1", "title": "First", "category": "Tests",
                    "status": "pending", "priority": 1, "description": "First task",
                    "dependencies": [],
                    "acceptance": [
                        {"id": "A", "description": "Criterion A", "verified": False, "evidence": None}
                    ],
                    "verification": [], "completion": None, "blocked_reason": None
                },
                {
                    "id": "T-2", "title": "Second", "category": "Tests",
                    "status": "pending", "priority": 2, "description": "Second task",
                    "dependencies": ["T-1"],
                    "acceptance": [
                        {"id": "A", "description": "Criterion B", "verified": False, "evidence": None}
                    ],
                    "verification": [], "completion": None, "blocked_reason": None
                }
            ]
        }
        (self.root / "project-status.json").write_text(json.dumps(self.data), encoding="utf-8")
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=self.root, check=True)
        (self.root / "seed.txt").write_text("seed", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=self.root, check=True)
        subprocess.run(["git", "commit", "-qm", "seed"], cwd=self.root, check=True)
        self.commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.root, text=True).strip()

    def tearDown(self):
        self.temp.cleanup()

    def run_cli(self, *args, expected=0):
        env = dict(os.environ, PROSAIC_STATUS_ROOT=str(self.root))
        result = subprocess.run(
            [sys.executable, str(self.root / "tools" / "project_status.py"), *args],
            cwd=self.root, env=env, text=True, capture_output=True
        )
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result

    def read_data(self):
        return json.loads((self.root / "project-status.json").read_text(encoding="utf-8"))

    def test_render_and_check(self):
        self.run_cli("render")
        self.run_cli("check")
        (self.root / "IMPLEMENTATION_STATUS.md").write_text("stale", encoding="utf-8")
        self.run_cli("check", expected=1)

    def test_cannot_start_task_with_incomplete_dependency(self):
        self.run_cli("start", "T-2", expected=2)

    def test_completion_requires_verified_criteria(self):
        self.run_cli("start", "T-1")
        self.run_cli("complete", "T-1", "--commit", self.commit, "--signoff", "Accepted", expected=2)
        self.run_cli("verify", "T-1", "--criterion", "A", "--evidence", "unit test passed")
        self.run_cli("complete", "T-1", "--commit", self.commit, "--signoff", "User accepted")
        data = self.read_data()
        self.assertEqual(data["tasks"][0]["status"], "completed")
        self.assertEqual(data["tasks"][0]["completion"]["commit"], self.commit)
        self.assertEqual(data["current_next_task"], "T-2")

    def test_unknown_commit_is_rejected(self):
        self.run_cli("start", "T-1")
        self.run_cli("verify", "T-1", "--criterion", "A", "--evidence", "checked")
        self.run_cli("complete", "T-1", "--commit", "not-a-real-commit", "--signoff", "Accepted", expected=2)

    def test_block_and_unblock(self):
        self.run_cli("block", "T-1", "--reason", "Waiting for environment")
        self.assertEqual(self.read_data()["tasks"][0]["status"], "blocked")
        self.run_cli("unblock", "T-1")
        self.assertEqual(self.read_data()["tasks"][0]["status"], "pending")


if __name__ == "__main__":
    unittest.main()
