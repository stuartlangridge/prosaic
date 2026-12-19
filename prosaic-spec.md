# Prosaic — Project Specification

**Version:** 0.5  
**Status:** CLI foundation and host-service verification implemented; autonomous run orchestration next  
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
- The host-side Ollama adapter, listening on port 18473.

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
│   └── analyst.md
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

The adapter listens on port 18473. The OpenCode environment accesses it through host routing.

All model requests must use this local adapter. Cloud inference fallback is prohibited.

Diagnostic logging that exposes complete prompt contents or tool definitions must be removed or disabled in production.

## 7. CLI

The current CLI commands are:

- `prosaic --version`
- `prosaic new <name>`
- `prosaic list`
- `prosaic verify`

The next command to implement is:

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

## 10. Verified implementation

The following tests have passed.

### CLI and project management

- Python package imports correctly from the Prosaic image.
- `prosaic new` creates the expected project structure.
- `prosaic list` discovers and lists prompts.
- Generated files and directories are owned by the invoking host user.
- The host launcher invokes the image successfully.
- Project creation and discovery work through the launcher.

### Host services

- Docker socket access works using a dynamically supplied supplementary socket GID.
- Ollama connectivity works from the Prosaic container.
- The current host has 13 locally available models.
- Full `prosaic verify` passes all five checks:
  - Project metadata.
  - Project directories.
  - Project settings.
  - Docker daemon access.
  - Ollama connectivity.

### OpenCode and isolated Docker

Previous Phase 0 tests established:

- OpenCode runs in its own container.
- Official rootless DIND runs without privileged mode on the tested host.
- Inner Docker TLS connectivity works.
- OpenCode can use its independent Docker daemon.
- `/src` and `/doc` mounts work.
- Host home, SSH directory, and host Docker socket are absent from a nested application container.
- OpenCode can use native tools to read and write source files.
- An autonomous coding task successfully implemented a feature, built a test image, ran nine passing tests, and wrote its work log to `/doc`.

These are prototype validations, not proof that the complete Prosaic application has been integrated.

## 11. Outstanding work

1. Implement `prosaic run`.
2. Integrate the Ollama adapter into the Prosaic runtime.
3. Implement OpenCode and rootless DIND lifecycle management.
4. Implement centrally managed OpenCode configuration and `/doc` permissions.
5. Validate Docker Compose compatibility.
6. Evaluate OpenCode's non-root execution and file ownership behavior.
7. Harden cleanup, error handling, and interrupted-run recovery.
8. Validate TLS certificate lifecycle and storage.
9. Perform repeated and long-duration autonomous-run tests.
10. Decide whether to retain the upstream Alpine-based OpenCode image or derive a custom Ubuntu 24.04-based image. The currently tested upstream image is Alpine 3.24.1, so an Ubuntu requirement has not yet been met.
11. Integrate dashboard and run history functionality.
12. Validate the architecture for future macOS support.

## 12. Acceptance criteria for the next milestone

The `run` milestone is not complete until a real Prosaic invocation can:

- Resolve a project and prompt.
- Start the isolated OpenCode and rootless DIND environment.
- Connect to the local Ollama adapter.
- Execute an autonomous coding task.
- Build and run an application/test container using the inner Docker daemon.
- Write changes under `/src`.
- Write an accurate work log under `/doc`.
- Keep host home, credentials, and host Docker control inaccessible to the agent.
- Clean up correctly after completion or failure.

A successful manual Phase 0 test does not by itself satisfy these acceptance criteria.

---

**End of specification — Prosaic v0.4**