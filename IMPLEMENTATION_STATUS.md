# Prosaic — Implementation Status

**Status date:** 2026-12-19  
**Specification:** v0.8  
**Overall status:** Runtime components implemented and tested; orchestration integration outstanding.

This document records inspected implementation and demonstrated tests.

It distinguishes:
- Implemented code in the working tree.
- Tests actually demonstrated.
- Integration work still outstanding.
- Requirements that have not yet been verified.

A component-level test does not establish that the complete Prosaic workflow works.

## 1. Implemented application components

### Project management — implemented

File: `prosaic/projects.py`

- Creates project directories: `source`, `worklog`, `prompts`, `scaffolding`.
- Creates project metadata and default settings.
- Installs analyst, coder and reviewer prompt templates.
- Supports dynamic host UID/GID ownership through environment variables.
- Provides project discovery and settings loading.
- Provides prompt listing.

Known configuration detail:
- The default `ollama.adapter_url` in project settings is currently `http://host.docker.internal:18473`.
- The managed runtime uses the per-run private-network endpoint `http://prosaic-adapter:18473`.
- The runtime endpoint, rather than the default host-oriented setting, is used when building OpenCode's execution configuration.

### OpenCode configuration — implemented

File: `prosaic/opencode_config.py`

- Builds OpenCode configuration.
- Requires an `ollama/` model identifier.
- Configures the adapter as the OpenCode Ollama-compatible provider.
- Configures the adapter `/v1` endpoint.
- Grants `/doc/**` access.
- Produces `OPENCODE_CONFIG_CONTENT`.

The runtime manager now invokes this configuration builder when starting OpenCode.

### Project verification — implemented

File: `prosaic/verify.py`

Checks:
- Project metadata.
- Required project directories.
- Settings readability.
- Host Docker Engine access.
- Ollama API connectivity and model catalogue.

Limitations:
- Does not check whether the configured model exists.
- Does not check adapter health.
- Does not verify OpenCode model discovery.
- It remains a quick environment/project verification command, not the full runtime readiness system.

The runtime manager performs the execution-specific readiness checks.

### CLI — implemented foundation

File: `prosaic/cli.py`

Commands:
- `prosaic new`
- `prosaic list`
- `prosaic verify`
- `prosaic runs create`
- `prosaic runs show`

Not implemented:
- `prosaic run`

The existing run commands manage persistent state records. They do not yet execute the complete autonomous workflow.

### Orchestration state machine — implemented

File: `prosaic/orchestration.py`

- Persistent JSON run state.
- Analyst → coder → reviewer transitions.
- Reviewer approval and revision requests.
- Bounded coder revision cycles.
- Failed attempts and retry support.
- Atomic state-file replacement.

Limitation:
- State transitions are not yet connected to actual OpenCode role executions.
- Reviewer verdicts are not yet automatically obtained and processed as part of a complete run.

## 2. Container components

### Prosaic container

File: `Dockerfile`

- Python 3.14 Alpine.
- Docker CLI.
- Application code.
- Python module entry point.

### OpenCode container

File: `runtime/opencode/Dockerfile`

- Based on `ghcr.io/anomalyco/opencode:2.6.4`.
- Includes Docker CLI.
- Uses `/src` as working directory.
- Currently runs as root inside the container.
- Image rebuilt successfully.
- Verified with `opencode --version`, reporting `opencode v2.6.4`.

### Adapter container

Files: `adapter/Dockerfile`, `adapter/adapter.py`

- Python 3.14 Alpine.
- OpenAI-compatible adapter implementation.
- Internal listening port 18473.
- Docker health check.
- Defaults to host Ollama at `host.docker.internal:11434`.
- Supports per-request context configuration.
- Used as a private per-run service.

The adapter is started by the runtime manager. It is not a separately managed host process.

### Launcher

File: `bin/prosaic`

- Discovers host UID and GID dynamically.
- Discovers Docker socket GID dynamically.
- Mounts the project directory.
- Mounts the host Docker socket into Prosaic.
- Does not directly mount the host Docker socket into OpenCode.
- Supplies host-gateway routing for access to host Ollama.

## 3. Runtime manager

File: `prosaic/runtime.py`

**Status: Implemented in the local working tree; component and integration tests passed.**

The runtime manager provides:

### Per-run network and adapter

