import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from prosaic.runtime import Runtime


class RuntimeIterationLogTests(unittest.TestCase):
    def test_cleanup_saves_adapter_logs_before_removing_container(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = Runtime.__new__(Runtime)
            runtime.run_directory = Path(directory)
            runtime.adapter_name = "test-adapter"
            runtime.network_name = "test-network"
            runtime.run_id = "test-run"
            runtime.metadata = {"status": "running"}
            runtime.log = lambda message: None
            runtime.save_metadata = lambda: None

            calls = []

            def docker(*arguments, check=True):
                calls.append(arguments)
                if arguments[:2] == ("logs", "--timestamps"):
                    return "adapter diagnostic output"
                return ""

            runtime.docker = docker

            def resource_labels(resource_type, name):
                if resource_type == "container" and name == "test-adapter":
                    return {
                        "prosaic.managed": "true",
                        "prosaic.run_id": "test-run",
                    }
                return {}

            runtime._resource_labels = resource_labels
            runtime.cleanup()

            adapter_log = Path(directory) / "adapter.log"
            self.assertEqual(
                adapter_log.read_text(encoding="utf-8"),
                "adapter diagnostic output",
            )
            self.assertEqual(
                calls,
                [
                    ("logs", "--timestamps", "test-adapter"),
                    ("rm", "--force", "test-adapter"),
                ],
            )

    def test_coder_iterations_get_distinct_log_files(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = Runtime.__new__(Runtime)
            runtime.run_directory = Path(directory)
            runtime.opencode_name = "test-opencode"
            runtime.execution_settings = {"timeout": 30}
            runtime.log = lambda message: None

            agent_outputs = {
                "first iteration": (
                    "iteration one output",
                    "iteration one diagnostic",
                ),
                "second iteration": (
                    "iteration two output",
                    "iteration two diagnostic",
                ),
            }
            subprocess_calls = []

            def fake_run(command, **kwargs):
                subprocess_calls.append(command)

                if "--agent" in command:
                    stdout, stderr = agent_outputs[command[-1]]
                else:
                    # OpenCode config installation and reload.
                    stdout, stderr = "", ""

                return SimpleNamespace(
                    returncode=0,
                    stdout=stdout,
                    stderr=stderr,
                )

            with patch("subprocess.run", side_effect=fake_run):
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

            agent_calls = [
                command for command in subprocess_calls
                if "--agent" in command
            ]
            self.assertEqual(len(agent_calls), 2)
            self.assertEqual(
                [command[-1] for command in agent_calls],
                ["first iteration", "second iteration"],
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
