# Prosaic

**Have a local AI write tests for or otherwise inspect an existing project safely.**

Prosaic is a local-first AI agent orchestrator designed primarily to retrofit automated test suites onto existing software projects, particularly projects that were developed with little or no automated testing.

It gives a locally hosted AI coding agent an isolated environment in which it can inspect a project, understand its behavior, write tests, execute them, and document its work, while keeping the AI agent away from other files on the host computer so that it can be allowed to make changes without individual approval.

Prosaic can also be used for other software development and code inspection tasks. Its default workflow, however, is focused on understanding an existing project and building a useful test suite for it.

## 1. Purpose

Prosaic is a local-first, general-purpose AI agent orchestrator.

It provides a controlled environment in which an autonomous coding agent can inspect, modify, build, and test software projects using locally hosted AI models.

Prosaic is responsible for orchestration, configuration, isolation, lifecycle management, and run history. It must not need application-specific knowledge about the projects being developed.

All inference must remain local. There must be no automatic cloud-model fallback.

## 2. Architectural principles

- **Local-first:** Model inference uses the host's local Ollama service.
- **General-purpose:** Prosaic must not encode application-specific build or test procedures.
- **Autonomous execution:** The agent can execute commands without interactive approval, within its explicitly supplied workspace.
- **Filesystem containment:** The agent must not have access to the host home directory, browser profiles, SSH keys, credentials, or unrelated host files.
- **Independent execution:** The agent controls its own Docker daemon and application/test containers.
- **Transparent Docker workflow:** The agent should use ordinary Docker and Docker Compose commands.
- **Host Docker preservation:** Prosaic must not require changes to the host Docker daemon configuration.
- **Portability:** Avoid making Linux-specific container runtimes a fundamental architectural dependency.
- **Reliability over speed:** Long-running and overnight tasks are acceptable. Execution quality and reliability take priority over throughput and hardware utilisation.

## 3. System architecture

### 3.1 Host

The physical host provides:

- Docker Engine.
- Ollama and locally installed models.
- The Prosaic installation and project directories.
- Host Ollama, reachable by each Prosaic-managed per-run adapter container.

Prosaic's trusted container receives access to the host Docker socket. The OpenCode environment must never receive that socket or an equivalent host Docker control interface.

The host Docker daemon configuration must remain unchanged.

### 3.2 Prosaic container

The Prosaic container provides:

- Python CLI and application logic.
- Project discovery and configuration.
- Prompt loading and interpretation.
- Ollama adapter lifecycle management.
- OpenCode container orchestration.
- Rootless Docker-in-Docker lifecycle management.
- Run history and dashboard functionality.

It runs under the invoking host user's numeric UID and GID.

The launcher discovers these values dynamically. It also discovers the numeric GID of the host Docker socket and supplies that as a supplementary group.

Prosaic is trusted to control the host Docker Engine. Its Docker access must not be passed through to the agent.

The host-side launcher is responsible for starting Prosaic and supplying the required host integration. There is no separately managed host-side adapter process.

### 3.3 OpenCode environment

OpenCode provides the autonomous coding agent and its tools.

Each execution run receives its own OpenCode container. It has:

- Its own container filesystem and home directory.
- OpenCode and the Docker CLI.
- Access to the project source at `/src`.
- Access to the agent worklog at `/doc`.
- Access to the run's independent rootless Docker daemon over TLS.
- Access to the run's private Ollama adapter.

OpenCode must not receive:

- The host home directory.
- Host browser profiles.
- Host SSH keys or credentials.
- The Prosaic installation or its configuration.
- The host Docker socket.
- Arbitrary host filesystem access.

Only explicitly designated project directories and run-specific resources are mounted into the environment.

The agent may modify or delete files in its supplied workspace. The original project outside that workspace must remain unaffected unless the user deliberately copies or integrates changes.

### 3.4 Per-run networking

Every execution run MUST have its own private Docker network.

The following containers join that network:

- The run's Ollama adapter.
- The run's OpenCode container.
- The run's rootless DIND container.

The adapter is reachable from OpenCode through the network alias `prosaic-adapter`. The DIND daemon is reachable through the alias `docker`.

The adapter uses internal port `18473`. This port is not published on the host. The same internal port can be used by every run because each run has an isolated network.

No global host port allocation is required for adapter instances. Concurrent runs must not contend for adapter ports.

