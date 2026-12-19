"""Connect Prosaic's persistent state machine to managed OpenCode runs."""

import re
from pathlib import Path

from prosaic.orchestration import (
    complete_role,
    create_run,
    fail_role,
    fail_run,
    load_run,
    record_coder_iteration,
    start_role,
)
from prosaic.projects import load_settings
from prosaic.prompt_files import load_prompt_file


ROLE_ARTIFACTS = {
    "analyst": Path("worklog/analysis.md"),
    "coder": Path("worklog/implementation-log.md"),
    "reviewer": Path("worklog/review.md"),
}

VERDICT_PATTERN = re.compile(
    r"^PROSAIC_VERDICT: (approved|revisions_required)$"
)


class WorkflowError(RuntimeError):
    """A Prosaic workflow could not complete successfully."""


def parse_reviewer_verdict(review: str) -> str:
    """Accept exactly one explicit, standalone verdict marker."""

    lines = review.splitlines()
    markers = [
        match.group(1)
        for line in lines
        if (match := VERDICT_PATTERN.fullmatch(line.strip()))
    ]

    if len(markers) != 1:
        raise WorkflowError(
            "Review must contain exactly one standalone verdict marker: "
            "PROSAIC_VERDICT: approved or "
            "PROSAIC_VERDICT: revisions_required"
        )

    final_line = next(
        (line.strip() for line in reversed(lines) if line.strip()),
        "",
    )
    if not VERDICT_PATTERN.fullmatch(final_line):
        raise WorkflowError(
            "Reviewer verdict marker must be the final non-empty line"
        )

    return markers[0]


def parse_coder_status(log: str) -> str:
    """Require exactly one coder status marker as the final non-empty line."""

    pattern = re.compile(
        r"^PROSAIC_CODER_STATUS: (continue|ready_for_review)$"
    )
    lines = log.splitlines()
    markers = [
        match.group(1)
        for line in lines
        if (match := pattern.fullmatch(line.strip()))
    ]

    if len(markers) != 1:
        raise WorkflowError(
            "Coder log must contain exactly one standalone status marker: "
            "PROSAIC_CODER_STATUS: continue or "
            "PROSAIC_CODER_STATUS: ready_for_review"
        )

    final_line = next(
        (line.strip() for line in reversed(lines) if line.strip()),
        "",
    )
    if not pattern.fullmatch(final_line):
        raise WorkflowError(
            "Coder status marker must be the final non-empty line"
        )

    return markers[0]


def _load_role_prompt(project: Path, role: str, defaults: dict) -> tuple[dict, str]:
    path = project / "prompts" / f"{role}.md"
    try:
        return load_prompt_file(path, defaults)
    except (OSError, ValueError) as exc:
        raise WorkflowError(
            f"Cannot load {role} prompt at {path}: {exc}"
        ) from exc


def _build_prompt(role: str, template: str, task: str) -> str:
    prompt = (
        f"{template.rstrip()}\n\n"
        "## User task\n\n"
        f"{task.strip()}\n"
    )

    if role == "coder":
        prompt += """
## Required coder iteration status

Maintain `/doc/implementation-log.md`, preserving useful evidence from
earlier iterations. Record the work performed in this iteration, commands
run, actual test results, failures, diagnosis, corrections and unresolved
issues.

The final non-empty line of the file MUST be exactly one of:

PROSAIC_CODER_STATUS: continue

PROSAIC_CODER_STATUS: ready_for_review

Use `continue` if more implementation or testing work is needed.
Use `ready_for_review` only when the analyst's acceptance criteria have
been addressed and the available evidence supports submission.

There must be exactly one status marker in the file. Replace the previous
iteration's marker when updating the log. Do not put text after the marker.
"""
    elif role == "reviewer":
        prompt += """
## Required machine-readable verdict

Write your complete review to `/doc/review.md`.

The final non-empty line of that file MUST be exactly one of:

PROSAIC_VERDICT: approved

PROSAIC_VERDICT: revisions_required

Use `approved` only when the test suite meets your review criteria.
Use `revisions_required` when actionable revisions are needed.
Do not include both markers. Do not put additional text after the marker.
"""
    return prompt


def _require_updated_artifact(
    path: Path,
    previous_mtime: int | None,
    role: str,
) -> str:
    if not path.is_file():
        raise WorkflowError(
            f"{role} did not create its required worklog artifact: {path}"
        )

    if path.stat().st_size == 0:
        raise WorkflowError(
            f"{role} produced an empty worklog artifact: {path}"
        )

    current_mtime = path.stat().st_mtime_ns
    if previous_mtime is not None and current_mtime <= previous_mtime:
        raise WorkflowError(
            f"{role} did not update its required worklog artifact: {path}"
        )

    return path.read_text(encoding="utf-8")


def _record_failure(project: Path, run_id: str, error: Exception) -> None:
    state = load_run(project, run_id)
    message = f"{type(error).__name__}: {error}"

    if state["status"] == "running":
        fail_role(project, run_id, message)
    elif state["status"] == "ready":
        fail_run(project, run_id, message)


