import json
import unittest

from prosaic.opencode_config import (
    build_opencode_config,
    build_opencode_environment,
)


class OpenCodeConfigTests(unittest.TestCase):
    def test_builds_role_specific_model_settings(self):
        config = build_opencode_config(
            "http://prosaic-adapter:18473",
            "ollama/qwen3-coder-next:latest",
            context=32768,
            temperature=0.3,
        )

        self.assertEqual(config["model"], "ollama/qwen3-coder-next:latest")
        provider = config["providers"]["ollama"]
        self.assertEqual(
            provider["settings"]["baseURL"],
            "http://prosaic-adapter:18473/v1",
        )
        model = provider["models"]["qwen3-coder-next:latest"]
        self.assertEqual(
            model["headers"]["X-Prosaic-Num-Ctx"],
            "32768",
        )
        self.assertEqual(model["limit"]["context"], 32768)
        self.assertEqual(model["body"]["temperature"], 0.3)
        self.assertIn(
            {
                "action": "external_directory",
                "resource": "/doc/**",
                "effect": "allow",
            },
            config["permissions"],
        )
        analyst_rules = config["agents"]["analyst"]["permissions"]
        self.assertIn(
            {"action": "edit", "resource": "*", "effect": "deny"},
            analyst_rules,
        )
        self.assertIn(
            {
                "action": "edit",
                "resource": "/doc/analysis.md",
                "effect": "allow",
            },
            analyst_rules,
        )
        self.assertIn(
            {"action": "shell", "resource": "*", "effect": "deny"},
            analyst_rules,
        )



    def test_defines_three_distinct_role_agents(self):
        config = build_opencode_config(
            "http://adapter:18473",
            "ollama/example",
        )
        agents = config["agents"]

        self.assertEqual(set(agents), {"analyst", "coder", "reviewer"})

        analyst = agents["analyst"]
        coder = agents["coder"]
        reviewer = agents["reviewer"]

        self.assertIn(
            "strategic codebase analyst",
            analyst["description"].lower(),
        )
        self.assertNotIn("system", analyst)
        self.assertIn("test-suite coder", coder["system"].lower())
        self.assertIn("independent reviewer", reviewer["system"].lower())

        coder_rules = coder["permissions"]
        self.assertIn(
            {"action": "edit", "resource": "/src/**", "effect": "allow"},
            coder_rules,
        )
        self.assertIn(
            {"action": "shell", "resource": "*", "effect": "allow"},
            coder_rules,
        )

        reviewer_rules = reviewer["permissions"]
        self.assertIn(
            {"action": "edit", "resource": "*", "effect": "deny"},
            reviewer_rules,
        )
        reviewer_edit_allows = [
            rule for rule in reviewer_rules
            if rule["action"] == "edit" and rule["effect"] == "allow"
        ]
        self.assertEqual(
            reviewer_edit_allows,
            [{
                "action": "edit",
                "resource": "/doc/review.md",
                "effect": "allow",
            }],
        )
        self.assertIn(
            "any worklog file other than /doc/review.md",
            reviewer["system"],
        )

        expected_discovery_rules = [
            {"action": action, "resource": "*", "effect": "allow"}
            for action in ("read", "glob", "grep")
        ]
        no_code_mode = {
            "action": "execute", "resource": "*", "effect": "deny"
        }

        for agent in agents.values():
            for rule in expected_discovery_rules:
                self.assertIn(rule, agent["permissions"])
            self.assertIn(no_code_mode, agent["permissions"])
            self.assertIn(
                {"action": "question", "resource": "*", "effect": "deny"},
                agent["permissions"],
            )
            self.assertIn(
                {"action": "subagent", "resource": "*", "effect": "deny"},
                agent["permissions"],
            )

        self.assertEqual(analyst["steps"], 16)
        self.assertEqual(coder["steps"], 48)
        self.assertEqual(reviewer["steps"], 16)

    def test_role_edit_permissions_are_ordered_and_restricted(self):
        config = build_opencode_config(
            "http://adapter:18473",
            "ollama/example",
        )
        agents = config["agents"]

        expected = {
            "analyst": [
                {"action": "edit", "resource": "*", "effect": "deny"},
                {
                    "action": "edit",
                    "resource": "/doc/analysis.md",
                    "effect": "allow",
                },
            ],
            "coder": [
                {"action": "edit", "resource": "*", "effect": "deny"},
                {
                    "action": "edit",
                    "resource": "/src/**",
                    "effect": "allow",
                },
                {
                    "action": "edit",
                    "resource": "/doc/**",
                    "effect": "allow",
                },
            ],
            "reviewer": [
                {"action": "edit", "resource": "*", "effect": "deny"},
                {
                    "action": "edit",
                    "resource": "/doc/review.md",
                    "effect": "allow",
                },
            ],
        }

        for role, expected_rules in expected.items():
            with self.subTest(role=role):
                actual_rules = [
                    rule
                    for rule in agents[role]["permissions"]
                    if rule["action"] == "edit"
                ]
                self.assertEqual(actual_rules, expected_rules)

        reviewer_shell = [
            rule for rule in agents["reviewer"]["permissions"]
            if rule["action"] == "shell"
        ]
        self.assertEqual(
            reviewer_shell,
            [{"action": "shell", "resource": "*", "effect": "allow"}],
        )

    def test_runtime_passes_the_selected_agent_and_complete_prompt(self):
        from pathlib import Path
        from types import SimpleNamespace
        from unittest.mock import patch
        import tempfile

        from prosaic.runtime import Runtime

        for role in ("analyst", "coder", "reviewer"):
            with self.subTest(role=role), tempfile.TemporaryDirectory() as directory:
                runtime = Runtime.__new__(Runtime)
                runtime.execution_settings = {}
                runtime.opencode_name = "prosaic-test-opencode"
                runtime.run_directory = Path(directory)
                runtime.log = lambda message: None

                prompt = f"COMPLETE_{role.upper()}_PROMPT_SENTINEL"

                with patch(
                    "prosaic.runtime.subprocess.run",
                    return_value=SimpleNamespace(
                        returncode=0,
                        stdout="completed",
                        stderr="",
                    ),
                ) as run:
                    result = runtime.execute_opencode(
                        role=role,
                        prompt=prompt,
                        model="ollama/example",
                        attempt_number=1,
                    )

                command = run.call_args.args[0]
                self.assertIn("--agent", command)
                self.assertEqual(
                    command[command.index("--agent") + 1],
                    role,
                )
                self.assertEqual(
                    command[command.index("--model") + 1],
                    "ollama/example",
                )
                self.assertEqual(command[-1], prompt)
                self.assertEqual(result["role"], role)

    def test_analyst_template_is_strategic_and_forbids_test_implementation(self):
        from pathlib import Path

        prompt = Path(
            "prosaic/templates/prompts/analyst.md"
        ).read_text(encoding="utf-8").lower()

        self.assertIn("/doc/analysis.md", prompt)
        self.assertIn("do not modify production source code", prompt)
        self.assertIn(
            "do not create or modify tests, fixtures or test scaffolding",
            prompt,
        )
        self.assertIn("do not run shell commands or tests", prompt)
        self.assertIn("strategic", prompt)
        self.assertIn("coder", prompt)

    def test_preserves_existing_two_argument_call(self):
        config = build_opencode_config(
            "http://prosaic-adapter:18473",
            "ollama/example",
        )
        self.assertEqual(config["model"], "ollama/example")
        self.assertNotIn("models", config["providers"]["ollama"])

    def test_context_and_temperature_can_be_set_independently(self):
        config = build_opencode_config(
            "http://adapter:18473",
            "ollama/example",
            context=8192,
        )
        model = config["providers"]["ollama"]["models"]["example"]
        self.assertEqual(model["limit"]["context"], 8192)
        self.assertNotIn("body", model)

        config = build_opencode_config(
            "http://adapter:18473",
            "ollama/example",
            temperature=0.7,
        )
        model = config["providers"]["ollama"]["models"]["example"]
        self.assertEqual(model["body"]["temperature"], 0.7)
        self.assertNotIn("headers", model)

    def test_rejects_non_local_model(self):
        with self.assertRaisesRegex(ValueError, "local Ollama"):
            build_opencode_config(
                "http://adapter:18473",
                "openai/example",
                context=8192,
                temperature=0.2,
            )

    def test_rejects_invalid_context(self):
        for value in (0, -1, 1.5, True, "8192"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "context"):
                    build_opencode_config(
                        "http://adapter:18473",
                        "ollama/example",
                        context=value,
                    )

    def test_rejects_invalid_temperature(self):
        for value in (-0.1, 2.1, True, "0.2"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "temperature"):
                    build_opencode_config(
                        "http://adapter:18473",
                        "ollama/example",
                        temperature=value,
                    )

    def test_environment_contains_serialized_configuration(self):
        environment = build_opencode_environment(
            "http://adapter:18473",
            "ollama/example",
            context=16384,
            temperature=0.2,
        )
        config = json.loads(environment["OPENCODE_CONFIG_CONTENT"])
        model = config["providers"]["ollama"]["models"]["example"]
        self.assertEqual(model["limit"]["context"], 16384)
        self.assertEqual(model["body"]["temperature"], 0.2)

    def test_rejects_invalid_adapter_url(self):
        with self.assertRaisesRegex(ValueError, "adapter_url"):
            build_opencode_config(
                "https://adapter:18473",
                "ollama/example",
            )


if __name__ == "__main__":
    unittest.main()