### 3.5 Rootless Docker-in-Docker

The execution environment uses the official `docker:dind-rootless` image.

The rootless DIND container:

- Runs on the per-run private network.
- Exposes its Docker API using TLS on port `2376`.
- Uses its own image, container, and volume storage.
- Does not use the host Docker socket.
- Shares the project source and worklog directories with OpenCode at `/src` and `/doc`.
- Uses a run-specific certificate volume and data volume.

OpenCode receives the DIND client certificates through a read-only mount.

OpenCode's Docker environment is configured with:

- `DOCKER_HOST=tcp://docker:2376`
- `DOCKER_TLS_VERIFY=1`
- `DOCKER_CERT_PATH=/run/prosaic-docker-certs/client`

The tested rootless configuration does not use `--privileged` and does not require changes to the host Docker daemon configuration.

The tested container configuration includes the permissions and devices required by rootless DIND on the target host. These settings must remain confined to the DIND container and must not be transferred to OpenCode.

The inner daemon must remain independent of the host Docker daemon.

### 3.6 Security scope

The isolation is designed primarily to contain accidental agent mistakes and limit filesystem visibility. It is not intended to be a security boundary against sophisticated container escapes or deliberate kernel exploitation.

The architecture must continue to prevent OpenCode from receiving the host Docker socket, host home directory, unrelated host files, and host credentials.

## 4. Project structure

`prosaic new myproj` creates:

    myproj/
    ├── prosaic.json
    ├── settings.json
    ├── source/
    ├── worklog/
    ├── prompts/
    │   ├── analyst.md
    │   ├── coder.md
    │   └── reviewer.md
    └── scaffolding/

### Directory responsibilities

- `source/`: The working copy of the software project. The user populates this directory, for example by copying an existing project or cloning a repository into it.
- `worklog/`: Agent-generated documentation, execution logs, and records of work performed. It is kept outside the source repository.
- `prompts/`: The analyst, coder and reviewer role instructions. These prompts define Prosaic's default test-suite workflow; the run command takes no separate task description.
- `scaffolding/`: Prosaic-managed supporting files and templates.
- `prosaic.json`: Project metadata and format version.
- `settings.json`: Project configuration and defaults.

The agent sees `source/` as `/src` and `worklog/` as `/doc`.

The `/doc` directory is specifically for documenting the agent's work, including a record of what it did for each commit. It is not a substitute for documentation maintained inside the source repository.

## 5. Configuration

The initial settings include:

- Ollama service URL.
- Ollama adapter URL.
- Default model.
- Default context length.
- Default temperature.
- Execution timeout.
- Network policy.
- OpenCode and DIND image names.
- Dashboard configuration.

The model and context are configurable. Qwen3-Coder-Next is the current tested model candidate, not a mandatory permanent model choice.

Context length is controlled per request by Prosaic through the adapter. Prosaic must not change the host Ollama configuration or environment.

The configured model must be a locally available Ollama model. Prosaic must reject cloud-provider model configurations rather than silently falling back to a cloud service.

## 6. Ollama adapter

The adapter translates OpenAI-compatible chat requests into Ollama's native chat API.

It supports:

- Standard HTTP passthrough.
- OpenAI-compatible chat completions.
- Streaming and non-streaming responses.
- Tool definitions and tool calls.
- Conversion of assistant tool-call history and tool results.
- Per-request context length through `X-Prosaic-Num-Ctx`.
- Translation of supported generation parameters.

The adapter is packaged as its own container image.

Prosaic MUST start and manage an adapter container for each execution run. The adapter MUST NOT run as a manually managed host process.

Each adapter listens on internal port `18473` on its run's private Docker network. OpenCode reaches it through `prosaic-adapter`.

The adapter reaches host Ollama through the host gateway using a configurable endpoint.

The adapter must not receive the host Docker socket or host home directory. Its API must not be published on a host port.

All model requests must use this local adapter. Cloud inference fallback is prohibited.

Diagnostic logging that exposes complete prompt contents, credentials, or unnecessary tool definitions must be removed or disabled in production.

## 7. Runtime management

The runtime manager is implemented in `prosaic/runtime.py`.

It is responsible for managing the per-run resources:

