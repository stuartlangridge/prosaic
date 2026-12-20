import tempfile
import unittest
from pathlib import Path

from prosaic.runner import (
    WorkflowError,
    _run_analyst_with_recovery,
)


class FakeRuntime:
    def __init__(self, artifact, write_on_calls):
        self.artifact = artifact
        self.write_on_calls = set(write_on_calls)
        self.calls = []

    def execute_opencode(self, **kwargs):
        self.calls.append(kwargs)
        number = len(self.calls)

        if number in self.write_on_calls:
            self.artifact.parent.mkdir(parents=True, exist_ok=True)
            self.artifact.write_text(
                "# Analysis\\n\\nA complete test plan.\\n",
                encoding="utf-8",
            )

        return {
            "returncode": 0,
            "timed_out": False,
            "stdout": f"Previous response {number}: summary only.",
            "stderr": "",
            "stdout_log": f"analyst-{number}.stdout.log",
            "stderr_log": f"analyst-{number}.stderr.log",
        }


class AnalystRecoveryTests(unittest.TestCase):
    def invoke(self, runtime, artifact):
        return _run_analyst_with_recovery(
            runtime=runtime,
            artifact=artifact,
            prompt="Original analyst instructions",
            model="ollama/test-model",
            attempt_number=1,
            context=16384,
            temperature=0.2,
        )

    def test_missing_artifact_gets_one_corrective_invocation(self):
        with tempfile.TemporaryDirectory() as directory:
            artifact = Path(directory) / "analysis.md"
            runtime = FakeRuntime(artifact, write_on_calls={2})

            content = self.invoke(runtime, artifact)

            self.assertIn("complete test plan", content)
            self.assertEqual(len(runtime.calls), 2)
            self.assertNotIn("iteration_number", runtime.calls[0])
            self.assertEqual(runtime.calls[1]["iteration_number"], 2)
            self.assertIn(
                "Previous response 1",
                runtime.calls[1]["prompt"],
            )
            self.assertIn(
                "prioritised test plan",
                runtime.calls[1]["prompt"],
            )

    def test_missing_artifact_after_recovery_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            artifact = Path(directory) / "analysis.md"
            runtime = FakeRuntime(artifact, write_on_calls=set())

            with self.assertRaises(WorkflowError) as caught:
                self.invoke(runtime, artifact)

            self.assertEqual(len(runtime.calls), 2)
            self.assertIn("corrective invocation also failed", str(caught.exception))
            self.assertIn("analyst-1.stdout.log", str(caught.exception))
            self.assertIn("analyst-2.stdout.log", str(caught.exception))

    def test_successful_first_invocation_does_not_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            artifact = Path(directory) / "analysis.md"
            runtime = FakeRuntime(artifact, write_on_calls={1})

            content = self.invoke(runtime, artifact)

            self.assertIn("complete test plan", content)
            self.assertEqual(len(runtime.calls), 1)


if __name__ == "__main__":
    unittest.main()