- Unique per-run Docker network.
- Run-specific container names and resource labels.
- Adapter container creation.
- Private network alias `prosaic-adapter`.
- Internal adapter port 18473.
- No host-published adapter port.
- Adapter health checking.
- Host Ollama connectivity checking.
- Configured local model verification, including model tags and model details.

### Rootless DIND

- Run-specific rootless DIND container.
- Run-specific certificate and data volumes.
- TLS/API readiness checking.
- Docker Engine information retrieval over TLS.
- Shared `/src` and `/doc` paths.
- DIND network alias `docker`.
- Required rootless runtime directory configuration.

The tested configuration uses the `docker:dind-rootless` image and does not use privileged mode or the host Docker socket.

### OpenCode

- OpenCode container creation.
- Private adapter configuration.
- DIND TLS client configuration.
- Read-only client certificate mount.
- Project source and worklog mounts.
- OpenCode startup checking.
- OpenCode version checking.
- DIND connectivity checking from inside OpenCode.
- OpenCode model-catalogue discovery.
- Managed role-prompt execution through `execute_opencode()`.

### Execution and diagnostics

`execute_opencode()`:

- Accepts a supported role, prompt, model and attempt number.
- Enforces local Ollama model identifiers.
- Runs `opencode run` in the managed OpenCode container.
- Applies an execution timeout.
- Captures standard output and standard error.
- Persists role-specific output logs under the run worklog.
- Returns execution status and log information to the caller.

This is a runtime execution primitive. It does not yet perform orchestration state transitions or reviewer handoffs.

### Cleanup

The runtime manager provides run-specific cleanup of:

- OpenCode container.
- DIND container.
- Adapter container.
- DIND certificate volume.
- DIND data volume.
- Private Docker network.

Cleanup checks resource ownership labels and run identity before removing resources.

## 4. Demonstrated tests

### Adapter and OpenCode integration — passed

A fresh test run demonstrated:

- Creation of a new private Docker network.
- Creation and successful health check of a new adapter container.
- Adapter connection to host Ollama.
- Successful model discovery through the adapter.
- Successful OpenCode connection through the private network alias.
- Successful OpenCode Write tool execution.
- Successful creation and host-side verification of a worklog file.
- OpenCode exit code 0.
- No host-published adapter port.

The test used existing built image tags, but newly created containers and a new isolated network.

The test resources and temporary workspace were subsequently removed. Cleanup was verified.

This was a manually orchestrated integration test, not a complete `prosaic run`.

### Earlier model-discovery intermittency — unresolved root cause

A historical failure produced `ModelUnavailableError` during model discovery. Adapter logs showed an upstream connection reset while requesting Ollama's `/api/tags`.

Later attempts succeeded, and the failure was not reproduced in the subsequent intended-architecture tests.

The precise cause has not been established. Bounded readiness checks and useful diagnostics remain required.

### Rootless DIND — passed

Rootless Docker-in-Docker was tested with the intended configuration.

Demonstrated:
- Rootless DIND container startup.
- TLS certificate generation.
- Successful inner Docker daemon startup.
- Successful Docker API access over TLS.
- Docker Engine version retrieval.
- Successful cleanup of containers, volumes and network.

Two configuration corrections were required during testing:
- TLS SAN configuration uses the correctly capitalised `DNS:docker` value.
- `/run/user` requires a writable tmpfs configured for the rootless DIND user's UID/GID.

The resulting configuration passed the readiness test.

### OpenCode and DIND integration — passed

Demonstrated:
- OpenCode v2.6.4 startup.
- DIND API access from inside OpenCode.
- Successful Docker Engine version retrieval from OpenCode.
- Host Docker socket absent from OpenCode.
- DIND client certificate volume mounted read-only.
- Successful cleanup.

### Model discovery and actual inference — passed

A fresh test run demonstrated:

- OpenCode's model catalogue exposed the configured local Ollama model.
- Actual inference completed using that model.
- OpenCode used its Write tool to create a worklog file.
- The exact expected file contents were verified on the host.
- OpenCode exited successfully.
- Test resources were removed.

This establishes actual model inference through the adapter, not merely successful API connectivity.

### Managed runtime execution — passed

A fresh test exercised the runtime manager's managed methods together.

Demonstrated:

1. Per-run private network creation.
2. Adapter startup and health readiness.
3. Ollama connectivity and model verification.
4. Rootless DIND startup and TLS readiness.
5. OpenCode startup.
6. OpenCode model discovery through the runtime manager.
7. Role execution through `execute_opencode()`.
8. Actual local-model inference.
9. Successful Write-tool creation of a worklog file.
10. Host-side verification of the expected marker contents.
11. Execution output and log creation.
12. Successful managed cleanup.

The test reported:

`MANAGED_EXECUTION_TEST_SUCCESS`

`MANAGED_EXECUTION_TEST_CLEANUP_COMPLETED`

This is the latest demonstrated runtime integration test.

It does not demonstrate that the orchestration state machine, role handoffs, or `prosaic run` CLI are integrated.

## 5. Intended architecture — preserve these decisions

- Host Ubuntu and host Ollama.
- Local-only inference; no cloud model fallback.
- Prosaic alone controls host Docker.
- No host Docker socket access for OpenCode or DIND.
- One isolated Docker network per run.
- One adapter container per run.
- Adapter listens on internal port 18473; no host port publication.
- OpenCode connects to `http://prosaic-adapter:18473/v1`.
- Adapter connects to host Ollama through the host gateway.
- One rootless DIND environment per run.
- DIND TLS connection available to OpenCode.
- OpenCode sees project source at `/src` and worklog at `/doc`.
- Host UID/GID discovered dynamically.
- No fixed host adapter port.
- Concurrent projects must not contend for global adapter ports.
- Host Docker daemon configuration should remain unchanged.
- No OpenCode installation on the host.
- No arbitrary waiting for model discovery; use bounded readiness checks.
- Slow or overnight execution is acceptable where it improves reliability.
- Run-specific containers, volumes and networks must be independently managed and cleaned up.
- Do not weaken isolation by passing host Docker access to the agent.

## 6. Outstanding implementation

1. Connect the runtime manager to the orchestration state machine.
2. Implement role prompt loading and prompt assembly.
3. Execute analyst, coder and reviewer roles using the managed runtime.
4. Persist role attempt start, completion and failure transitions around actual executions.
5. Define a reliable machine-readable reviewer verdict format.
6. Parse reviewer approval and revisions-required outcomes.
7. Implement coder revision handoffs driven by reviewer findings.
8. Handle technical execution failures separately from review-requested revisions.
9. Implement `prosaic run` as the complete user-facing execution command.
10. Add lifecycle progress and useful CLI reporting.
11. Handle interruption and failure recovery safely.
12. Verify run-state consistency and protection against concurrent state updates.
13. Test a complete fresh-project workflow.
14. Test repeated fresh-project execution.
15. Test concurrent independent runs.
16. Verify Docker Compose operation through the inner Docker daemon.
17. Evaluate OpenCode non-root execution and file ownership behaviour.
18. Integrate dashboard functionality with persistent run history.

## 7. Recommended implementation order

1. Inspect the existing prompt templates and orchestration state machine.
2. Define the exact role prompt inputs and expected output artifacts.
3. Implement a runner that connects `Runtime.execute_opencode()` to the orchestration state transitions.
4. Implement reliable reviewer verdict handling.
5. Implement coder/reviewer revision cycles.
6. Add `prosaic run` and lifecycle reporting.
7. Add interruption handling and reliable cleanup around the complete workflow.
8. Test the complete workflow using a fresh project.
9. Test repeated runs and concurrent independent runs.
10. Verify Docker Compose compatibility and other remaining acceptance criteria.
11. Integrate dashboard functionality.

## 8. Important working rules

- Do not expose the host Docker socket to OpenCode.
- Do not change host Docker daemon configuration without necessity.
- Do not hard-code host UID or GID.
- Do not publish a fixed adapter host port.
- Do not silently fall back to cloud inference.
- Do not mark an acceptance criterion complete without demonstrated evidence.
- Preserve existing unrelated Docker resources during tests.
- Use `/tmp` only for temporary test artifacts.
- Keep the actual project under `~/Scratch/prosaic`.
- Do not ask the user to repeat source code already supplied.
- Do not overwrite newer local implementation with an older published archive.
- Test one meaningful change at a time.
- Preserve diagnostic evidence and distinguish confirmed defects from untested behaviour.

## 9. Immediate next task

