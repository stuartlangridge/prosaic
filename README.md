# Prosaic

**Have a local AI write tests for or otherwise inspect an existing project safely.**

Prosaic is a local-first AI agent orchestrator designed primarily to retrofit automated test suites onto existing software projects, particularly projects that were developed with little or no automated testing.

It gives a locally hosted AI coding agent an isolated environment in which it can inspect a project, understand its behavior, write tests, execute them, and document its work, while keeping the AI agent away from other files on the host computer so that it can be allowed to make changes without individual approval.

Prosaic can also be used for other software development and code inspection tasks. Its default workflow, however, is focused on understanding an existing project and building a useful test suite for it.

## The default workflow

A new Prosaic project includes three agent prompts:

### Analyst

The analyst inspects the existing project and develops an understanding of its structure, technologies, behavior, and dependencies.

It produces a test strategy identifying important functionality, test boundaries, edge cases, and suggested testing priorities.

The analyst does not modify the project's source code.

### Coder

The coder implements the proposed tests.

It runs the test suite, investigates failures, and iteratively improves the tests in response to review feedback.

The default objective is to test existing behavior, not to change production code to make tests pass.

### Reviewer

The reviewer independently evaluates the test suite.

It looks for missing coverage, weak assertions, untested edge cases, brittle tests, false positives, and tests that merely reproduce implementation details.

It provides actionable feedback to the coder, who revises the tests accordingly.

The coder and reviewer iterate until the test suite meets an acceptable quality standard.

The analyst, coder, and reviewer prompts are independently configurable. Users can modify them or create entirely different prompts for other tasks.

## Design principles

- **Local-first inference:** all model inference uses locally hosted Ollama models. There is no cloud-model fallback. (If you want to use cloud models because they provide better abilities... use another project. Prosaic is local-only models and will remain that way.)
- **Project isolation:** the agent receives access only to the project workspace and supporting directories explicitly provided to it.
- **Autonomous execution:** the agent can run commands, build containers, and execute tests without requiring approval for each operation.
- **Independent Docker environment:** the agent uses its own Docker daemon rather than receiving access to the host Docker socket.
- **General-purpose execution:** Prosaic does not need to know how a particular project is built or tested. The agent discovers that itself.
- **Work documentation:** the agent records its activities and commit-related work logs separately from the project's own documentation.
- **Preservation of the original project:** the agent works on a designated copy of the project. The original remains untouched unless the user deliberately integrates the changes.

## Architecture

Prosaic runs on the host through a Docker container.

The architecture consists of three main parts:

1. **Prosaic:** manages projects, prompts, configuration, execution, and run history.
2. **OpenCode:** provides the autonomous coding agent and its tools.
3. **Rootless Docker-in-Docker:** provides an independent Docker environment for building and running application and test containers.

Ollama runs on the host and provides local model inference through a Prosaic-managed adapter.

The agent does not receive the host Docker socket or access to the host user's home directory, browser profiles, SSH keys, or unrelated credentials.

The isolation is designed primarily to contain accidental agent mistakes and limit filesystem visibility. It is not intended to be a security boundary against sophisticated container escapes or deliberate kernel exploitation.

## Project structure

A Prosaic project is created with `prosaic new myproj`:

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

- `source/` — the working copy of the software project being inspected or modified.
- `worklog/` — Prosaic's records of agent activity and work performed, including documentation associated with commits.
- `prompts/` — the analyst, coder and reviewer instructions that define the default test-suite workflow.
- `scaffolding/` — supporting templates and files managed by Prosaic.
- `prosaic.json` — project metadata.
- `settings.json` — project configuration and execution defaults.

The agent sees `source/` as `/src` and `worklog/` as `/doc`.

Project documentation belonging to the software being inspected should remain inside `source/`, in the normal location for that project.

## Requirements

The initial implementation targets an Ubuntu Linux host with:

- Docker Engine.
- Ollama.
- Locally installed Ollama models.
- A working Docker socket.
- Network access from the containers to the host Ollama adapter.

OpenCode and its independent rootless Docker environment are managed by Prosaic.

## Getting started

The Prosaic repository currently provides a host-side launcher at:

```text
bin/prosaic
```

It is intentionally not installed globally or added to the user's `PATH`.

Build the Prosaic image:

```bash
docker build -t prosaic:dev .
```

Create a project:

```bash
mkdir my-project
cd my-project

/path/to/prosaic/bin/prosaic new myproj
```

List available prompts:

```bash
cd myproj
/path/to/prosaic/bin/prosaic list
```

Verify the project and host services:

```bash
/path/to/prosaic/bin/prosaic verify
```

The launcher discovers the host UID, GID, and Docker socket GID dynamically.

Run the default workflow from inside the Prosaic project:

```bash
/path/to/prosaic/bin/prosaic run
```

No task description is required. The role prompts in `prompts/` define the analyst, coder and reviewer work. Edit those prompts if you deliberately want a different workflow.

To use an existing project, copy it or clone its repository into the new project's `source/` directory.

## Current development status

Prosaic is under active development.

Implemented and tested:

- Initial Python application and CLI.
- Project creation and discovery.
- Project settings and prompt listing.
- Host-side Docker launcher.
- Dynamic host UID/GID handling.
- Dynamic Docker socket group handling.
- Host Docker connectivity.
- Host Ollama connectivity.
- Project verification.

Previously validated in prototype tests:

- OpenCode execution using local Ollama models.
- Native model tool calling.
- Independent rootless Docker-in-Docker.
- TLS communication with the inner Docker daemon.
- Source and work-log mounts.
- Autonomous code modification and test execution.
- Work-log generation.

Still under development:

- Default analyst, coder, and reviewer prompts.
- `prosaic run` and full execution orchestration.
- Automated agent iteration.
- Run lifecycle management and recovery.
- Persistent run history and dashboard.
- Long-duration reliability testing.

The current CLI foundation is functional, but the complete autonomous Prosaic workflow is not yet implemented.

## Project philosophy

Prosaic is intended to make it practical to apply modern automated testing to existing software without first requiring the project to be redesigned around a testing framework.

The AI should learn the project before changing it, establish what its existing behavior is, and produce tests that help preserve that behavior in the future.

The goal is not simply to generate more tests.

The goal is to produce a useful, maintainable test suite that gives an existing project a foundation for safer future development.
