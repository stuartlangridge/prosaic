"""Loading and validation for Prosaic role prompt files."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml


_ALLOWED_FIELDS = {"model", "context", "temperature"}
_FRONT_MATTER = re.compile(
    r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)(.*)\Z",
    re.DOTALL,
)


class PromptFileError(ValueError):
    """A role prompt file is malformed or contains invalid metadata."""


def _validate_settings(settings: dict[str, Any], *, source: str) -> dict[str, Any]:
    unknown = set(settings) - _ALLOWED_FIELDS
    if unknown:
        names = ", ".join(sorted(str(name) for name in unknown))
        raise PromptFileError(
            f"{source}: unsupported front matter field(s): {names}"
        )

    result = dict(settings)

    if "model" in result:
        model = result["model"]
        if (
            not isinstance(model, str)
            or not model.startswith("ollama/")
            or not model[7:].strip()
            or model != model.strip()
        ):
            raise PromptFileError(
                f"{source}: model must be a non-empty local Ollama "
                "model ID beginning with 'ollama/'"
            )

    if "context" in result:
        context = result["context"]
        if (
            isinstance(context, bool)
            or not isinstance(context, int)
            or context <= 0
        ):
            raise PromptFileError(
                f"{source}: context must be a positive integer"
            )

    if "temperature" in result:
        temperature = result["temperature"]
        if (
            isinstance(temperature, bool)
            or not isinstance(temperature, (int, float))
            or not 0 <= temperature <= 2
        ):
            raise PromptFileError(
                f"{source}: temperature must be a number between 0 and 2"
            )
        result["temperature"] = float(temperature)

    return result


def parse_prompt_file(
    content: str,
    defaults: dict[str, Any] | None = None,
    *,
    source: str = "prompt",
) -> tuple[dict[str, Any], str]:
    """Return effective metadata and the prompt body, excluding front matter.

    Values omitted from the front matter are inherited from ``defaults``.
    Only model, context, and temperature are currently supported.
    """
    if not isinstance(content, str):
        raise PromptFileError(f"{source}: prompt content must be text")

    match = _FRONT_MATTER.match(content)
    if match is None:
        raise PromptFileError(
            f"{source}: expected YAML front matter delimited by "
            "'---' at the start of the file"
        )

    raw_header, body = match.groups()

    try:
        metadata = yaml.safe_load(raw_header)
    except yaml.YAMLError as exc:
        raise PromptFileError(
            f"{source}: invalid YAML front matter: {exc}"
        ) from exc

    if metadata is None:
        metadata = {}
    if not isinstance(metadata, dict):
        raise PromptFileError(
            f"{source}: YAML front matter must be a mapping"
        )

    inherited = {} if defaults is None else defaults
    if not isinstance(inherited, dict):
        raise PromptFileError("project prompt defaults must be a mapping")

    effective = dict(inherited)
    effective.update(metadata)
    effective = _validate_settings(effective, source=source)

    missing = _ALLOWED_FIELDS - set(effective)
    if missing:
        names = ", ".join(sorted(missing))
        raise PromptFileError(
            f"{source}: missing required setting(s): {names}"
        )

    if not body.strip():
        raise PromptFileError(f"{source}: prompt body is empty")

    return effective, body.lstrip("\r\n")


def load_prompt_file(
    path: Path,
    defaults: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], str]:
    """Read and parse a role prompt file."""
    path = Path(path)
    try:
        content = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise PromptFileError(
            f"Cannot read prompt file {path}: {exc}"
        ) from exc

    return parse_prompt_file(content, defaults, source=str(path))