**Implement the orchestration runner.**

The runtime manager can now start the isolated execution environment, discover the configured model, and execute a role prompt. The orchestration state machine can already represent the analyst → coder → reviewer sequence and revision outcomes.

The next task is to connect these existing components without duplicating their responsibilities.

The runner must:
- Create or load the run state.
- Start the managed runtime.
- Load the correct role prompt.
- Execute the role.
- Record the attempt outcome.
- Advance the state machine.
- Obtain and interpret the reviewer verdict.
- Perform coder revision cycles within the configured limit.
- Clean up run-specific runtime resources.
- Preserve the worklog and diagnostic output.

Do not implement the complete CLI workflow until the runner's state transitions and role handoffs have been tested independently.

---

**End of implementation status**
<!-- PROSAIC_TWO_LOOP_IMPLEMENTATION_STATUS -->

## Workflow architecture reconciliation (2026-12-19)

This section clarifies the intended workflow and corrects any implication
elsewhere in this status document that the complete two-loop workflow has
already been implemented.

### Intended workflow

The workflow consists of:
1. One strategic analyst phase producing a durable plan and acceptance
   criteria.
2. A bounded coder inner loop: implement, write/modify tests, run tests,
   diagnose failures and iterate.
3. A bounded reviewer outer loop: independently assess the work against the
   analyst's plan and execution evidence, then approve or return actionable
   findings to the coder.
4. On requested revisions, the coder runs its inner loop again before
   resubmitting to the reviewer.

The inner-loop iteration cap and outer-loop revision cap are separate.
Both loops and their evidence must be recorded in the worklog.

### Current implementation status — verified as of this entry

| Area | Status |
|---|---|
| CLI `prosaic run` command | Implemented; CLI help and dispatch tests passed. |
| Persistent workflow state and attempts | Implemented and component-tested. |
| Analyst → coder → reviewer outer revision cycle | Implemented and component-tested. |
| Reviewer verdict parsing and validation | Implemented and component-tested. |
| Runtime infrastructure startup and cleanup | Implemented and exercised in managed runtime tests. |
| YAML front-matter parser | Implemented; 13 parser tests passed. |
| Parsing the three bundled role prompts | Passed; all three produce a non-empty Markdown body and effective settings. |
| Per-role model/context/temperature integration | Not yet integrated into the runner/runtime. |
| Coder inner self-testing loop | Not implemented or demonstrated. |
| Separate inner-loop iteration limit | Not implemented. |
| Reviewer independent execution/evidence checks | Not yet demonstrated as a workflow capability. |
| Deliberately differentiated bundled model defaults | Not yet selected or implemented; all three current bundled prompts use `ollama/qwen3-coder-next:latest`. |
| Complete real-model two-loop workflow | Not yet demonstrated end to end. |

### Next implementation sequence

1. Complete per-role prompt metadata integration, including model, context and
   temperature, and validate every configured local model before role execution.
2. Implement the coder inner self-testing loop with its own limit, explicit
   completion criteria and recorded test evidence.
3. Integrate the inner loop with the existing reviewer outer revision cycle.
4. Ensure reviewer assessment uses the analyst's original plan and actual
   test evidence, and that review findings return to the coder.
5. Select appropriate local defaults: large-context strategic analyst,
   smaller practical coder, and a reviewer from a different model family.
6. Add component tests for inner-loop repetition, inner-loop exhaustion,
   outer-loop revision, reviewer approval, failure handling and evidence
   recording.
7. Demonstrate a complete real-model workflow before marking the two-loop
   workflow complete.

The existing outer-loop runner tests do not demonstrate the coder inner
loop. Parser tests do not demonstrate per-role inference configuration.
Infrastructure tests do not demonstrate a complete workflow. These
distinctions must be retained in future status updates.

<!-- END PROSAIC_TWO_LOOP_IMPLEMENTATION_STATUS -->

<!-- PROSAIC_ROLE_SETTINGS_INTEGRATION_UPDATE -->
## Role-specific prompt settings integration — 2026-12-19

Verified by automated tests:

- YAML front matter is parsed for analyst, coder, and reviewer prompts.
- Each role's model, context length, and temperature are passed through
  the workflow runner into the managed OpenCode runtime.