def run_workflow(
    project: Path,
    task: str,
    max_revisions: int = 2,
    runtime_factory=None,
    max_coder_iterations: int = 3,
) -> dict:
    """Execute a complete analyst/coder/reviewer workflow."""

    project = Path(project).resolve()

    if not isinstance(task, str) or not task.strip():
        raise ValueError("A non-empty user task is required")

    settings = load_settings(project)
    defaults = settings.get("defaults", {})
    model = defaults.get("model")

    if not isinstance(model, str) or not model.startswith("ollama/"):
        raise ValueError(
            "Prosaic only supports locally hosted Ollama models"
        )

    prompts = {
        role: _load_role_prompt(project, role, defaults)
        for role in ("analyst", "coder", "reviewer")
    }

    for role, (metadata, _body) in prompts.items():
        role_model = metadata["model"]
        if not isinstance(role_model, str) or not role_model.startswith("ollama/"):
            raise WorkflowError(
                f"The {role} prompt must select a local Ollama model"
            )

    state = create_run(
        project,
        max_revisions=max_revisions,
        max_coder_iterations=max_coder_iterations,
    )
    run_id = state["run_id"]

    if runtime_factory is None:
        from prosaic.runtime import Runtime
        runtime_factory = Runtime

    runtime = None
    failure = None

    try:
        runtime = runtime_factory(project, run_id, settings)

        # Start and verify every component before beginning the first role.
        analyst_model = prompts["analyst"][0]["model"]
        runtime.start(analyst_model)
        runtime.start_dind()
        runtime.wait_for_dind()
        runtime.start_opencode(analyst_model)
        runtime.wait_for_opencode()

        # Validate every role model before beginning any agent work.
        for role in ("analyst", "coder", "reviewer"):
            role_model = prompts[role][0]["model"]
            runtime.verify_model(role_model)
            runtime.wait_for_opencode_model(role_model)

        state = load_run(project, run_id)

        while state["status"] == "ready":
            role = state["current_role"]
            if role not in prompts:
                raise WorkflowError(
                    f"Unexpected role in run state: {role!r}"
                )

            state = start_role(project, run_id)

            attempt_number = sum(
                1 for attempt in state["attempts"]
                if attempt["role"] == role
            )

            artifact = project / ROLE_ARTIFACTS[role]
            metadata, template_body = prompts[role]
            prompt = _build_prompt(role, template_body, task)

            if role == "coder":
                maximum = state["max_coder_iterations"]

                for iteration_number in range(1, maximum + 1):
                    previous_mtime = (
                        artifact.stat().st_mtime_ns
                        if artifact.is_file()
                        else None
                    )

                    result = runtime.execute_opencode(
                        role=role,
                        prompt=prompt,
                        model=metadata["model"],
                        attempt_number=attempt_number,
                        context=metadata["context"],
                        temperature=metadata["temperature"],
                        iteration_number=iteration_number,
                    )

                    if result.get("timed_out"):
                        raise WorkflowError(
                            f"Coder iteration {iteration_number} timed out. "
                            f"See {result.get('stderr_log', 'runtime logs')}."
                        )

                    if result.get("returncode") != 0:
                        raise WorkflowError(
                            f"Coder iteration {iteration_number} failed "
                            f"with exit code {result.get('returncode')}. "
                            f"See {result.get('stderr_log', 'runtime logs')}."
                        )

                    artifact_content = _require_updated_artifact(
                        artifact,
                        previous_mtime,
                        f"coder iteration {iteration_number}",
                    )
                    coder_status = parse_coder_status(artifact_content)

                    recorded_status = coder_status
                    if (
                        coder_status == "continue"
                        and iteration_number == maximum
                    ):
                        recorded_status = "iteration_limit_reached"

                    state = record_coder_iteration(
                        project,
                        run_id,
                        status=recorded_status,
                        summary=artifact_content.strip()[-2000:],
                        stdout_log=result.get("stdout_log"),
                        stderr_log=result.get("stderr_log"),
                    )

                    if recorded_status != "continue":
                        break

                verdict = None

            else:
                previous_mtime = (
                    artifact.stat().st_mtime_ns
                    if artifact.is_file()
                    else None
                )

                result = runtime.execute_opencode(
                    role=role,
                    prompt=prompt,
                    model=metadata["model"],
                    attempt_number=attempt_number,
                    context=metadata["context"],
                    temperature=metadata["temperature"],
                )

                if result.get("timed_out"):
                    raise WorkflowError(
                        f"{role} execution timed out. "
                        f"See {result.get('stderr_log', 'runtime logs')}."
                    )

                if result.get("returncode") != 0:
                    raise WorkflowError(
                        f"{role} execution failed with exit code "
                        f"{result.get('returncode')}. "
                        f"See {result.get('stderr_log', 'runtime logs')}."
                    )

                artifact_content = _require_updated_artifact(
                    artifact,
                    previous_mtime,
                    role,
                )

                verdict = None
                if role == "reviewer":
                    verdict = parse_reviewer_verdict(artifact_content)

            state = complete_role(
                project,
                run_id,
                verdict=verdict,
            )

        if state["status"] not in (
            "approved",
            "revisions_exhausted",
            "coder_iterations_exhausted",
        ):
            raise WorkflowError(
                f"Workflow stopped in unexpected state: {state['status']}"
            )

        return state

    except Exception as exc:
        failure = exc
        try:
            _record_failure(project, run_id, exc)
        except Exception as state_error:
            exc.add_note(
                f"Additionally, recording the failed run state failed: "
                f"{state_error}"
            )
        raise WorkflowError(
            f"Run {run_id} failed: {exc}"
        ) from exc

    finally:
        if runtime is not None:
            try:
                runtime.cleanup()
            except Exception as cleanup_error:
                if failure is None:
                    raise WorkflowError(
                        f"Run {run_id} finished, but runtime cleanup failed: "
                        f"{cleanup_error}"
                    ) from cleanup_error
                failure.add_note(
                    f"Runtime cleanup also failed: {cleanup_error}"
                )
