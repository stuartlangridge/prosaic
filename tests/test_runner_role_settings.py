import json
import os
import tempfile
import time
import unittest
from pathlib import Path

from prosaic.runner import run_workflow


class FakeRuntime:
    def __init__(self, project, run_id, settings):
        self.project = project
        self.events = []
        self.executions = []
        self.reviewer_count = 0
        self.cleaned = False

    def start(self, model):
        self.events.append(("start", model))

    def start_dind(self):
        self.events.append(("start_dind",))

    def wait_for_dind(self):
        self.events.append(("wait_dind",))

    def start_opencode(self, model):
        self.events.append(("start_opencode", model))

    def wait_for_opencode(self):
        self.events.append(("wait_opencode",))

    def verify_model(self, model):
        self.events.append(("verify_model", model))

    def wait_for_opencode_model(self, model):
        self.events.append(("wait_model", model))

    def execute_opencode(
        self, role, prompt, model, attempt_number,
        context=None, temperature=None, **kwargs
    ):
        self.events.append(("execute", role))
        self.executions.append({
            "role": role,
            "prompt": prompt,
            "model": model,
            "attempt_number": attempt_number,
            "context": context,
            "temperature": temperature,
        })

        artifacts = {
            "analyst": Path("worklog/analysis.md"),
            "coder": Path("worklog/implementation-log.md"),
            "reviewer": Path("worklog/review.md"),
        }
        artifact = self.project / artifacts[role]
        artifact.parent.mkdir(parents=True, exist_ok=True)

        if role == "reviewer":
            self.reviewer_count += 1
            verdict = (
                "revisions_required"
                if self.reviewer_count == 1
                else "approved"
            )
            content = (
                f"Review {self.reviewer_count}\n\n"
                f"PROSAIC_VERDICT: {verdict}\n"
            )
        else:
            content = f"{role} artifact\n"

        artifact.write_text(content, encoding="utf-8")
        timestamp = time.time_ns() + self.reviewer_count * 1_000_000
        os.utime(artifact, ns=(timestamp, timestamp))

        return {
            "returncode": 0,
            "timed_out": False,
            "stdout": "OK",
            "stderr": "",
        }

    def cleanup(self):
        self.cleaned = True


class RunnerRoleSettingsTests(unittest.TestCase):
    def test_role_settings_and_revision_cycle(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)

            (project / "prosaic.json").write_text(
                json.dumps({"name": "role-settings-test", "format_version": 1}),
                encoding="utf-8",
            )
            (project / "settings.json").write_text(
                json.dumps({
                    "defaults": {
                        "model": "ollama/fallback",
                        "context": 8192,
                        "temperature": 0.2,
                    }
                }),
                encoding="utf-8",
            )

            prompts = {
                "analyst": (
                    "ollama/large-analyst", 65536, 0.2, "ANALYST_BODY"
                ),
                "coder": (
                    "ollama/small-coder", 16384, 0.1, "CODER_BODY"
                ),
                "reviewer": (
                    "ollama/independent-reviewer", 32768, 0.3,
                    "REVIEWER_BODY"
                ),
            }

            prompt_dir = project / "prompts"
            prompt_dir.mkdir()
            for role, (model, context, temperature, body) in prompts.items():
                (prompt_dir / f"{role}.md").write_text(
                    f"---\nmodel: {model}\ncontext: {context}\n"
                    f"temperature: {temperature}\n---\n{body}\n",
                    encoding="utf-8",
                )

            runtimes = []

            def runtime_factory(project, run_id, settings):
                runtime = FakeRuntime(project, run_id, settings)
                runtimes.append(runtime)
                return runtime

            state = run_workflow(
                project,
                "Test role-specific settings",
                max_revisions=2,
                runtime_factory=runtime_factory,
            )

            self.assertEqual(state["status"], "approved")
            self.assertEqual(state["revisions"], 1)
            self.assertEqual(
                [attempt["role"] for attempt in state["attempts"]],
                ["analyst", "coder", "reviewer", "coder", "reviewer"],
            )

            runtime = runtimes[0]
            self.assertTrue(runtime.cleaned)

            # Every role model is checked before the first role executes.
            first_execution = next(
                i for i, event in enumerate(runtime.events)
                if event[0] == "execute"
            )
            model_checks = [
                event[1] for event in runtime.events[:first_execution]
                if event[0] == "verify_model"
            ]
            self.assertEqual(
                model_checks,
                [prompts[role][0] for role in prompts],
            )

            # Each invocation receives its own metadata and body.
            expected_roles = [
                "analyst", "coder", "reviewer", "coder", "reviewer"
            ]
            self.assertEqual(
                [item["role"] for item in runtime.executions],
                expected_roles,
            )

            for item in runtime.executions:
                model, context, temperature, body = prompts[item["role"]]
                self.assertEqual(item["model"], model)
                self.assertEqual(item["context"], context)
                self.assertEqual(item["temperature"], temperature)
                self.assertIn(body, item["prompt"])
                self.assertNotIn("---", item["prompt"])
                self.assertNotIn("model:", item["prompt"])

            # The coder receives its own settings again after rejection.
            coder_calls = [
                item for item in runtime.executions
                if item["role"] == "coder"
            ]
            self.assertEqual(len(coder_calls), 2)
            for field in ("role", "model", "prompt", "context", "temperature"):
                self.assertEqual(coder_calls[0][field], coder_calls[1][field])
            self.assertEqual(coder_calls[0]["attempt_number"], 1)
            self.assertEqual(coder_calls[1]["attempt_number"], 2)


if __name__ == "__main__":
    unittest.main()