- YAML front matter is excluded from the prompt body sent to OpenCode.
- All three configured role models are validated before agent execution.
- A reviewer rejection returns control to the coder.
- The coder's subsequent attempt retains its own model, context,
  temperature, and prompt, while its attempt number increments.
- The second reviewer cycle can approve the workflow.
- Runtime cleanup is invoked after the workflow.

Regression test: `tests/test_runner_role_settings.py`.
Full test suite: 22 tests passed.

This is a mocked-runtime integration test. It does not demonstrate a
complete real-model workflow using the role-specific settings.

Still outstanding:
- Implement the coder's bounded inner test-and-correction loop.
- Ensure the reviewer evaluates the analyst's plan, implementation,
  test evidence, and completion criteria.
- Select differentiated bundled defaults based on locally available models.
- Demonstrate the complete two-loop workflow with real local models.
<!-- /PROSAIC_ROLE_SETTINGS_INTEGRATION_UPDATE -->


<!-- PROSAIC_IMPLEMENTATION_HANDOVER_2026-12-19 -->
## Implementation handover — 2026-12-19

This section records the demonstrated implementation state and the
remaining work at the point implementation is paused.

### Implemented and tested

#### CLI and project workflow
- `prosaic run` is integrated into the CLI.
- Task text is forwarded to the workflow runner.
- `--max-revisions` controls the reviewer outer-loop revision limit.
- CLI dispatch behaviour has been tested, including exit statuses for
  approval and exhausted revisions.
- `prosaic new` creates the project structure and bundled prompts.
- Project verification has been exercised against the host Docker
  installation and local Ollama service.

#### Persistent orchestration
- Run state is persisted under the project worklog.
- Role attempts and their outcomes are recorded.
- The outer state machine supports analyst, coder and reviewer phases.
- Reviewer approval, revision requests and revision exhaustion are
  represented as distinct outcomes.
- Failure handling persists run or active-role failure information.

#### Prompt parsing and role configuration
- `prosaic/prompt_files.py` parses YAML front matter.
- Supported role settings are model, context and temperature.
- Defaults are inherited from project settings.
- Cloud model identifiers are rejected.
- Parser tests cover valid and invalid front matter, inherited defaults,
  missing settings, invalid values and CRLF input.
- The three bundled prompts have been checked for successful parsing.
- `prosaic/opencode_config.py` builds role-specific OpenCode model
  configuration, including context and temperature settings.
- Runtime execution passes the role-specific configuration to OpenCode.

#### Runner integration regression test
- `tests/test_runner_role_settings.py` exercises the real workflow runner
  and persistent orchestration state machine with a fake runtime.
- It verifies distinct model, context and temperature settings for all
  three roles.
- It verifies that YAML front matter is not sent as prompt text.
- It verifies that all role models are checked before agent execution.
- It verifies reviewer rejection followed by a coder retry and eventual
  reviewer approval.
- It verifies that the coder retry retains its role configuration and
  prompt while its attempt number increments.
- Runtime cleanup is checked.

The complete automated test suite was run on 2026-12-19:
**22 tests passed.**

These tests include mocked-runtime tests. They do not establish that a
complete two-loop workflow has succeeded using real local models.

#### Runtime and container architecture
The following infrastructure tests have previously succeeded:
- Rootless DIND startup and cleanup.
- OpenCode and DIND integration on a per-run network.
- OpenCode model discovery through the adapter.
- Actual local Ollama inference through the adapter.
- OpenCode writing a test artifact to the worklog mount.
- Managed runtime execution through the Prosaic runtime.
- Verification that the host can see the resulting worklog artifact.
- Cleanup of managed containers and per-run resources.

No host-published adapter port is required. OpenCode does not receive
the host Docker socket.

### Not yet implemented or demonstrated

1. **Coder inner loop**
   - The current runner implements the outer analyst/coder/reviewer
     revision cycle.
   - It does not yet implement the coder's bounded test-and-correction
     loop.
   - The coder must run tests, inspect results, diagnose failures and
     correct them before handing work to the reviewer.
   - The inner-loop limit must be separate from `--max-revisions`.

2. **Reviewer evidence**
   - The reviewer must assess the original analyst plan and acceptance
     criteria, implementation and actual test evidence.
   - Independent reviewer test execution and evidence verification have
     not yet been demonstrated.