1. Create the private Docker network.
2. Start the adapter container.
3. Check adapter health.
4. Verify connectivity to host Ollama.
5. Verify that the configured model exists and is available.
6. Start rootless DIND with run-specific volumes and TLS.
7. Wait for the inner Docker daemon to become ready.
8. Start OpenCode on the same private network.
9. Configure OpenCode to use the private adapter and DIND API.
10. Check OpenCode startup and model discovery.
11. Execute a role prompt.
12. Persist execution output and diagnostics.
13. Clean up run-specific containers, volumes, and network resources.

Runtime readiness checks must use bounded retries and produce diagnostics identifying the failing layer.

The runtime manager must not require arbitrary delays or manual waiting by the user.

Each run's resources must be uniquely named and labelled so that cleanup can target only resources owned by that run. Cleanup must not affect another active run or unrelated Docker resources.

The runtime manager is a component of Prosaic, not a separately managed host service.

## 8. CLI

The current CLI commands include:

- `prosaic --version`
- `prosaic new <name>`
- `prosaic list`
- `prosaic verify`
- `prosaic runs create [--max-revisions N]`
- `prosaic runs show <run-id>`

`prosaic runs create` creates a persistent orchestration state record under `worklog/runs/`; it does not by itself start containers or execute agents.

`prosaic runs show` displays the record.

The orchestration module contains role-transition functions. The runtime manager now provides managed environment startup, readiness checks, model discovery, execution, and cleanup. These components have not yet been integrated into a complete user-facing autonomous workflow.

The user-facing workflow command is:

- `prosaic run`

The CLI must discover the current project by locating `prosaic.json` in the current directory or its parent directories.

### Launcher

The host-side launcher is located at:

    ~/Scratch/prosaic/bin/prosaic

It invokes the Prosaic Docker image and dynamically supplies:

- Host UID.
- Host GID.
- Host Docker socket GID.
- Current working directory and project mount.
- Host routing for `host.docker.internal`.

The launcher is intentionally not installed globally. Prosaic must not modify the user's shell configuration or `PATH`. Users may add the `bin` directory to their `PATH` if they choose.

## 9. Agent workflow

The default workflow uses three independently configurable roles.

### Analyst

- Inspects `/src` without modifying it.
- Documents project structure, technologies, behavior, build and test procedures.
- Designs a prioritised test strategy.
- Writes findings to `/doc/analysis.md`.
- Reports suspected bugs separately; does not fix them.

### Coder

- Uses `/doc/analysis.md` as the implementation plan.
- Implements tests for existing behavior in `/src`.
- Does not change production code merely to make tests pass.
- Records changes, commands, test results, and suspected bugs in `/doc/implementation-log.md`.
- Responds to actionable reviewer findings.

### Reviewer

- Independently inspects the analysis, source, tests, and implementation log.
- Evaluates coverage, assertions, edge cases, reliability, maintainability, and test validity.
- Does not modify source or tests.
- Writes findings and an explicit approval or revision-required verdict to `/doc/review.md`.

### Handoff and iteration

The intended workflow is:

1. Analyst completes `/doc/analysis.md`.
2. Coder implements the test suite and records work in `/doc/implementation-log.md`.
3. Reviewer independently evaluates the result and writes `/doc/review.md`.
4. If revisions are required, Coder addresses the findings and Reviewer evaluates the revised work.
5. The workflow records its final review outcome in the worklog.

The orchestration must not treat a successful test run as proof that the test suite is adequate. Reviewer approval is a separate quality gate.

The prompts define role responsibilities. Prosaic must implement and manage the execution sequence, handoffs, iteration, and run status. Creating the prompts alone does not constitute implementation of that workflow.

## 10. Run state and orchestration

The orchestration state machine is implemented in `prosaic/orchestration.py`.

It supports:

- Persistent run records with schema versioning.
- Analyst, coder, and reviewer role sequencing.
- Coder revision limits.
- Reviewer approval and revisions-required outcomes.
- Failed-run recording and retry-state handling.
- Atomic replacement when saving state files.

The intended role sequence is:

`analyst → coder → reviewer`

A reviewer approval completes the run. A revisions-required verdict returns execution to the coder, subject to the configured revision limit.

Technical execution failures and review-requested revisions are different events and must be represented separately.

The state machine must be connected to real OpenCode executions. Role attempts, outcomes, and transitions must be persisted so that a run can be inspected and its failure diagnosed.

Concurrent updates to a single run's state must not silently overwrite one another.

## 11. Lifecycle, readiness, and reliability

The implementation must include:

