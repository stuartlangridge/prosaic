import json
import tempfile
import unittest
from pathlib import Path

from prosaic.orchestration import (
    complete_role,
    create_run,
    record_coder_iteration,
    start_role,
)


class CoderIterationLimitTests(unittest.TestCase):
    def test_reviewer_approval_does_not_override_coder_iteration_limit(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            (project / "prosaic.json").write_text(
                json.dumps({"name": "iteration-limit-test"}),
                encoding="utf-8",
            )

            state = create_run(
                project,
                max_revisions=2,
                max_coder_iterations=2,
            )
            run_id = state["run_id"]

            # Analyst completes and hands off to the coder.
            start_role(project, run_id)
            complete_role(project, run_id)

            # The coder continues on iteration one, then reaches the
            # configured limit while still requesting another iteration.
            start_role(project, run_id)
            record_coder_iteration(
                project,
                run_id,
                status="continue",
                summary="One more implementation pass is needed.",
            )
            state = record_coder_iteration(
                project,
                run_id,
                status="iteration_limit_reached",
                summary="Iteration budget exhausted; submitting for review.",
            )
            self.assertTrue(state["coder_iterations_exhausted"])
            self.assertEqual(
                [item["status"] for item in state["attempts"][-1]["iterations"]],
                ["continue", "iteration_limit_reached"],
            )
            complete_role(project, run_id)

            # Reviewer approval must not erase the exhausted outcome.
            start_role(project, run_id)
            state = complete_role(project, run_id, verdict="approved")

            self.assertEqual(state["review_verdict"], "approved")
            self.assertEqual(state["status"], "coder_iterations_exhausted")
            self.assertIsNone(state["current_role"])


if __name__ == "__main__":
    unittest.main()
