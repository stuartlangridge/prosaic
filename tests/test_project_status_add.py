import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import tools.project_status as status


class ProjectStatusAddTests(unittest.TestCase):
    def task(self, task_id="NEW-001", dependencies=None):
        return {
            "id": task_id,
            "title": "New task",
            "category": "Testing",
            "status": "pending",
            "priority": 20,
            "description": "A task for testing.",
            "dependencies": dependencies or [],
            "acceptance": [
                {
                    "id": "A",
                    "description": "The task is testable.",
                    "verified": False,
                    "evidence": None,
                }
            ],
            "verification": [],
            "completion": None,
            "blocked_reason": None,
        }

    def test_adds_multiple_tasks_and_renders(self):
        data = {
            "version": 1,
            "tasks": [self.task("BASE-001")],
            "current_next_task": "BASE-001",
        }
        proposed = [self.task("NEW-001"), self.task("NEW-002", ["NEW-001"])]

        result = status.add_tasks(data, proposed)

        self.assertEqual(
            [t["id"] for t in result["tasks"]],
            ["BASE-001", "NEW-001", "NEW-002"],
        )
        status.validate(result)

    def test_rejects_duplicate_existing_id(self):
        data = {"version": 1, "tasks": [self.task("NEW-001")]}
        with self.assertRaisesRegex(ValueError, "already exists"):
            status.add_tasks(data, [self.task("NEW-001")])

    def test_rejects_duplicate_ids_in_input(self):
        data = {"version": 1, "tasks": [self.task("BASE-001")]}
        with self.assertRaisesRegex(ValueError, "duplicate"):
            status.add_tasks(data, [self.task("NEW-001"), self.task("NEW-001")])

    def test_rejects_unknown_dependency(self):
        data = {"version": 1, "tasks": [self.task("BASE-001")]}
        with self.assertRaisesRegex(ValueError, "unknown dependency"):
            status.add_tasks(data, [self.task("NEW-001", ["MISSING-001"])])

    def test_rejects_dependency_cycle(self):
        data = {"version": 1, "tasks": [self.task("BASE-001")]}
        with self.assertRaisesRegex(ValueError, "cycle"):
            status.add_tasks(
                data,
                [
                    self.task("NEW-001", ["NEW-002"]),
                    self.task("NEW-002", ["NEW-001"]),
                ],
            )

    def test_does_not_mutate_input_on_failure(self):
        data = {"version": 1, "tasks": [self.task("BASE-001")]}
        original = json.dumps(data, sort_keys=True)
        with self.assertRaises(ValueError):
            status.add_tasks(data, [self.task("NEW-001", ["UNKNOWN"])])
        self.assertEqual(json.dumps(data, sort_keys=True), original)

    def test_rejects_incomplete_task_record(self):
        data = {"version": 1, "tasks": [self.task("BASE-001")]}
        with self.assertRaisesRegex(ValueError, "required fields"):
            status.add_tasks(data, [{"id": "NEW-001"}])
