import os
import subprocess
import sys
import urllib.request
import json


def check(label, operation):
    print(f"\n[{label}]", flush=True)
    try:
        result = operation()
        print(f"PASS: {result}", flush=True)
        return True
    except Exception as exc:
        print(f"FAIL: {exc}", flush=True)
        return False


def check_docker():
    result = subprocess.run(
        ["docker", "version", "--format", "{{.Server.Version}}"],
        capture_output=True,
        text=True,
        check=True,
    )
    return f"Host Docker Engine {result.stdout.strip()}"


def check_project():
    path = os.environ.get("PROSAIC_PROJECT_PATH", os.getcwd())
    if not os.path.isdir(path):
        raise RuntimeError(f"Project directory not accessible: {path}")
    return f"{path} (UID={os.getuid()}, GID={os.getgid()})"


def check_ollama():
    base_url = os.environ.get(
        "OLLAMA_URL", "http://host.docker.internal:11434"
    )
    request = urllib.request.Request(f"{base_url}/api/tags")
    with urllib.request.urlopen(request, timeout=5) as response:
        data = json.load(response)

    models = [model["name"] for model in data.get("models", [])]
    return f"{len(models)} local models available: {', '.join(models)}"


print("Prosaic Phase 0 validation", flush=True)

checks = [
    check("Docker daemon access", check_docker),
    check("Project filesystem access", check_project),
    check("Ollama connectivity", check_ollama),
]

sys.exit(0 if all(checks) else 1)