3. **Differentiated bundled model defaults**
   - Current bundled prompt settings have not yet been finalised as
     distinct analyst, coder and reviewer model choices.
   - Model selection must be based on the models actually available
     through local Ollama.
   - The reviewer should use a different model family or class from
     the coder where practical.

4. **Complete two-loop workflow**
   - A complete analyst → coder inner loop → reviewer → coder revision
     inner loop → reviewer approval run using real local models has not
     yet been demonstrated.

### Recommended implementation sequence on resumption

1. Read the current published source archive and compare it with the
   working checkout before changing code.
2. Inspect the current runner, orchestration state machine, coder prompt,
   analyst prompt, reviewer prompt, CLI and project settings.
3. Design the coder inner loop to fit the existing artifact and state
   contracts. Preserve the analyst plan and acceptance criteria.
4. Add focused tests for multiple coder iterations, successful test
   completion, repeated test failure, iteration-limit exhaustion,
   persisted iteration evidence and reviewer handoff.
5. Add a separately configurable coder iteration limit to the CLI and
   persistent run record.
6. Update reviewer instructions and tests so review covers the plan,
   implementation and test evidence.
7. Inspect locally available Ollama models and choose differentiated
   bundled role defaults.
8. Run the complete automated suite.
9. Exercise the complete workflow using real local models and managed
   runtime resources.
10. Update this status document with demonstrated results, not intended
    or assumed results.

### Source archive and handover

The published source archive is intended to be the convenient way to
retrieve the complete source files without asking the user to paste
individual files.

Archive locations:
- `https://stuartlangridge.github.io/prosaic/filelist.json`
- `https://stuartlangridge.github.io/prosaic/filelist.txt`
- Repository: `https://github.com/stuartlangridge/prosaic`

The JSON archive uses the top-level `date_published` field as its
publication timestamp. Do not expect a `date_generated` field.

On resumption, retrieve the archive directly if possible and inspect
`date_published` before relying on its contents. The user's machine was
able to download the JSON archive on 2026-12-19, but the assistant's
web retrieval was unsuccessful during this session. Do not claim to
have inspected the latest archive unless it has actually been retrieved.

If the published archive is unavailable to the assistant, do not
silently substitute a stale raw GitHub file or assume a branch name.
Establish which source revision is current before proposing changes.

### Working conventions

- Permanent checkout: `~/Scratch/prosaic`.
- `/tmp` is reserved for disposable test artifacts, not application files.
- Do not ask the user to paste files already available in the source
  archive when direct retrieval is working.
- Do not ask the user to repeat information already recorded here.
- Make changes in small, testable increments and request test output
  before proceeding to the next test.
- Provide complete copy-and-pasteable commands.
- Never use shell commands such as `exit`, `exit 1`, `exec` or `set -e`
  that can terminate the user's interactive terminal.
- Do not change unrelated files or test data.
- Do not expose the host Docker socket to OpenCode.
- Do not change host Docker daemon configuration without a compelling
  demonstrated need.
- Do not claim tests or acceptance criteria have passed unless they
  have actually been demonstrated.

<!-- /PROSAIC_IMPLEMENTATION_HANDOVER_2026-12-19 -->


<!-- PROSAIC_CODER_LOOP_IMPLEMENTATION_2026-12-19 -->

## Coder inner loop implementation update — 2026-12-19

### Implemented

- Coder attempts execute a bounded inner iteration loop.
- Coder status markers are parsed and validated.
- Each iteration is recorded in run state with its status, summary, and log references.
- Runtime execution logs distinguish coder iterations.
- `continue` on the final permitted iteration is recorded as `iteration_limit_reached`.
- Iteration numbering restarts for a new coder attempt after reviewer feedback.
- Reviewer assessment still occurs after the coder iteration limit is reached.
- Reviewer approval preserves the terminal `coder_iterations_exhausted` status.
- CLI supports `--max-coder-iterations`, defaulting to 3.
- CLI returns exit code 2 for coder iteration exhaustion.

### Verification completed

- Coder iteration state tests passed.
- Coder status parser tests passed.
- Runtime iteration log tests passed.
- Runner regression tests passed for repeated iterations and reviewer revision cycles.
- Full-runner iteration-limit and reviewer-handoff test passed.
- CLI default, argument forwarding, and exhausted exit-status tests passed.
- Full test suite: **38 tests passed** (`python3 -m unittest discover -s tests -v`).

