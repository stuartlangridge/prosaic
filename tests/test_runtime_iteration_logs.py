import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from prosaic.runtime import Runtime


class RuntimeIterationLogTests(unittest.TestCase):
    def test_coder_iterations_get_distinct_log_files(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = Runtime.__new__(Runtime)
            runtime.run_directory = Path(directory)
            runtime.opencode_name = "test-opencode"
            runtime.execution_settings = {"timeout": 30}
            runtime.log = lambda message: None

            results = [
                SimpleNamespace(
                    returncode=0,
                    stdout="iteration one output",
                    stderr="iteration one diagnostic",
                ),
                SimpleNamespace(
                    returncode=0,
                    stdout="iteration two output",
                    stderr="iteration two diagnostic",
                ),
            ]

            with patch("subprocess.run", side_effect=results):
                first = runtime.execute_opencode(
                    role="coder",
                    prompt="first iteration",
                    model="ollama/test-model",
                    attempt_number=1,
                    iteration_number=1,
                )
                second = runtime.execute_opencode(
                    role="coder",
                    prompt="second iteration",
                    model="ollama/test-model",
                    attempt_number=1,
                    iteration_number=2,
                )

            self.assertNotEqual(first["stdout_log"], second["stdout_log"])
            self.assertNotEqual(first["stderr_log"], second["stderr_log"])

            self.assertEqual(
                Path(first["stdout_log"]).read_text(),
                "iteration one output",
            )
            self.assertEqual(
                Path(second["stdout_log"]).read_text(),
                "iteration two output",
            )
            self.assertEqual(
                Path(first["stderr_log"]).read_text(),
                "iteration one diagnostic",
            )
            self.assertEqual(
                Path(second["stderr_log"]).read_text(),
                "iteration two diagnostic",
            )

            self.assertEqual(first["iteration_number"], 1)
            self.assertEqual(second["iteration_number"], 2)

    def test_rejects_invalid_iteration_number(self):
        runtime = Runtime.__new__(Runtime)
        runtime.execution_settings = {"timeout": 30}

        for invalid in (0, -1, True, 1.5):
            with self.subTest(value=invalid):
                with self.assertRaises(ValueError):
                    runtime.execute_opencode(
                        role="coder",
                        prompt="test",
                        model="ollama/test-model",
                        attempt_number=1,
                        iteration_number=invalid,
                    )


if __name__ == "__main__":
    unittest.main()
