# Prosaic — Project Specification

**Version:** 0.7
**Status:** CLI foundation, run-state tracking, and runtime component prototypes implemented; integrated autonomous execution remains outstanding
**Platform:** Ubuntu host initially, with future macOS support as an architectural goal

## 1. Purpose

Prosaic is a local-first, general-purpose AI agent orchestrator.

It provides a controlled environment in which an autonomous coding agent can inspect, modify, build, and test software projects using locally hosted AI models.

Prosaic is responsible for orchestration, configuration, isolation, lifecycle management, and run history. It must not need application-specific knowledge about the projects being developed.

All inference must remain local. There must be no automatic cloud-model fallback.

## 2. Architectural principles

- Local-first: model inference uses the host's local Ollama service.
- General-purpose: Prosaic must not encode application-specific build or test procedures.
- Autonomous execution: the agent can execute commands without interactive approval, within its explicitly supplied workspace.
- Filesystem containment: the agent must not have access to the host home directory, browser profiles, SSH keys, credentials, or unrelated host files.
- Independent execution: the agent controls its own Docker daemon and application/test containers.
- Transparent Docker workflow: the agent should use ordinary Docker and Docker Compose commands.
- Host Docker preservation: Prosaic must not require changes to the host Docker daemon configuration.
- Portability: avoid making Linux-specific container runtimes a fundamental architectural dependency.

## 3. System architecture

### 3.1 Host

The physical host provides:

- Docker Engine.
- Ollama and locally installed models.
- The Prosaic installation and project directories.
- Host Ollama, reachable by each Prosaic-managed per-run adapter container.

Prosaic's trusted container receives access to the host Docker socket. The OpenCode environment must never receive that socket or an equivalent host Docker control interface.

### 3.2 Prosaic container

The Prosaic container provides:

- Python CLI and application logic.
- Project discovery and configuration.
- Prompt loading and interpretation.
- Ollama adapter integration.
- OpenCode container orchestration.
- Rootless Docker-in-Docker lifecycle management.
- Run history and dashboard functionality.

It runs under the invoking host user's numeric UID and GID.

The launcher discovers these values dynamically. It also discovers the numeric GID of the host Docker socket and supplies that as a supplementary group.

Prosaic is trusted to control the host Docker Engine. Its Docker access must not be passed through to the agent.

### 3.3 OpenCode environment

The OpenCode environment provides:

- OpenCode as the autonomous coding agent.
- Its own home directory and browser profiles.
- Its own isolated Docker daemon.
- Docker CLI and Docker Compose support.
- Access to the project source at `/src`.
- Access to the agent's work log at `/doc`.

The OpenCode environment must not receive:

- The host home directory.
- Host browser profiles.
- Host SSH keys or credentials.
- The Prosaic installation or its configuration.
- The host Docker socket.
- Arbitrary host filesystem access.

Only explicitly designated project directories are mounted into the environment.

The agent may modify or delete files in its supplied workspace. The original project outside that workspace must remain unaffected unless the user deliberately copies or integrates changes.

### 3.4 Rootless Docker-in-Docker

The current implementation uses the official `docker:dind-rootless` image.

The tested configuration runs without `--privileged` and without changing the host Docker daemon configuration.

The OpenCode and DIND containers communicate over a private Docker network using TLS. Client certificates are made available to OpenCode through a read-only named volume.

The inner daemon owns its own image and container storage. It must not use the host Docker socket.

The final implementation must retain this separation.

## 4. Project structure

`prosaic new myproj` creates:

```text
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
```

### Directory responsibilities

- `source/`: the actual working copy of the software project. The user populates this directory, for example by copying an existing project or cloning a repository into it.
- `worklog/`: agent-generated documentation and work logs, kept outside the source repository.
- `prompts/`: user-defined prompts and task instructions.
- `scaffolding/`: Prosaic-managed supporting files and templates.
- `prosaic.json`: project metadata and format version.
- `settings.json`: project configuration and defaults.

The agent sees `source/` as `/src` and `worklog/` as `/doc`.

The `/doc` directory is specifically for documenting the agent's work, including a record of what it did for each commit. It is not a substitute for documentation maintained inside the source repository.

## 5. Configuration

The current initial settings include:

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

