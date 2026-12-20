"""OpenCode configuration for Prosaic's local inference adapter."""

import json


def build_opencode_config(
    adapter_url: str,
    model: str,
    context: int | None = None,
    temperature: float | None = None,
) -> dict:
    """Build an OpenCode configuration for one Prosaic role."""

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

    return {
        "$schema": "https://opencode.ai/config.json",
        "model": model,
        "providers": {
            "ollama": provider,
        },
        "permission": {
            "external_directory": {
                "/doc/**": "allow",
            },
            "edit": {
                "/doc/**": "allow",
            },
        },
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
