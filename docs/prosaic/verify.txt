import json
import os
import subprocess
import urllib.request
from pathlib import Path

from prosaic.projects import PROJECT_DIRECTORIES, load_settings


def verify_project(project: Path) -> bool:
    success = True

    def report(label: str, operation) -> None:
        nonlocal success

        print(f"\n[{label}]")

        try:
            result = operation()
            print(f"PASS: {result}")
        except Exception as exc:
            success = False
            print(f"FAIL: {exc}")

    def check_metadata() -> str:
        path = project / "prosaic.json"
        data = json.loads(path.read_text(encoding="utf-8"))

        if not isinstance(data, dict):
            raise ValueError("Project metadata must be a JSON object")

        if not data.get("name"):
            raise ValueError("Project name is missing")

        if data.get("format_version") != 1:
            raise ValueError("Unsupported project format version")

        return f"{data['name']} (format version 1)"

    def check_directories() -> str:
        missing = [
            name for name in PROJECT_DIRECTORIES
            if not (project / name).is_dir()
        ]

        if missing:
            raise RuntimeError(
                "Missing project directories: " + ", ".join(missing)
            )

        return ", ".join(PROJECT_DIRECTORIES)

    def check_settings() -> str:
        settings = load_settings(project)
        return f"{len(settings)} top-level configuration sections"

    def check_docker() -> str:
        result = subprocess.run(
            ["docker", "version", "--format", "{{.Server.Version}}"],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )

        return f"Host Docker Engine {result.stdout.strip()}"

    def check_ollama() -> str:
        settings = load_settings(project)
        url = os.environ.get(
            "OLLAMA_URL",
            settings.get("ollama", {}).get(
                "url", "http://host.docker.internal:11434"
            ),
        ).rstrip("/")

        request = urllib.request.Request(f"{url}/api/tags")

        with urllib.request.urlopen(request, timeout=10) as response:
            data = json.load(response)

        models = [
            model["name"]
            for model in data.get("models", [])
        ]

        return (
            f"{len(models)} local models available"
            + (": " + ", ".join(models) if models else "")
        )

    print(f"Verifying Prosaic project: {project}")

    report("Project metadata", check_metadata)
    report("Project directories", check_directories)
    report("Project settings", check_settings)
    report("Docker daemon access", check_docker)
    report("Ollama connectivity", check_ollama)

    print("\n" + ("Verification passed." if success else "Verification failed."))

    return success