Each execution run has its own adapter container, listening on internal port 18473 on that run's private Docker network. OpenCode reaches it through the private network alias `prosaic-adapter`; the adapter port is not published on the host. The adapter reaches host Ollama through the host gateway.

All model requests must use this local adapter. Cloud inference fallback is prohibited.

Diagnostic logging that exposes complete prompt contents or tool definitions must be removed or disabled in production.

## 7. CLI

The current CLI commands are:

- `prosaic --version`
- `prosaic new <name>`
- `prosaic list`
- `prosaic verify`
- `prosaic runs create [--max-revisions N]`
- `prosaic runs show <run-id>`

`prosaic runs create` creates a persistent orchestration state record under `worklog/runs/`; it does not start containers or execute agents. `prosaic runs show` displays that record. The orchestration module also contains role-transition functions, but those functions are not yet connected to OpenCode.

The next execution command to implement is:

- `prosaic run <prompt>`

The CLI must discover the current project by locating `prosaic.json` in the current directory or its parent directories.

### Launcher

The host-side launcher is located at:

```text
~/Scratch/prosaic/bin/prosaic
```

It invokes the Prosaic Docker image and dynamically supplies:

- Host UID.
- Host GID.
- Host Docker socket GID.
- Current working directory and project mount.
- Host routing for `host.docker.internal`.

The launcher is intentionally not installed globally. Prosaic must not modify the user's shell configuration or `PATH`. Users may add the `bin` directory to their `PATH` if they choose.

## 8. `prosaic run` requirements

The run command is the next major implementation milestone.

It must:

1. Locate and validate the current Prosaic project.
2. Load project settings.
3. Resolve the requested prompt from the project's prompt directory.
4. Parse prompt-level model and generation settings where supplied.
5. Prepare the source and worklog directories.
6. Start or reuse the required isolated execution environment.
7. Start the rootless inner Docker daemon and wait until it is ready.
8. Start OpenCode with the appropriate configuration and permissions.
9. Connect OpenCode to the local Ollama adapter.
10. Allow OpenCode to use its own Docker daemon and ordinary Docker commands.
11. Execute the requested task autonomously.
12. Capture the execution result, errors, and relevant lifecycle information.
13. Preserve the agent's work log in `/doc`.
14. Clean up transient resources reliably without deleting project data.

### Filesystem permissions

OpenCode must be allowed to write to `/src` and `/doc`.

The external-directory permission for `/doc` must be configured centrally by Prosaic. Users must not need to modify individual project OpenCode configurations to enable work-log writing.

The agent must not be able to access arbitrary host directories through symlinks, path traversal, or accidental mounts.

### Lifecycle and reliability

The implementation must include:

- Container readiness checks and bounded retries.
- Clear startup and execution errors.
- Reliable shutdown and cleanup.
- Safe handling of interrupted runs.
- Appropriate persistence of inner Docker data.
- Protection against accidentally removing project data or reusable volumes.

Long-running tasks are acceptable. Reliability and output quality take priority over speed.

## 9. Dashboard and run history

Prosaic is intended to provide a dashboard and persistent run history.

The dashboard should expose useful run information, including status, selected model, context settings, elapsed time, and results.

These features must not compromise filesystem isolation or expose host Docker control to the agent.

## 10. Implementation status and verified tests

This section distinguishes implemented code from component-level tests and from
end-to-end Prosaic functionality. A successful manual component test does not
mean the complete `prosaic run` workflow is integrated.

### CLI and project management

Implemented, with previous tests confirming:

- Python package imports correctly from the Prosaic image.
- `prosaic new` creates the expected project structure and default role prompts.
- `prosaic list` discovers and lists prompts.
- Generated files and directories are owned by the invoking host user.
- The host launcher invokes the image successfully and supplies host UID/GID
  dynamically.
- Project creation and discovery work through the launcher.
- `prosaic verify` checks project metadata, project directories, project settings,
  Docker daemon access, and Ollama connectivity.

The CLI currently exposes `runs create` and `runs show`. The former creates a
persistent run-state record; the latter displays it. Neither command launches
agents or containers.

### Orchestration state machine

Implemented in `prosaic/orchestration.py`:

- Persistent run records with schema versioning.
- Analyst, coder, and reviewer role sequencing.
- Coder revision limits.
- Reviewer approval and revisions-required outcomes.
- Failed-run recording and retry-state handling.
- Atomic replacement when saving state files.

