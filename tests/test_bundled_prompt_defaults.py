import unittest
from pathlib import Path

from prosaic.prompt_files import parse_prompt_file


DEFAULTS = {
    "model": "ollama/default-model",
    "context": 8192,
    "temperature": 0.2,
}


class BundledPromptDefaultsTests(unittest.TestCase):
    def test_bundled_role_templates_have_distinct_model_defaults(self):
        prompt_directory = (
            Path(__file__).resolve().parents[1]
            / "prosaic"
            / "templates"
            / "prompts"
        )
        expected = {
            "analyst": ("ollama/qwen3-coder-next:latest", 16384),
            "coder": ("ollama/deepseek-coder:6.7b", 16384),
            "reviewer": ("ollama/gemma4:12b", 8192),
        }

        for role, (model, context) in expected.items():
            with self.subTest(role=role):
                content = (
                    prompt_directory / f"{role}.md"
                ).read_text(encoding="utf-8")
                metadata, _body = parse_prompt_file(content, DEFAULTS)
                self.assertEqual(metadata["model"], model)
