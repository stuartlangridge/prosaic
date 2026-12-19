# Prosaic — Implementation Status

**Status date:** 2026-12-19
**Specification:** v0.7
**Overall status:** Runtime integration outstanding

This document records inspected implementation and demonstrated tests.
It distinguishes implemented code from independently tested prototypes
and from requirements that remain outstanding.

## 1. Implemented application components

### Project management — implemented

File: `prosaic/projects.py`

- Creates project directories: source, worklog, prompts, scaffolding.
- Creates project metadata and default settings.
- Installs analyst, coder and reviewer prompt templates.
- Supports dynamic host UID/GID ownership through environment variables.
- Provides project discovery and settings loading.

Known discrepancy:
- The default `ollama.adapter_url` is currently
  `http://host.docker.internal:18473`.
- The intended runtime URL is
  `http://prosaic-adapter:18473` on the per-run private network.

### OpenCode configuration — implemented

File: `prosaic/opencode_config.py`

- Builds OpenCode configuration.
- Requires an `ollama/` model identifier.
- Configures the adapter as the OpenCode Ollama-compatible provider.
- Grants `/doc/**` access.
- Produces `OPENCODE_CONFIG_CONTENT`.

Known limitation:
- No integrated runtime caller currently invokes this configuration builder.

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
- Is not the runtime readiness system required by v0.7.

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

The existing run commands manage persistent state records. They do not
launch agents or containers.

### Orchestration state machine — implemented

File: `prosaic/orchestration.py`

- Persistent JSON run state.
- Analyst → coder → reviewer transitions.
- Reviewer approval and revision requests.
- Bounded coder revision cycles.
- Failed attempts and retry support.
- Atomic state-file replacement.

Limitation:
- State transitions are not yet connected to actual OpenCode executions.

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

File: `adapter/Dockerfile`

- Python 3.14 Alpine.
- Adapter implementation.
- Internal listening port 18473.
- Docker health check.
- Defaults to host Ollama at `host.docker.internal:11434`.

### Launcher

File: `bin/prosaic`

- Discovers host UID and GID dynamically.
- Discovers Docker socket GID dynamically.
- Mounts the project directory.
- Mounts the host Docker socket into Prosaic.
- Does not directly mount the host Docker socket into OpenCode.

## 3. Demonstrated tests

### Adapter and OpenCode integration — passed

On 2026-12-19, a fresh test run demonstrated:

- Creation of a new private Docker network.
- Creation and successful health check of a new adapter container.
- Adapter connection to host Ollama.
- Successful model discovery through the adapter.
- Successful OpenCode connection through the private network alias.
- Successful OpenCode Write tool execution.
- Successful creation and host-side verification of a worklog file.
- OpenCode exit code 0.
- No host-published adapter port.

The test used existing built image tags, but newly created containers and a
new isolated network.

The test resources and temporary workspace were subsequently removed.
Cleanup was verified.

This was a manually orchestrated integration test, not a complete
`prosaic run`.

### Earlier model-discovery intermittency — unresolved root cause

A historical failure produced `ModelUnavailableError` during model
discovery. Adapter logs showed an upstream connection reset while
requesting Ollama's `/api/tags`.

Later attempts succeeded, and the failure has not been reproduced in the
final intended-architecture test.

The precise cause has not been established. Bounded readiness checks and
useful diagnostics remain required.

### Rootless DIND — prototype tested

Rootless Docker-in-Docker was tested separately.

Intended arrangement:
- Per-run DIND container.
- OpenCode connects over TLS using `DOCKER_HOST=tcp://docker:2376`.
- DIND and OpenCode share `/src` and `/doc`.
- OpenCode receives client certificates, not the host Docker socket.

Full integration with the runtime manager remains outstanding.

## 4. Intended architecture — preserve these decisions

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

## 5. Outstanding implementation

1. Runtime manager and per-run Docker resource lifecycle.
2. Per-run private network creation and teardown.
3. Adapter container creation, health checks and diagnostics.
4. Host Ollama connectivity and configured-model verification.
5. Rootless DIND lifecycle and TLS certificate management.
6. OpenCode container creation and execution.
7. Role prompt loading and execution.
8. Integration with the existing orchestration state machine.
9. `prosaic run` CLI command.
10. Bounded readiness retries and layer-specific diagnostics.
11. Lifecycle progress, verbose and debug logging.
12. Persisted per-run logs in the worklog.
13. Interruption handling and reliable cleanup.
14. Repeated-run and concurrent-run acceptance testing.
15. Fresh-project model discovery acceptance testing.

## 6. Recommended implementation order

1. Inspect remaining adapter and DIND implementation details as needed.
2. Implement the per-run runtime manager.
3. Integrate adapter and model readiness checks.
4. Integrate DIND and OpenCode execution.
5. Connect role execution to the existing state machine.
6. Add `prosaic run` and lifecycle reporting.
7. Run acceptance tests, including concurrency and cleanup.

## 7. Important working rules

- Do not expose the host Docker socket to OpenCode.
- Do not change host Docker daemon configuration without necessity.
- Do not hard-code host UID or GID.
- Do not publish a fixed adapter host port.
- Do not silently fall back to cloud inference.
- Do not mark an acceptance criterion complete without demonstrated evidence.
- Preserve existing unrelated Docker resources during tests.
- Use `/tmp` only for temporary test artifacts.
- Keep the actual project under `~/Scratch/prosaic`.


# Completed work

- [x] Updated the OpenCode runtime image from 2.0.0 to 2.6.4.
- [x] Rebuilt `prosaic-opencode:dev` and verified its version with `opencode --version`.