- Container readiness checks and bounded retries.
- Separate checks for adapter health, Ollama connectivity, model availability, DIND readiness, OpenCode readiness, and OpenCode model discovery.
- Clear startup and execution errors.
- Reliable shutdown and cleanup.
- Safe handling of interrupted runs.
- Appropriate persistence of run state and worklogs.
- Protection against accidentally removing project data or reusable volumes.
- Per-run diagnostic logs.

Long-running tasks are acceptable. Reliability and output quality take priority over speed.

Fresh projects must be able to begin execution without arbitrary user delays.

Concurrent projects must be supported. Per-run containers, networks, volumes, and adapter endpoints must remain isolated.

## 12. Dashboard and run history

Prosaic is intended to provide a dashboard and persistent run history.

The dashboard should expose useful run information, including:

- Run status.
- Selected model and context settings.
- Current role and role history.
- Elapsed time.
- Execution results.
- Reviewer verdict.
- Relevant diagnostic information.

These features must not compromise filesystem isolation or expose host Docker control to the agent.

## 13. Implementation status and verified tests

This section distinguishes implemented code, component-level tests, and complete end-to-end functionality. A successful manual component test does not mean the complete `prosaic run` workflow is integrated.

### 13.1 CLI and project management

Implemented and previously tested:

- Python application and CLI foundation.
- Project creation and discovery.
- Project settings and prompt listing.
- Host-side Docker launcher.
- Dynamic host UID/GID handling.
- Dynamic Docker socket group handling.
- Host Docker connectivity.
- Host Ollama connectivity.
- Project verification.
- Persistent run-state creation and display.

The CLI does not yet execute the complete autonomous workflow.

### 13.2 Orchestration state machine

Implemented in `prosaic/orchestration.py`:

- Persistent run records with schema versioning.
- Analyst, coder, and reviewer role sequencing.
- Coder revision limits.
- Reviewer approval and revisions-required outcomes.
- Failed-run recording and retry-state handling.
- Atomic replacement when saving state files.

The state machine is not yet connected to the runtime executor.

### 13.3 Runtime manager

Implemented in `prosaic/runtime.py`:

- Per-run private Docker network creation.
- Per-run adapter container startup.
- Adapter health checking.
- Host Ollama connectivity checking.
- Configured local model availability checking.
- Rootless DIND container startup.
- Run-specific DIND certificate and data volumes.
- DIND TLS/API readiness checking.
- OpenCode container startup.
- OpenCode version and DIND connectivity checking.
- OpenCode model-catalogue discovery.
- Managed OpenCode role-prompt execution.
- Per-role stdout and stderr log persistence.
- Run-specific resource cleanup.

### 13.4 Verified runtime tests

The following component and integration tests have passed.

**Per-run adapter and local model access**

- A private Docker network was created.
- A fresh adapter container joined that network and became healthy.
- The adapter had no host-published API port.
- The adapter reached host Ollama through the host gateway.
- Ollama model tags and model details were retrieved through the adapter.
- OpenCode connected to the adapter through the private network.
- OpenCode completed a file-writing task, and the resulting file was verified on the host.
- Test resources were cleaned up.

**Rootless DIND**

- Rootless DIND started without privileged mode.
- TLS certificate generation succeeded.
- The inner Docker API became ready.
- Docker Engine information was retrieved over TLS.
- The required `/run/user` runtime directory configuration was verified.
- Test containers, volumes, and network were cleaned up.

**OpenCode and DIND integration**

- OpenCode v2.6.4 started successfully.
- OpenCode reached the independent DIND daemon.
- The host Docker socket was absent from OpenCode.
- DIND client certificates were mounted read-only.
- Test resources were cleaned up.

**Model discovery and actual inference**

- OpenCode's model catalogue exposed the configured local Ollama model.
- An actual inference request was completed.
- OpenCode used its Write tool to create a worklog file.
- The file contents were verified on the host.
- Test resources were cleaned up.

**Managed runtime execution**

A fresh managed-runtime test exercised the newly implemented runtime methods together:

- Private network creation.
- Adapter startup and health readiness.
- Ollama connectivity and model verification.
- Rootless DIND startup and TLS readiness.
- OpenCode startup.
- OpenCode model discovery through the runtime manager.
- Role execution through `execute_opencode`.
- Actual local-model inference and a Write-tool operation.
- Host-side verification of the resulting worklog file.
- Managed execution output and log creation.
- Successful cleanup of test resources.

