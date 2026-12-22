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


def _build_prompt(role: str, template: str) -> str:
    prompt = template.rstrip()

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

IMPORTANT: The status marker is part of `/doc/implementation-log.md`,
not merely your final conversational response.

Before finishing this iteration:
1. Finish all implementation and test work.
2. Update `/doc/implementation-log.md` with the actual results.
3. Put exactly one status marker on its own final non-empty line:
   `PROSAIC_CODER_STATUS: continue` if more work is needed, or
   `PROSAIC_CODER_STATUS: ready_for_review` if the work is complete.
4. Do not format the marker as Markdown or put it in a code block.
5. Read `/doc/implementation-log.md` back and verify that its final
   non-empty line is exactly the chosen marker.

Do not finish the iteration until that verification succeeds.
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





ANALYST_RECOVERY_SUFFIX = """
## Mandatory analyst-only recovery instructions

The previous invocation did not produce the required strategic analysis.
Complete the analyst role now.

You are NOT the coder. Do not implement the test suite.

Inspect the existing project and produce a strategic plan for the coder.
Identify the architecture, technologies, important interfaces, observable
behaviours, existing test coverage, test gaps, risks, and suspected bugs.
Specify prioritised test areas, concrete proposed test cases, expected
behaviour, edge cases, and evidence the coder should collect.

Do not create, edit, or write any test files.
Do not run tests or shell commands.
Do not modify production source code.
Do not create files in /tmp or anywhere else.
Do not ask questions or offer choices.

Your only permitted deliverable is /doc/analysis.md.
Write the complete strategic analysis there, then read it back to verify it.
The coder will implement the tests in a later workflow stage.
"""
def _run_analyst_with_recovery(
    runtime,
    artifact: Path,
    prompt: str,
    model: str,
    attempt_number: int,
    context: int,
    temperature: float,
) -> str:
    """Run the analyst, allowing one corrective invocation for a missing artifact."""

    previous_mtime = (
        artifact.stat().st_mtime_ns if artifact.is_file() else None
    )

    recovery_prompt = prompt + ANALYST_RECOVERY_SUFFIX
    result = runtime.execute_opencode(
        role="analyst",
        prompt=prompt,
        model=model,
        attempt_number=attempt_number,
        context=context,
        temperature=temperature,
    )

    def validate_execution(execution, label):
        if execution.get("timed_out"):
            raise WorkflowError(
                f"{label} timed out. "
                f"See {execution.get('stderr_log', 'runtime logs')}."
            )
        if execution.get("returncode") != 0:
            raise WorkflowError(
                f"{label} failed with exit code "
                f"{execution.get('returncode')}. "
                f"See {execution.get('stderr_log', 'runtime logs')}."
            )

    validate_execution(result, "Analyst execution")

    try:
        return _require_updated_artifact(
            artifact, previous_mtime, "analyst"
        )
    except WorkflowError as first_error:
        first_response = str(result.get("stdout", ""))[-12000:]

        recovery_prompt = prompt + """

## Mandatory recovery: previous attempt incomplete

Your previous execution did not create the required `/doc/analysis.md`.
It therefore did not complete the analyst role.

Your previous response was:

--- BEGIN PREVIOUS RESPONSE ---
""" + first_response + """
--- END PREVIOUS RESPONSE ---

Do not repeat that response, summarise the project again, or ask the
developer what to do. Complete the actual analysis now.

You must inspect the project sufficiently to produce all of the following
in `/doc/analysis.md`:

1. Project structure, language, technologies and dependencies.
2. Build, installation and test commands, established from project files.
3. Public interfaces and observable behaviours that matter.
4. Existing tests and specific coverage gaps.
5. A suitable test framework and organisation, with reasons.
6. A prioritised test plan containing concrete cases and expected outcomes.
7. Normal, boundary, edge and failure cases.
8. Suspected bugs, risks and uncertainties, clearly distinguished from
   requirements.
9. Evidence supporting your priorities and recommendations.

Use the available file-writing tool to create `/doc/analysis.md`.
Then verify that the file exists and contains the complete analysis.

This is an unattended workflow stage. Do not ask questions or offer
choices. Your job is not complete until the file has been written.
"""

        recovery = runtime.execute_opencode(
            role="analyst",
            prompt=recovery_prompt,
            model=model,
            attempt_number=attempt_number,
            context=context,
            temperature=temperature,
            iteration_number=2,
        )

        validate_execution(recovery, "Analyst recovery execution")

        try:
            return _require_updated_artifact(
                artifact, previous_mtime, "analyst recovery attempt"
            )
        except WorkflowError as recovery_error:
            raise WorkflowError(
                f"{first_error}; one corrective invocation also failed: "
                f"{recovery_error}. "
                f"First attempt logs: "
                f"{result.get('stdout_log', 'unavailable')} and "
                f"{result.get('stderr_log', 'unavailable')}. "
                f"Recovery logs: "
                f"{recovery.get('stdout_log', 'unavailable')} and "
                f"{recovery.get('stderr_log', 'unavailable')}."
            ) from recovery_error


def _record_failure(project: Path, run_id: str, error: Exception) -> None:
    state = load_run(project, run_id)
    message = f"{type(error).__name__}: {error}"

    if state["status"] == "running":
        fail_role(project, run_id, message)
    elif state["status"] == "ready":
        fail_run(project, run_id, message)


def run_workflow(
    project: Path,
    max_revisions: int = 2,
    runtime_factory=None,
    max_coder_iterations: int = 3,
    skip_analyst: bool = False,
) -> dict:
    """Execute a complete analyst/coder/reviewer workflow."""

    project = Path(project).resolve()

    if skip_analyst:
        analysis = project / ROLE_ARTIFACTS["analyst"]
        if not analysis.is_file() or not analysis.read_text(
            encoding="utf-8"
        ).strip():
            raise WorkflowError(
                "--temporarily-skip-analyst requires an existing, "
                "non-empty worklog/analysis.md"
            )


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
        skip_analyst=skip_analyst,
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
        startup_role = "coder" if skip_analyst else "analyst"
        startup_model = prompts[startup_role][0]["model"]
        runtime.start(startup_model)
        runtime.start_dind()
        runtime.wait_for_dind()
        runtime.start_opencode(startup_model)
        runtime.wait_for_opencode()

        # Validate every role model before beginning any agent work.
        for role in ("analyst", "coder", "reviewer"):
            if skip_analyst and role == "analyst":
                continue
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
            prompt = _build_prompt(role, template_body)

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

            elif role == "analyst":
                artifact_content = _run_analyst_with_recovery(
                    runtime=runtime,
                    artifact=artifact,
                    prompt=prompt,
                    model=metadata["model"],
                    attempt_number=attempt_number,
                    context=metadata["context"],
                    temperature=metadata["temperature"],
                )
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
