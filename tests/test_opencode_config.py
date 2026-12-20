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
        self.assertEqual(
            config["permission"]["external_directory"]["/doc/**"],
            "allow",
        )
        self.assertEqual(
            config["permission"]["edit"]["/doc/**"],
            "allow",
        )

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