The test reported:

`MANAGED_EXECUTION_TEST_SUCCESS`

`MANAGED_EXECUTION_TEST_CLEANUP_COMPLETED`

This demonstrates successful managed component execution. It does not demonstrate that the orchestration state machine, role handoffs, or `prosaic run` CLI are integrated.

### 13.5 Remaining verification

The following are not yet established as complete:

- Full analyst → coder → reviewer execution.
- Automated reviewer verdict parsing and role handoffs.
- Coder revision cycles driven by reviewer feedback.
- Complete `prosaic run` invocation.
- Recovery of interrupted runs.
- Repeated and concurrent full Prosaic runs.
- Long-duration reliability.
- Docker Compose compatibility through DIND.
- Dashboard integration.

## 14. Outstanding implementation work

The next work should proceed in this order:

1. Integrate the runtime executor with the existing orchestration state machine.
2. Implement prompt loading and role-specific handoff artifacts.
3. Define and implement reliable reviewer verdict handling.
4. Implement coder/reviewer revision cycles and their persistent state transitions.
5. Implement `prosaic run` as the user-facing execution command.
6. Implement lifecycle reporting, failure recovery, and interruption handling.
7. Test the complete workflow with a fresh project.
8. Repeat tests to establish fresh-project readiness and reliability.
9. Test concurrent independent runs.
10. Validate Docker Compose compatibility through the inner Docker daemon.
11. Evaluate OpenCode's non-root execution and file ownership behaviour.
12. Integrate dashboard functionality with persistent run history.
13. Evaluate portability and the architecture required for future macOS support.

## 15. Acceptance criteria for the complete run workflow

The complete workflow is not finished until a real Prosaic invocation can:

- Resolve and validate the current project and its three role prompts.
- Create and track a persistent run record.
- Create an isolated per-run Docker network.
- Start a per-run adapter without publishing its API port on the host.
- Verify adapter health, host Ollama connectivity, configured model availability, and OpenCode model discovery with bounded retries.
- Start OpenCode and rootless DIND with the required private networking and TLS configuration.
- Keep the host Docker socket, host home, credentials, and unrelated host files inaccessible to the agent.
- Execute the analyst, coder, and reviewer workflow.
- Perform revision handoffs and record a final review outcome.
- Allow the agent to build and run application/test containers using its independent inner Docker daemon.
- Write source changes under `/src` and accurate worklogs under `/doc`.
- Preserve project data and clean up transient per-run resources after completion or failure.
- Report actionable errors and retain useful per-run diagnostic information.
- Support repeated and concurrent runs without resource collisions or cross-run cleanup.

A successful manual runtime or component-level test does not by itself satisfy these acceptance criteria.

---

**End of specification — Prosaic v0.8**
<!-- PROSAIC_TWO_LOOP_WORKFLOW_REQUIREMENTS -->

## Normative workflow clarification: two feedback loops

The intended analyst/coder/reviewer workflow has two distinct feedback loops.
They are separate responsibilities and must not be collapsed into a single
coder/reviewer exchange.

### 1. Analyst: strategic planning phase

The analyst runs once at the beginning of a task. It examines the project and
the user's requirements, develops an understanding of the relevant codebase,
identifies risks and important behaviours, and produces a durable plan.

The plan must specify:
- The requirements and acceptance criteria to be satisfied.
- The behaviours, edge cases and failure modes that need testing.
- The proposed test strategy and relevant project areas.
- What evidence will demonstrate that the requirements have been met.

The analyst's plan is an authoritative reference for subsequent work. Later
roles must not silently weaken or redefine its acceptance criteria.

### 2. Coder inner loop: implementation and self-testing

The coder is responsible for implementing the plan and iterating on its own
work before requesting independent review.

Its inner loop is:

1. Inspect the analyst's plan and relevant project material.
2. Write or modify the implementation and test suite.
3. Run the tests and inspect their actual output.
4. Diagnose failures and decide whether the implementation, tests, or both
   need correction.
5. Make corrections and run the tests again.
6. Repeat until its completion criteria are satisfied or its configured
   inner-loop limit is reached.

The coder must not simply weaken or remove tests to make them pass. Changes
must remain consistent with the analyst's requirements and acceptance
criteria.

The coder submits its work for review only after completing this inner loop,
or after explicitly reporting that its inner-loop limit was reached.

