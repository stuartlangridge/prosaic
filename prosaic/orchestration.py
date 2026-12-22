import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROLES = ("analyst", "coder", "reviewer")
RUNS_DIRECTORY = Path("worklog") / "runs"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _run_directory(project: Path, run_id: str) -> Path:
    if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z-[a-f0-9]{8}", run_id):
        raise ValueError(f"Invalid run ID: {run_id}")
    return project / RUNS_DIRECTORY / run_id


def _save(state: dict, path: Path) -> None:
    state["updated_at"] = _now()
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(state, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, path)


def load_run(project: Path, run_id: str) -> dict:
    path = _run_directory(project, run_id) / "state.json"
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot load run {run_id}: {exc}") from exc

    if state.get("schema_version") != 1:
        raise ValueError(f"Unsupported run-state version in {path}")
    return state


def create_run(
    project: Path,
    max_revisions: int = 2,
    max_coder_iterations: int = 3,
    skip_analyst: bool = False,
) -> dict:
    if (
        isinstance(max_revisions, bool)
        or not isinstance(max_revisions, int)
        or not 0 <= max_revisions <= 20
    ):
        raise ValueError("max_revisions must be an integer from 0 to 20")

    if (
        isinstance(max_coder_iterations, bool)
        or not isinstance(max_coder_iterations, int)
        or not 1 <= max_coder_iterations <= 20
    ):
        raise ValueError(
            "max_coder_iterations must be an integer from 1 to 20"
        )

    project = project.resolve()
    if not (project / "prosaic.json").is_file():
        raise ValueError(f"Not a Prosaic project: {project}")

    run_id = (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        + "-"
        + uuid.uuid4().hex[:8]
    )
    directory = _run_directory(project, run_id)
    directory.mkdir(parents=True, exist_ok=False)

    now = _now()
    state = {
        "schema_version": 1,
        "run_id": run_id,
        "project": str(project),
        "created_at": now,
        "updated_at": now,
        "status": "ready",
        "current_role": "coder" if skip_analyst else "analyst",
        "max_revisions": max_revisions,
        "revisions": 0,
        "max_coder_iterations": max_coder_iterations,
        "coder_iterations_exhausted": False,
        "attempts": [],
        "review_verdict": None,
    }
    _save(state, directory / "state.json")
    return state


def start_role(project: Path, run_id: str) -> dict:
    state = load_run(project, run_id)
    if state["status"] != "ready" or state["current_role"] is None:
        raise ValueError("Run is not ready to start a role")

    role = state["current_role"]
    state["attempts"].append({
        "role": role,
        "revision": state["revisions"],
        "status": "running",
        "started_at": _now(),
        "finished_at": None,
        "error": None,
        "verdict": None,
        "iterations": [],
    })
    state["status"] = "running"
    _save(state, _run_directory(project, run_id) / "state.json")
    return state


def _running_attempt(state: dict) -> dict:
    if state["status"] != "running" or not state["attempts"]:
        raise ValueError("Run has no active role attempt")
    attempt = state["attempts"][-1]
    if attempt["status"] != "running":
        raise ValueError("The current role attempt is not running")
    if attempt["role"] != state["current_role"]:
        raise ValueError("Active attempt does not match current role")
    return attempt


def record_coder_iteration(
    project: Path,
    run_id: str,
    *,
    status: str,
    summary: str,
    stdout_log: str | None = None,
    stderr_log: str | None = None,
) -> dict:
    """Persist one completed iteration of the active coder phase."""

    allowed_statuses = {
        "continue",
        "ready_for_review",
        "iteration_limit_reached",
    }
    if status not in allowed_statuses:
        raise ValueError(
            "Invalid coder iteration status: "
            f"{status!r}"
        )
    if not isinstance(summary, str) or not summary.strip():
        raise ValueError("Coder iteration summary must not be empty")

    for name, value in (
        ("stdout_log", stdout_log),
        ("stderr_log", stderr_log),
    ):
        if value is not None and not isinstance(value, str):
            raise ValueError(f"{name} must be a string or None")

    state = load_run(project, run_id)
    attempt = _running_attempt(state)

    if attempt["role"] != "coder":
        raise ValueError("Coder iterations can only be recorded during a coder attempt")

    iterations = attempt.setdefault("iterations", [])
    iteration_number = len(iterations) + 1
    maximum = state.get("max_coder_iterations", 3)

    if iteration_number > maximum:
        raise ValueError("Coder iteration limit has already been reached")

    if status == "iteration_limit_reached" and iteration_number != maximum:
        raise ValueError(
            "iteration_limit_reached is only valid on the final iteration"
        )

    if status == "continue" and iteration_number == maximum:
        raise ValueError(
            "The final coder iteration cannot request another iteration"
        )

    iterations.append({
        "iteration": iteration_number,
        "status": status,
        "summary": summary.strip(),
        "stdout_log": stdout_log,
        "stderr_log": stderr_log,
        "recorded_at": _now(),
    })

    if status == "iteration_limit_reached":
        state["coder_iterations_exhausted"] = True

    _save(state, _run_directory(project, run_id) / "state.json")
    return state


def complete_role(
    project: Path,
    run_id: str,
    verdict: str | None = None,
) -> dict:
    state = load_run(project, run_id)
    attempt = _running_attempt(state)
    role = state["current_role"]

    if role == "reviewer":
        if verdict not in ("approved", "revisions_required"):
            raise ValueError(
                "Reviewer completion requires verdict "
                "'approved' or 'revisions_required'"
            )
        attempt["verdict"] = verdict
        state["review_verdict"] = verdict
    elif verdict is not None:
        raise ValueError("Only the reviewer can provide a verdict")

    attempt["status"] = "completed"
    attempt["finished_at"] = _now()

    if role == "analyst":
        state["current_role"] = "coder"
        state["status"] = "ready"
    elif role == "coder":
        state["current_role"] = "reviewer"
        state["status"] = "ready"
    elif verdict == "approved":
        state["current_role"] = None
        state["status"] = (
            "coder_iterations_exhausted"
            if state.get("coder_iterations_exhausted")
            else "approved"
        )
    elif state["revisions"] < state["max_revisions"]:
        state["revisions"] += 1
        state["current_role"] = "coder"
        state["status"] = "ready"
    else:
        state["current_role"] = None
        state["status"] = "revisions_exhausted"

    _save(state, _run_directory(project, run_id) / "state.json")
    return state


def fail_role(project: Path, run_id: str, error: str) -> dict:
    state = load_run(project, run_id)
    attempt = _running_attempt(state)
    attempt["status"] = "failed"
    attempt["finished_at"] = _now()
    attempt["error"] = str(error)
    state["status"] = "failed"
    _save(state, _run_directory(project, run_id) / "state.json")
    return state


def retry_failed_role(project: Path, run_id: str) -> dict:
    state = load_run(project, run_id)
    if state["status"] != "failed":
        raise ValueError("Only a failed run can be retried")
    state["status"] = "ready"
    _save(state, _run_directory(project, run_id) / "state.json")
    return state


def fail_run(project: Path, run_id: str, error: str) -> dict:
    """Mark a run failed when infrastructure fails outside a role attempt."""
    state = load_run(project, run_id)
    if state["status"] != "ready":
        raise ValueError("Only a ready run can be failed without an active role")
    state["status"] = "failed"
    state["run_error"] = str(error)
    _save(state, _run_directory(project, run_id) / "state.json")
    return state
