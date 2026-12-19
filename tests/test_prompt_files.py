import unittest

from prosaic.prompt_files import PromptFileError, parse_prompt_file


DEFAULTS = {
    "model": "ollama/default-model",
    "context": 8192,
    "temperature": 0.2,
}


class ParsePromptFileTests(unittest.TestCase):
    def test_parses_metadata_and_returns_body_without_header(self):
        content = (
            "---\n"
            "model: ollama/role-model\n"
            "context: 16384\n"
            "temperature: 0.5\n"
            "---\n\n"
            "Do the work.\n"
        )
        metadata, body = parse_prompt_file(content, DEFAULTS)

        self.assertEqual(metadata, {
            "model": "ollama/role-model",
            "context": 16384,
            "temperature": 0.5,
        })
        self.assertEqual(body, "Do the work.\n")
        self.assertFalse(body.startswith("---"))

    def test_uses_defaults_for_omitted_fields(self):
        metadata, body = parse_prompt_file(
            "---\nmodel: ollama/analyst\n---\nAnalyse this.\n",
            DEFAULTS,
        )
        self.assertEqual(metadata, {
            "model": "ollama/analyst",
            "context": 8192,
            "temperature": 0.2,
        })
        self.assertEqual(body, "Analyse this.\n")

    def test_rejects_missing_front_matter(self):
        with self.assertRaisesRegex(PromptFileError, "front matter"):
            parse_prompt_file("Just a prompt", DEFAULTS)

    def test_rejects_unclosed_front_matter(self):
        with self.assertRaisesRegex(PromptFileError, "front matter"):
            parse_prompt_file(
                "---\nmodel: ollama/test\nPrompt body",
                DEFAULTS,
            )

    def test_rejects_invalid_yaml(self):
        with self.assertRaisesRegex(PromptFileError, "invalid YAML"):
            parse_prompt_file(
                "---\nmodel: [\n---\nBody\n",
                DEFAULTS,
            )

    def test_rejects_non_mapping_yaml(self):
        with self.assertRaisesRegex(PromptFileError, "must be a mapping"):
            parse_prompt_file(
                "---\n- one\n- two\n---\nBody\n",
                DEFAULTS,
            )

    def test_rejects_unknown_metadata(self):
        with self.assertRaisesRegex(PromptFileError, "unsupported.*extra"):
            parse_prompt_file(
                "---\nmodel: ollama/test\ncontext: 10\n"
                "temperature: 0.1\nextra: yes\n---\nBody\n",
                DEFAULTS,
            )

    def test_rejects_cloud_model(self):
        with self.assertRaisesRegex(PromptFileError, "local Ollama"):
            parse_prompt_file(
                "---\nmodel: openai/gpt\ncontext: 10\n"
                "temperature: 0.1\n---\nBody\n",
                DEFAULTS,
            )

    def test_rejects_invalid_context(self):
        for value in (0, -1, 1.5, True):
            with self.subTest(value=value):
                content = (
                    f"---\nmodel: ollama/test\ncontext: {value}\n"
                    "temperature: 0.1\n---\nBody\n"
                )
                with self.assertRaisesRegex(PromptFileError, "context"):
                    parse_prompt_file(content, DEFAULTS)

        quoted_string = (
            '---\nmodel: ollama/test\ncontext: "8192"\n'
            'temperature: 0.1\n---\nBody\n'
        )
        with self.assertRaisesRegex(PromptFileError, "context"):
            parse_prompt_file(quoted_string, DEFAULTS)

    def test_rejects_invalid_temperature(self):
        for value in (-0.1, 2.1, "warm", True):
            with self.subTest(value=value):
                content = (
                    f"---\nmodel: ollama/test\ncontext: 10\n"
                    f"temperature: {value}\n---\nBody\n"
                )
                with self.assertRaisesRegex(
                    PromptFileError, "temperature"
                ):
                    parse_prompt_file(content, DEFAULTS)

    def test_rejects_missing_effective_setting(self):
        with self.assertRaisesRegex(PromptFileError, "missing required"):
            parse_prompt_file(
                "---\nmodel: ollama/test\n---\nBody\n"
            )

    def test_rejects_empty_body(self):
        with self.assertRaisesRegex(PromptFileError, "body is empty"):
            parse_prompt_file(
                "---\nmodel: ollama/test\ncontext: 10\n"
                "temperature: 0.1\n---\n\n",
                DEFAULTS,
            )

    def test_supports_crlf_files(self):
        metadata, body = parse_prompt_file(
            "---\r\nmodel: ollama/test\r\ncontext: 10\r\n"
            "temperature: 0.1\r\n---\r\nBody\r\n",
            DEFAULTS,
        )
        self.assertEqual(metadata["model"], "ollama/test")
        self.assertEqual(body, "Body\r\n")


if __name__ == "__main__":
    unittest.main()
