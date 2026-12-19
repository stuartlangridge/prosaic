import json
import tempfile
import unittest
from pathlib import Path

from prosaic.orchestration import (
    complete_role,
    create_run,
    load_run,
    record_coder_iteration,
    start_role,
)


class CoderIterationStateTests(unittest.TestCase):
    def make_project(self, directory):
        project = Path(directory)
        (project / "prosaic.json").write_text(
            json.dumps({"name": "iteration-test", "format_version": 1}),
            encoding="utf-8",
        )
        return project

    def reach_coder(self, project, max_iterations=3):
        state = create_run(
            project,
            max_revisions=2,
            max_coder_iterations=max_iterations,
        )
        run_id = state["run_id"]

        start_role(project, run_id)
        complete_role(project, run_id)

        state = start_role(project, run_id)
        self.assertEqual(state["current_role"], "coder")
        return run_id

    def test_records_multiple_coder_iterations(self):
        with tempfile.TemporaryDirectory() as directory:
            project = self.make_project(directory)
            run_id = self.reach_coder(project)

            record_coder_iteration(
                project,
                run_id,
                status="continue",
                summary="Initial tests exposed two failures.",
                stdout_log="worklog/runs/test/coder-01.stdout.log",
            )
            state = record_coder_iteration(
                project,
                run_id,
                status="ready_for_review",
                summary="Corrections made; tests rerun.",
                stdout_log="worklog/runs/test/coder-02.stdout.log",
            )

            attempt = state["attempts"][-1]
            self.assertEqual(
                [item["iteration"] for item in attempt["iterations"]],
                [1, 2],
            )
            self.assertEqual(
                [item["status"] for item in attempt["iterations"]],
                ["continue", "ready_for_review"],
            )
            self.assertEqual(state["max_coder_iterations"], 3)
            self.assertFalse(state["coder_iterations_exhausted"])

            reloaded = load_run(project, run_id)
            self.assertEqual(
                reloaded["attempts"][-1]["iterations"],
                attempt["iterations"],
            )

    def test_rejects_continue_on_final_iteration(self):
        with tempfile.TemporaryDirectory() as directory:
            project = self.make_project(directory)
            run_id = self.reach_coder(project, max_iterations=1)

            with self.assertRaisesRegex(ValueError, "final coder iteration"):
                record_coder_iteration(
                    project,
                    run_id,
                    status="continue",
                    summary="More work needed.",
                )

    def test_records_explicit_iteration_exhaustion(self):
        with tempfile.TemporaryDirectory() as directory:
            project = self.make_project(directory)
            run_id = self.reach_coder(project, max_iterations=1)

            state = record_coder_iteration(
                project,
                run_id,
                status="iteration_limit_reached",
                summary="The configured iteration limit was reached.",
            )
            self.assertTrue(state["coder_iterations_exhausted"])

            complete_role(project, run_id)
            start_role(project, run_id)
            complete_role(
                project,
                run_id,
                verdict="approved",
            )

            state = load_run(project, run_id)
            self.assertEqual(
                state["status"],
                "coder_iterations_exhausted",
            )
            self.assertNotEqual(state["status"], "approved")

    def test_rejects_iteration_record_outside_coder_attempt(self):
        with tempfile.TemporaryDirectory() as directory:
            project = self.make_project(directory)
            state = create_run(project)
            run_id = state["run_id"]
            start_role(project, run_id)

            with self.assertRaisesRegex(ValueError, "only be recorded"):
                record_coder_iteration(
                    project,
                    run_id,
                    status="ready_for_review",
                    summary="Not a coder attempt.",
                )

    def test_validates_iteration_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            project = self.make_project(directory)

            for invalid in (0, -1, 21, True, 1.5):
                with self.subTest(value=invalid):
                    with self.assertRaises(ValueError):
                        create_run(
                            project,
                            max_coder_iterations=invalid,
                        )


if __name__ == "__main__":
    unittest.main()