### Not yet demonstrated

- A real end-to-end workflow using live analyst, coder, and reviewer model executions, including multiple coder iterations and reviewer-driven re-entry.
- Durable worklog quality and completeness across a real multi-iteration run.
- Independent reviewer assessment using a different model family/class in a real run.

Do not mark these outstanding items complete based solely on unit or fake-runtime tests.

<!-- END PROSAIC_CODER_LOOP_IMPLEMENTATION_2026-12-19 -->


<!-- PROSAIC_HOST_CHECKOUT_DEVELOPMENT_STATUS -->
## Host-checkout development execution — 2026-12-19

A fresh project was created using the standard `prosaic new` command at
`/tmp/prosaic-live-workflow-test`.

Project creation and metadata, directory, settings, and Docker checks passed.
Host-side `prosaic verify` failed at Ollama connectivity because the
application was run directly from the source checkout and attempted to
resolve the container-oriented `host.docker.internal` endpoint.

This is an execution-context mismatch. It does not establish that host
Ollama is unavailable.

Required follow-up:
- Document the direct-host development mode.
- Use `http://localhost:11434` as the Ollama endpoint for direct host-side
  verification.
- Keep the Docker host-gateway endpoint for the intended containerised
  runtime.
- Verify both modes independently.
- Do not treat the host-checkout path as a substitute for testing the
  launcher-managed Prosaic container.

The exact configuration key/override mechanism must be confirmed against
the current source before publishing copy-and-paste development commands.

<!-- END PROSAIC_HOST_CHECKOUT_DEVELOPMENT_STATUS -->


<!-- PROSAIC_PRIMARY_TESTING_PURPOSE_CORRECTION -->

## Primary purpose clarification — 2026-12-19

Prosaic's primary purpose is to retrofit automated test suites onto
existing software projects, especially projects with little or no existing
automated testing.

The default workflow should therefore:
- Inspect and understand the existing application.
- Identify its intended and observable behaviour.
- Develop a test strategy and acceptance criteria.
- Create a useful automated test suite.
- Execute the tests and assess what they reveal about the existing code.
- Have an independent reviewer assess test quality, coverage, and evidence.
- Record defects and risks found without silently changing application
  behaviour to make tests pass.

The primary deliverable is the test suite and its supporting evidence and
documentation. Application feature development and arbitrary refactoring
are secondary use cases, not the default workflow.

The earlier `prosaic-live-workflow-test` CSV exercise was not a valid test
of Prosaic's primary purpose: it supplied an existing test suite and asked
the agent to implement functionality. It must not be counted as successful
end-to-end validation of the intended workflow.

The replacement live test uses an existing application with no test suite.
The agent is instructed to add tests only. Application source modifications
are outside the acceptance criteria.

<!-- END PROSAIC_PRIMARY_TESTING_PURPOSE_CORRECTION -->


<!-- PROSAIC_RUN_WITHOUT_TASK_ARGUMENT -->

## Default workflow requires no command-line task — 2026-12-19

The default purpose of Prosaic is to retrofit a useful automated test
suite onto an existing project. The bundled analyst, coder and reviewer
prompts already define that work.

The previous implementation required a positional task string:
- The CLI joined the supplied words.
- The runner appended them under a `User task` heading to every role prompt.
- The resulting prompt was sent to OpenCode for the analyst, coder and
  reviewer executions.

That design incorrectly made the developer responsible for specifying
the work that Prosaic is intended to know how to do.

The corrected interface is `prosaic run`, with no positional task.
The role prompt files are the complete instructions for the default
workflow. The deterministic orchestrator loads and executes those
prompts, manages handoffs and iteration limits, and does not invent or
request another task description.

The earlier handover statement that task text is forwarded to the runner
is superseded by this correction.

Verification required:
- CLI accepts `prosaic run` without positional text.
- CLI rejects a positional task.
- Runner invokes role prompts without appending a `User task` section.
- Analyst, coder and reviewer role sequencing and coder iteration limits
  continue to pass their regression tests.
- A real-model run must demonstrate that the bundled prompts alone
  produce the intended test-writing workflow.

<!-- END PROSAIC_RUN_WITHOUT_TASK_ARGUMENT -->