### 3. Reviewer outer loop: independent assessment and revision

The reviewer provides a genuinely independent assessment. It must evaluate
the analyst's original plan and acceptance criteria against the actual
implementation, tests and available execution evidence.

It must assess at least:
- Whether the required behaviours and edge cases are covered.
- Whether the tests meaningfully exercise the intended behaviours.
- Whether the tests are robust and avoid false confidence.
- Whether the implementation satisfies the requirements.
- Whether test results and other evidence support the coder's claims.

The reviewer must not rely solely on the coder's description that tests pass.
It should inspect and, where appropriate, independently execute the tests.

The reviewer produces an explicit verdict:
- Approved: the work satisfies the analyst's criteria and review requirements.
- Revisions required: actionable deficiencies remain.

When revisions are required, the findings return to the coder. The coder
addresses them and runs its inner loop again before submitting for another
review. This outer loop repeats until approval or its configured revision
limit is reached.

The reviewer must assess the work against the original analyst plan, not
merely against the coder's latest interpretation of the task.

### 4. Independent limits and recorded outcomes

The inner coder iteration limit and outer reviewer revision limit are
independent configuration values. Reaching either limit must be recorded
explicitly; exhausting one must not be reported as approval.

The worklog must preserve enough information to reconstruct both loops,
including:
- The analyst's plan and acceptance criteria.
- Coder iterations and their test commands/results.
- The work submitted for each review.
- Reviewer verdicts and actionable findings.
- The coder's responses to review findings.
- The final outcome and any iteration/revision limits reached.

The workflow must distinguish approval, exhausted limits and execution
failure. It must not claim approval merely because the coder's own tests pass.

### 5. Role-specific local models

The analyst, coder and reviewer are deliberately separate model roles, not
three prompt variants for one mandatory shared model.

Model selection, context length and temperature are configurable per role
through that role's prompt-file YAML front matter, with project defaults
providing fallbacks.

The intended local-inference allocation is:

- Analyst: prioritise strategic reasoning and large context capacity. It is
  acceptable for this infrequent phase to use a large model that requires
  system RAM and CPU offload and takes a long time.
- Coder: prioritise practical coding ability, tool use and instruction
  following, using a smaller and faster local model suitable for repeated
  inner-loop iterations.
- Reviewer: use a different model family/class from the coder wherever
  practical, to provide a meaningful independent second opinion. It should
  remain capable of evaluating code and tests while being efficient enough
  for repeated outer-loop reviews.

These are role-selection principles, not a requirement that every model fit
in GPU VRAM. Local-only inference remains mandatory; no cloud fallback is
permitted.

<!-- END PROSAIC_TWO_LOOP_WORKFLOW_REQUIREMENTS -->


<!-- PROSAIC_WORKFLOW_AND_ARCHITECTURE_RECONCILIATION_2026-12-19 -->
## Workflow and architecture reconciliation — 2026-12-19

This section consolidates the intended workflow and architectural
constraints established during implementation.

### Agent workflow

A Prosaic run has two distinct feedback loops.

1. **Analyst phase — once per run**
   - Examine the project and the task.
   - Produce a durable implementation plan.
   - Define acceptance criteria and completion conditions.
   - Identify risks, dependencies and a test strategy.
   - Do not silently weaken the criteria later to make an implementation
     appear successful.

2. **Coder inner loop**
   - Implement the plan.
   - Create or update tests as appropriate.
   - Run relevant tests and inspect their actual results.
   - Diagnose failures and make corrections.
   - Repeat until the completion criteria are satisfied or the configured
     coder iteration limit is reached.
   - Record each iteration, commands, results, failures and corrections
     in the worklog.

3. **Reviewer outer loop**
   - Independently assess the analyst's plan and acceptance criteria,
     implementation, tests and recorded evidence.
   - Return actionable findings when revisions are required.
   - Approve only when the evidence supports completion.
   - A rejection returns control to the coder inner loop.

The analyst phase is not repeated for ordinary reviewer revisions.
The coder inner-loop limit and reviewer outer-loop revision limit are
separate controls. Exhausting either limit must produce an explicit,
persisted outcome rather than silently claiming success.

The exact CLI name and configuration mechanism for the coder iteration
limit must be finalised against the current implementation before coding.

### Role-specific inference