The CLI does not yet expose the individual role-transition operations, and the
state machine is not connected to actual OpenCode executions. Its presence is
not evidence that autonomous role handoffs are operational.

### Host services

Previous tests established:

- Docker socket access through a dynamically supplied supplementary socket GID.
- Ollama connectivity from the Prosaic container.
- Full `prosaic verify` passing all five checks.

The host Docker daemon configuration is not changed by the intended architecture.

### OpenCode and rootless Docker-in-Docker

Previous Phase 0 tests established:

- OpenCode runs in its own container.
- Official rootless DIND runs without privileged mode on the tested host.
- Inner Docker TLS connectivity works.
- OpenCode can use its independent Docker daemon.
- `/src` and `/doc` mounts work.
- Host home, SSH directory, and host Docker socket are absent from a nested
  application container.
- An autonomous coding task implemented a feature, built a test image, ran
  nine passing tests, and wrote its work log to `/doc`.

These validate prototype components, not Prosaic-managed lifecycle integration.

### Per-run adapter isolation and model access

A later manual test using the intended per-run adapter architecture established:

- A fresh private Docker network was created for the test.
- A fresh adapter container joined that network and became healthy.
- The adapter had no host-published API port.
- The adapter reached host Ollama through the host gateway.
- Ollama model tags and model details were retrieved through the adapter.
- OpenCode connected to the adapter using the private network endpoint.
- OpenCode completed a file-writing task, and the resulting file was verified
  in the host-mounted worklog directory.
- The test's adapter, OpenCode container, network, and temporary workspace were
  subsequently cleaned up successfully.

This was a manual component integration test. It did not invoke a complete
`prosaic run`, nor did it exercise Prosaic-managed rootless DIND lifecycle
management in that same test.

An earlier model-discovery failure was observed when the adapter's upstream
request to Ollama ended in a connection reset while OpenCode was requesting
model tags. Later manual attempts succeeded, but the original cause was not
established. The later successes do not prove that fresh-project model
discovery is reliably race-free.

OpenCode's own model-catalogue discovery must also be explicitly checked; a
successful model lookup through the adapter alone does not prove that OpenCode
has discovered the model before execution.

## 11. Outstanding work

1. Implement the Prosaic runtime manager to create and manage a private network
   and per-run adapter, OpenCode, and rootless DIND containers.
2. Integrate adapter health, upstream Ollama connectivity, model existence,
   and OpenCode model discovery into bounded, configurable readiness checks.
3. Investigate and repeatedly test the previously observed intermittent model
   discovery failure. Fresh projects must work without arbitrary user delays.
4. Connect the existing analyst/coder/reviewer state machine to real OpenCode
   executions, including prompt loading, handoffs, review verdicts, and
   revision cycles.
5. Implement `prosaic run <prompt>` as the user-facing execution command.
6. Implement reliable lifecycle reporting, persistent per-run logs, cleanup,
   and recovery from interrupted or failed runs.
7. Validate TLS certificate creation, access, persistence, and cleanup for
   rootless DIND.
8. Validate Docker Compose compatibility through the inner Docker daemon.
9. Evaluate OpenCode's non-root execution and file ownership behavior.
10. Perform repeated, concurrent, and long-duration autonomous-run tests.
11. Integrate dashboard functionality with persistent run history.
12. Evaluate portability and the architecture required for future macOS support.

The tested upstream OpenCode image is Alpine-based. Whether a different base
image is required remains a design decision; an Ubuntu-based OpenCode image
has not been established as an acceptance requirement.

## 12. Acceptance criteria for the `run` milestone

The milestone is not complete until a real Prosaic invocation can:

- Resolve and validate a project and requested prompt.
- Create and track a persistent run record.
- Create an isolated per-run Docker network.
- Start a per-run adapter without publishing its API port on the host.
- Verify adapter health, host Ollama connectivity, configured model
  availability, and OpenCode model discovery with bounded retries.
- Start OpenCode and rootless DIND with the required private networking and
  TLS configuration.
- Keep the host Docker socket, host home, credentials, and unrelated host
  files inaccessible to the agent.
- Execute the analyst, coder, and reviewer workflow, including revision
  handoffs and a recorded final review outcome.
- Allow the agent to build and run application/test containers using its
  independent inner Docker daemon.
- Write source changes under `/src` and accurate work logs under `/doc`.
- Preserve project data and clean up transient per-run resources after
  completion or failure.
