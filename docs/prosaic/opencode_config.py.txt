import json


def build_opencode_config(adapter_url: str, model: str) -> dict:
    """Build isolated OpenCode configuration for one Prosaic role."""

    if not isinstance(adapter_url, str) or not adapter_url.startswith("http://"):
        raise ValueError("adapter_url must be an HTTP URL")

    if not isinstance(model, str) or not model.startswith("ollama/"):
        raise ValueError("Prosaic only supports local Ollama models")

    base_url = adapter_url.rstrip("/")
    if not base_url.endswith("/v1"):
        base_url += "/v1"

    return {
        "$schema": "https://opencode.ai/config.json",
        "model": model,
        "providers": {
            "ollama": {
                "settings": {
                    "baseURL": base_url,
                },
            },
        },
        "permission": {
            "external_directory": {
                "/doc/**": "allow",
            },
        },
    }


def build_opencode_environment(adapter_url: str, model: str) -> dict[str, str]:
    config = build_opencode_config(adapter_url, model)
    return {
        "OPENCODE_CONFIG_CONTENT": json.dumps(config),
    }