- All inference is local through Ollama. There is no cloud-model fallback.
- Analyst, coder and reviewer prompts can specify their own model,
  context length and temperature through YAML front matter.
- Project defaults provide fallback values.
- The analyst should use a capable large-context reasoning model.
  Long execution times and CPU/system-RAM offload are acceptable.
- The coder should use a capable, instruction-following coding model
  suitable for repeated implementation and testing iterations.
- The reviewer should use a meaningfully different model family or
  class from the coder where practical, to provide an independent
  assessment.
- Bundled role defaults must be selected using models actually available
  in the target local Ollama installation, not assumed availability.

### Worklog and evidence

The worklog is persistent project data, separate from source control.
It records the analyst plan, acceptance criteria, coder iterations,
test commands and results, reviewer findings, coder responses and
final outcome.

The reviewer must be able to inspect the plan and the evidence supporting
completion. A successful command exit alone is not sufficient evidence
that all acceptance criteria have been met.

Project source remains separate from the worklog. Agent changes are made
to the project source copy, not to the original source from which the
project was populated.

### Runtime and isolation constraints

- Prosaic runs on the Ubuntu host and controls host Docker.
- Only Prosaic receives access to the host Docker socket.
- OpenCode must never receive the host Docker socket.
- OpenCode runs in a container and sees the project source at `/src`
  and the worklog at `/doc`.
- The adapter is a Prosaic-managed container, isolated on a per-run
  Docker network. It is not host-published and does not require a
  globally allocated host port.
- Rootless Docker-in-Docker runs on the same per-run network.
  OpenCode accesses it through its TLS client connection.
- DIND and OpenCode share the required `/src` and `/doc` paths.
- Per-run containers, networks and volumes are cleaned up after a run.
- Host Docker daemon configuration should remain at its normal defaults.
- The host Ollama service is reached through the adapter; Prosaic controls
  context length per request rather than changing host Ollama settings.
- Host UID and GID are discovered dynamically by the launcher.
- OpenCode must not receive the host home directory, SSH material,
  browser profiles or unrelated host credentials.
- Network access for the agent is permitted; inference remains local-only.

### Reliability and concurrency

- A new project should be usable immediately through `prosaic run`,
  without arbitrary manual waiting.
- Runtime readiness checks use bounded retries and actionable diagnostics.
- Each run has its own network and runtime resources, so concurrent
  projects do not depend on a shared adapter host port.
- Long-running and overnight work is acceptable. Reliability and
  completion quality take priority over throughput and GPU-only execution.

<!-- /PROSAIC_WORKFLOW_AND_ARCHITECTURE_RECONCILIATION_2026-12-19 -->


<!-- PROSAIC_CODER_LOOP_CLI_REQUIREMENTS -->

### Coder iteration limit CLI

- `prosaic run` exposes `--max-coder-iterations N`.
- The default is 3 iterations per coder attempt.
- The configured value is passed through to workflow orchestration.
- A run ending with `coder_iterations_exhausted` must not be reported as successful; the CLI returns exit code 2.
- Reaching the coder iteration limit does not skip reviewer assessment. The reviewer still evaluates the available implementation and evidence.
- Reviewer approval does not erase the fact that the coder iteration budget was exhausted.

<!-- END PROSAIC_CODER_LOOP_CLI_REQUIREMENTS -->


<!-- PROSAIC_HOST_CHECKOUT_DEVELOPMENT_MODE -->
## Development execution outside the Prosaic container

The intended production execution context is the Prosaic container started
by the host launcher. Its adapter reaches host Ollama using the Docker
host-gateway address `host.docker.internal:11434`.

Running the Python application directly from a host source checkout is a
development-only execution mode, not the intended production architecture.

In this mode, `host.docker.internal` must not be assumed to resolve.
The Ollama service URL must be explicitly overridden to
`http://localhost:11434` for host-side verification and other direct
host-side operations that contact Ollama.

The development instructions must document:
- How to run Prosaic directly from the source checkout.
- How to override the Ollama service URL for host-side execution.
- That the override is specific to host-side development.
- That the normal containerised runtime must retain its host-gateway
  endpoint and must not inherit an inappropriate host-loopback URL.

Host-side verification failure caused by an unresolvable Docker host-gateway
name must be diagnosed as an execution-context/configuration mismatch,
not as proof that Ollama is unavailable.

<!-- END PROSAIC_HOST_CHECKOUT_DEVELOPMENT_MODE -->

