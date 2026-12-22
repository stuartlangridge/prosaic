import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from prosaic.cli import build_parser, main


class CLICoderIterationTests(unittest.TestCase):
    def test_run_option_defaults_to_three(self):
        args = build_parser().parse_args(["run"])
        self.assertEqual(args.max_coder_iterations, 3)

    def test_run_rejects_a_positional_task(self):
        with self.assertRaises(SystemExit):
            build_parser().parse_args(["run", "write some tests"])

    def test_run_forwards_iteration_limit_and_returns_exhausted_status(self):
        project = Path("/tmp/prosaic-cli-test")
        state = {"status": "coder_iterations_exhausted"}

        with (
            patch.object(
                sys,
                "argv",
                [
                    "prosaic",
                    "run",
                    "--max-revisions",
                    "4",
                    "--max-coder-iterations",
                    "5",
                ],
            ),
            patch("prosaic.cli.find_project", return_value=project),
            patch("prosaic.cli.run_workflow", return_value=state) as workflow,
            patch("prosaic.cli.print_run"),
        ):
            result = main()

        self.assertEqual(result, 2)
        workflow.assert_called_once_with(
            project,
            max_revisions=4,
            max_coder_iterations=5,
            skip_analyst=False,
        )


if __name__ == "__main__":
    unittest.main()
