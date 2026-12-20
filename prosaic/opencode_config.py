"""OpenCode configuration for Prosaic's local inference adapter."""

import json


def build_opencode_config(
    adapter_url: str,
    model: str,
    context: int | None = None,
    temperature: float | None = None,
) -> dict:
    """Build the OpenCode V2 configuration and its three distinct agents."""

    if not isinstance(adapter_url, str) or not adapter_url.startswith("http://"):
        raise ValueError("adapter_url must be an HTTP URL")

    if not isinstance(model, str) or not model.startswith("ollama/"):
        raise ValueError("Prosaic only supports local Ollama models")

    model_id = model.removeprefix("ollama/")
    if not model_id or model_id.strip() != model_id:
        raise ValueError("model must include a valid Ollama model ID")

    model_config = {}

    if context is not None:
        if isinstance(context, bool) or not isinstance(context, int) or context <= 0:
            raise ValueError("context must be a positive integer")
        model_config["headers"] = {
            "X-Prosaic-Num-Ctx": str(context),
        }
        model_config["limit"] = {
            "context": context,
        }

    if temperature is not None:
        if (
            isinstance(temperature, bool)
            or not isinstance(temperature, (int, float))
            or not 0 <= temperature <= 2
        ):
            raise ValueError("temperature must be a number between 0 and 2")
        model_config["body"] = {
            "temperature": float(temperature),
        }

    base_url = adapter_url.rstrip("/")
    if not base_url.endswith("/v1"):
        base_url += "/v1"

    provider = {
        "settings": {
            "baseURL": base_url,
        },
    }

    if model_config:
        provider["models"] = {
            model_id: model_config,
        }

    def rule(action, resource, effect):
        return {
            "action": action,
            "resource": resource,
            "effect": effect,
        }

    no_questions = rule("question", "*", "deny")
    no_subagents = rule("subagent", "*", "deny")
    discovery_permissions = [
        rule("read", "*", "allow"),
        rule("glob", "*", "allow"),
        rule("grep", "*", "allow"),
        # Native OpenCode tools are sufficient; Code Mode adds no value here.
        rule("execute", "*", "deny"),
    ]

    agents = {
        "analyst": {
            "description": (
                "Strategic codebase analyst. Produces the test plan only; "
                "never writes or runs tests."
            ),
            "mode": "primary",
            "steps": 16,
            "system": (
                "You are Prosaic's strategic analyst. Your job is to inspect "
                "the existing codebase, understand its architecture and "
                "observable behaviour, identify test gaps and risks, and "
                "write a detailed strategic test plan to /doc/analysis.md. "
                "You must not create, edit, or run tests. You must not modify "
                "production source code. You must not use shell commands. "
                "You must not ask the developer questions. The coder, not "
                "you, implements the test suite."
            ),
            "permissions": [
                *discovery_permissions,
                rule("edit", "*", "deny"),
                rule("edit", "/doc/analysis.md", "allow"),
                rule("shell", "*", "deny"),
                no_questions,
                no_subagents,
            ],
        },
        "coder": {
            "description": (
                "Implements and tests the suite specified by the analyst."
            ),
            "mode": "primary",
            "steps": 24,
            "system": (
                "You are Prosaic's test-suite coder. Follow /doc/analysis.md. "
                "Implement and run the planned tests, diagnose failures, "
                "record actual evidence in /doc/implementation-log.md, and "
                "address reviewer findings. The default task is to test "
                "existing behaviour, not to change production code merely "
                "to make tests pass. Do not ask the developer questions."
            ),
            "permissions": [
                *discovery_permissions,
                rule("edit", "*", "deny"),
                rule("edit", "/src/**", "allow"),
                rule("edit", "/doc/**", "allow"),
                rule("shell", "*", "allow"),
                no_questions,
                no_subagents,
            ],
        },
        "reviewer": {
            "description": (
                "Independently assesses the test suite and its evidence."
            ),
            "mode": "primary",
            "steps": 16,
            "system": (
                "You are Prosaic's independent reviewer. Assess the coder's "
                "tests against the original /doc/analysis.md plan. Inspect "
                "the source, tests, implementation log, and actual evidence. "
                "You may run tests independently, but must not modify source, "
                "tests, or any worklog file other than /doc/review.md. Record findings in /doc/review.md "
                "and finish with the required verdict marker. Do not ask "
                "the developer questions."
            ),
            "permissions": [
                *discovery_permissions,
                rule("edit", "*", "deny"),
                rule("edit", "/doc/review.md", "allow"),
                rule("shell", "*", "allow"),
                no_questions,
                no_subagents,
            ],
        },
    }

    return {
        "$schema": "https://opencode.ai/config.json",
        "model": model,
        "providers": {
            "ollama": provider,
        },
        "permissions": [
            rule("external_directory", "/doc/**", "allow"),
        ],
        "agents": agents,
    }


def build_opencode_environment(
    adapter_url: str,
    model: str,
    context: int | None = None,
    temperature: float | None = None,
) -> dict[str, str]:
    """Build environment variables containing the OpenCode configuration."""

    config = build_opencode_config(
        adapter_url,
        model,
        context=context,
        temperature=temperature,
    )
    return {
        "OPENCODE_CONFIG_CONTENT": json.dumps(config),
    }