- Report actionable errors and retain useful per-run diagnostic information.

A successful manual Phase 0 or component-level test does not by itself satisfy
these acceptance criteria.

---

## Version 0.6 — Default agent roles and handoffs

### Default prompts

Every newly created Prosaic project must contain three independently editable prompts:

- `prompts/analyst.md`
- `prompts/coder.md`
- `prompts/reviewer.md`

Prosaic supplies these from bundled templates when `prosaic new` creates a project. Editing a project's prompt files must not modify the bundled templates or prompts in other projects.

### Agent responsibilities

**Analyst**
- Inspects `/src` without modifying it.
- Documents project structure, technologies, behavior, build and test procedures.
- Designs a prioritized test strategy.
- Writes findings to `/doc/analysis.md`.
- Reports suspected bugs separately; does not fix them.

**Coder**
- Uses `/doc/analysis.md` as the implementation plan.
- Implements tests for existing behavior in `/src`.
- Does not change production code merely to make tests pass.
- Records changes, commands, test results, and suspected bugs in `/doc/implementation-log.md`.
- Responds to actionable reviewer findings.

**Reviewer**
- Independently inspects the analysis, source, tests, and implementation log.
- Evaluates coverage, assertions, edge cases, reliability, maintainability, and test validity.
- Does not modify source or tests.
- Writes findings and an explicit approval or revision-required verdict to `/doc/review.md`.

### Handoff and iteration

The role documents are durable handoff artifacts. The intended workflow is:

1. Analyst completes `/doc/analysis.md`.
2. Coder implements the test suite and records work in `/doc/implementation-log.md`.
3. Reviewer independently evaluates the result and writes `/doc/review.md`.
4. If revisions are required, Coder addresses the findings and Reviewer evaluates the revised work.
5. The workflow records its final review outcome in the worklog.

The orchestration must not treat a successful test run as proof that the test suite is adequate. Reviewer approval is a separate quality gate.

The prompts define role responsibilities; Prosaic must implement and manage the execution sequence, handoffs, iteration, and run status. Creating the prompts alone does not constitute implementation of that workflow.

---

## v0.7 — Per-run adapter isolation and model readiness

### Adapter deployment

1. The Ollama compatibility adapter is a first-class Prosaic component,
   packaged as its own container image.
2. Prosaic MUST start and manage an adapter container for each execution run.
3. The adapter MUST NOT run as a manually managed host process.
4. The adapter MUST NOT receive the host Docker socket or host home directory.
5. The adapter MUST connect to the host Ollama service through the host
   gateway, using a configurable endpoint.
6. The adapter MUST expose its API only on the private network belonging
   to its execution run. It MUST NOT publish a host port.

### Network isolation and concurrency

1. Each execution run MUST have its own Docker network.
2. Each run MUST have its own adapter container and OpenCode container.
3. OpenCode MUST connect to the adapter using a private network alias,
   not a host address or host-published port.
4. The adapter MAY use the same internal listening port in every run,
   because the networks are isolated.
5. Concurrent projects MUST NOT contend for host adapter ports.
6. Prosaic MUST namespace and track all per-run Docker resources and
   clean them up without affecting other runs.

### Model readiness

1. Prosaic MUST verify adapter health before starting OpenCode.
2. Prosaic MUST verify that the configured local Ollama model is discoverable
   through the adapter before attempting agent execution.
3. Readiness checks MUST distinguish adapter connectivity, Ollama
   connectivity, model existence, and OpenCode model discovery.
4. Readiness retries MUST have a configurable, bounded timeout.
5. Failure MUST produce a useful diagnostic identifying the failing layer.
6. A newly created project MUST NOT require the user to wait an arbitrary
   period before its first execution.

### Local-only inference

All inference MUST use locally available Ollama models. Prosaic MUST NOT
silently fall back to cloud model providers.

### Observability

1. Normal execution MUST report meaningful lifecycle progress and failures.
2. Verbose mode MUST report container lifecycle, readiness checks,
   model discovery, and role transitions.
3. Debug mode MUST include diagnostic details and relevant container logs.
4. Per-run logs MUST be persisted in the project's worklog.
5. Logs MUST NOT disclose credentials, private keys, or unnecessary
   prompt contents.

---

**End of specification — Prosaic v0.7**
