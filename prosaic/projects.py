import json
import os
from pathlib import Path


PROJECT_FILE = "prosaic.json"
SETTINGS_FILE = "settings.json"

PROJECT_DIRECTORIES = (
    "source",
    "worklog",
    "prompts",
    "scaffolding",
)

DEFAULT_SETTINGS = {
    "ollama": {
        "url": "http://host.docker.internal:11434",
        "adapter_url": "http://host.docker.internal:18473",
    },
    "defaults": {
        "model": "ollama/qwen3-coder-next:latest",
        "context": 16384,
        "temperature": 0.2,
    },
    "execution": {
        "timeout": 14400,
        "network": True,
    },
    "images": {
        "agent": "prosaic-opencode:dev",
        "docker": "docker:dind-rootless",
    },
    "dashboard": {
        "enabled": True,
    },
}

STARTER_PROMPT = """---
model: ollama/qwen3-coder-next:latest
context: 16384
temperature: 0.2
---

Inspect the project in /src.

Summarise its structure, technologies, and how it is built and tested.

Write your findings to /doc/project-analysis.md.

Do not modify files under /src.
"""


def find_project(start: Path | None = None) -> Path | None:
    current = (start or Path.cwd()).resolve()

    for directory in (current, *current.parents):
        if (directory / PROJECT_FILE).is_file():
            return directory

    return None


def load_settings(project: Path) -> dict:
    path = project / SETTINGS_FILE

    try:
        settings = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read {path}: {exc}") from exc

    if not isinstance(settings, dict):
        raise ValueError(f"{path} must contain a JSON object")

    return settings


def create_project(name: str) -> Path:
    if not name or name in (".", ".."):
        raise ValueError("Project name must be a valid directory name")

    target = Path(name).expanduser()

    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise FileExistsError(
            f"Target already exists and is not empty: {target}"
        )

    target.mkdir(parents=True, exist_ok=True)

    for directory in PROJECT_DIRECTORIES:
        (target / directory).mkdir(exist_ok=True)

    metadata = {
        "name": target.name,
        "format_version": 1,
    }

    (target / PROJECT_FILE).write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )

    (target / SETTINGS_FILE).write_text(
        json.dumps(DEFAULT_SETTINGS, indent=2) + "\n",
        encoding="utf-8",
    )

    (target / "prompts" / "analyst.md").write_text(
        STARTER_PROMPT,
        encoding="utf-8",
    )

    # The container launcher supplies these values from the host.
    # Never assume that the host user has a particular UID or GID.
    host_uid = os.environ.get("HOST_UID")
    host_gid = os.environ.get("HOST_GID")

    if host_uid is not None and host_gid is not None:
        uid = int(host_uid)
        gid = int(host_gid)

        for path in (target, *target.rglob("*")):
            os.chown(path, uid, gid)

    return target.resolve()


def list_prompts(project: Path) -> list[Path]:
    prompt_directory = project / "prompts"

    if not prompt_directory.is_dir():
        return []

    return sorted(
        path for path in prompt_directory.glob("*.md")
        if path.is_file()
    )
